"""Đo độ trễ hội thoại tự động (Bài nâng cao C).

Observer Pipecat ghi thời điểm ``UserStoppedSpeakingFrame`` và ``BotStartedSpeakingFrame``
cho mỗi lượt nói, tính latency (giây) rồi ghi vào file transcript JSONL.
Phần thống kê (``compute_stats``, ``extract_latencies``) thuần Python để test nhanh
mà không cần import Pipecat.
"""

from __future__ import annotations

import glob
import math
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from .transcript import TranscriptLogger, read_transcript


@dataclass(frozen=True)
class LatencyStats:
    count: int
    mean: float
    p50: float
    p90: float
    min_s: float
    max_s: float


def percentile(sorted_values: Sequence[float], p: float) -> float:
    """Tính phân vị p (0..100) bằng nội suy tuyến tính trên dãy đã sắp xếp."""
    if not sorted_values:
        raise ValueError("Không có dữ liệu để tính phân vị")
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    rank = (p / 100.0) * (len(sorted_values) - 1)
    lo = math.floor(rank)
    hi = math.ceil(rank)
    if lo == hi:
        return float(sorted_values[lo])
    frac = rank - lo
    return float(sorted_values[lo] + frac * (sorted_values[hi] - sorted_values[lo]))


def compute_stats(samples: Sequence[float]) -> LatencyStats | None:
    if not samples:
        return None
    ordered = sorted(float(x) for x in samples)
    return LatencyStats(
        count=len(ordered),
        mean=sum(ordered) / len(ordered),
        p50=percentile(ordered, 50),
        p90=percentile(ordered, 90),
        min_s=ordered[0],
        max_s=ordered[-1],
    )


def expand_paths(patterns: Sequence[str]) -> list[Path]:
    """Hỗ trợ cả đường dẫn trực tiếp lẫn glob (vd: logs/transcript-*.jsonl trên Windows)."""
    paths: list[Path] = []
    seen: set[Path] = set()
    for pat in patterns:
        matches = sorted(glob.glob(pat))
        candidates = [Path(m) for m in matches] if matches else [Path(pat)]
        for path in candidates:
            if path.is_file() and path not in seen:
                seen.add(path)
                paths.append(path)
    return paths


def extract_latencies(paths: Sequence[Path]) -> list[float]:
    """Đọc tất cả bản ghi event='latency' từ danh sách file transcript JSONL."""
    samples: list[float] = []
    for path in paths:
        for row in read_transcript(path):
            if row.get("event") == "latency" and isinstance(row.get("latency_s"), (int, float)):
                samples.append(float(row["latency_s"]))
    return samples


def build_latency_observer(
    transcript: TranscriptLogger,
    *,
    monotonic: Callable[[], float] = time.monotonic,
    wall_time: Callable[[], float] = time.time,
):
    """Tạo Pipecat BaseObserver ghi latency từng lượt vào transcript JSONL."""
    from loguru import logger
    from pipecat.frames.frames import BotStartedSpeakingFrame, UserStoppedSpeakingFrame
    from pipecat.observers.base_observer import BaseObserver, FramePushed

    class TurnLatencyObserver(BaseObserver):
        def __init__(self) -> None:
            super().__init__()
            self._seen_ids: set[int] = set()
            self._user_stopped_mono: float | None = None
            self._user_stopped_wall: float | None = None

        async def on_push_frame(self, data: FramePushed) -> None:
            frame = data.frame
            if not isinstance(frame, (UserStoppedSpeakingFrame, BotStartedSpeakingFrame)):
                return
            if frame.id in self._seen_ids:
                return
            self._seen_ids.add(frame.id)

            if isinstance(frame, UserStoppedSpeakingFrame):
                self._user_stopped_mono = monotonic()
                self._user_stopped_wall = wall_time()
            elif isinstance(frame, BotStartedSpeakingFrame) and self._user_stopped_mono is not None:
                latency_s = round(max(0.0, monotonic() - self._user_stopped_mono), 3)
                stopped_wall = round(self._user_stopped_wall or wall_time(), 3)
                started_wall = round(wall_time(), 3)
                self._user_stopped_mono = None
                self._user_stopped_wall = None
                transcript.write_event(
                    "latency",
                    user_stopped_ts=stopped_wall,
                    bot_started_ts=started_wall,
                    latency_s=latency_s,
                )
                logger.info("Turn latency (UserStopped -> BotStarted): {:.3f}s", latency_s)

    return TurnLatencyObserver()
