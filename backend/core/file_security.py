"""
File Security and Content Validation Module
Provides deep, server-side content validation for profile photos and resumes.
Validates true binary structures, file headers, and decodability using Pillow and pypdf.
Rejects forged MIME types, corrupted streams, decompression bombs, and path traversal attempts.
"""

import io
import re
import uuid
import warnings
import zipfile
from pathlib import Path
from typing import Tuple, Optional
from fastapi import UploadFile, HTTPException, status
from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PdfReadError

# -----------------------------------------------------------------------------
# Configuration & Constants
# -----------------------------------------------------------------------------
ALLOWED_PHOTO_FORMATS = {
    "JPEG": {".jpg", ".jpeg"},
    "PNG": {".png"},
    "WEBP": {".webp"}
}

ALLOWED_PHOTO_MIMES = {
    "image/jpeg": "JPEG",
    "image/jpg": "JPEG",
    "image/pjpeg": "JPEG",
    "image/png": "PNG",
    "image/x-png": "PNG",
    "image/webp": "WEBP"
}

# Image Dimension & Decompression Bomb Protection
MAX_PHOTO_WIDTH = 4096
MAX_PHOTO_HEIGHT = 4096
MAX_PHOTO_PIXELS = 16_777_216  # 4096 * 4096 (16 Megapixels)

# Enforce strict pixel limit in Pillow to neutralize decompression bombs
Image.MAX_IMAGE_PIXELS = MAX_PHOTO_PIXELS
# Elevate DecompressionBombWarning to an error to abort parsing immediately on excessive dimensions
warnings.simplefilter("error", Image.DecompressionBombWarning)


# -----------------------------------------------------------------------------
# Profile Photo Content Validation (JPEG, PNG, WebP)
# -----------------------------------------------------------------------------
def validate_profile_photo(
    content: bytes,
    declared_content_type: Optional[str] = None,
    max_size_bytes: int = 2 * 1024 * 1024
) -> Tuple[str, str]:
    """
    Validates actual binary image content for profile photos using Pillow.
    Ensures:
    1. Content is non-empty and does not exceed max_size_bytes (default 2 MB).
    2. Declared Content-Type is in allowed photo MIME types.
    3. Actual format is strictly JPEG, PNG, or WebP (rejects GIF, BMP, SVG, TIFF, executables, text).
    4. Format matches the declared Content-Type (rejects forged MIME types).
    5. Dimensions are within reasonable bounds (1x1 to 4096x4096).
    6. Decompression-bomb protections are strictly enforced.
    7. Pixel data is fully decodable (rejects truncated or corrupted scanlines).

    Returns:
        (canonical_format, safe_extension) e.g. ("PNG", ".png"), ("JPEG", ".jpg")
    Raises:
        ValueError: If file is invalid, forged, malformed, or exceeds constraints.
    """
    if not content or len(content) == 0:
        raise ValueError("Photo file is empty.")

    if len(content) > max_size_bytes:
        size_mb = len(content) / (1024 * 1024)
        max_mb = max_size_bytes // (1024 * 1024)
        raise ValueError(f"File size ({size_mb:.2f} MB) exceeds the {max_mb} MB limit.")

    normalized_declared_mime = (declared_content_type or "").strip().lower()
    if normalized_declared_mime and normalized_declared_mime not in ALLOWED_PHOTO_MIMES:
        raise ValueError("Unsupported file type. Only JPEG, PNG, and WebP images are allowed.")

    # 1. Structural inspection with Pillow
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            stream = io.BytesIO(content)
            with Image.open(stream) as img:
                actual_format = (img.format or "").upper()
                if actual_format not in ALLOWED_PHOTO_FORMATS:
                    raise ValueError(
                        f"Unsupported image format: '{actual_format}'. Only JPEG, PNG, and WebP images are allowed."
                    )

                # Cross-verify declared Content-Type matches actual format (detect MIME forgery)
                if normalized_declared_mime:
                    expected_format = ALLOWED_PHOTO_MIMES.get(normalized_declared_mime)
                    if expected_format != actual_format:
                        raise ValueError(
                            f"MIME type forgery detected: declared '{declared_content_type}' but actual format is '{actual_format}'."
                        )

                width, height = img.size
                if width < 1 or height < 1:
                    raise ValueError("Image dimensions are invalid (0 or negative).")

                if width > MAX_PHOTO_WIDTH or height > MAX_PHOTO_HEIGHT:
                    raise ValueError(
                        f"Image dimensions ({width}x{height}) exceed maximum allowed ({MAX_PHOTO_WIDTH}x{MAX_PHOTO_HEIGHT})."
                    )

                if width * height > MAX_PHOTO_PIXELS:
                    raise ValueError(
                        f"Image total pixels ({width * height}) exceed maximum decompression limit ({MAX_PHOTO_PIXELS})."
                    )

                # Verify structural integrity
                img.verify()

            # 2. Decode full pixel raster to detect truncated streams or mid-file corruption
            stream.seek(0)
            with Image.open(stream) as img_raster:
                img_raster.load()

            canonical_ext = ".png" if actual_format == "PNG" else (".webp" if actual_format == "WEBP" else ".jpg")
            return actual_format, canonical_ext

    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as e:
        raise ValueError(f"Image dimensions exceed maximum allowed decompression limit: {e}")
    except (UnidentifiedImageError, OSError, SyntaxError) as e:
        raise ValueError(f"Invalid or corrupted image content: {e}")
    except ValueError:
        raise
    except Exception as e:
        raise ValueError(f"Failed to validate image content: {e}")


