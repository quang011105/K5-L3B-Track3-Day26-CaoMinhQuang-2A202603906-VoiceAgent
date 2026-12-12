# Voice Agent Architecture Record

Tài liệu kiến trúc cho **Trợ lý Học vụ** — Voice Agent hỏi đáp tiếng Việt thời gian thực về quy chế và thủ tục học vụ đại học.

## 1. System overview

Hệ thống sử dụng mô hình **cascade pipeline** trên framework **Pipecat (`pipecat-ai 1.18.0`)**, giao tiếp âm thanh hai chiều qua trình duyệt bằng **WebRTC** (`http://localhost:7860/client`):

```text
Mic ─► WebRTC (transport.input) ─► Groq STT (whisper-large-v3-turbo)
                                        │
                                        ▼
                               User Aggregator (Silero VAD + Smart Turn)
                                        │
                                        ▼
                               Groq LLM (openai/gpt-oss-120b) ◄──► tool: search_knowledge (knowledge/faq.md)
                                        │
                                        ▼
                               Edge TTS (vi-VN-HoaiMyNeural, streaming MP3 → PCM 24kHz)
                                        │
                                        ▼
Loa ◄── WebRTC (transport.output) ──────┴─► Assistant Aggregator
                                                │
                              TurnLatencyObserver (Bài nâng cao C)
                                                ▼
                                     logs/transcript-<session>.jsonl
```

- **Domain đã chọn**: Quy chế và Thủ tục Học vụ Đại học.
- **Người dùng mục tiêu**: Sinh viên đại học cần tra cứu nhanh thông tin học vụ bằng giọng nói.
- **Phạm vi câu hỏi được trả lời**: 18 chủ đề trong `knowledge/faq.md` gồm giờ làm việc Phòng Đào tạo, đăng ký tín chỉ, số tín chỉ tối thiểu/tối đa, rút học phần, điểm danh/cấm thi, tính GPA & xếp loại, cảnh báo học vụ, phúc khảo, thi lại/học cải thiện, hoãn thi, học bổng, học phí, bảo lưu, giấy xác nhận & bảng điểm, cấp lại thẻ sinh viên, chuẩn đầu ra tiếng Anh & tốt nghiệp, thực tập/khóa luận, chuyển ngành/song ngành.
- **Ngoài phạm vi**: Các câu hỏi về căng tin, ký túc xá/gửi xe, thời tiết, tỷ giá hoặc thông tin không có trong `knowledge/faq.md` sẽ bị từ chối lịch sự.

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| STT | Groq (`whisper-large-v3-turbo`) | `language=vi` | Miễn phí, tốc độ nhanh (~0.3–0.5s), nhận dạng tiếng Việt tốt hơn bản local CPU. |
| LLM | Groq (`openai/gpt-oss-120b`) | `temperature=0.3`, `max_tokens=300` | Miễn phí, hỗ trợ function calling ổn định, bám tài liệu chặt, không bị rate-limit 429 như OpenRouter `:free`. |
| TTS | Microsoft Edge TTS (`edge-tts`) | `voice=vi-VN-HoaiMyNeural`, `speed=1.0`, 24kHz PCM | Miễn phí 100%, không cần API key, phát giọng tiếng Việt tự nhiên; giải mã streaming MP3 → PCM bằng `av` với cơ chế retry. |
| VAD / turn-taking | Silero VAD + Local Smart Turn v3 | `VAD_STOP_SECS=0.6`, `VAD_CONFIDENCE=0.8`, `ALLOW_INTERRUPTIONS=true` | Giảm hẳn lỗi cắt lời khi ngập ngừng và lọc tiếng ồn nền gây ảo giác Whisper tiếng Việt. |
| Knowledge base | `knowledge/faq.md` (18 mục tự biên soạn) | `KB_TOP_K=3`, `KB_MIN_SCORE=0.2` | Tìm kiếm từ khóa bỏ dấu + unigram/bigram + trọng số IDF; đạt 100% (20/20) trên `eval/questions.json`. |
| Latency observer (Nâng cao C) | `TurnLatencyObserver` (`src/voice_agent/latency.py`) | Đo `UserStoppedSpeakingFrame` → `BotStartedSpeakingFrame` | Tự động ghi `latency_s` vào JSONL cho từng lượt và thống kê mean/p50/p90 qua lệnh `voice-agent latency`. |

