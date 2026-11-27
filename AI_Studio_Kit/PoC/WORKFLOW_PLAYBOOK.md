# Sổ tay Quy trình Sản xuất Video 9:16 (Agent-First Production Playbook)

Tài liệu này chốt quy trình vận hành chuẩn từ ý tưởng/bài báo khoa học đến video dọc `1080x1920` (TikTok / YouTube Shorts / Reels) trên repo tự khép kín `PoC/`, đã được kiểm chứng thực tế qua tập mẫu `ep001_deep_cross_attention` (*DeepCrossAttention*, `arXiv:2502.06785`).

---

## 1. Kiến trúc & Tech Stack đã chốt

| Lớp | Công nghệ lựa chọn | Vai trò |
| :--- | :--- | :--- |
| **Điều phối & Schema** | Python 3.11 + Pydantic v2 (`core/schemas/models.py`) | Khóa hợp đồng `spec.yaml`, `meta.yaml`, `assets_manifest.yaml`, `timeline.json`, `state.yaml` (`extra="forbid"`). |
| **Giọng nói (TTS)** | `blaze-voice-ai/vienue-v3-turbo-enhanced` (`d3` ONNX) + `OnnxDenoiser` + FFmpeg DSP | Sinh WAV 48 kHz 100% offline, trộn ECAPA 192-d, co giãn nhịp nghỉ `\n\n`, lọc rè neural + EQ Veritasium. |
| **Đồng bộ từng từ** | `faster-whisper` (`small`, CPU `INT8`) + `difflib.SequenceMatcher` | Trích timestamp từng từ, đối chiếu `spoken_text` ↔ `display_text` ra `@remotion/captions` JSON. |
| **Hoạt họa Toán học** | Manim Community (`v0.22.1`) + Pango/Cairo (`BeVietnamPro`) | Render clip 9:16 (`540x960` nháp / `1080x1920` cuối) cache theo SHA-256, không phụ thuộc `XeLaTeX`. |
| **Trình biên dịch Timeline** | `core/compiler/timeline_compiler.py` | Biên dịch tuần tự `audio` / `visual` / `beat`, tự động `atempo` (`<= 1.12x`), kiểm tra cổng `FINAL`. |
| **Hiển thị & Kết xuất** | Remotion 4 (`MasterVideo.tsx`, `KineticCaptions.tsx`) + FFmpeg 2-pass `loudnorm` | Ghép `<Series>`, BGM auto-ducking, SFX chính xác từng frame, phụ đề Safe-Zone 9:16, chuẩn hóa `-14 LUFS`. |

---

## 2. Sơ đồ Luồng Sản xuất Đầu-Cuối

```mermaid
flowchart TD
    A["1. Ý tưởng / Bài báo khoa học<br/>(VD: DeepCrossAttention arXiv:2502.06785)"] --> B["2. Soạn spec.yaml & meta.yaml<br/>(Phân tách spoken_text vs display_text)"]
    B --> C["3. Tạo Giọng nói & Word Alignment<br/>(VieneuTTSAdapter -> close -> WhisperAligner)"]
    C --> D["4. Chuẩn bị & Duyệt Tài nguyên<br/>(RealImageManager Contact Sheet + Manim cache_runner)"]
    D --> E["5. Biên dịch & Xem nháp DRAFT<br/>(render_pipeline --mode draft --variants --still-check)"]
    E --> F{"Kiểm tra Keyframe & Nhịp cắt<br/>(0.85x / 1.0x / 1.15x trên Remotion Studio)"}
    F -- "Chưa ưng ý" --> B
    F -- "Đã duyệt" --> G["6. Kết xuất FINAL 1080x1920<br/>(render_pipeline --mode final -> FFmpeg -14 LUFS)"]
```

---

## 3. Quy trình 6 Bước cho Mỗi Tập Video Mới

### Bước 1: Kiểm tra môi trường Windows & NTFS Junction
```powershell
.\.venv\Scripts\python.exe core\scripts\doctor.py
```
Xác nhận `node`, `ffmpeg`, `manim`, model `vienue-v3-turbo-enhanced`, snapshot `faster-whisper-small`, và liên kết `core\remotion\public\media -> E:\Videos\AI_Generated`.

