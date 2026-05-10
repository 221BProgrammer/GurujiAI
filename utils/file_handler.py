"""
GuruAI - utils/file_handler.py
Handles all file I/O operations for uploaded syllabi and exports.
Provides:
  • File type detection & validation
  • PDF text extraction (pdfplumber → pypdf → PyPDF2 fallback chain)
  • Image reading & base64 encoding (for llama3.2 vision)
  • Plain text / markdown file reading
  • Temporary file management (write, cleanup)
  • File size & page count checks
  • Supported format registry
  • Export helpers (write JSON / CSV / TXT to disk)
  • Upload metadata extraction
  • Safe filename sanitisation
  • Directory management (data/, uploads/)

No Streamlit imports — this module is pure Python I/O.
Pages call these functions and handle st.* UI themselves.
"""

import os
import io
import re
import csv
import json
import base64
import shutil
import hashlib
import tempfile
import datetime
import mimetypes
from pathlib import Path
from typing import Literal

BASE_DIR     = Path(__file__).parent.parent          # project root
DATA_DIR     = BASE_DIR / "data"
UPLOADS_DIR  = DATA_DIR / "uploads"
EXPORTS_DIR  = DATA_DIR / "exports"

MAX_FILE_SIZE_MB  = 20       # maximum upload size
MAX_PDF_PAGES     = 100      # maximum pages to extract from a PDF
MAX_TEXT_CHARS    = 50_000   # maximum characters returned from any file

SUPPORTED_PDF        = {".pdf"}
SUPPORTED_IMAGES     = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
SUPPORTED_TEXT       = {".txt", ".md", ".rst", ".csv"}
SUPPORTED_ALL        = SUPPORTED_PDF | SUPPORTED_IMAGES | SUPPORTED_TEXT

MIME_TO_EXT: dict[str, str] = {
    "application/pdf": ".pdf",
    "image/png":       ".png",
    "image/jpeg":      ".jpg",
    "image/webp":      ".webp",
    "image/gif":       ".gif",
    "text/plain":      ".txt",
    "text/markdown":   ".md",
    "text/csv":        ".csv",
}



def ensure_dirs() -> None:
    """Create all required data directories if they don't exist."""
    for d in [DATA_DIR, UPLOADS_DIR, EXPORTS_DIR]:
        d.mkdir(parents=True, exist_ok=True)


def get_uploads_dir() -> Path:
    """Return the uploads directory path, creating it if needed."""
    ensure_dirs()
    return UPLOADS_DIR


def get_exports_dir() -> Path:
    """Return the exports directory path, creating it if needed."""
    ensure_dirs()
    return EXPORTS_DIR



def detect_type(
    filename: str = "",
    mime_type: str = "",
    file_bytes: bytes = b"",
) -> Literal["pdf", "image", "text", "unknown"]:
    """
    Detect a file's type from its name, MIME type, or magic bytes.
    Tries all three methods in order, returning on the first match.

    Args:
        filename   : Original filename (e.g. "syllabus.pdf").
        mime_type  : MIME type string (e.g. "application/pdf").
        file_bytes : Raw file bytes (for magic-byte detection).

    Returns:
        "pdf" | "image" | "text" | "unknown"
    """
    # 1. Extension-based detection
    if filename:
        ext = Path(filename).suffix.lower()
        if ext in SUPPORTED_PDF:
            return "pdf"
        if ext in SUPPORTED_IMAGES:
            return "image"
        if ext in SUPPORTED_TEXT:
            return "text"

    # 2. MIME-type based detection
    if mime_type:
        if "pdf" in mime_type:
            return "pdf"
        if mime_type.startswith("image/"):
            return "image"
        if mime_type.startswith("text/") or "markdown" in mime_type:
            return "text"

    # 3. Magic bytes detection
    if file_bytes:
        if file_bytes[:4] == b"%PDF":
            return "pdf"
        # PNG: 89 50 4E 47
        if file_bytes[:4] == b"\x89PNG":
            return "image"
        # JPEG: FF D8 FF
        if file_bytes[:3] == b"\xff\xd8\xff":
            return "image"
        # WEBP: RIFF....WEBP
        if file_bytes[:4] == b"RIFF" and file_bytes[8:12] == b"WEBP":
            return "image"
        # GIF
        if file_bytes[:6] in (b"GIF87a", b"GIF89a"):
            return "image"
        # Plain text (heuristic: mostly printable ASCII)
        try:
            sample = file_bytes[:512].decode("utf-8", errors="strict")
            if sample.isprintable() or "\n" in sample:
                return "text"
        except UnicodeDecodeError:
            pass

    return "unknown"


