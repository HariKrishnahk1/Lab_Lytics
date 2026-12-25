"""Secure upload validation, magic-byte inspection, PDF password check, and encrypted storage."""
from dataclasses import dataclass
import io
from pathlib import Path
import uuid

import fitz  # PyMuPDF
from PIL import Image, UnidentifiedImageError

from app.core.config import get_settings
from app.core.encryption import encrypt_bytes, decrypt_bytes, sha256_hex
from app.services.malware_scan import get_malware_scanner

ALLOWED_MIME_BY_EXT: dict[str, set[str]] = {
    "pdf": {"application/pdf", "application/x-pdf"},
    "png": {"image/png"},
    "jpg": {"image/jpeg", "image/pjpeg"},
    "jpeg": {"image/jpeg", "image/pjpeg"},
}

PDF_MAGIC = b"%PDF-"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"


class UploadValidationError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


@dataclass
class ValidatedFile:
    extension: str
    mime_type: str
    file_size_bytes: int
    sha256_hash: str
    page_count: int
    malware_scan_status: str
    password_used: bool = False


def detect_magic_type(content: bytes) -> str | None:
    if content.startswith(PDF_MAGIC):
        return "pdf"
    if content.startswith(PNG_MAGIC):
        return "png"
    if content.startswith(JPEG_MAGIC):
        return "jpg"
    return None


def validate_and_inspect_upload(
    *,
    filename: str,
    content_type: str | None,
    content: bytes,
    pdf_password: str | None = None,
    max_size_mb: int | None = None,
    max_pages: int | None = None,
    allowed_extensions: list[str] | None = None,
) -> ValidatedFile:
    """Validate extension, MIME type, magic bytes, malware scan, size, corruption, and PDF encryption."""
    settings = get_settings()
    allowed_exts = [e.lower().lstrip(".") for e in (allowed_extensions or settings.allowed_extensions_list)]
    max_bytes = (max_size_mb or settings.MAX_UPLOAD_SIZE_MB) * 1024 * 1024
    page_limit = max_pages or settings.MAX_PDF_PAGES

    if not content:
        raise UploadValidationError("EMPTY_FILE", "The uploaded file is empty.")

    if len(content) > max_bytes:
        raise UploadValidationError(
            "FILE_TOO_LARGE",
            f"File exceeds the maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
            status_code=413,
        )

    ext = Path(filename or "").suffix.lower().lstrip(".")
    if ext not in allowed_exts or ext not in ALLOWED_MIME_BY_EXT:
        raise UploadValidationError(
            "UNSUPPORTED_FORMAT",
            "Only PDF, PNG, JPG, and JPEG lab report files are accepted.",
            status_code=415,
        )

    # Check declared MIME type if provided
    declared_mime = (content_type or "").split(";")[0].strip().lower()
    if declared_mime and declared_mime not in ALLOWED_MIME_BY_EXT[ext] and declared_mime != "application/octet-stream":
        raise UploadValidationError(
            "MIME_TYPE_MISMATCH",
            "The file type does not match the file extension. Only PDF, PNG, and JPG reports are allowed.",
            status_code=415,
        )

    # Magic-byte verification (never trust extension alone)
    magic_type = detect_magic_type(content)
    expected_family = "jpg" if ext in {"jpg", "jpeg"} else ext
    if magic_type != expected_family:
        raise UploadValidationError(
            "INVALID_FILE_SIGNATURE",
            "The file contents do not match a valid PDF, PNG, or JPEG document.",
            status_code=415,
        )

    # Pluggable malware scanning hook
    scan = get_malware_scanner().scan_bytes(content, filename=filename)
    if not scan.is_clean:
        raise UploadValidationError(
            "MALWARE_SCAN_FAILED",
            "The file could not pass security scanning and was rejected.",
            status_code=400,
        )

    page_count = 1
    password_used = False

    if expected_family == "pdf":
        try:
            doc = fitz.open(stream=content, filetype="pdf")
        except Exception as exc:
            raise UploadValidationError(
                "CORRUPT_PDF",
                "This PDF appears to be damaged or unreadable. Please re-download or upload a clear image.",
            ) from exc

        try:
            if doc.needs_pass:
                if not pdf_password:
                    raise UploadValidationError(
                        "PASSWORD_REQUIRED",
                        "This PDF is password-protected. Please enter the password once to unlock and process it (the password is never stored).",
                        status_code=422,
                    )
                auth_ok = doc.authenticate(pdf_password)
                if not auth_ok:
                    raise UploadValidationError(
                        "PASSWORD_REQUIRED",
                        "Incorrect PDF password. Please double-check and try again (the password is never stored).",
                        status_code=422,
                    )
                password_used = True

            page_count = doc.page_count
            if page_count <= 0:
                raise UploadValidationError("EMPTY_PDF", "This PDF has no readable pages.")
            if page_count > page_limit:
                raise UploadValidationError(
                    "TOO_MANY_PAGES",
                    f"This PDF has {page_count} pages. The maximum allowed is {page_limit} pages.",
                    status_code=400,
                )
        finally:
            doc.close()
    else:
        try:
            with Image.open(io.BytesIO(content)) as img:
                img.verify()
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise UploadValidationError(
                "CORRUPT_IMAGE",
                "This image file appears damaged or unreadable. Please upload a valid PNG or JPG image.",
            ) from exc

    canonical_mime = (
        "application/pdf"
        if expected_family == "pdf"
        else ("image/png" if expected_family == "png" else "image/jpeg")
    )
    return ValidatedFile(
        extension=ext,
        mime_type=canonical_mime,
        file_size_bytes=len(content),
        sha256_hash=sha256_hex(content),
        page_count=page_count,
        malware_scan_status=scan.status,
        password_used=password_used,
    )


def save_encrypted_upload(content: bytes, extension: str) -> tuple[str, str]:
    """Encrypt bytes with Fernet and write outside web root with randomized filename."""
    settings = get_settings()
    stored_name = f"{uuid.uuid4().hex}.{extension}.enc"
    target_path = settings.storage_path / stored_name
    target_path.write_bytes(encrypt_bytes(content))
    return stored_name, str(target_path)


def read_decrypted_upload(encrypted_path: str) -> bytes:
    path = Path(encrypted_path)
    if not path.exists():
        raise FileNotFoundError("Encrypted upload file not found on disk.")
    return decrypt_bytes(path.read_bytes())


def delete_encrypted_upload(encrypted_path: str) -> bool:
    path = Path(encrypted_path)
    if path.exists():
        path.unlink()
        return True
    return False
