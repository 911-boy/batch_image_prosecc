from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class AppConfig:
    input_dir: str
    output_dir: str
    watermark_path: str | None
    text: Optional[str] = None
    font_path: Optional[str] = None
    font_size: int = 48
    color: str = "#FFFFFF"
    position: str = "center"
    alpha: int = 128
    opacity: Optional[float] = None
    mirror: bool = False
    log_level: str = "INFO"
    log_file: Optional[str] = None


