from __future__ import annotations

from typing import Any, Dict

from PIL import Image, ImageOps

from core.processor import ImageProcessor


class MirrorImageProcessor(ImageProcessor):
    def process(self, image: Image.Image, context: Dict[str, Any]) -> Image.Image:
        # Mirror horizontally
        return ImageOps.mirror(image)