def validate_upload(
    filename: str,
    file_bytes: bytes,
    mime_type: str = "",
    max_size_mb: float = MAX_FILE_SIZE_MB,
) -> dict:
    """
    Validate an uploaded file for type, size, and readability.

    Args:
        filename    : Original filename.
        file_bytes  : Raw bytes.
        mime_type   : MIME type string.
        max_size_mb : Maximum allowed size in MB.

    Returns:
        {
            "valid":    bool,
            "errors":   list[str],
            "warnings": list[str],
            "type":     "pdf" | "image" | "text" | "unknown",
            "size_kb":  float,
            "size_mb":  float,
        }
    """
    errors   : list[str] = []
    warnings : list[str] = []

    # Size check
    size_bytes = len(file_bytes)
    size_kb    = round(size_bytes / 1024, 1)
    size_mb    = round(size_bytes / (1024 * 1024), 2)

    if size_bytes == 0:
        errors.append("File is empty.")
    elif size_mb > max_size_mb:
        errors.append(
            f"File is too large ({size_mb} MB). Maximum allowed: {max_size_mb} MB."
        )
    elif size_mb > max_size_mb * 0.8:
        warnings.append(f"File is large ({size_mb} MB). Processing may be slow.")

    # Type check
    file_type = detect_type(filename, mime_type, file_bytes)
    if file_type == "unknown":
        ext = Path(filename).suffix.lower()
        errors.append(
            f"Unsupported file type '{ext}'. "
            f"Supported: PDF, PNG, JPG, WEBP, TXT, MD."
        )

    # Filename check
    if not filename.strip():
        errors.append("Filename is empty.")

    return {
        "valid":    len(errors) == 0,
        "errors":   errors,
        "warnings": warnings,
        "type":     file_type,
        "size_kb":  size_kb,
        "size_mb":  size_mb,
    }


def get_file_info(filename: str, file_bytes: bytes, mime_type: str = "") -> dict:
    """
    Extract metadata about an uploaded file.

    Returns:
        {
            "filename", "extension", "type", "size_kb", "size_mb",
            "mime_type", "md5_hash", "is_supported"
        }
    """
    ext       = Path(filename).suffix.lower()
    file_type = detect_type(filename, mime_type, file_bytes)
    size_kb   = round(len(file_bytes) / 1024, 1)
    size_mb   = round(len(file_bytes) / (1024 * 1024), 2)
    md5_hash  = hashlib.md5(file_bytes).hexdigest()[:8]

    return {
        "filename":     filename,
        "extension":    ext,
        "type":         file_type,
        "size_kb":      size_kb,
        "size_mb":      size_mb,
        "mime_type":    mime_type or mimetypes.guess_type(filename)[0] or "unknown",
        "md5_hash":     md5_hash,
        "is_supported": file_type != "unknown",
    }



