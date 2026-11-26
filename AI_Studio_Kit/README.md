# AI Studio Kit

Hệ thống sản xuất video giải thích AI/kỹ thuật định dạng dọc 9:16 (`1080x1920`) vận hành theo mô hình **Agent-First** (Antigravity + Python Core + Remotion Thin View Layer + Manim CE).

## Tài liệu chính

*   **Ý tưởng & bài toán cốt lõi:** [concepts_brief.md](./concepts_brief.md)
*   **Tài liệu thiết kế kiến trúc & kế hoạch 4 pha:** [agent_first_9x16_video_pipeline.md](./docs/designs/agent_first_9x16_video_pipeline.md)
*   **Báo cáo kiểm định đa góc nhìn (EGM Review):** [consolidated_review_report.md](./consolidated_review_report.md)

## Lưu trữ Model TTS Ngoại Tuyến

Mặc định Phase 0 dùng **`blaze-voice-ai/vienue-v3-turbo-enhanced`** (ONNX 48 kHz) kết hợp **`faster-whisper`** cho forced alignment. Trọng số model không được đưa vào Git mà xuất cục bộ tại `$MEDIA_STORE_ROOT/models/` (mặc định `E:/Videos/AI_Generated/models/`):

*   `$MEDIA_STORE_ROOT/models/vienue-v3-turbo-enhanced/`
*   `$MEDIA_STORE_ROOT/models/MOSS-Audio-Tokenizer-Nano-ONNX/`

Chạy với `HF_HUB_OFFLINE=1` và trỏ `backbone_repo` / `onnx_dir` về thư mục cục bộ trên để vận hành ngoại tuyến mà không cần tải lại từ Hugging Face hay cấu hình `HF_TOKEN`.
