from __future__ import annotations

import logging
from typing import Any, Dict, Tuple, Optional, Callable

from PIL import Image, ImageEnhance, ImageDraw, ImageFont

from core.processor import ImageProcessor, get_resource_path


class WatermarkProcessor(ImageProcessor):
    def __init__(
        self,
        watermark_path: Optional[str] = None,
        text: Optional[str] = None,
        position: str = "center",
        alpha: int = 128,
        opacity: float | None = None,
        font_path: Optional[str] = None,
        font_size: int = 48,
        color: str = "#FFFFFF",
        margin: int = 12,
        opacity_getter: Optional[Callable[[], float]] = None,
    ) -> None:
        self._logger = logging.getLogger(self.__class__.__name__)
        self._position = position
        self._alpha = int(max(0, min(255, alpha)))
        self._opacity = None if opacity is None else float(max(0.0, min(1.0, opacity)))
        self._text = (text or "").strip()
        self._font_path = font_path
        self._font_size = max(1, int(font_size))
        self._color = color
        self._watermark_path = watermark_path
        self._opacity_getter = opacity_getter
        self._margin = max(0, int(margin))
        self._watermark_img: Optional[Image.Image] = None
        if not self._text:
            if not watermark_path:
                raise ValueError("Нужно указать путь к изображению водяного знака или текст")
            self._watermark_img = self._load_watermark(watermark_path)

    def _load_watermark(self, watermark_path: str) -> Image.Image:
        resolved = get_resource_path(watermark_path)
        self._logger.debug("Loading watermark from: %s", resolved)
        with Image.open(resolved) as wm:
            wm.load()
            if wm.mode != "RGBA":
                return wm.convert("RGBA")
            return wm.copy()

    def _compute_position(self, base_size: Tuple[int, int], wm_size: Tuple[int, int]) -> Tuple[int, int]:
        bw, bh = base_size
        ww, wh = wm_size
        m = self._margin
        mapping = {
            "center": ((bw - ww) // 2, (bh - wh) // 2),
            "top-left": (m, m),
            "top-right": (max(0, bw - ww - m), m),
            "bottom-left": (m, max(0, bh - wh - m)),
            "bottom-right": (max(0, bw - ww - m), max(0, bh - wh - m)),
        }
        return mapping.get(self._position, mapping["center"])

    def _apply_opacity(self, image: Image.Image) -> Image.Image:
        # If provided, fetch live opacity (0.0..1.0) at call time
        live_opacity = None
        if self._opacity_getter is not None:
            try:
                live_opacity = float(self._opacity_getter())
            except Exception:
                live_opacity = None
        if live_opacity is not None:
            alpha_value = int(round(max(0.0, min(1.0, live_opacity)) * 255))
        elif self._opacity is not None:
            # Convert opacity [0.0,1.0] to alpha [0,255]
            alpha_value = int(round(self._opacity * 255))
        else:
            alpha_value = self._alpha

        if alpha_value >= 255:
            return image

        # Ensure image has alpha channel
        if image.mode != "RGBA":
            image = image.convert("RGBA")

        # Adjust existing alpha channel proportionally
        r, g, b, a = image.split()
        # Scale alpha channel by factor, but easier: blend with constant
        factor = alpha_value / 255.0
        enhancer = ImageEnhance.Brightness(a)
        a = enhancer.enhance(factor)
        return Image.merge("RGBA", (r, g, b, a))

    def process(self, image: Image.Image, context: Dict[str, Any]) -> Image.Image:
        base = image
        if self._text:
            wm = self._render_text_watermark(base.size)
        else:
            wm = self._apply_opacity(self._watermark_img)  # type: ignore[arg-type]

        # Don't upscale watermark; shrink if larger than base
        bw, bh = base.size
        ww, wh = wm.size
        if ww > bw or wh > bh:
            scale = min(bw / ww, bh / wh)
            new_size = (max(1, int(ww * scale)), max(1, int(wh * scale)))
            wm = wm.resize(new_size, Image.LANCZOS)

        pos = self._compute_position(base.size, wm.size)

        composed = base.copy()
        composed.alpha_composite(wm, dest=pos)
        return composed

    def _parse_color(self, color: str) -> Tuple[int, int, int]:
        c = color.strip()
        if c.startswith('#'):
            c = c[1:]
        if len(c) == 3:
            r, g, b = (int(c[i] * 2, 16) for i in range(3))
            return int(r), int(g), int(b)
        if len(c) == 6:
            r = int(c[0:2], 16)
            g = int(c[2:4], 16)
            b = int(c[4:6], 16)
            return r, g, b
        # fallback: white
        return (255, 255, 255)

    def _get_font(self) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        if self._font_path:
            try:
                path = get_resource_path(self._font_path)
                return ImageFont.truetype(path, self._font_size)
            except Exception as exc:
                self._logger.warning("Не удалось загрузить шрифт '%s': %s. Использую дефолтный.", self._font_path, exc)
        try:
            return ImageFont.truetype("arial.ttf", self._font_size)
        except Exception:
            return ImageFont.load_default()

    def _render_text_watermark(self, base_size: Tuple[int, int]) -> Image.Image:
        # Создаём прозрачное изображение под текст
        font = self._get_font()
        color_rgb = self._parse_color(self._color)

        # Вычисление размера текста
        tmp = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
        d = ImageDraw.Draw(tmp)
        bbox = d.textbbox((0, 0), self._text, font=font)
        padding = 2
        tw = max(1, (bbox[2] - bbox[0]) + 2 * padding)
        th = max(1, (bbox[3] - bbox[1]) + 2 * padding)

        wm = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        draw = ImageDraw.Draw(wm)
        draw_x = padding - bbox[0]
        draw_y = padding - bbox[1]
        draw.text((draw_x, draw_y), self._text, font=font, fill=(color_rgb[0], color_rgb[1], color_rgb[2], 255))

        wm = self._apply_opacity(wm)
        return wm


