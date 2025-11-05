import argparse
import logging
import os
import sys
from typing import List

from config import AppConfig
from core.pipeline import ImageProcessingPipeline
from processors.watermark import WatermarkProcessor
from processors.mirror import MirrorImageProcessor
from app import BatchImageProcessorApp


def setup_logging(log_level: str, log_file: str | None) -> None:
    level = getattr(logging, log_level.upper(), logging.INFO)
    logger = logging.getLogger()
    logger.setLevel(level)

    # Clear default handlers to avoid duplicate logs in some environments
    for h in list(logger.handlers):
        logger.removeHandler(h)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    if log_file:
        try:
            os.makedirs(os.path.dirname(log_file), exist_ok=True)
        except Exception:
            # If path has no directory component or cannot be created, ignore
            pass
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)


def parse_args() -> AppConfig:
    parser = argparse.ArgumentParser(
        description=(
            "Batch process images: apply watermark and optionally mirror them."
        )
    )
    parser.add_argument("-i", "--input", required=True, help="Input directory path")
    parser.add_argument("-o", "--output", required=True, help="Output directory path")
    parser.add_argument(
        "-w",
        "--watermark",
        required=False,
        help="Path to watermark image (can be bundled resource)",
    )
    parser.add_argument(
        "--text",
        required=False,
        default=None,
        help="Text watermark (if set, image path is optional)",
    )
    parser.add_argument(
        "--font",
        required=False,
        default=None,
        help="Path to TTF font to use for text watermark",
    )
    parser.add_argument(
        "--font-size",
        type=int,
        default=48,
        help="Font size for text watermark",
    )
    parser.add_argument(
        "--color",
        default="#FFFFFF",
        help="Text color in hex (#RRGGBB)",
    )
    parser.add_argument(
        "-p",
        "--position",
        default="center",
        choices=[
            "center",
            "top-left",
            "top-right",
            "bottom-left",
            "bottom-right",
        ],
        help="Watermark position",
    )
    parser.add_argument(
        "-a",
        "--alpha",
        type=int,
        default=128,
        help="Watermark alpha transparency (0-255)",
    )
    parser.add_argument(
        "--opacity",
        type=float,
        default=None,
        help="Watermark opacity 0.0-1.0 (alternative to alpha)",
    )
    parser.add_argument(
        "-m",
        "--mirror",
        action="store_true",
        help="Mirror image horizontally",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging level",
    )
    parser.add_argument(
        "--log-file",
        default=None,
        help="Optional log file path (e.g., logs/run.log)",
    )

    args = parser.parse_args()

    if not args.watermark and not args.text:
        parser.error("You must provide either --watermark image or --text message")

    return AppConfig(
        input_dir=args.input,
        output_dir=args.output,
        watermark_path=args.watermark,
        text=args.text,
        font_path=args.font,
        font_size=args.font_size,
        color=args.color,
        position=args.position,
        alpha=args.alpha,
        opacity=args.opacity,
        mirror=args.mirror,
        log_level=args.log_level,
        log_file=args.log_file,
    )


def build_pipeline(config: AppConfig) -> ImageProcessingPipeline:
    processors = []  # type: List
    # First apply geometric operations (mirror), then overlay watermark so it isn't mirrored
    if config.mirror:
        processors.append(MirrorImageProcessor())
    processors.append(
        WatermarkProcessor(
            watermark_path=config.watermark_path,
            text=getattr(config, "text", None),
            position=config.position,
            alpha=config.alpha,
            opacity=config.opacity,
            font_path=getattr(config, "font_path", None),
            font_size=getattr(config, "font_size", 48),
            color=getattr(config, "color", "#FFFFFF"),
        )
    )
    return ImageProcessingPipeline(processors)


def is_image_file(path: str) -> bool:
    ext = os.path.splitext(path)[1].lower()
    return ext in {".jpg", ".jpeg", ".png", ".webp"}


def main() -> int:
    # If user provided CLI args with required flags, run CLI mode; otherwise launch GUI
    if any(a in sys.argv for a in ("-i", "--input", "-o", "--output", "-w", "--watermark")):
        config = parse_args()
        setup_logging(config.log_level, config.log_file)
        logger = logging.getLogger("main")

        logger.info("Starting batch processing")

        pipeline = build_pipeline(config)

        input_dir = os.path.abspath(config.input_dir)
        output_dir = os.path.abspath(config.output_dir)

        total = 0
        success = 0
        failed = 0

        for root, _dirs, files in os.walk(input_dir):
            rel_root = os.path.relpath(root, input_dir)
            out_root = os.path.join(output_dir, rel_root) if rel_root != "." else output_dir
            for name in files:
                in_path = os.path.join(root, name)
                if not is_image_file(in_path):
                    continue
                total += 1
                out_path = os.path.join(out_root, name)
                try:
                    os.makedirs(os.path.dirname(out_path), exist_ok=True)
                    pipeline.process_file(in_path, out_path)
                    success += 1
                except Exception as exc:
                    failed += 1
                    logger.error("Failed: %s -> %s | %s", in_path, out_path, exc, exc_info=True)

        logger.info("Done. Total: %d, Success: %d, Failed: %d", total, success, failed)
        return 0 if failed == 0 else 1
    else:
        # GUI mode
        app = BatchImageProcessorApp()
        app.mainloop()
        return 0


if __name__ == "__main__":
    raise SystemExit(main())


