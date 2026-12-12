from __future__ import annotations

from types import SimpleNamespace

import pytest
from pipecat.frames.frames import BotStartedSpeakingFrame, UserStoppedSpeakingFrame

from voice_agent.cli import main
from voice_agent.latency import (
    build_latency_observer,
    compute_stats,
    expand_paths,
    extract_latencies,
)
from voice_agent.transcript import TranscriptLogger, read_transcript


def _push(frame) -> SimpleNamespace:
    return SimpleNamespace(frame=frame)


async def test_latency_observer_records_turn_and_ignores_greeting(tmp_path):
    ticks = iter([10.0, 10.85, 20.0, 21.25])
    walls = iter([1000.0, 1000.85, 1010.0, 1011.25])
    log = TranscriptLogger("lat01", log_dir=tmp_path)
    observer = build_latency_observer(
        log, monotonic=lambda: next(ticks), wall_time=lambda: next(walls)
    )

    # Greeting trước khi người dùng nói -> phải bỏ qua
    await observer.on_push_frame(_push(BotStartedSpeakingFrame()))

    # Lượt 1: mỗi frame đi qua nhiều processor (cùng frame.id) -> chỉ tính 1 lần
    stop1 = UserStoppedSpeakingFrame()
    start1 = BotStartedSpeakingFrame()
    await observer.on_push_frame(_push(stop1))
    await observer.on_push_frame(_push(stop1))
    await observer.on_push_frame(_push(start1))
    await observer.on_push_frame(_push(start1))

    # Lượt 2
    await observer.on_push_frame(_push(UserStoppedSpeakingFrame()))
    await observer.on_push_frame(_push(BotStartedSpeakingFrame()))

    rows = read_transcript(log.path)
    assert len(rows) == 2
    assert [r["event"] for r in rows] == ["latency", "latency"]
    assert [r["latency_s"] for r in rows] == [0.85, 1.25]


def test_compute_stats_mean_p50_p90():
    stats = compute_stats([0.5, 0.8, 1.0, 1.2, 2.0])
    assert stats is not None
    assert stats.count == 5
    assert stats.mean == pytest.approx(1.1)
    assert stats.p50 == pytest.approx(1.0)
    assert stats.p90 == pytest.approx(1.68)
    assert stats.min_s == pytest.approx(0.5)
    assert stats.max_s == pytest.approx(2.0)
    assert compute_stats([]) is None


def test_cli_latency_command_reads_glob_and_prints_summary(tmp_path, capsys):
    log = TranscriptLogger("sess1", log_dir=tmp_path)
    log.write("user", "Học phí bao nhiêu?")
    log.write_event("latency", user_stopped_ts=100.0, bot_started_ts=100.9, latency_s=0.9)
    log.write_event("latency", user_stopped_ts=110.0, bot_started_ts=111.5, latency_s=1.5)

    pattern = str(tmp_path / "transcript-*.jsonl")
    assert len(expand_paths([pattern])) == 1
    assert extract_latencies(expand_paths([pattern])) == [0.9, 1.5]

    code = main(["latency", pattern])
    out = capsys.readouterr().out
    assert code == 0
    assert "Số lượt đo   : 2" in out
    assert "Trung bình   : 1.200s" in out
    assert "Phân vị p90  : 1.440s" in out


def test_cli_latency_returns_error_when_no_records(tmp_path, capsys):
    log = TranscriptLogger("empty", log_dir=tmp_path)
    log.write("user", "xin chào")
    assert main(["latency", str(log.path)]) == 1
    assert "Không có bản ghi latency" in capsys.readouterr().out
