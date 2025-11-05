from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

from PIL import Image

from core.processor import ImageProcessor


class ResizeProcessor(ImageProcessor):
    def __init__(self, max_width: Optional[int] = None, max_height: Optional[int] = None) -> None:
        self._max_width = max_width
        self._max_height = max_height

    def process(self, image: Image.Image, context: Dict[str, Any]) -> Image.Image:
        if not self._max_width and not self._max_height:
            return image

        src_w, src_h = image.size
        max_w = self._max_width or src_w
        max_h = self._max_height or src_h

        scale = min(max_w / src_w, max_h / src_h, 1.0)
        if scale >= 1.0:
            return image

        new_size: Tuple[int, int] = (max(1, int(src_w * scale)), max(1, int(src_h * scale)))
        return image.resize(new_size, Image.LANCZOS)