### Bước 2: Khởi tạo Đặc tả Tập (`projects/<video_id>/`)
Tạo `meta.yaml` và `spec.yaml` dựa trên mẫu trong `templates/`. Nguyên tắc quan trọng:
- **`spoken_text` vs `display_text`:** Viết phiên âm dễ đọc cho AI trong `spoken_text` (ví dụ `"sáu mươi tầng"`, `"Deep Cross Attention"`), giữ ký hiệu chuẩn trong `display_text` (`"60 tầng"`, `"DeepCrossAttention"`).
- **Nhịp kể chuyện Veritasium:** Dùng `\n\n` trước câu chốt hoặc câu hỏi tu từ; đặt `pause_scale: 1.15–1.20` và `fx_preset: "veritasium_drama"` với giọng mặc định `Hải Đăng`.
- **Chiến lược Thời lượng (`timing_authority`):** Dùng `"audio"` cho cảnh giải thích, `"visual"` (`overflow_policy: "speed_up"`) cho cảnh ghép nhịp ảnh, và `"beat"` (khớp bội số BPM nhạc nền, ví dụ `2000ms` cho 120 BPM) cho cảnh cao trào cuối.

### Bước 3: Duyệt Ảnh theo Lô (`RealImageManager`) & Sinh Manim
```powershell
.\.venv\Scripts\python.exe -m core.providers.image.real_image_manager ingest --video <video_id> --scene S1 --files path\to\*.jpg
.\.venv\Scripts\python.exe -m core.providers.image.real_image_manager approve --video <video_id> --picks "S1:A,S1:B,S1:C,S1:D"
```
Cổng `FINAL` sẽ chặn render nếu bất kỳ ảnh nào còn trạng thái `pending_review`, thiếu `license_type` / `source_url`, hoặc chiều rộng `< 1080px`.

### Bước 4: Dựng Nháp 3 Tốc độ & Kiểm định Tĩnh (`DRAFT`)
```powershell
.\.venv\Scripts\python.exe -m core.scripts.render_pipeline <video_id> --mode draft --variants --still-check
```
Lệnh này tự động chạy tuần tự (tránh tràn RAM/VRAM): `Vieneu` -> giải phóng RAM -> `Whisper` -> `Manim (540x960)` -> `timeline_compiler` -> xuất 3 ảnh `stills/` kiểm tra dấu tiếng Việt + Safe-Zone và 3 bản nháp `draft_v1_fast.mp4` (`0.85x`), `draft_v2_normal.mp4` (`1.0x`), `draft_v3_slow.mp4` (`1.15x`).

Để tua kiểm tra trực quan từng frame hoặc bật/tắt `SafeZoneHud`:
```powershell
npm run studio
```

### Bước 5: Xuất bản Cuối (`FINAL 1080x1920`, `-14 LUFS`)
```powershell
.\.venv\Scripts\python.exe -m core.scripts.render_pipeline <video_id> --mode final
```
Pipeline render lại Manim ở `1080x1920`, chuyển `assets_manifest` sang `assets/originals/`, kết xuất Remotion `--scale=1`, chạy **FFmpeg `loudnorm` 2-pass** (`I=-14:TP=-1.5:LRA=11`, AAC 192 kbps @ 48 kHz) và lưu nguyên tử ra `$MEDIA_STORE_ROOT/renders/<video_id>/final_1080x1920.mp4`.

### Bước 6: Bảo trì Cache & Chỉ mục
```powershell
.\.venv\Scripts\python.exe -m core.scripts.sync_registry
.\.venv\Scripts\python.exe -m core.scripts.clean_cache --max-age-days 14 --max-size-mb 2048 --dry-run
```

---

## 4. Hướng mở rộng: Đóng gói Style Skill mới & Voice Lab

1. **Học Style Skill từ video tham khảo:**
   - Đặt video mẫu vào `$MEDIA_STORE_ROOT/refs/<style_id>/sample.mp4`.
   - Chạy `.\.venv\Scripts\python.exe -m core.scripts.extract_ref_cues --video ... --roi x,y,w,h --output ref_cues.json` để tách mốc cắt và tọa độ neo `AnchorBox`.
   - Thử nghiệm trong `skills/_drafts/<style_id>/` (`npm run studio:draft`), sau khi ổn định đóng gói bất biến vào `skills/<style_id>/v<N>/` và đăng ký vào `core/remotion/src/skillRegistry.ts`.
2. **Thử nghiệm giọng & Lồng tiếng giữ diễn xuất:**
   - Chạy `.\.venv\Scripts\python.exe -m core.scripts.voice_lab_showcase` để nghe đối chiếu 7 kỹ thuật trộn timbre, chuyển ngữ điệu, pure x-vector và EQ.
   - Khi muốn tự đọc lấy diễn xuất thật (nhịp ngắt, nhấn chữ, phát âm thuật ngữ), có thể cắm thêm adapter Voice Conversion (`Seed-VC` / `RVC v2`) vào `core/providers/tts/` xuất cùng chuẩn `audio.wav` + `alignment.json` mà không cần sửa compiler hay Remotion.
