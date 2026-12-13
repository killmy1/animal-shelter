"""Определение формата изображения по содержимому (а не по расширению файла)."""


def detect_image(data: bytes):
    """Возвращает 'jpg' | 'png' | 'gif' | 'webp' или None, если это не картинка."""
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None
