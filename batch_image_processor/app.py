from __future__ import annotations

import logging
import os
import queue
import threading
from typing import Callable, Optional

import customtkinter as ctk
from tkinter import filedialog

from config import AppConfig
from core.controller import ProcessingController, JobConfig
from core.pipeline import ImageProcessingPipeline
from processors.watermark import WatermarkProcessor
from processors.mirror import MirrorImageProcessor
from processors.resize import ResizeProcessor


class BatchImageProcessorApp(ctk.CTk):
    def __init__(self, icon_path: Optional[str] = None) -> None:
        super().__init__()
        ctk.set_appearance_mode("system")
        ctk.set_default_color_theme("blue")

        self.title("Batch Image Processor")
        self.geometry("900x650")
        if icon_path and os.path.exists(icon_path):
            try:
                self.iconbitmap(icon_path)
            except Exception:
                pass

        self._log_queue: "queue.Queue[str]" = queue.Queue()
        self._controller = ProcessingController(
            pipeline_factory=self._make_pipeline_from_ui,
            log_cb=lambda m: self._log_queue.put(m),
            progress_cb=self._on_progress,
            done_cb=self._on_done,
        )

        self._build_ui()
        self._load_settings()
        self._after_poll_log()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        pad = 8
        self.grid_columnconfigure(1, weight=1)

        # Paths
        self.in_label = ctk.CTkLabel(self, text="Входная папка:")
        self.in_label.grid(row=0, column=0, padx=pad, pady=pad, sticky="w")
        self.in_entry = ctk.CTkEntry(self)
        self.in_entry.grid(row=0, column=1, padx=pad, pady=pad, sticky="ew")
        self.in_btn = ctk.CTkButton(self, text="Обзор", command=self._choose_input)
        self.in_btn.grid(row=0, column=2, padx=pad, pady=pad)

        self.out_label = ctk.CTkLabel(self, text="Выходная папка:")
        self.out_label.grid(row=1, column=0, padx=pad, pady=pad, sticky="w")
        self.out_entry = ctk.CTkEntry(self)
        self.out_entry.grid(row=1, column=1, padx=pad, pady=pad, sticky="ew")
        self.out_btn = ctk.CTkButton(self, text="Обзор", command=self._choose_output)
        self.out_btn.grid(row=1, column=2, padx=pad, pady=pad)

        self.wm_label = ctk.CTkLabel(self, text="Водяной знак (картинка):")
        self.wm_label.grid(row=2, column=0, padx=pad, pady=pad, sticky="w")
        self.wm_entry = ctk.CTkEntry(self)
        self.wm_entry.grid(row=2, column=1, padx=pad, pady=pad, sticky="ew")
        self.wm_btn = ctk.CTkButton(self, text="Обзор", command=self._choose_watermark)
        self.wm_btn.grid(row=2, column=2, padx=pad, pady=pad)

        # Text watermark
        self.text_label = ctk.CTkLabel(self, text="Текст водяного знака (опционально):")
        self.text_label.grid(row=3, column=0, padx=pad, pady=pad, sticky="w")
        self.text_entry = ctk.CTkEntry(self)
        self.text_entry.grid(row=3, column=1, padx=pad, pady=pad, sticky="ew")

        # Watermark settings
        self.pos_label = ctk.CTkLabel(self, text="Позиция:")
        self.pos_label.grid(row=5, column=0, padx=pad, pady=pad, sticky="w")
        self.pos_combo = ctk.CTkComboBox(
            self,
            values=["center", "top-left", "top-right", "bottom-left", "bottom-right"],
        )
        self.pos_combo.set("center")
        self.pos_combo.grid(row=5, column=1, padx=pad, pady=pad, sticky="w")

        self.alpha_label = ctk.CTkLabel(self, text="Прозрачность (%):")
        self.alpha_label.grid(row=4, column=0, padx=pad, pady=pad, sticky="w")
        self.opacity_entry = ctk.CTkEntry(self)
        self.opacity_entry.insert(0, "50")
        self.opacity_entry.grid(row=4, column=1, padx=pad, pady=pad, sticky="w")

        # Font size and color
        self.fontsize_label = ctk.CTkLabel(self, text="Размер шрифта:")
        self.fontsize_label.grid(row=6, column=0, padx=pad, pady=pad, sticky="w")
        self.fontsize_slider = ctk.CTkSlider(self, from_=10, to=200, number_of_steps=190)
        self.fontsize_slider.set(48)
        self.fontsize_slider.grid(row=6, column=1, padx=pad, pady=pad, sticky="we")

        self.color_label = ctk.CTkLabel(self, text="Цвет (#RRGGBB):")
        self.color_label.grid(row=6, column=2, padx=pad, pady=pad, sticky="w")
        self.color_entry = ctk.CTkEntry(self)
        self.color_entry.insert(0, "#FFFFFF")
        self.color_entry.grid(row=6, column=2, padx=(120, pad), pady=pad, sticky="w")

        # Options
        self.skew_chk = ctk.CTkCheckBox(self, text="Наклонить водяной знак (пока не реализовано)")
        self.skew_chk.grid(row=7, column=0, padx=pad, pady=pad, columnspan=2, sticky="w")

        self.mirror_chk = ctk.CTkCheckBox(self, text="Отразить изображения")
        self.mirror_chk.grid(row=8, column=0, padx=pad, pady=pad, sticky="w")

        self.resize_chk = ctk.CTkCheckBox(self, text="Изменить размер (макс. ширина x высота)", command=self._toggle_resize)
        self.resize_chk.grid(row=9, column=0, padx=pad, pady=pad, sticky="w")
        self.resize_w_entry = ctk.CTkEntry(self, placeholder_text="Макс. ширина")
        self.resize_h_entry = ctk.CTkEntry(self, placeholder_text="Макс. высота")
        self.resize_w_entry.grid(row=9, column=1, padx=(pad, 4), pady=pad, sticky="w")
        self.resize_h_entry.grid(row=9, column=1, padx=(160, pad), pady=pad, sticky="w")
        self._toggle_resize()

        # Controls
        self.start_btn = ctk.CTkButton(self, text="▶ Старт", command=self._on_start)
        self.stop_btn = ctk.CTkButton(self, text="■ Остановить", command=self._on_stop, state="disabled")
        self.start_btn.grid(row=10, column=0, padx=pad, pady=pad)
        self.stop_btn.grid(row=10, column=1, padx=pad, pady=pad, sticky="w")

        # Progress
        self.progress_label = ctk.CTkLabel(self, text="Прогресс: 0%")
        self.progress_label.grid(row=11, column=0, padx=pad, pady=pad, sticky="w")
        self.progress = ctk.CTkProgressBar(self)
        self.progress.set(0)
        self.progress.grid(row=11, column=1, padx=pad, pady=pad, sticky="we")

        # Log
        self.log_label = ctk.CTkLabel(self, text="Лог выполнения:")
        self.log_label.grid(row=12, column=0, padx=pad, pady=(pad, 0), sticky="w")
        self.log_box = ctk.CTkTextbox(self, height=220)
        self.log_box.grid(row=13, column=0, columnspan=3, padx=pad, pady=(0, pad), sticky="nsew")
        self.grid_rowconfigure(13, weight=1)
        self.clear_log_btn = ctk.CTkButton(self, text="Очистить лог", command=self._clear_log)
        self.clear_log_btn.grid(row=14, column=0, padx=pad, pady=pad, sticky="w")

    def _toggle_resize(self) -> None:
        state = "normal" if self.resize_chk.get() == 1 else "disabled"
        self.resize_w_entry.configure(state=state)
        self.resize_h_entry.configure(state=state)

    def _choose_input(self) -> None:
        d = filedialog.askdirectory()
        if d:
            self.in_entry.delete(0, "end")
            self.in_entry.insert(0, d)

    def _choose_output(self) -> None:
        d = filedialog.askdirectory()
        if d:
            self.out_entry.delete(0, "end")
            self.out_entry.insert(0, d)

    def _choose_watermark(self) -> None:
        f = filedialog.askopenfilename(filetypes=[("Images", "*.png;*.jpg;*.jpeg;*.webp")])
        if f:
            self.wm_entry.delete(0, "end")
            self.wm_entry.insert(0, f)

    def _append_log(self, msg: str) -> None:
        self.log_box.insert("end", msg + "\n")
        self.log_box.see("end")

    def _clear_log(self) -> None:
        self.log_box.delete("1.0", "end")

    def _after_poll_log(self) -> None:
        try:
            while True:
                msg = self._log_queue.get_nowait()
                self._append_log(msg)
        except queue.Empty:
            pass
        self.after(100, self._after_poll_log)

    def _validate(self) -> Optional[str]:
        if not os.path.isdir(self.in_entry.get() or ""):
            return "Укажите корректную входную папку"
        out = self.out_entry.get() or ""
        if not out:
            return "Укажите выходную папку"
        wm = self.wm_entry.get() or ""
        if not wm:
            return "Укажите файл водяного знака"
        return None

    def _set_running(self, running: bool) -> None:
        self.start_btn.configure(state="disabled" if running else "normal")
        self.stop_btn.configure(state="normal" if running else "disabled")
        self.in_btn.configure(state="disabled" if running else "normal")
        self.out_btn.configure(state="disabled" if running else "normal")
        self.wm_btn.configure(state="disabled" if running else "normal")

    def _on_start(self) -> None:
        err = self._validate()
        if err:
            self._append_log(f"Ошибка: {err}")
            return
        self.progress.set(0)
        self.progress_label.configure(text="Прогресс: 0%")
        self._set_running(True)
        job = JobConfig(input_dir=self.in_entry.get(), output_dir=self.out_entry.get())
        self._controller.start(job)

    def _on_stop(self) -> None:
        self._controller.cancel()
        self._append_log("Отмена запрошена...")

    def _on_progress(self, done: int, total: int) -> None:
        ratio = 0 if total == 0 else done / total
        self.progress.set(ratio)
        pct = int(ratio * 100)
        self.progress_label.configure(text=f"Прогресс: {pct}%")

    def _on_done(self, total: int, success: int, failed: int) -> None:
        self._append_log(f"Готово. Всего: {total}, Успех: {success}, Ошибок: {failed}")
        self._set_running(False)

    def _make_pipeline_from_ui(self) -> ImageProcessingPipeline:
        position = self.pos_combo.get()
        opacity = self._get_opacity()
        watermark_path = self.wm_entry.get()
        text = (self.text_entry.get() or "").strip()
        font_size = int(self.fontsize_slider.get())
        color = self.color_entry.get() or "#FFFFFF"

        processors = []
        # Mirror first so watermark (text or image) is not mirrored
        if self.mirror_chk.get() == 1:
            processors.append(MirrorImageProcessor())
        processors.append(
            WatermarkProcessor(
                watermark_path=watermark_path if not text else None,
                text=text if text else None,
                position=position,
                opacity_getter=self._get_opacity,
                font_size=font_size,
                color=color,
            )
        )
        if self.resize_chk.get() == 1:
            max_w = self._int_or_none(self.resize_w_entry.get())
            max_h = self._int_or_none(self.resize_h_entry.get())
            processors.append(ResizeProcessor(max_width=max_w, max_height=max_h))
        return ImageProcessingPipeline(processors)

    @staticmethod
    def _int_or_none(text: str) -> Optional[int]:
        try:
            v = int(text)
            return v if v > 0 else None
        except Exception:
            return None

    def _get_opacity(self) -> float:
        txt = (self.opacity_entry.get() or "0").strip()
        try:
            pct = int(float(txt))
        except Exception:
            pct = 0
        pct = max(0, min(100, pct))
        return pct / 100.0

    # ---------------- Settings persistence ----------------
    def _settings_file(self) -> str:
        if os.name == "nt":
            base = os.getenv("APPDATA") or os.path.expanduser("~")
        else:
            base = os.path.expanduser("~")
        app_dir = os.path.join(base, "BatchImageProcessor")
        os.makedirs(app_dir, exist_ok=True)
        return os.path.join(app_dir, "settings.json")

    def _save_settings(self) -> None:
        import json
        data = {
            "input_dir": self.in_entry.get(),
            "output_dir": self.out_entry.get(),
            "watermark_path": self.wm_entry.get(),
            "text": self.text_entry.get(),
            "position": self.pos_combo.get(),
            "opacity_percent": (self.opacity_entry.get() or "50"),
            "font_size": int(self.fontsize_slider.get()),
            "color": self.color_entry.get(),
            "mirror": bool(self.mirror_chk.get() == 1),
            "resize": bool(self.resize_chk.get() == 1),
            "resize_w": self.resize_w_entry.get(),
            "resize_h": self.resize_h_entry.get(),
        }
        try:
            with open(self._settings_file(), "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _load_settings(self) -> None:
        import json
        try:
            with open(self._settings_file(), "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            return
        try:
            if data.get("input_dir"):
                self.in_entry.delete(0, "end"); self.in_entry.insert(0, data.get("input_dir", ""))
            if data.get("output_dir"):
                self.out_entry.delete(0, "end"); self.out_entry.insert(0, data.get("output_dir", ""))
            if data.get("watermark_path"):
                self.wm_entry.delete(0, "end"); self.wm_entry.insert(0, data.get("watermark_path", ""))
            if data.get("text") is not None:
                self.text_entry.delete(0, "end"); self.text_entry.insert(0, data.get("text", ""))
            if data.get("position"):
                try:
                    self.pos_combo.set(data.get("position", "center"))
                except Exception:
                    pass
            if data.get("opacity_percent") is not None:
                self.opacity_entry.delete(0, "end"); self.opacity_entry.insert(0, str(data.get("opacity_percent")))
            if data.get("font_size"):
                try:
                    self.fontsize_slider.set(int(data.get("font_size", 48)))
                except Exception:
                    pass
            if data.get("color"):
                self.color_entry.delete(0, "end"); self.color_entry.insert(0, data.get("color", "#FFFFFF"))
            if data.get("mirror"):
                self.mirror_chk.select()
            else:
                self.mirror_chk.deselect()
            if data.get("resize"):
                self.resize_chk.select()
            else:
                self.resize_chk.deselect()
            self._toggle_resize()
            if data.get("resize_w"):
                self.resize_w_entry.delete(0, "end"); self.resize_w_entry.insert(0, str(data.get("resize_w")))
            if data.get("resize_h"):
                self.resize_h_entry.delete(0, "end"); self.resize_h_entry.insert(0, str(data.get("resize_h")))
        except Exception:
            pass

    def _on_close(self) -> None:
        self._save_settings()
        self.destroy()


