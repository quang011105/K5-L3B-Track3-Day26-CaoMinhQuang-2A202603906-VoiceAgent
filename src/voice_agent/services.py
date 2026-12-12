"""Factory tạo service STT / LLM / TTS / VAD từ AgentConfig.

Muốn thêm provider mới: thêm nhánh trong hàm tương ứng, thêm tên vào
``*_PROVIDERS`` trong config.py, thêm API key vào ``API_KEY_ENV`` và viết test.
Constructor của Pipecat không mở kết nối mạng, nên test được với key giả.
"""

from __future__ import annotations

from typing import Any

from .config import AgentConfig


def _language(code: str):
    from pipecat.transcriptions.language import Language

    return Language(code)


def _drop_empty(**kwargs: Any) -> dict[str, Any]:
    return {k: v for k, v in kwargs.items() if v not in (None, "")}


def build_stt(cfg: AgentConfig):
    model = cfg.model_for("stt")
    if cfg.stt_provider == "openai":
        from pipecat.services.openai.stt import OpenAISTTService

        return OpenAISTTService(
            api_key=cfg.api_key("openai"),
            settings=OpenAISTTService.Settings(
                **_drop_empty(model=model, language=_language(cfg.language))
            ),
        )
    if cfg.stt_provider == "deepgram":
        from pipecat.services.deepgram.stt import DeepgramSTTService

        return DeepgramSTTService(
            api_key=cfg.api_key("deepgram"),
            settings=DeepgramSTTService.Settings(
                **_drop_empty(model=model, language=_language(cfg.language))
            ),
        )
    if cfg.stt_provider == "groq":
        from pipecat.services.groq.stt import GroqSTTService

        return GroqSTTService(
            api_key=cfg.api_key("groq"),
            settings=GroqSTTService.Settings(
                **_drop_empty(model=model, language=_language(cfg.language))
            ),
        )
    raise ValueError(f"STT provider không hỗ trợ: {cfg.stt_provider}")


def build_llm(cfg: AgentConfig, system_instruction: str):
    common = _drop_empty(
        model=cfg.model_for("llm"),
        system_instruction=system_instruction,
        temperature=cfg.llm_temperature,
        max_tokens=cfg.llm_max_tokens,
    )
    if cfg.llm_provider == "openai":
        from pipecat.services.openai.llm import OpenAILLMService

        return OpenAILLMService(
            **_drop_empty(api_key=cfg.api_key("openai"), base_url=cfg.llm_base_url),
            settings=OpenAILLMService.Settings(**common),
        )
    if cfg.llm_provider == "anthropic":
        from pipecat.services.anthropic.llm import AnthropicLLMService

        return AnthropicLLMService(
            api_key=cfg.api_key("anthropic"),
            settings=AnthropicLLMService.Settings(**common),
        )
    if cfg.llm_provider == "groq":
        from pipecat.services.openai.llm import OpenAILLMService

        return OpenAILLMService(
            api_key=cfg.api_key("groq"),
            base_url=cfg.llm_base_url or "https://api.groq.com/openai/v1",
            settings=OpenAILLMService.Settings(**common),
        )
    raise ValueError(f"LLM provider không hỗ trợ: {cfg.llm_provider}")


def build_tts(cfg: AgentConfig):
    model = cfg.model_for("tts")
    if cfg.tts_provider == "openai":
        from pipecat.services.openai.tts import OpenAIRealtimeTTSService

        return OpenAIRealtimeTTSService(
            api_key=cfg.api_key("openai"),
            settings=OpenAIRealtimeTTSService.Settings(
                **_drop_empty(
                    model=model,
                    voice=cfg.tts_voice,
                    language=_language(cfg.language),
                    speed=cfg.tts_speed,
                    instructions=cfg.tts_instructions,
                )
            ),
        )
    if cfg.tts_provider == "cartesia":
        from pipecat.services.cartesia.tts import CartesiaTTSService

        return CartesiaTTSService(
            api_key=cfg.api_key("cartesia"),
            settings=CartesiaTTSService.Settings(
                **_drop_empty(model=model, voice=cfg.tts_voice, language=_language(cfg.language))
            ),
        )
    if cfg.tts_provider == "edge":
        voice = cfg.tts_voice if "-" in cfg.tts_voice else "vi-VN-HoaiMyNeural"
        return _build_edge_tts(voice=voice, speed=cfg.tts_speed)
    raise ValueError(f"TTS provider không hỗ trợ: {cfg.tts_provider}")


def _build_edge_tts(*, voice: str, speed: float):
    import asyncio
    from collections.abc import AsyncGenerator

    import av
    import edge_tts
    from pipecat.frames.frames import ErrorFrame, Frame, TTSAudioRawFrame
    from pipecat.services.tts_service import TTSService

    class EdgeTTSService(TTSService):
        """TTS miễn phí dùng Microsoft Edge Neural voices (không cần API key)."""

        def __init__(self, *, voice_name: str, rate_speed: float, sample_rate: int = 24000):
            super().__init__(sample_rate=sample_rate)
            self._voice = voice_name
            pct = round((rate_speed - 1.0) * 100)
            self._rate = f"{pct:+d}%"

        def can_generate_metrics(self) -> bool:
            return True

        async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
            await self.start_tts_usage_metrics(text)
            last_exc: Exception | None = None
            for attempt in range(3):
                first_chunk = True
                emitted = False
                try:
                    communicate = edge_tts.Communicate(text, voice=self._voice, rate=self._rate)
                    codec = av.CodecContext.create("mp3", "r")
                    resampler = av.AudioResampler(
                        format="s16", layout="mono", rate=self.sample_rate
                    )

                    async for chunk in communicate.stream():
                        if chunk.get("type") != "audio":
                            continue
                        for packet in codec.parse(chunk["data"]):
                            for frame in codec.decode(packet):
                                for resampled in resampler.resample(frame):
                                    pcm = bytes(resampled.planes[0])
                                    if not pcm:
                                        continue
                                    if first_chunk:
                                        await self.stop_ttfb_metrics()
                                        first_chunk = False
                                    emitted = True
                                    yield TTSAudioRawFrame(
                                        pcm, self.sample_rate, 1, context_id=context_id
                                    )

                    for frame in codec.decode(None):
                        for resampled in resampler.resample(frame):
                            pcm = bytes(resampled.planes[0])
                            if pcm:
                                emitted = True
                                yield TTSAudioRawFrame(
                                    pcm, self.sample_rate, 1, context_id=context_id
                                )
                    return
                except Exception as exc:
                    last_exc = exc
                    if emitted or attempt == 2:
                        break
                    await asyncio.sleep(0.5 * (attempt + 1))
            yield ErrorFrame(error=f"EdgeTTS error: {last_exc}")

    return EdgeTTSService(voice_name=voice, rate_speed=speed)


def build_vad(cfg: AgentConfig):
    from pipecat.audio.vad.silero import SileroVADAnalyzer
    from pipecat.audio.vad.vad_analyzer import VADParams

    return SileroVADAnalyzer(
        params=VADParams(confidence=cfg.vad_confidence, stop_secs=cfg.vad_stop_secs)
    )
