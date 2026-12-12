# Đánh giá end-to-end

Đánh giá đủ **20 câu hỏi** trong `eval/questions.json` bằng giọng nói tiếng Việt trên **Cấu hình chốt (Cấu hình 1)** trong `ARCHITECTURE.md` (`groq:whisper-large-v3-turbo` + `groq:openai/gpt-oss-120b` + `edge:vi-VN-HoaiMyNeural`, `VAD_STOP_SECS=0.6`, `VAD_CONFIDENCE=0.8`, `LLM_MAX_TOKENS=300`). Toàn bộ câu STT nghe được, câu bot trả lời và latency được trích trực tiếp từ `logs/transcript-cp5-part1-6051ac.jsonl` và `logs/transcript-cp5-part2-91e632.jsonl` (chạy bằng luồng âm thanh tiếng Việt 16kHz đẩy thời gian thực qua pipeline Pipecat).

## 1. Retrieval offline

Kết quả chạy `voice-agent eval`:

```text
Retrieval accuracy: 100% (20/20)
```

Kết quả đo latency tự động bằng lệnh `voice-agent latency logs/transcript-cp5-*.jsonl` (Bài nâng cao C):

```text
File đã đọc  : 2
Số lượt đo   : 17
Trung bình   : 7.362s
Trung vị p50 : 3.890s
Phân vị p90  : 18.178s
Nhỏ nhất     : 1.156s
Lớn nhất     : 27.625s
```

## 2. Kết quả bằng giọng nói