def extract_text_from_pdf(
    file_bytes: bytes,
    max_pages: int = MAX_PDF_PAGES,
    max_chars: int = MAX_TEXT_CHARS,
) -> dict:
    """
    Extract plain text from a PDF file.
    Tries pdfplumber → pypdf → PyPDF2 in order, returning on first success.

    Args:
        file_bytes : Raw PDF bytes.
        max_pages  : Maximum number of pages to extract.
        max_chars  : Maximum characters to return.

    Returns:
        {
            "text":       str,
            "pages":      int,
            "method":     str,   # which library succeeded
            "truncated":  bool,
            "error":      str | None,
        }
    """
    result = {
        "text":      "",
        "pages":     0,
        "method":    "",
        "truncated": False,
        "error":     None,
    }

    try:
        import pdfplumber

        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            pages_text = []
            n_pages    = min(len(pdf.pages), max_pages)

            for page in pdf.pages[:n_pages]:
                text = page.extract_text()
                if text:
                    pages_text.append(text)

            combined = "\n".join(pages_text)
            if combined.strip():
                result["text"]   = _clean_extracted_text(combined)
                result["pages"]  = n_pages
                result["method"] = "pdfplumber"

                if len(result["text"]) > max_chars:
                    result["text"]      = result["text"][:max_chars]
                    result["truncated"] = True
                return result

    except ImportError:
        pass   # pdfplumber not installed, try next
    except Exception as e:
        result["error"] = f"pdfplumber: {e}"
    try:
        from pypdf import PdfReader

        reader     = PdfReader(io.BytesIO(file_bytes))
        n_pages    = min(len(reader.pages), max_pages)
        pages_text = []

        for page in reader.pages[:n_pages]:
            text = page.extract_text()
            if text:
                pages_text.append(text)

        combined = "\n".join(pages_text)
        if combined.strip():
            result["text"]   = _clean_extracted_text(combined)
            result["pages"]  = n_pages
            result["method"] = "pypdf"

            if len(result["text"]) > max_chars:
                result["text"]      = result["text"][:max_chars]
                result["truncated"] = True
            return result

    except ImportError:
        pass
    except Exception as e:
        result["error"] = f"pypdf: {e}"

    try:
        import PyPDF2

        reader     = PyPDF2.PdfReader(io.BytesIO(file_bytes))
        n_pages    = min(len(reader.pages), max_pages)
        pages_text = []

        for page in reader.pages[:n_pages]:
            text = page.extract_text()
            if text:
                pages_text.append(text)

        combined = "\n".join(pages_text)
        if combined.strip():
            result["text"]   = _clean_extracted_text(combined)
            result["pages"]  = n_pages
            result["method"] = "PyPDF2"

            if len(result["text"]) > max_chars:
                result["text"]      = result["text"][:max_chars]
                result["truncated"] = True
            return result

    except ImportError:
        result["error"] = "No PDF library available. Install pdfplumber: pip install pdfplumber"
    except Exception as e:
        result["error"] = f"PyPDF2: {e}"

    return result


def get_pdf_page_count(file_bytes: bytes) -> int:
    """
    Return the number of pages in a PDF without extracting text.

    Returns:
        Page count, or -1 on failure.
    """
    try:
        import pdfplumber
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            return len(pdf.pages)
    except Exception:
        pass
    try:
        from pypdf import PdfReader
        return len(PdfReader(io.BytesIO(file_bytes)).pages)
    except Exception:
        pass
    return -1


def _clean_extracted_text(text: str) -> str:
    """
    Clean raw PDF-extracted text:
    - Remove page number patterns
    - Collapse excessive blank lines
    - Strip non-printable characters
    """
    lines   = text.splitlines()
    cleaned = []

    for line in lines:
        stripped = line.strip()
        # Skip page number lines
        if re.match(r"^(page\s*\d+\s*(of\s*\d+)?|\d+\s*of\s*\d+|-\s*\d+\s*-)$",
                    stripped, re.IGNORECASE):
            continue
        # Skip lines that are just whitespace or single chars
        if len(stripped) < 2:
            cleaned.append("")   # preserve paragraph breaks
            continue
        cleaned.append(stripped)

    # Collapse 3+ blank lines into 2
    result = re.sub(r"\n{3,}", "\n\n", "\n".join(cleaned))
    return result.strip()



def image_to_base64(file_bytes: bytes, mime_type: str = "image/jpeg") -> str:
    """
    Convert raw image bytes to a base64-encoded data URI.
    Used for sending images to llama3.2 vision endpoint.

    Args:
        file_bytes : Raw image bytes.
        mime_type  : MIME type e.g. "image/png".

    Returns:
        Base64 data URI string: "data:image/png;base64,..."
    """
    b64 = base64.b64encode(file_bytes).decode("utf-8")
    return f"data:{mime_type};base64,{b64}"


def image_to_base64_raw(file_bytes: bytes) -> str:
    """
    Return just the raw base64 string (no data URI prefix).
    Used when the API endpoint expects bare base64.
    """
    return base64.b64encode(file_bytes).decode("utf-8")


def get_image_dimensions(file_bytes: bytes) -> tuple[int, int] | None:
    """
    Return (width, height) for an image, or None if PIL is not available.
    """
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(file_bytes))
        return img.size   # (width, height)
    except Exception:
        return None


