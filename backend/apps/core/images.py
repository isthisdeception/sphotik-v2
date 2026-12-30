"""
SPHOTIK (স্ফটিক) — Universal Image Support (HEIC/HEIF/AVIF/JPG/PNG/WebP/BMP/GIF/TIFF)
& Automatic WebP Optimization Utilities.
Accepts up to 30 MB per image (warning shown ONLY when exceeded), strips EXIF,
resizes cleanly, and compresses to lightweight WebP for fast page loads.
"""

import io
import uuid

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_IMAGE_UPLOAD_MB = 30
MAX_AVATAR_UPLOAD_MB = 10
AVATAR_TARGET_MAX_BYTES = 65 * 1024  # Target lightweight ~<=65 KB compressed WebP avatar
ALLOWED_IMAGE_FORMATS = {
    'JPEG', 'JPG', 'PNG', 'WEBP', 'HEIF', 'HEIC', 'AVIF',
    'GIF', 'BMP', 'TIFF', 'MPO', 'ICO',
}
PAPER_BG_RGB = (247, 246, 242)  # #F7F6F2 archival paper for transparent PNG compositing

_HEIF_REGISTERED = False


def register_image_openers() -> None:
    """Register pillow-heif opener so Pillow & Django ImageField support .HEIC/.HEIF/.AVIF."""
    global _HEIF_REGISTERED
    if _HEIF_REGISTERED:
        return
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
    except Exception:
        pass
    _HEIF_REGISTERED = True


register_image_openers()


def validate_image_file_size(uploaded_file, max_mb: int = MAX_IMAGE_UPLOAD_MB) -> None:
    """Raise a clear ValidationError ONLY if file size exceeds max_mb (default 30 MB)."""
    if not uploaded_file:
        return
    max_bytes = max_mb * 1024 * 1024
    if getattr(uploaded_file, 'size', 0) > max_bytes:
        raise ValidationError(
            f'ছবির সাইজ {max_mb} MB-এর বেশি হতে পারবে না। অনুগ্রহ করে {max_mb} MB-এর কম সাইজের ছবি আপলোড করুন।'
        )


def _open_and_validate(uploaded_file, max_mb: int = MAX_IMAGE_UPLOAD_MB) -> Image.Image:
    """Validate file size and image format, return EXIF-oriented RGB PIL Image."""
    register_image_openers()

    if not uploaded_file:
        raise ValidationError('কোনো ছবি নির্বাচন করা হয়নি।')

    validate_image_file_size(uploaded_file, max_mb=max_mb)

    try:
        if hasattr(uploaded_file, 'seek'):
            uploaded_file.seek(0)
        img = Image.open(uploaded_file)
        img_format = (img.format or '').upper()
        if img_format and img_format not in ALLOWED_IMAGE_FORMATS:
            raise ValidationError('সঠিক ও জনপ্রিয় ফরম্যাটের ছবি আপলোড করুন (JPG, PNG, HEIC, WebP ইত্যাদি)।')
        img.load()
    except ValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValidationError('সঠিক ও অক্ষত একটি ছবি নির্বাচন করুন।') from exc

    img = ImageOps.exif_transpose(img)

    # Flatten transparency cleanly onto warm archival paper background
    if img.mode in ('RGBA', 'LA') or (img.mode == 'P' and 'transparency' in img.info):
        rgba = img.convert('RGBA')
        bg = Image.new('RGB', rgba.size, PAPER_BG_RGB)
        bg.paste(rgba, mask=rgba.split()[-1])
        img = bg
    elif img.mode != 'RGB':
        img = img.convert('RGB')

    return img


def process_avatar_image(uploaded_file, size=(400, 400), max_mb: int = MAX_AVATAR_UPLOAD_MB) -> ContentFile:
    """
    Validate (default max 10 MB), center-crop to 1:1 square, resize to 400x400,
    strip EXIF, and adaptively compress to lightweight WebP for fast loading.
    """
    img = _open_and_validate(uploaded_file, max_mb=max_mb)
    fitted = ImageOps.fit(img, size, method=Image.Resampling.LANCZOS)

    best_bytes = b''
    for quality in (78, 70, 62):
        buffer = io.BytesIO()
        fitted.save(buffer, format='WEBP', quality=quality, method=6)
        best_bytes = buffer.getvalue()
        if len(best_bytes) <= AVATAR_TARGET_MAX_BYTES:
            break

    filename = f'{uuid.uuid4().hex}.webp'
    return ContentFile(best_bytes, name=filename)


def process_book_photo(
    uploaded_file,
    max_width: int = 1000,
    max_height: int = 1400,
    max_mb: int = MAX_IMAGE_UPLOAD_MB,
) -> ContentFile:
    """
    Validate any popular image format (including iPhone .HEIC/.HEIF),
    downscale cleanly within max_width x max_height preserving aspect ratio,
    strip EXIF, and optimize to lightweight WebP for fast web loading.
    """
    img = _open_and_validate(uploaded_file, max_mb=max_mb)
    if img.width > max_width or img.height > max_height:
        img.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)

    buffer = io.BytesIO()
    img.save(buffer, format='WEBP', quality=78, method=6)
    filename = f'{uuid.uuid4().hex}.webp'
    return ContentFile(buffer.getvalue(), name=filename)
