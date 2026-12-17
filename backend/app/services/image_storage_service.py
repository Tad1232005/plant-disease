"""Kiểm tra upload ảnh và quản lý file ảnh (local filesystem hoặc Cloudflare R2)."""

from dataclasses import dataclass
from functools import lru_cache
import io
import os
from pathlib import Path, PurePosixPath
from uuid import uuid4
import warnings

from fastapi import UploadFile, status
from PIL import Image, UnidentifiedImageError

from app.core.config import BASE_DIR, settings


_FORMAT_CONFIG = {
    "JPEG": (".jpg", {"image/jpeg", "image/jpg"}),
    "PNG": (".png", {"image/png"}),
}


class UploadValidationError(Exception):
    """Lỗi upload có HTTP status/detail an toàn để trả cho client."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True)
class ValidatedImage:
    """Ảnh đã qua kiểm tra byte, định dạng và kích thước."""

    data: bytes
    extension: str
    mime_type: str
    width: int
    height: int


async def validate_upload(file: UploadFile) -> ValidatedImage:
    """Đọc upload có giới hạn và xác thực MIME bằng nội dung ảnh thật."""
    claimed_mime = (file.content_type or "").lower().split(";", 1)[0]
    allowed_mimes = {
        mime for _, mime_set in _FORMAT_CONFIG.values() for mime in mime_set
    }
    if claimed_mime not in allowed_mimes:
        raise UploadValidationError(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "Chỉ hỗ trợ ảnh JPEG hoặc PNG.",
        )

    data = bytearray()
    while chunk := await file.read(1024 * 1024):
        data.extend(chunk)
        if len(data) > settings.MAX_UPLOAD_BYTES:
            raise UploadValidationError(
                status.HTTP_413_CONTENT_TOO_LARGE,
                f"Ảnh vượt quá giới hạn {settings.MAX_UPLOAD_BYTES} byte.",
            )
    if not data:
        raise UploadValidationError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "File ảnh rỗng.",
        )

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as image:
                image_format = image.format
                width, height = image.size
                image.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError,
            Image.DecompressionBombWarning) as exc:
        raise UploadValidationError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "File không phải ảnh hợp lệ hoặc đã bị hỏng.",
        ) from exc

    if image_format not in _FORMAT_CONFIG:
        raise UploadValidationError(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "Định dạng ảnh thực tế không được hỗ trợ.",
        )
    extension, actual_mimes = _FORMAT_CONFIG[image_format]
    if claimed_mime not in actual_mimes:
        raise UploadValidationError(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "Content-Type không khớp định dạng ảnh thực tế.",
        )
    if width <= 0 or height <= 0 or width * height > settings.MAX_IMAGE_PIXELS:
        raise UploadValidationError(
            status.HTTP_413_CONTENT_TOO_LARGE,
            "Kích thước pixel của ảnh vượt quá giới hạn cho phép.",
        )

    # verify() alone does not decode JPEG pixels, so truncated streams may pass.
    try:
        with Image.open(io.BytesIO(data)) as decoded:
            decoded.load()
    except (OSError, ValueError) as exc:
        raise UploadValidationError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Không thể giải mã đầy đủ ảnh; vui lòng gửi lại ảnh gốc.",
        ) from exc

    return ValidatedImage(
        data=bytes(data),
        extension=extension,
        mime_type=claimed_mime,
        width=width,
        height=height,
    )


@lru_cache(maxsize=1)
def _get_r2_client():
    """Khởi tạo S3 client trỏ Cloudflare R2 theo cấu hình hiện tại."""
    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=settings.R2_ENDPOINT_URL,
        aws_access_key_id=settings.R2_ACCESS_KEY_ID,
        aws_secret_access_key=settings.R2_SECRET_ACCESS_KEY,
        region_name="auto",
        config=Config(retries={"max_attempts": 3, "mode": "standard"}),
    )


def _normalize_logical_key(image_path: str) -> str | None:
    """Chuẩn hóa key lưu trữ logic dưới prefix storage/uploads/."""
    normalized = image_path.replace("\\", "/").lstrip("/")
    if not normalized.startswith("storage/uploads/"):
        return None
    posix = PurePosixPath(normalized)
    if ".." in posix.parts:
        return None
    if posix.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
        return None
    return posix.as_posix()


def _media_type_for_path(image_path: str) -> str:
    return "image/png" if image_path.lower().endswith(".png") else "image/jpeg"


def _write_local_bytes(relative_dir: str, filename: str, data: bytes) -> str:
    upload_dir = Path(settings.UPLOAD_DIR).resolve()
    target_dir = (upload_dir / relative_dir) if relative_dir else upload_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / filename
    temporary = target.with_suffix(f"{target.suffix}.tmp")
    try:
        temporary.write_bytes(data)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    prefix = f"storage/uploads/{relative_dir}/" if relative_dir else "storage/uploads/"
    return f"{prefix}{target.name}"


def _save_bytes(data: bytes, *, relative_dir: str, filename: str, mime_type: str) -> str:
    prefix = f"storage/uploads/{relative_dir}/" if relative_dir else "storage/uploads/"
    logical_key = f"{prefix}{filename}"
    if settings.STORAGE_BACKEND == "r2":
        _get_r2_client().put_object(
            Bucket=settings.R2_BUCKET_NAME,
            Key=logical_key,
            Body=data,
            ContentType=mime_type,
        )
        return logical_key
    return _write_local_bytes(relative_dir, filename, data)


def save_image(image: ValidatedImage) -> str:
    """Ghi ảnh gốc atomically (local hoặc R2) và trả về logical path lưu trong DB."""
    filename = f"{uuid4().hex}{image.extension}"
    return _save_bytes(
        image.data,
        relative_dir="",
        filename=filename,
        mime_type=image.mime_type,
    )


def save_gradcam_image(content: bytes) -> str:
    """Lưu ảnh Grad-CAM PNG (local hoặc R2) và trả về logical path."""
    return _save_bytes(
        content,
        relative_dir="gradcam",
        filename=f"{uuid4().hex}.png",
        mime_type="image/png",
    )


def resolve_stored_image(image_path: str) -> Path | None:
    """Resolve only files inside the configured private upload directory."""
    upload_dir = Path(settings.UPLOAD_DIR).resolve()
    candidate = Path(image_path)
    normalized = image_path.replace("\\", "/")
    prefix = "storage/uploads/"
    if normalized.startswith(prefix):
        candidate = upload_dir / normalized.removeprefix(prefix)
    elif not candidate.is_absolute():
        candidate = BASE_DIR / candidate
    target = candidate.resolve()
    if not target.is_relative_to(upload_dir) or not target.is_file():
        return None
    if target.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
        return None
    return target


def stored_image_exists(image_path: str) -> bool:
    """Kiểm tra ảnh đã tồn tại trên backend lưu trữ hiện tại."""
    if settings.STORAGE_BACKEND == "r2":
        from botocore.exceptions import ClientError

        key = _normalize_logical_key(image_path)
        if key is None:
            return False
        try:
            _get_r2_client().head_object(Bucket=settings.R2_BUCKET_NAME, Key=key)
            return True
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in {"404", "NoSuchKey", "NotFound"}:
                return False
            raise
    return resolve_stored_image(image_path) is not None


def read_stored_image(image_path: str) -> tuple[bytes, str] | None:
    """Đọc bytes ảnh và media_type từ local hoặc Cloudflare R2."""
    if settings.STORAGE_BACKEND == "r2":
        from botocore.exceptions import ClientError

        key = _normalize_logical_key(image_path)
        if key is None:
            return None
        try:
            obj = _get_r2_client().get_object(Bucket=settings.R2_BUCKET_NAME, Key=key)
            return obj["Body"].read(), _media_type_for_path(key)
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in {"404", "NoSuchKey", "NotFound"}:
                return None
            raise
    target = resolve_stored_image(image_path)
    if target is None:
        return None
    return target.read_bytes(), _media_type_for_path(str(target))


def delete_stored_image(image_path: str) -> bool:
    """Delete only a validated private image path."""
    if settings.STORAGE_BACKEND == "r2":
        key = _normalize_logical_key(image_path)
        if key is None:
            return False
        _get_r2_client().delete_object(Bucket=settings.R2_BUCKET_NAME, Key=key)
        return True
    target = resolve_stored_image(image_path)
    if target is None:
        return False
    target.unlink()
    return True
