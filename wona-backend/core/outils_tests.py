"""Aides partagées par les tests."""

import io

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image


def photo_png(nom="preuve.png"):
    """Petite image PNG réelle (Pillow la reconnaît comme une image)."""

    tampon = io.BytesIO()
    Image.new("RGB", (4, 4), (232, 121, 30)).save(tampon, format="PNG")
    return SimpleUploadedFile(nom, tampon.getvalue(), content_type="image/png")
