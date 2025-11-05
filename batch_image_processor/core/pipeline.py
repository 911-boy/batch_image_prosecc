from __future__ import annotations

import logging
import os
from typing import Any, Dict, Iterable, List

from PIL import Image

from .processor import ImageProcessor


class ImageProcessingPipeline:
    def __init__(self, processors: Iterable[ImageProcessor]):
        self._processors: List[ImageProcessor] = list(processors)
        self._logger = logging.getLogger(self.__class__.__name__)

    def process_file(self, input_path: str, output_path: str) -> None:
        context: Dict[str, Any] = {
            "input_path": input_path,
            "output_path": output_path,
        }
        self._logger.debug("Processing file: %s", input_path)

        with Image.open(input_path) as img:
            img.load()
            working = img.convert("RGBA") if img.mode != "RGBA" else img.copy()

        for processor in self._processors:
            self._logger.debug("Applying processor: %s", processor.__class__.__name__)
            working = processor.process(working, context)

        # Preserve format by extension
        ext = os.path.splitext(output_path)[1].lower()
        save_kwargs: Dict[str, Any] = {}
        if ext in (".jpg", ".jpeg"):
            # Convert back to RGB for JPEG
            working_to_save = working.convert("RGB")
            save_kwargs["quality"] = 95
            save_kwargs["optimize"] = True
        else:
            working_to_save = working

        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        working_to_save.save(output_path, **save_kwargs)
        self._logger.debug("Saved to: %s", output_path)


