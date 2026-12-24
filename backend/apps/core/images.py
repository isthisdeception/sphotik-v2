"""
SPHOTIK (স্ফটিক) — Pillow Image Validation, EXIF Stripping & Resizing Utilities
Handles member profile images, donor avatars, and donated book photos cleanly.
"""

import io
import uuid

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_IMAGE_FORMATS = {'JPEG', 'PNG', 'WEBP'}
PAPER_BG_RGB = (247, 246, 242)  # #F7F6F2 archival paper for transparent PNG compositing


def _open_and_validate(uploaded_file, max_mb: int) -> Image.Image:
    """Validate file size and image format, return EXIF-oriented RGB PIL Image."""
    if not uploaded_file:
        raise ValidationError('কোনো ছবি নির্বাচন করা হয়নি।')

    max_bytes = max_mb * 1024 * 1024
    if getattr(uploaded_file, 'size', 0) > max_bytes:
        limit_bn = str(max_mb).translate(str.maketrans('0123456789', '০১২৩৪৫৬৭৮৯'))
        raise ValidationError(f'ছবির আকার সর্বোচ্চ {limit_bn} মেগাবাইট হতে পারবে।')

    try:
        if hasattr(uploaded_file, 'seek'):
            uploaded_file.seek(0)
        img = Image.open(uploaded_file)
        img_format = (img.format or '').upper()
        if img_format not in ALLOWED_IMAGE_FORMATS:
            raise ValidationError('কেবল JPG, PNG অথবা WebP ফরম্যাটের ছবি আপলোড করা যাবে।')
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


def process_avatar_image(uploaded_file, size=(400, 400), max_mb: int = 2) -> ContentFile:
    """
    Validate, center-crop to 1:1 square, resize to 400x400, strip EXIF,
    and return a clean WebP ContentFile ready for ImageField storage.
    """
    img = _open_and_validate(uploaded_file, max_mb=max_mb)
    fitted = ImageOps.fit(img, size, method=Image.Resampling.LANCZOS)

    buffer = io.BytesIO()
    fitted.save(buffer, format='WEBP', quality=85, method=6)
    filename = f'{uuid.uuid4().hex}.webp'
    return ContentFile(buffer.getvalue(), name=filename)


def process_book_photo(uploaded_file, max_width: int = 900, max_mb: int = 4) -> ContentFile:
    """
    Validate, preserve aspect ratio (max width 900px), strip EXIF,
    and return a clean WebP ContentFile for donated/catalog book photos.
    """
    img = _open_and_validate(uploaded_file, max_mb=max_mb)
    if img.width > max_width:
        ratio = max_width / float(img.width)
        new_height = max(1, int(round(img.height * ratio)))
        img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)

    buffer = io.BytesIO()
    img.save(buffer, format='WEBP', quality=84, method=6)
    filename = f'{uuid.uuid4().hex}.webp'
    return ContentFile(buffer.getvalue(), name=filename)