def resize_image_if_needed(
    file_bytes: bytes,
    max_dimension: int = 1600,
    quality: int = 85,
) -> bytes:
    """
    Resize an image if either dimension exceeds max_dimension.
    Returns original bytes if PIL is not available or resizing fails.

    Args:
        file_bytes    : Raw image bytes.
        max_dimension : Maximum width or height in pixels.
        quality       : JPEG/WebP quality (1–95).

    Returns:
        Possibly resized image bytes.
    """
    try:
        from PIL import Image

        img    = Image.open(io.BytesIO(file_bytes))
        w, h   = img.size

        if max(w, h) <= max_dimension:
            return file_bytes   # no resize needed

        # Calculate new size preserving aspect ratio
        scale  = max_dimension / max(w, h)
        new_w  = int(w * scale)
        new_h  = int(h * scale)
        resized = img.resize((new_w, new_h), Image.LANCZOS)

        buffer = io.BytesIO()
        fmt    = img.format or "JPEG"
        resized.save(buffer, format=fmt, quality=quality)
        return buffer.getvalue()

    except Exception:
        return file_bytes   # return original on failure



def read_text_file(
    file_bytes: bytes,
    max_chars: int = MAX_TEXT_CHARS,
    encoding: str = "utf-8",
) -> dict:
    """
    Read a plain text or markdown file.

    Args:
        file_bytes : Raw file bytes.
        max_chars  : Maximum characters to return.
        encoding   : Text encoding (default utf-8, falls back to latin-1).

    Returns:
        {
            "text":      str,
            "truncated": bool,
            "encoding":  str,
            "error":     str | None,
        }
    """
    # Try UTF-8 first, then latin-1 as fallback
    for enc in [encoding, "latin-1", "cp1252"]:
        try:
            text = file_bytes.decode(enc)
            truncated = len(text) > max_chars
            return {
                "text":      text[:max_chars] if truncated else text,
                "truncated": truncated,
                "encoding":  enc,
                "error":     None,
            }
        except (UnicodeDecodeError, LookupError):
            continue

    return {
        "text":      "",
        "truncated": False,
        "encoding":  "unknown",
        "error":     "Could not decode file — unknown encoding.",
    }


def read_csv_file(
    file_bytes: bytes,
    max_rows: int = 500,
) -> dict:
    """
    Read a CSV file and return rows as a list of dicts.

    Args:
        file_bytes : Raw CSV bytes.
        max_rows   : Maximum rows to read.

    Returns:
        {
            "rows":      list[dict],
            "headers":   list[str],
            "row_count": int,
            "truncated": bool,
            "text":      str,   # raw text for AI parsing
            "error":     str | None,
        }
    """
    try:
        text_result = read_text_file(file_bytes)
        text        = text_result["text"]

        reader  = csv.DictReader(io.StringIO(text))
        headers = reader.fieldnames or []
        rows    = []

        for i, row in enumerate(reader):
            if i >= max_rows:
                break
            rows.append(dict(row))

        return {
            "rows":      rows,
            "headers":   list(headers),
            "row_count": len(rows),
            "truncated": len(rows) >= max_rows,
            "text":      text[:MAX_TEXT_CHARS],
            "error":     None,
        }
    except Exception as e:
        return {
            "rows":      [],
            "headers":   [],
            "row_count": 0,
            "truncated": False,
            "text":      "",
            "error":     str(e),
        }



def read_file(
    file_bytes: bytes,
    filename: str,
    mime_type: str = "",
    max_chars: int = MAX_TEXT_CHARS,
) -> dict:
    """
    Unified file reader — auto-detects type and dispatches to the
    appropriate reader.

    Args:
        file_bytes : Raw file bytes.
        filename   : Original filename.
        mime_type  : MIME type string.
        max_chars  : Maximum text characters to return.

    Returns:
        {
            "text":      str,      # extracted / raw text content
            "type":      str,      # "pdf" | "image" | "text" | "unknown"
            "pages":     int,      # PDF page count (0 for non-PDFs)
            "truncated": bool,
            "method":    str,      # extraction method used
            "error":     str | None,
            "info":      dict,     # file metadata
        }
    """
    info      = get_file_info(filename, file_bytes, mime_type)
    file_type = info["type"]

    base = {
        "type":      file_type,
        "pages":     0,
        "truncated": False,
        "method":    "",
        "error":     None,
        "info":      info,
    }

    if file_type == "pdf":
        result = extract_text_from_pdf(file_bytes, max_chars=max_chars)
        base.update({
            "text":      result["text"],
            "pages":     result["pages"],
            "truncated": result["truncated"],
            "method":    result["method"],
            "error":     result["error"],
        })

    elif file_type == "image":
        # For images we return base64 for llama3.2 vision
        # Text is empty — the caller must use llm_client to OCR
        base.update({
            "text":   "",
            "method": "base64",
            "b64":    image_to_base64_raw(file_bytes),
        })

    elif file_type == "text":
        ext = Path(filename).suffix.lower()
        if ext == ".csv":
            result = read_csv_file(file_bytes)
            base.update({
                "text":      result["text"],
                "truncated": result["truncated"],
                "method":    "csv",
                "error":     result["error"],
            })
        else:
            result = read_text_file(file_bytes, max_chars=max_chars)
            base.update({
                "text":      result["text"],
                "truncated": result["truncated"],
                "method":    f"text/{result['encoding']}",
                "error":     result["error"],
            })

    else:
        base["text"]  = ""
        base["error"] = f"Unsupported file type: {filename}"

    return base