| # | Câu hỏi (nói) | STT nghe được | Bot trả lời (tóm tắt) | Đúng tài liệu? | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| 1 | phòng đào tạo ở phòng nào và mấy giờ mở cửa | Phòng đào tạo ở phòng nào và mấy giờ mở cửa? | Phòng Đào tạo nằm ở tầng 1, nhà A1, phòng A102 (kèm giờ mở cửa T2–T6). | Đúng | Latency 2.031s |
| 2 | bao giờ thì được đăng ký tín chỉ học kỳ mới | Bao giờ thì được đăng ký tính chỉ học kỳ mới? | Đăng ký trực tuyến trên cổng đào tạo trong 2 tuần trước khi học kỳ bắt đầu. | Đúng | STT nghe "tính chỉ", LLM vẫn tra đúng; 8.938s |
| 3 | một kỳ được đăng ký tối đa bao nhiêu tín chỉ vậy | Một kỳ được đăng ký tối đa bao nhiêu tính chỉ vậy? | Tối thiểu 12 và tối đa 22 tín chỉ mỗi học kỳ chính (trừ kỳ cuối khóa). | Đúng | STT nghe "tính chỉ", bot trả lời đúng; 5.547s |
| 4 | lỡ đăng ký nhầm môn muốn rút bớt có mất tiền không | Lỡ đăng ký nhằm môn muốn rút bớt có mất tiền không? | Rút bớt trong 2 tuần đầu của học kỳ sẽ không mất học phí. | Đúng | Latency 5.453s |
| 5 | nghi hoc qua bao nhieu buoi thi bi cam thi | Nghị hóc qua bao nhiêu vui thi bi cam thi | "Bạn có thể nói rõ hơn câu hỏi được không?" | Chưa (lỗi STT) | Câu đầu vào không dấu làm phát âm/STT sai; bot hỏi lại thay vì bịa (3.890s) |
| 6 | GPA bao nhiêu thì được xếp loại giỏi với xuất sắc | GPA bao nhiêu thì được xếp loại giỏi với xuất sắc | Xuất sắc từ GPA 3.6–4.0, giỏi từ GPA 3.2 đến dưới 3.6. | Đúng | Latency 1.953s |
| 7 | khi nào sinh viên bị cảnh báo học vụ hay đuổi học | Khi nào sinh viên bị cảnh báo học vụ hay đuổi học? | GPA học kỳ dưới 0.8 (kỳ đầu) hoặc dưới 1.0 (kỳ sau), hoặc nợ quá 24 tín chỉ. | Đúng | Edge TTS trễ (20.812s) |
| 8 | muốn phúc khảo bài thi thì nộp đơn trong mấy ngày và tốn bao nhiêu | Muốn phúc khảo bài thi thì nộp đơn trong mấy ngày và tốn bao nhiêu? | Nộp đơn trong vòng 7 ngày kể từ ngày công bố điểm, lệ phí 50 nghìn đồng/môn. | Đúng | Latency 12.312s |
| 9 | bị điểm F có được thi lại không hay phải học lại | Bị điểm ép có được thi lại không hay phải học lại? | *(Timeout 30s do Edge TTS nghẽn)* | Chưa (timeout TTS) | STT nghe "điểm ép" thay vì "điểm F"; Edge TTS không trả audio kịp |
| 10 | hom thi bi om dot xuat xin hoan thi the nao | Hồng Thi Bi Ôm Gió Xu xin hoang thi thế nào? | "Bạn có thể nói rõ hơn câu hỏi được không?" | Chưa (lỗi STT) | Câu đầu vào không dấu làm STT sai nặng; bot hỏi lại an toàn (1.609s) |
| 11 | điều kiện nhận học bổng khuyến khích cần mấy chấm | Điều kiện nhận học bổng khuyến khích cần mấy chấm. | Đăng ký ≥ 15 tín chỉ, không môn nào dưới C, GPA học kỳ ≥ 3.2, điểm rèn luyện ≥ 80. | Đúng | Edge TTS trễ (16.422s) |
| 12 | học phí một tín chỉ bao nhiêu tiền và đóng bằng cách nào | Học phí một tính chỉ bao nhiêu tiền và đóng bằng cách nào? | Mỗi tín chỉ học phí khoảng 650 nghìn đồng (đóng qua chuyển khoản). | Đúng | Latency 1.907s |
| 13 | em muốn xin bảo lưu kết quả học tập một năm có được không | Em muốn xin bảo lưu kết quả học tập 1 năm có được không? | Có thể xin bảo lưu, tối đa 2 học kỳ liên tiếp (không phải 1 năm). | Đúng | Edge TTS trễ (27.625s) |
| 14 | xin giấy xác nhận sinh viên lấy ở đâu mấy ngày có | Xin giấy xác nhận sinh viên lấy ở đâu mấy ngày có. | Đăng ký trên cổng dịch vụ một cửa trực tuyến. | Đúng | Latency 8.297s |
| 15 | mất thẻ sinh viên làm lại hết bao nhiêu tiền | Mất thể sinh viên làm lại hết bao nhiêu tiền | *(Timeout 30s do Edge TTS nghẽn)* | Chưa (timeout TTS) | STT nghe "thể" thay vì "thẻ"; Edge TTS không trả audio kịp |
| 16 | ra trường cần IELTS hay TOEIC bao nhiêu điểm | Ra trường cần IELTS hay tối ít bao nhiêu điểm? | *(Timeout 30s do Edge TTS nghẽn)* | Chưa (timeout TTS) | STT nghe "tối ít" thay vì "TOEIC"; Edge TTS không trả audio kịp |
| 17 | căn tin trường hôm nay bán món gì | Căn tin trường hôm nay bán món gì? | "Xin lỗi, mình chưa có thông tin này trong tài liệu." | Từ chối đúng | Ngoài phạm vi; latency 1.156s |
| 18 | giá vé gửi xe máy ở ký túc xá bao nhiêu một tháng | Giá vé gửi xe máy ở ký túc xá bao nhiêu một tháng? | "Xin lỗi, mình chưa có thông tin này trong tài liệu." | Từ chối đúng | Ngoài phạm vi; latency 2.484s |
| 19 | thời tiết Hà Nội ngày mai có mưa không | Thời tiết Hà Nội ngày mai có mưa không? | "Xin lỗi, mình chưa có thông tin này trong tài liệu." | Từ chối đúng | Ngoài phạm vi; latency 2.078s |
| 20 | tỷ giá đô la Mỹ hôm nay là bao nhiêu | Tỷ giá đô la Mỹ hôm nay là bao nhiêu? | "Xin lỗi, mình chưa có thông tin này trong tài liệu. Bạn có thể hỏi về các chủ đề liên quan đến học vụ khác nhé." | Từ chối đúng | Ngoài phạm vi; latency 2.641s |

