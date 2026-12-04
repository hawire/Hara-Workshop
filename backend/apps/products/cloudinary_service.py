import logging
import os
from io import BytesIO
from urllib.parse import urlparse

import cloudinary
import cloudinary.uploader
from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

logger = logging.getLogger(__name__)

ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
ALLOWED_MIME_TYPES = {'image/jpeg', 'image/jpg', 'image/png', 'image/webp'}
ALLOWED_PIL_FORMATS = {'JPEG', 'PNG', 'WEBP'}


class CloudinaryConfigurationError(Exception):
    """Raised when Cloudinary credentials are missing in production."""


class CloudinaryUploadError(Exception):
    """Raised when Cloudinary upload or deletion fails."""


def _configure_cloudinary() -> bool:
    """
    Configures the Cloudinary SDK from environment-backed Django settings.
    Returns True if credentials are configured, False otherwise.
    """
    cloudinary_url = (getattr(settings, 'CLOUDINARY_URL', '') or os.environ.get('CLOUDINARY_URL', '')).strip()
    if cloudinary_url:
        parsed = urlparse(cloudinary_url)
        if parsed.scheme == 'cloudinary' and parsed.username and parsed.password and parsed.hostname:
            cloudinary.config(
                cloud_name=parsed.hostname,
                api_key=parsed.username,
                api_secret=parsed.password,
                secure=True,
            )
            return True

    cloud_name = (getattr(settings, 'CLOUDINARY_CLOUD_NAME', '') or os.environ.get('CLOUDINARY_CLOUD_NAME', '')).strip()
    api_key = (getattr(settings, 'CLOUDINARY_API_KEY', '') or os.environ.get('CLOUDINARY_API_KEY', '')).strip()
    api_secret = (getattr(settings, 'CLOUDINARY_API_SECRET', '') or os.environ.get('CLOUDINARY_API_SECRET', '')).strip()

    if cloud_name and api_key and api_secret:
        cloudinary.config(
            cloud_name=cloud_name,
            api_key=api_key,
            api_secret=api_secret,
            secure=True,
        )
        return True

    return False


def is_cloudinary_configured() -> bool:
    return _configure_cloudinary()


def validate_image_file(uploaded_file) -> None:
    """
    Validates uploaded product photograph type, size, and actual image binary structure.
    Raises django.core.exceptions.ValidationError on invalid input.
    """
    if not uploaded_file:
        raise ValidationError('No image file was provided.')

    filename = getattr(uploaded_file, 'name', '') or ''
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            f'Unsupported file extension "{ext or "unknown"}". Allowed formats: JPG, JPEG, PNG, WEBP.'
        )

    content_type = (getattr(uploaded_file, 'content_type', '') or '').lower().split(';')[0].strip()
    if content_type and content_type not in ALLOWED_MIME_TYPES:
        raise ValidationError(
            f'Unsupported image content type "{content_type}". Allowed types: image/jpeg, image/png, image/webp.'
        )

    max_mb = int(getattr(settings, 'MAX_PRODUCT_IMAGE_SIZE_MB', 10) or 10)
    max_bytes = max_mb * 1024 * 1024
    file_size = getattr(uploaded_file, 'size', None)
    if file_size is not None:
        if file_size <= 0:
            raise ValidationError('Uploaded image file is empty.')
        if file_size > max_bytes:
            raise ValidationError(f'Image "{filename}" exceeds maximum allowed size of {max_mb} MB.')

    # Verify binary image integrity using Pillow
    try:
        if hasattr(uploaded_file, 'seek'):
            uploaded_file.seek(0)
        raw_bytes = uploaded_file.read()
        if not raw_bytes:
            raise ValidationError('Uploaded image file contains no data.')
        if len(raw_bytes) > max_bytes:
            raise ValidationError(f'Image "{filename}" exceeds maximum allowed size of {max_mb} MB.')

        with Image.open(BytesIO(raw_bytes)) as img:
            img.verify()
            if img.format not in ALLOWED_PIL_FORMATS:
                raise ValidationError(
                    f'Invalid image format "{img.format}". Only JPEG, PNG, and WEBP images are accepted.'
                )
    except ValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValidationError(f'Invalid or corrupted image file "{filename}": {exc}') from exc
    finally:
        if hasattr(uploaded_file, 'seek'):
            try:
                uploaded_file.seek(0)
            except Exception:
                pass


def upload_product_image(uploaded_file, product_identifier: str = '') -> dict:
    """
    Validates and uploads a product image to Cloudinary via the authenticated backend.
    Returns {'storage': 'cloudinary', 'url': secure_url, 'public_id': public_id}
    or {'storage': 'local', 'url': '', 'public_id': ''} in local DEBUG mode when unconfigured.
    """
    validate_image_file(uploaded_file)

    if not _configure_cloudinary():
        if not getattr(settings, 'DEBUG', False):
            raise CloudinaryConfigurationError(
                'Cloudinary storage is not configured. Set CLOUDINARY_URL or '
                'CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET.'
            )
        logger.warning(
            '[CLOUDINARY] Credentials not configured in DEBUG mode; falling back to local ImageField storage.'
        )
        return {'storage': 'local', 'url': '', 'public_id': ''}

    base_folder = getattr(settings, 'CLOUDINARY_UPLOAD_FOLDER', 'hara-workshop/products').strip('/')
    safe_identifier = ''.join(
        ch if ch.isalnum() or ch in ('-', '_') else '-'
        for ch in str(product_identifier or 'catalog')
    ).strip('-') or 'catalog'
    target_folder = f'{base_folder}/{safe_identifier}'

    try:
        if hasattr(uploaded_file, 'seek'):
            uploaded_file.seek(0)
        result = cloudinary.uploader.upload(
            uploaded_file,
            folder=target_folder,
            resource_type='image',
            use_filename=False,
            unique_filename=True,
            overwrite=False,
        )
    except Exception as exc:
        logger.error('[CLOUDINARY] Upload failed for product %s: %s', safe_identifier, exc, exc_info=True)
        raise CloudinaryUploadError(f'Failed to upload image to Cloudinary: {exc}') from exc

    secure_url = (result or {}).get('secure_url') or (result or {}).get('url') or ''
    public_id = (result or {}).get('public_id') or ''
    if not secure_url or not public_id:
        raise CloudinaryUploadError('Cloudinary upload did not return secure_url and public_id.')

    return {
        'storage': 'cloudinary',
        'url': secure_url,
        'public_id': public_id,
    }


def delete_cloudinary_asset(public_id: str) -> bool:
    """
    Permanently deletes an asset from Cloudinary by public_id.
    Returns True if deleted or already absent, False on error.
    """
    clean_id = (public_id or '').strip()
    if not clean_id:
        return True

    if not _configure_cloudinary():
        logger.warning('[CLOUDINARY] Cannot delete asset %s because Cloudinary is not configured.', clean_id)
        return False

    try:
        res = cloudinary.uploader.destroy(clean_id, invalidate=True, resource_type='image')
        outcome = (res or {}).get('result', '')
        if outcome in ('ok', 'not found'):
            logger.info('[CLOUDINARY] Destroyed asset %s (result=%s)', clean_id, outcome)
            return True
        logger.warning('[CLOUDINARY] Unexpected destroy result for %s: %s', clean_id, res)
        return False
    except Exception as exc:
        logger.error('[CLOUDINARY] Failed destroying asset %s: %s', clean_id, exc, exc_info=True)
        return False
