from base64 import b64decode
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_LOGO_BYTES = 1024 * 1024
MAX_LOGO_BASE64_LENGTH = 4 * ((MAX_LOGO_BYTES + 2) // 3)


def normalize_logo(encoded: str) -> bytes:
    try:
        data = b64decode(encoded, validate=True)
    except ValueError as exc:
        raise ValueError("Не удалось прочитать файл логотипа") from exc
    if len(data) > MAX_LOGO_BYTES:
        raise ValueError("Размер логотипа должен быть не больше 1 МБ")

    try:
        with Image.open(BytesIO(data), formats=("PNG", "JPEG", "WEBP")) as source:
            if source.width * source.height > 16_000_000:
                raise ValueError("Уменьшите разрешение логотипа до 16 мегапикселей")
            image = ImageOps.exif_transpose(source)
            image.thumbnail((384, 384), Image.Resampling.LANCZOS)
            image = image.convert("RGBA")
    except Image.DecompressionBombError as exc:
        raise ValueError("Уменьшите разрешение логотипа до 16 мегапикселей") from exc
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise ValueError("Выберите исправное изображение PNG, JPG или WebP") from exc

    # Сохраняем только пиксели логотипа и прозрачность.
    image.info.clear()
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()
