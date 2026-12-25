import asyncio
import gc
import logging
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import List, Optional, Tuple

from funasr import AutoModel

from app.config import settings
from app.models import Segment

logger = logging.getLogger(__name__)

_executor = ThreadPoolExecutor(max_workers=2)
_load_lock = threading.Lock()
_state_lock = threading.Lock()
_model: Optional[AutoModel] = None
_inflight = 0
_last_used = 0.0
_idle_task: Optional[asyncio.Task] = None


def load_model() -> AutoModel:
    """
    Return the cached FunASR model, loading it on first use.

    The model is not loaded at service startup anymore: it is created when the
    first recognition task needs it, so an idle service keeps its memory.
    """
    global _model, _last_used
    model = _model
    if model is not None:
        return model
    with _load_lock:
        if _model is None:
            logger.info("Loading ASR model (first use, this may take a while)...")
            _model = AutoModel(
                model=settings.ASR_MODEL,
                vad_model=settings.ASR_VAD_MODEL,
                punc_model=settings.ASR_PUNC_MODEL,
                trust_remote_code=True,
                disable_update=True,
            )
            with _state_lock:
                _last_used = time.monotonic()
            logger.info("ASR model loaded.")
        return _model


def _trim_working_set() -> None:
    """
    Ask Windows to hand freed pages back to the OS (best effort).

    CPython/torch free the tensors, but Windows keeps the pages in the process
    working set, so an idle service would still look like it holds GBs.
    """
    if os.name != "nt":
        return
    try:
        import ctypes
        from ctypes import wintypes

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        k32.SetProcessWorkingSetSize.argtypes = [
            wintypes.HANDLE,
            ctypes.c_size_t,
            ctypes.c_size_t,
        ]
        k32.SetProcessWorkingSetSize.restype = wintypes.BOOL
        k32.SetProcessWorkingSetSize(
            k32.GetCurrentProcess(),
            ctypes.c_size_t(-1).value,
            ctypes.c_size_t(-1).value,
        )
    except Exception:  # noqa: BLE001 -- trimming is optional
        logger.debug("Working-set trim skipped.", exc_info=True)


def unload_model(force: bool = False) -> bool:
    """
    Release the model and return its memory to the operating system.

    Skipped when a recognition is running unless ``force`` is set. Returns
    ``True`` when a loaded model was released.
    """
    global _model
    with _load_lock:
        with _state_lock:
            if _model is None or (_inflight > 0 and not force):
                return False
            model, _model = _model, None
        del model
        gc.collect()
        _trim_working_set()
        logger.info("ASR model released; memory returned to the system.")
        return True


def is_model_loaded() -> bool:
    """Return ``True`` while the model is held in memory."""
    return _model is not None


def _extract_segments(raw: List[dict]) -> List[Segment]:
    segments: List[Segment] = []
    for item in raw:
        start = item.get("start", item.get("start_time", 0.0))
        end = item.get("end", item.get("end_time", 0.0))
        text = item.get("text") or item.get("sentence") or ""
        try:
            start_f = float(start)
        except (TypeError, ValueError):
            start_f = 0.0
        try:
            end_f = float(end)
        except (TypeError, ValueError):
            end_f = start_f
        segments.append(Segment(start=start_f, end=end_f, text=text))
    return segments


def _recognize_sync(
    audio_path: str,
    enable_timestamp: bool = False,
) -> Tuple[str, Optional[List[Segment]]]:
    """
    Synchronous recognition wrapper around FunASR AutoModel.generate.
    """
    global _inflight, _last_used
    with _state_lock:
        _inflight += 1
    try:
        model = load_model()

        results = model.generate(
            input=audio_path,
            batch_size_s=settings.ASR_BATCH_SIZE_S,
            device=settings.ASR_DEVICE,
            sentence_timestamp=enable_timestamp,
        )

        if not results:
            return "", None

        first = results[0] if isinstance(results, (list, tuple)) else results
        text = first.get("text") or first.get("raw_text") or ""

        segments: Optional[List[Segment]] = None
        if enable_timestamp:
            raw_segments = (
                first.get("segments")
                or first.get("sentence_info")
                or first.get("sentences")
                or []
            )
            if isinstance(raw_segments, list):
                segments = _extract_segments(raw_segments)

        return text, segments
    finally:
        with _state_lock:
            _inflight -= 1
            _last_used = time.monotonic()


async def recognize(
    audio_path: str,
    enable_timestamp: bool = False,
) -> Tuple[str, Optional[List[Segment]]]:
    """
    Asynchronous API for speech recognition, wrapped with ThreadPoolExecutor.
    """
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        _executor,
        partial(_recognize_sync, audio_path, enable_timestamp),
    )


async def _idle_watcher() -> None:
    interval = max(5.0, min(60.0, settings.ASR_IDLE_UNLOAD_SECONDS / 2))
    while True:
        await asyncio.sleep(interval)
        with _state_lock:
            should_unload = (
                _model is not None
                and _inflight == 0
                and (time.monotonic() - _last_used) >= settings.ASR_IDLE_UNLOAD_SECONDS
            )
        if should_unload:
            try:
                await asyncio.to_thread(unload_model)
            except Exception:  # noqa: BLE001 -- never let the watcher die
                logger.exception("Failed to release idle ASR model.")


def start_idle_watcher() -> None:
    """Start the background idle-unload loop (no-op when disabled)."""
    global _idle_task
    if settings.ASR_IDLE_UNLOAD_SECONDS <= 0:
        logger.info("ASR idle unload disabled (ASR_IDLE_UNLOAD_SECONDS=0).")
        return
    if _idle_task is not None and not _idle_task.done():
        return
    _idle_task = asyncio.create_task(_idle_watcher())
    logger.info("ASR idle unload enabled: %ss.", settings.ASR_IDLE_UNLOAD_SECONDS)


async def stop_idle_watcher() -> None:
    """Stop the idle-unload loop on service shutdown."""
    global _idle_task
    task, _idle_task = _idle_task, None
    if task is not None and not task.done():
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