# -----------------------------------------------------------------------------
# Bounded Stream Reader (Early Memory & Disk Protection)
# -----------------------------------------------------------------------------
async def read_bounded_upload_file(upload_file: UploadFile, max_bytes: int) -> bytes:
    """
    Reads an UploadFile in 64 KB chunks up to max_bytes without loading unlimited bytes into RAM.
    If the file content exceeds max_bytes, reading stops immediately, the SpooledTemporaryFile
    is closed/unlinked from disk, and an HTTPException(413) is raised.
    """
    chunk_size = 64 * 1024
    buffer = bytearray()
    while chunk := await upload_file.read(chunk_size):
        buffer.extend(chunk)
        if len(buffer) > max_bytes:
            await upload_file.close()
            max_mb = max_bytes // (1024 * 1024)
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail={"success": False, "message": f"File size exceeds the {max_mb} MB limit."}
            )
    return bytes(buffer)


# -----------------------------------------------------------------------------
# Resume Document Content Validation (PDF Only)
# -----------------------------------------------------------------------------
def validate_resume_pdf(
    content: bytes,
    declared_content_type: Optional[str] = None,
    max_size_bytes: int = 5 * 1024 * 1024
) -> int:
    """
    Validates actual binary PDF document structure for resumes using pypdf.
    Ensures:
    1. Content is non-empty and does not exceed max_size_bytes (default 5 MB).
    2. Declared Content-Type is 'application/pdf' (if provided).
    3. Contains valid '%PDF-' signature in the file header (first 1024 bytes).
    4. Valid PDF cross-reference / object structure decodable by pypdf.
    5. Document contains at least one readable page.
    6. Rejects plain text, executables, scripts, or arbitrary binary data.

    Returns:
        Number of readable pages in the PDF document.
    Raises:
        ValueError: If file is not a valid, non-corrupted PDF document.
    """
    if not content or len(content) == 0:
        raise ValueError("Resume file is empty.")

    if len(content) > max_size_bytes:
        size_mb = len(content) / (1024 * 1024)
        max_mb = max_size_bytes // (1024 * 1024)
        raise ValueError(f"Resume file size ({size_mb:.2f} MB) exceeds the {max_mb} MB limit.")

    normalized_declared_mime = (declared_content_type or "").strip().lower()
    if normalized_declared_mime and normalized_declared_mime != "application/pdf":
        raise ValueError("Invalid document MIME type. Only PDF resumes are supported.")

    # 1. Header signature check
    header_idx = content[:1024].find(b"%PDF-")
    if header_idx == -1:
        raise ValueError("Invalid PDF: Missing '%PDF-' header signature.")

    # 2. Structural parsing with pypdf
    try:
        stream = io.BytesIO(content)
        reader = PdfReader(stream, strict=False)
        num_pages = len(reader.pages)
        if num_pages == 0:
            raise ValueError("Invalid PDF: Document contains 0 pages.")

        # Ensure the first page object is valid and accessible
        _ = reader.pages[0]
        return num_pages

    except (PdfReadError, Exception) as e:
        raise ValueError(f"Invalid or malformed PDF document structure: {e}")


# -----------------------------------------------------------------------------
# Resume Document Content Validation (DOCX)
# -----------------------------------------------------------------------------
ALLOWED_DOCX_MIMES = {
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/octet-stream",
}

def validate_resume_docx(
    content: bytes,
    declared_content_type: Optional[str] = None,
    max_size_bytes: int = 5 * 1024 * 1024
) -> int:
    """
    Validates binary DOCX structure safely against zip bombs and arbitrary zip disguises.
    Returns paragraph count if valid; raises ValueError otherwise.
    """
    if not content or len(content) == 0:
        raise ValueError("Resume file is empty.")

    if len(content) > max_size_bytes:
        size_mb = len(content) / (1024 * 1024)
        max_mb = max_size_bytes // (1024 * 1024)
        raise ValueError(f"Resume file size ({size_mb:.2f} MB) exceeds the {max_mb} MB limit.")

    normalized_declared_mime = (declared_content_type or "").strip().lower()
    if normalized_declared_mime and normalized_declared_mime not in ALLOWED_DOCX_MIMES:
        raise ValueError("Invalid document MIME type for DOCX resume.")

    if content[:4] != b"PK\x03\x04":
        raise ValueError("Invalid DOCX: Missing ZIP/OOXML header signature.")

    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            names = set(zf.namelist())
            if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                raise ValueError("Invalid DOCX: Missing required Word document XML structure.")
            # Zip-bomb uncompressed size limit (max 25 MB uncompressed)
            total_uncompressed = sum(info.file_size for info in zf.infolist())
            if total_uncompressed > 25 * 1024 * 1024:
                raise ValueError("DOCX archive exceeds safe uncompressed size limits.")
    except zipfile.BadZipFile:
        raise ValueError("Invalid or corrupted DOCX archive.")

    try:
        from docx import Document
        doc = Document(io.BytesIO(content))
        return len(doc.paragraphs)
    except Exception as e:
        raise ValueError(f"Malformed DOCX document: {e}")


