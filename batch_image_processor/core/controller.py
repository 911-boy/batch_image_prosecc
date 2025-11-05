from __future__ import annotations

import logging
import os
import threading
from dataclasses import dataclass
from typing import Callable, Iterable, Optional

from .pipeline import ImageProcessingPipeline


ProgressCallback = Callable[[int, int], None]
LogCallback = Callable[[str], None]
DoneCallback = Callable[[int, int, int], None]


@dataclass
class JobConfig:
    input_dir: str
    output_dir: str


class ProcessingController:
    def __init__(
        self,
        pipeline_factory: Callable[[], ImageProcessingPipeline],
        log_cb: Optional[LogCallback] = None,
        progress_cb: Optional[ProgressCallback] = None,
        done_cb: Optional[DoneCallback] = None,
    ) -> None:
        self._pipeline_factory = pipeline_factory
        self._log_cb = log_cb
        self._progress_cb = progress_cb
        self._done_cb = done_cb
        self._logger = logging.getLogger(self.__class__.__name__)
        self._thread: Optional[threading.Thread] = None
        self._cancel_event = threading.Event()

    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def cancel(self) -> None:
        self._cancel_event.set()

    def start(self, job: JobConfig) -> None:
        if self.is_running():
            return
        self._cancel_event.clear()
        self._thread = threading.Thread(target=self._run_job, args=(job,), daemon=True)
        self._thread.start()

    def _emit_log(self, message: str) -> None:
        if self._log_cb:
            self._log_cb(message)
        else:
            self._logger.info(message)

    def _emit_progress(self, done: int, total: int) -> None:
        if self._progress_cb:
            self._progress_cb(done, total)

    def _emit_done(self, total: int, success: int, failed: int) -> None:
        if self._done_cb:
            self._done_cb(total, success, failed)

    def _gather_files(self, input_dir: str) -> list[str]:
        files: list[str] = []
        for root, _dirs, names in os.walk(input_dir):
            for n in names:
                p = os.path.join(root, n)
                ext = os.path.splitext(p)[1].lower()
                if ext in {".jpg", ".jpeg", ".png", ".webp"}:
                    files.append(p)
        return files

    def _run_job(self, job: JobConfig) -> None:
        input_dir = os.path.abspath(job.input_dir)
        output_dir = os.path.abspath(job.output_dir)

        files = self._gather_files(input_dir)
        total = len(files)
        success = 0
        failed = 0
        self._emit_log(f"Найдено файлов: {total}")
        self._emit_progress(0, total)

        pipeline = self._pipeline_factory()

        for idx, in_path in enumerate(files, start=1):
            if self._cancel_event.is_set():
                self._emit_log("Операция отменена пользователем")
                break
            rel = os.path.relpath(in_path, input_dir)
            out_path = os.path.join(output_dir, rel)
            try:
                os.makedirs(os.path.dirname(out_path), exist_ok=True)
                pipeline.process_file(in_path, out_path)
                success += 1
                self._emit_log(f"Обработано: {rel}")
            except Exception as exc:
                failed += 1
                self._emit_log(f"Ошибка: {rel} | {exc}")
            finally:
                self._emit_progress(idx, total)

        self._emit_done(total, success, failed)