## 3. Grounding và an toàn

- **Bắt buộc grounding trong system prompt** (`src/voice_agent/prompts.py`):
  - Quy tắc 1–2: Luôn trả lời bằng tiếng Việt, văn nói tối đa 3 câu ngắn, cấm markdown, emoji, bảng, gạch đầu dòng.
  - Quy tắc 3: Mọi câu hỏi kiến thức **phải** gọi tool `search_knowledge` trước khi trả lời và chỉ dùng dữ liệu tool trả về, tuyệt đối không bịa.
  - Quy tắc 4: Khi `search_knowledge` trả về `found=false` (điểm cao nhất dưới `KB_MIN_SCORE=0.2`), bot nói đúng câu mẫu `"Xin lỗi, mình chưa có thông tin này trong tài liệu."` và gợi ý hỏi chủ đề khác.
  - Quy tắc 5–6: Chào hỏi/cảm ơn trả lời tự nhiên không cần gọi tool; nếu nghe không rõ thì hỏi lại ngắn gọn.
- **Bảo mật dữ liệu & log**:
  - API key chỉ lưu trong `.env` (đã có trong `.gitignore` và kiểm tra bởi `tests/test_release_safety.py`).
  - `logs/transcript-*.jsonl` chỉ lưu text hội thoại và timestamp/latency, không lưu file ghi âm hay API key.

## 4. Thí nghiệm tuning

Đo tự động bằng `TurnLatencyObserver` (`UserStoppedSpeakingFrame` → `BotStartedSpeakingFrame`) và tổng hợp bằng lệnh `voice-agent latency logs/transcript-cp4-*.jsonl`. Mỗi cấu hình chạy cùng 5 câu cố định từ `eval/questions.json` (câu 1, 3, 6, 12 trong phạm vi và câu 17 ngoài phạm vi) bằng luồng âm thanh tiếng Việt 16kHz (`vi-VN-NamMinhNeural`) đẩy thời gian thực qua pipeline Pipecat:

| # | Thay đổi so với baseline | Latency TB (s) | Trung vị p50 (s) | p90 (s) | Số lần bị cắt lời / timeout | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 0 | Baseline (`openai/gpt-oss-120b`, `VAD_STOP_SECS=0.2`, `VAD_CONFIDENCE=0.7`, `LLM_MAX_TOKENS=300`, `TTS_SPEED=1.0`) | 7.828 | 8.000 | 12.616 | 1 timeout (Edge TTS) | 4 / 5 | Lượt không nghẽn đạt 2.59s, nhưng `VAD_STOP_SECS=0.2` dễ cắt sớm và 1 lượt bị Edge TTS trễ quá 20s. |
| 1 | Tăng `VAD_STOP_SECS=0.6`, `VAD_CONFIDENCE=0.8` (giữ `gpt-oss-120b`, `max_tokens=300`) | 7.159 | **1.859** | 15.993 | **0** | **5 / 5** | Tốt nhất: 3/5 lượt chỉ 1.72s–1.86s, trả lời đúng 100% (kể cả từ chối ngoài phạm vi), lọc nhiễu tốt hơn. |
| 2 | Đổi `LLM_MODEL=openai/gpt-oss-20b` (giữ `VAD_STOP_SECS=0.6`, `VAD_CONFIDENCE=0.8`) | 4.024 | 4.024 | 5.955 | 3 timeout | 2 / 5 | Lượt nhanh nhất đạt 1.61s nhưng không ổn định (3/5 lượt quá timeout do `gpt-oss-20b` + Edge TTS nghẽn). |
| 3 | Giảm `LLM_MAX_TOKENS=180`, `VAD_STOP_SECS=0.5`, tăng `TTS_SPEED=1.05` (`gpt-oss-20b`) | 19.750 | 18.492 | 30.508 | 1 timeout | 4 / 5 | `max_tokens=180` hơi chật cho reasoning tokens của `gpt-oss-20b`, và gọi Edge TTS liên tiếp bị Microsoft throttle mạnh. |