# -----------------------------------------------------------------------------
# Safe Storage and Filename Generation
# -----------------------------------------------------------------------------
def generate_safe_upload_filename(user_id: str, canonical_ext: str, prefix: str = "") -> str:
    """
    Generates a cryptographically random, collision-resistant, safe server filename.
    Completely discards any client-supplied filename to eliminate path traversal and overwrites.
    """
    clean_user = re.sub(r"[^a-zA-Z0-9_-]", "", str(user_id))[:32]
    clean_prefix = re.sub(r"[^a-zA-Z0-9_-]", "", str(prefix))[:16]
    clean_ext = canonical_ext.lower().strip()
    if not clean_ext.startswith("."):
        clean_ext = f".{clean_ext}"

    if clean_ext not in {".jpg", ".jpeg", ".png", ".webp", ".pdf", ".docx"}:
        raise ValueError(f"Unsupported file extension: '{clean_ext}'")

    token = uuid.uuid4().hex
    if clean_prefix:
        return f"{clean_user}_{clean_prefix}_{token}{clean_ext}"
    return f"{clean_user}_{token}{clean_ext}"


def safe_save_file(dest_dir: Path, filename: str, content: bytes) -> Path:
    """
    Safely writes validated binary content to disk with:
    1. Strict path traversal checking (must resolve strictly inside dest_dir).
    2. Atomic write via temporary file (prevents partial or corrupted writes).
    3. Automatic cleanup of temporary files if an error occurs.
    """
    if dest_dir.is_symlink():
        raise ValueError("Symlink destination directories are forbidden.")
    resolved_dir = dest_dir.resolve()
    resolved_dir.mkdir(parents=True, exist_ok=True)

    candidate = resolved_dir / filename
    if candidate.is_symlink():
        raise ValueError("Symlink target files are forbidden.")
    target_path = candidate.resolve()
    if not target_path.is_relative_to(resolved_dir):
        raise ValueError("Path traversal attempt detected in target filename.")

    temp_path = target_path.with_suffix(f"{target_path.suffix}.tmp.{uuid.uuid4().hex[:8]}")
    try:
        with open(temp_path, "wb") as f:
            f.write(content)
        temp_path.replace(target_path)
    except Exception:
        if temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass
        raise

    return target_path


if __name__ == "__main__":
    # Self-test validation routines
    print("Testing file_security module self-tests...")
    # 1. Valid PNG
    img = Image.new("RGB", (50, 50), color="blue")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    fmt, ext = validate_profile_photo(buf.getvalue(), "image/png")
    assert fmt == "PNG" and ext == ".png", f"Unexpected {fmt}, {ext}"
    print("  [PASS] Valid PNG validation")

    # 2. Forged MIME
    buf_jpg = io.BytesIO()
    img.save(buf_jpg, format="JPEG")
    try:
        validate_profile_photo(buf_jpg.getvalue(), "image/png")
        assert False, "Failed to catch MIME forgery"
    except ValueError as e:
        print(f"  [PASS] Caught MIME forgery: {e}")

    # 3. Plain text renamed as photo
    try:
        validate_profile_photo(b"Just plain text", "image/jpeg")
        assert False, "Failed to catch text file"
    except ValueError as e:
        print(f"  [PASS] Caught fake photo: {e}")

    # 4. Resume PDF
    from reportlab.pdfgen import canvas
    b_pdf = io.BytesIO()
    c = canvas.Canvas(b_pdf)
    c.drawString(50, 700, "Candidate Resume")
    c.showPage()
    c.save()
    pages = validate_resume_pdf(b_pdf.getvalue(), "application/pdf")
    assert pages == 1
    print("  [PASS] Valid Resume PDF validation")

    # 5. Plain text renamed as PDF
    try:
        validate_resume_pdf(b"Not a PDF document", "application/pdf")
        assert False, "Failed to catch fake PDF"
    except ValueError as e:
        print(f"  [PASS] Caught fake PDF: {e}")

    # 6. Binary garbage with forged %PDF- header
    try:
        validate_resume_pdf(b"%PDF-1.4\nGarbage binary data not a valid PDF", "application/pdf")
        assert False, "Failed to catch malformed PDF"
    except ValueError as e:
        print(f"  [PASS] Caught malformed PDF: {e}")

    # 7. Safe filename generation
    s_name = generate_safe_upload_filename("user_123", ".png", prefix="avatar")
    assert s_name.startswith("user_123_avatar_") and s_name.endswith(".png")
    print(f"  [PASS] Safe filename generated: {s_name}")
    print("ALL file_security self-tests passed successfully!")