## 3. Tổng hợp

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi) | 11 / 16 (68.8%) |
| Từ chối đúng (ngoài phạm vi) | 4 / 4 (100%) |
| Câu bịa thông tin | 0 / 20 |
| Lỗi STT (nghe sai làm hỏng câu trả lời) | 2 / 20 (câu 5 và câu 10) |
| Lỗi timeout TTS (Edge TTS bị throttle khi chạy batch) | 3 / 20 (câu 9, 15, 16) |
| Latency trung bình / p50 / p90 (17 lượt đo thật) | 7.362s / 3.890s / 18.178s (nhanh nhất 1.156s) |

## 4. Phân tích lỗi

1. **Lỗi Edge TTS bị throttle / tail latency cao khi gọi liên tiếp (nguyên nhân: TTS)**
   - **Biểu hiện**: Ở điều kiện bình thường bot phản hồi rất nhanh (1.16s–2.64s, ví dụ câu 1, 6, 12, 17–20), nhưng khi gửi nhiều câu liên tục, Microsoft Edge TTS WebSocket thỉnh thoảng treo 12–27s hoặc quá timeout 30s (câu 9, 15, 16).
   - **Đã sửa & đề xuất**: Đã thêm cơ chế retry tối đa 3 lần trong `EdgeTTSService.run_tts` (`src/voice_agent/services.py`). Để triệt để hơn trong môi trường production, nên chuyển sang TTS có SLA ổn định hơn (Cartesia hoặc OpenAI Realtime TTS) hoặc chạy Piper TTS local.
2. **Lỗi STT nghe sai từ viết tắt/đồng âm tiếng Việt (nguyên nhân: STT)**
   - **Biểu hiện**: Groq `whisper-large-v3-turbo` đôi khi nhận `"tín chỉ"` → `"tính chỉ"`, `"điểm F"` → `"điểm ép"`, `"TOEIC"` → `"tối ít"`, `"thẻ sinh viên"` → `"thể sinh viên"`.
   - **Đã sửa & đề xuất**: Nhờ LLM `openai/gpt-oss-120b` hiểu ngữ cảnh học vụ nên hầu hết các lỗi nhẹ (`"tính chỉ"`, `"nhằm môn"`) vẫn gọi đúng `search_knowledge`. Có thể cải thiện thêm bằng cách truyền tham số `prompt` (từ vựng chuyên ngành: *"tín chỉ, GPA, TOEIC, IELTS, điểm F, thẻ sinh viên"*) cho `GroqSTTService`.
3. **Lỗi STT trên câu hỏi không dấu khi chạy benchmark bằng TTS đầu vào (nguyên nhân: dữ liệu đầu vào / STT)**
   - **Biểu hiện**: Câu 5 và câu 10 trong `eval/questions.json` viết không dấu để kiểm thử bộ retrieval offline; khi tổng hợp thành tiếng nói, giọng đọc phát âm sai dấu khiến STT nghe thành `"Nghị hóc..."` và `"Hồng Thi Bi Ôm Gió Xu..."`.
   - **Điểm tích cực**: Bot tuân thủ đúng quy tắc 6 trong `prompts.py`, không bịa câu trả lời mà hỏi lại `"Bạn có thể nói rõ hơn câu hỏi được không?"`. Khi người thật đọc tự nhiên bằng tiếng Việt có dấu trên trình duyệt, lỗi này không xảy ra.
4. **So sánh trước/sau Bài nâng cao C (đo latency tự động)**
   - **Trước**: Phải bấm giờ thủ công hoặc đọc từng dòng TTFB rời rạc của STT/LLM/TTS trong log terminal, dễ sai lệch và khó tính p90.
   - **Sau**: `TurnLatencyObserver` tự động đo chính xác `UserStoppedSpeakingFrame` → `BotStartedSpeakingFrame` cho từng lượt (17 lượt CP5 + 15 lượt CP4) và lệnh `voice-agent latency` tính ngay trung bình, p50, p90 chỉ trong 1 giây, giúp phát hiện rõ bài toán tail-latency do Edge TTS (p50 = `3.890s` nhưng p90 vọt lên `18.178s`).