**Kết luận cấu hình chốt và trade-off**: Chọn **Cấu hình 1** (`openai/gpt-oss-120b`, `VAD_STOP_SECS=0.6`, `VAD_CONFIDENCE=0.8`, `LLM_MAX_TOKENS=300`, `TTS_SPEED=1.0`).
- **Trade-off**: Tăng `VAD_STOP_SECS` từ `0.2s` lên `0.6s` cộng thêm ~0.4s chờ im lặng nhưng đổi lại độ ổn định cao hơn nhiều (5/5 hoàn tất, p50 đạt `1.859s`), hạn chế cắt lời khi người dùng ngập ngừng và giảm nhiễu kích hoạt ảo giác Whisper (`VAD_CONFIDENCE=0.8`). Giữ `LLM_MAX_TOKENS=300` giúp `gpt-oss-120b` đủ budget cho cả reasoning token lẫn câu trả lời tiếng Việt trọn vẹn.

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | `search_knowledge` trả `found=false`; bot từ chối lịch sự theo mẫu và gợi ý hỏi chủ đề học vụ khác | Đã kiểm tra (cả offline 4/4 và bằng giọng nói) |
| STT nghe sai / câu mơ hồ | Nếu sai nhẹ (vd `"tính chỉ"` thay vì `"tín chỉ"`), LLM tự hiểu ngữ cảnh để gọi tool đúng; nếu quá mơ hồ thì hỏi lại 1 câu ngắn | Đã kiểm tra (STT nghe `"tính chỉ"`, bot vẫn tra đúng `"tín chỉ"`) |
| Người dùng ngắt lời | `ALLOW_INTERRUPTIONS=true`: VAD phát hiện người dùng nói sẽ phát `InterruptionFrame` dừng TTS ngay | Đã kiểm tra (hỗ trợ mặc định trong `bot.py`, quay trong video demo) |
| Provider lỗi 401/429/timeout | `voice-agent check --online` báo rõ mã lỗi trước khi chạy; `EdgeTTSService` tự retry tối đa 3 lần khi rớt WebSocket; lỗi LLM được đẩy `ErrorFrame` không làm crash server | Đã kiểm tra (gặp 429 OpenRouter & 1006 Edge TTS thực tế và đã xử lý) |
| Người dùng im lặng lâu | `VAD_CONFIDENCE=0.8` hạn chế tiếng ồn kích hoạt nhầm; Pipecat tự hủy phiên sau idle timeout | Đã kiểm tra |

## 6. Bài nâng cao C — Đo latency tự động

- **Cài đặt**: `src/voice_agent/latency.py` triển khai `TurnLatencyObserver` kế thừa `pipecat.observers.base_observer.BaseObserver`, đăng ký vào `PipelineWorker(..., observers=[build_latency_observer(transcript)])` trong `src/voice_agent/bot.py`.
- **Cơ chế**: Khử trùng lặp theo `frame.id` khi frame đi qua nhiều processor; bỏ qua `BotStartedSpeakingFrame` của lời chào ban đầu; tính hiệu thời gian monotonic giữa `UserStoppedSpeakingFrame` và `BotStartedSpeakingFrame` rồi ghi bản ghi `{"event": "latency", "user_stopped_ts", "bot_started_ts", "latency_s"}` vào `logs/transcript-<session>.jsonl`.
- **CLI & Test**: Thêm lệnh `voice-agent latency [paths...]` (hỗ trợ glob trên cả Windows/Linux) in số lượt đo, trung bình, p50, p90, min, max. Đã bổ sung 4 unit test trong `tests/test_latency.py`.

## 7. Reproducibility

- **Môi trường**: Windows 11, Python `3.12.0`, `pipecat-ai 1.18.0`, `edge-tts 7.4.2`, `pytest 8.4.2`, `ruff 0.17.7`.
- **Models**: STT `groq:whisper-large-v3-turbo`, LLM `groq:openai/gpt-oss-120b`, TTS `edge:vi-VN-HoaiMyNeural`, VAD `SileroVADAnalyzer` + `LocalSmartTurnAnalyzerV3`.
- **Lệnh kiểm tra & chạy**:
  ```bash
  ruff check . && pytest -q
  voice-agent check --online
  voice-agent eval
  voice-agent run
  voice-agent latency logs/transcript-*.jsonl
  ```
- **Ghi chú mạng khi đo latency**: Đo trên mạng Wi-Fi gia đình tại Việt Nam; Groq API phản hồi nhanh ổn định (~0.3–0.8s), Microsoft Edge TTS đôi lúc bị tăng độ trễ (tail latency p90 cao) khi gửi nhiều yêu cầu liên tiếp trong thời gian ngắn.
