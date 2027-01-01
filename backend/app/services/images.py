from __future__ import annotations

import base64
import binascii
import re

_DATA_URL_RE = re.compile(
    r"^data:(image/(?:png|jpeg|webp));base64,([A-Za-z0-9+/=\s]+)$",
    re.IGNORECASE,
)

DEFAULT_MAX_IMAGE_BYTES = 2 * 1024 * 1024  # 2 MB


class ImageTooLargeError(ValueError):
    """Raised when a decoded image exceeds the configured byte limit."""


def _magic_matches(mime: str, data: bytes) -> bool:
    if mime == "image/png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if mime == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")
    if mime == "image/webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return False


def decode_image_data_url(
    data_url: str,
    *,
    max_bytes: int = DEFAULT_MAX_IMAGE_BYTES,
) -> tuple[str, bytes]:
    """Validate and decode a PNG/JPEG/WEBP base64 data URL.

    Returns (mime_type, raw_bytes). Raises ImageTooLargeError when the decoded
    bytes exceed max_bytes, or ValueError for invalid format/magic bytes.
    """
    if not isinstance(data_url, str) or not data_url.strip():
        raise ValueError("Dữ liệu ảnh không hợp lệ.")

    match = _DATA_URL_RE.match(data_url.strip())
    if not match:
        raise ValueError("Chỉ hỗ trợ ảnh PNG, JPEG hoặc WEBP dạng base64.")

    mime = match.group(1).lower()
    encoded = re.sub(r"\s+", "", match.group(2))
    # Fast pre-check before decoding huge payloads into memory
    estimated_bytes = (len(encoded) * 3) // 4
    if estimated_bytes > max_bytes + 3:
        limit_mb = max_bytes / (1024 * 1024)
        raise ImageTooLargeError(
            f"Ảnh vượt quá dung lượng tối đa ({limit_mb:.0f} MB)."
        )

    try:
        raw = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Dữ liệu base64 của ảnh bị lỗi.") from exc

    if not raw:
        raise ValueError("Ảnh rỗng.")
    if len(raw) > max_bytes:
        limit_mb = max_bytes / (1024 * 1024)
        raise ImageTooLargeError(
            f"Ảnh vượt quá dung lượng tối đa ({limit_mb:.0f} MB)."
        )
    if not _magic_matches(mime, raw):
        raise ValueError("Nội dung tệp không khớp với định dạng ảnh đã khai báo.")

    return mime, raw
