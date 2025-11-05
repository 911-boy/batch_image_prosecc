from __future__ import annotations

import os
import sys
from abc import ABC, abstractmethod
from typing import Any, Dict

from PIL import Image


def get_resource_path(relative_path: str) -> str:
    """
    Resolve resource path for both development and PyInstaller bundle.
    """
    base_path = getattr(sys, "_MEIPASS", None)
    if base_path:
        return os.path.join(base_path, relative_path)
    # Development: relative to current working directory
    return os.path.abspath(relative_path)


class ImageProcessor(ABC):
    """
    Base interface for image processors.

    Implementations must be stateless with respect to a single call or
    manage internal state safely; they should not mutate input images directly.
    """

    @abstractmethod
    def process(self, image: Image.Image, context: Dict[str, Any]) -> Image.Image:
        """
        Process the given image and return a new or modified image.

        Args:
            image: PIL Image to process.
            context: Arbitrary context data for processors coordination.

        Returns:
            Processed PIL Image.
        """
        raise NotImplementedError