def save_upload_temp(
    file_bytes: bytes,
    filename: str,
    prefix: str = "guruai_",
) -> Path:
    """
    Save uploaded bytes to a named temp file in the uploads directory.
    Returns the full path.

    Args:
        file_bytes : Raw bytes to write.
        filename   : Original filename (used for extension).
        prefix     : Filename prefix.

    Returns:
        Path to the saved temp file.
    """
    ensure_dirs()
    ext       = Path(filename).suffix.lower()
    safe_name = sanitise_filename(f"{prefix}{_timestamp()}{ext}")
    dest      = UPLOADS_DIR / safe_name

    with open(dest, "wb") as f:
        f.write(file_bytes)

    return dest


def cleanup_uploads(
    max_age_hours: float = 24.0,
    pattern: str = "guruai_*",
) -> int:
    """
    Delete temp upload files older than max_age_hours.

    Args:
        max_age_hours : Files older than this are deleted.
        pattern       : Glob pattern to match files.

    Returns:
        Number of files deleted.
    """
    ensure_dirs()
    cutoff  = datetime.datetime.now().timestamp() - (max_age_hours * 3600)
    deleted = 0

    for path in UPLOADS_DIR.glob(pattern):
        try:
            if path.stat().st_mtime < cutoff:
                path.unlink()
                deleted += 1
        except OSError:
            pass

    return deleted


def cleanup_file(path: Path | str) -> bool:
    """
    Delete a single file safely.

    Returns:
        True if deleted, False if file didn't exist or couldn't be deleted.
    """
    try:
        p = Path(path)
        if p.exists():
            p.unlink()
            return True
    except OSError:
        pass
    return False


def with_temp_file(
    file_bytes: bytes,
    suffix: str = ".tmp",
) -> tempfile.NamedTemporaryFile:
    """
    Context manager that writes bytes to a named temp file and
    yields the file path. Deletes the file on exit.

    Usage:
        with with_temp_file(pdf_bytes, suffix=".pdf") as tmp_path:
            # use tmp_path
    """
    tmp = tempfile.NamedTemporaryFile(
        delete=False,
        suffix=suffix,
        dir=UPLOADS_DIR,
        prefix="guruai_tmp_",
    )
    try:
        tmp.write(file_bytes)
        tmp.flush()
        tmp.close()
        yield Path(tmp.name)
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass



def write_json_export(
    data: dict | list,
    filename: str,
    pretty: bool = True,
) -> Path:
    """
    Write a JSON export file to the exports directory.

    Args:
        data     : Data to serialise.
        filename : Output filename (will be sanitised).
        pretty   : If True, indent with 2 spaces.

    Returns:
        Path to the written file.
    """
    ensure_dirs()
    safe  = sanitise_filename(filename)
    if not safe.endswith(".json"):
        safe += ".json"
    dest  = EXPORTS_DIR / safe

    with open(dest, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2 if pretty else None,
                  ensure_ascii=False, default=str)

    return dest


def write_text_export(text: str, filename: str) -> Path:
    """
    Write a plain text export file to the exports directory.

    Returns:
        Path to the written file.
    """
    ensure_dirs()
    safe = sanitise_filename(filename)
    if not safe.endswith(".txt"):
        safe += ".txt"
    dest = EXPORTS_DIR / safe

    with open(dest, "w", encoding="utf-8") as f:
        f.write(text)

    return dest


def write_csv_export(
    rows: list[dict],
    filename: str,
    fieldnames: list[str] | None = None,
) -> Path:
    """
    Write a CSV export file.

    Args:
        rows       : List of row dicts.
        filename   : Output filename.
        fieldnames : Column order. Inferred from first row if None.

    Returns:
        Path to the written file.
    """
    ensure_dirs()
    safe = sanitise_filename(filename)
    if not safe.endswith(".csv"):
        safe += ".csv"
    dest = EXPORTS_DIR / safe

    if not rows:
        dest.write_text("")
        return dest

    fields = fieldnames or list(rows[0].keys())

    with open(dest, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    return dest


def read_export(path: Path | str) -> str:
    """
    Read a previously written export file back as a string.

    Returns:
        File content string, or "" if file doesn't exist.
    """
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError:
        return ""


def list_exports(extension: str = "") -> list[dict]:
    """
    List all files in the exports directory.

    Args:
        extension : Filter by extension e.g. ".json". Empty = all files.

    Returns:
        List of {"name", "path", "size_kb", "modified"} dicts.
    """
    ensure_dirs()
    results = []

    for path in sorted(EXPORTS_DIR.iterdir()):
        if not path.is_file():
            continue
        if extension and path.suffix.lower() != extension.lower():
            continue
        stat = path.stat()
        results.append({
            "name":     path.name,
            "path":     str(path),
            "size_kb":  round(stat.st_size / 1024, 1),
            "modified": datetime.datetime.fromtimestamp(stat.st_mtime).strftime(
                "%d %b %Y %H:%M"
            ),
        })

    return results


def delete_export(filename: str) -> bool:
    """Delete a file from the exports directory by name."""
    path = EXPORTS_DIR / sanitise_filename(filename)
    return cleanup_file(path)


def clear_exports() -> int:
    """Delete all files in the exports directory. Returns count deleted."""
    ensure_dirs()
    deleted = 0
    for path in EXPORTS_DIR.iterdir():
        if path.is_file():
            try:
                path.unlink()
                deleted += 1
            except OSError:
                pass
    return deleted



def sanitise_filename(filename: str, max_length: int = 100) -> str:
    """
    Sanitise a filename to be safe for all operating systems.
    Removes/replaces problematic characters and truncates if necessary.

    Args:
        filename   : Raw filename string.
        max_length : Maximum filename length (excluding extension).

    Returns:
        Safe filename string.
    """
    # Replace spaces and common unsafe chars with underscores
    safe = re.sub(r'[\s\\/:"*?<>|]', "_", filename)
    # Remove any remaining non-ASCII or control chars
    safe = re.sub(r"[^\w\.\-]", "", safe)
    # Collapse multiple underscores
    safe = re.sub(r"_+", "_", safe).strip("_.")

    # Split name and extension
    stem = Path(safe).stem
    ext  = Path(safe).suffix

    # Truncate stem if too long
    if len(stem) > max_length:
        stem = stem[:max_length]

    return (stem + ext) if ext else stem


def _timestamp() -> str:
    """Return a compact timestamp string for unique filenames."""
    return datetime.datetime.now().strftime("%Y%m%d_%H%M%S")


def format_file_size(size_bytes: int) -> str:
    """
    Return a human-readable file size string.

    Examples:
        format_file_size(512)        → "512 B"
        format_file_size(2048)       → "2.0 KB"
        format_file_size(1_500_000)  → "1.4 MB"
    """
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 ** 2:
        return f"{size_bytes / 1024:.1f} KB"
    else:
        return f"{size_bytes / (1024 ** 2):.1f} MB"


def get_disk_usage() -> dict:
    """
    Return disk usage statistics for the data directory.

    Returns:
        {"data_dir_mb": float, "uploads_mb": float, "exports_mb": float}
    """
    def _dir_size_mb(path: Path) -> float:
        if not path.exists():
            return 0.0
        total = sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
        return round(total / (1024 ** 2), 2)

    return {
        "data_dir_mb":  _dir_size_mb(DATA_DIR),
        "uploads_mb":   _dir_size_mb(UPLOADS_DIR),
        "exports_mb":   _dir_size_mb(EXPORTS_DIR),
    }


def file_exists(filename: str, directory: str = "exports") -> bool:
    """
    Check if a file exists in the data subdirectory.

    Args:
        filename  : File to check.
        directory : "exports" | "uploads" | "data"
    """
    dir_map = {
        "exports": EXPORTS_DIR,
        "uploads": UPLOADS_DIR,
        "data":    DATA_DIR,
    }
    base = dir_map.get(directory, EXPORTS_DIR)
    return (base / sanitise_filename(filename)).exists()