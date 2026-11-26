# Agent-First 9:16 Video Production Pipeline & Style Skill Library

*   **Author:** pencoding1
*   **Status:** Proposed
*   **Date:** 2026-11-26

## Overview

Hệ thống sản xuất video giải thích AI và nội dung kỹ thuật định dạng dọc 9:16 (`1080x1920`, phục vụ TikTok, YouTube Shorts, Facebook Reels, Instagram Reels) dành cho một nhà sáng tạo độc lập tại Việt Nam. Nội dung kết hợp nhịp kể chuyện nhanh kiểu Veritasium với cách giải thích bản chất, trực giác toán học kiểu 3Blue1Brown.

Người dùng điều phối quy trình qua chat với **Antigravity** (môi trường điều phối AI coding agent cục bộ) trên kho mã nguồn, và xem trước trực quan trong **Remotion Studio**. Hệ thống không xây giao diện web riêng ở phiên bản đầu (MVP), và phân tách phần sáng tạo của con người khỏi khâu dựng kỹ thuật qua 4 lớp:

1.  **Lớp Tool Provider trừu tượng (Phase 0 Atomic Modules):** Chuẩn hóa hợp đồng dữ liệu trên đĩa cho các công cụ sinh tài nguyên (giọng nói tiếng Việt kèm timestamp từng từ, ảnh thật/proxy, kho nhạc no-copyright và SFX) để kiểm chứng độc lập trước khi ghép pipeline hoặc chuyển sang Cloud API.
2.  **Kho Style Skill khóa phiên bản:** Lưu trữ kỹ thuật dựng dưới dạng hướng dẫn (`SKILL.md`), mã nguồn tham số hóa, video tham khảo gốc ngoài Git (`refs/*.mp4`) và bản xem trước trên Remotion Studio.
3.  **Đặc tả dự án có kiểm tra schema:** Người dùng nhập mô tả gọn để hệ thống ánh xạ vào 2 tệp đầu vào chính (`spec.yaml`, `meta.yaml`) kèm 3 tệp trạng thái/biên dịch tự sinh (`state.yaml`, `assets_manifest.yaml`, `timeline.json`). Agent bắt buộc hỏi lại khi thiếu trường bắt buộc thay vì tự suy diễn.
4.  **Pipeline lõi Python + Lớp hiển thị Remotion:** Python đảm nhiệm toàn bộ schema, adapter, trình biên dịch `timeline.json`, phân tích video mẫu và sinh clip toán học bằng Manim CE; Remotion chỉ đóng vai trò lớp hiển thị và kết xuất đọc `timeline.json` ở chế độ nháp (`DRAFT`) trước khi xuất bản cuối (`FINAL`).

## The Problem

Một nhà sáng tạo độc lập có thể lên ý tưởng, viết kịch bản, phác thảo storyboard trên giấy và mô tả kỹ thuật dựng mong muốn (ví dụ: *match-cut* giữ tâm một vật thể cố định qua nhiều bối cảnh), nhưng bị tắc ở khâu chuyển kịch bản thành video hoàn chỉnh vì 4 nguyên nhân:

1.  **Chi phí thao tác thủ công và giới hạn phần cứng:** Tự căn chỉnh từng hiệu ứng, chữ động, phụ đề tiếng Việt và nhịp cắt trên CapCut hoặc After Effects tốn nhiều thời gian và dễ quá tải khi lặp lại trên nhiều tập.
2.  **Khoảng cách từ mô tả tự do đến mã dựng chạy được:** Storyboard phác thảo nhanh thường thiếu chi tiết về bố cục, nhịp cắt và vùng an toàn 9:16. Nếu giao thẳng cho AI dựng tự do mà không có schema và thư viện kỹ thuật chuẩn hóa, AI sẽ tự suy diễn tham số thiếu, sai lệch yêu cầu trình bày và buộc người dùng phản hồi sửa kỹ thuật lặp lại nhiều lần.
3.  **Lệch nhịp khi chỉnh sửa nội dung:** Video giải thích kỹ thuật cần linh hoạt giữa cảnh chạy theo giọng đọc (`audio`-first), cảnh chạy theo hình vẽ/nhịp cắt (`visual`-first) và cảnh khớp nhịp nhạc (`beat`-first). Khi thiếu lớp đồng bộ trung gian, chỉ cần sửa một câu thoại tiếng Việt sẽ làm trôi toàn bộ mốc cắt và hiệu ứng ở các cảnh sau.
4.  **Chi phí thử nghiệm và ràng buộc bản quyền/tài nguyên:** Gọi thẳng Cloud API khi luồng dựng chưa ổn định gây lãng phí chi phí; ngược lại, chạy đồng thời nhiều model AI nặng GPU trên phần cứng cục bộ (RTX 3050 4 GB VRAM / Dual GTX 1080Ti Pascal) dễ tràn bộ nhớ. Đồng thời, ưu tiên ảnh thật và nhạc no-copyright đòi hỏi bước duyệt nguồn và giấy phép rõ ràng trước khi xuất bản.

## Goals

*   **Phase 0 — Kiểm chứng độc lập từng module công cụ:** Khóa cứng hợp đồng tệp đầu ra (`audio.wav` + `alignment.json`, `assets_manifest.yaml`, chỉ mục âm thanh) và kiểm chứng rời từng module trước khi ghép thành pipeline video hoàn chỉnh.
*   **Làm chủ định dạng dọc 9:16 (`1080x1920`) cho tiếng Việt:** Mọi cảnh dựng tuân thủ vùng an toàn 9:16 (tránh vùng nút tương tác và mô tả của TikTok/Shorts/Reels), hiển thị đầy đủ dấu chồng tiếng Việt bằng bộ font đóng gói cục bộ, và đồng bộ phụ đề/nhịp cắt mức từng từ.
*   **Tối ưu thời gian cho ý tưởng, giảm số lượt phản hồi kỹ thuật:** Agent tự kiểm định keyframe tĩnh trước khi trình duyệt và hỗ trợ xuất 3 biến thể tốc độ/nhịp cắt trong một lượt preview `DRAFT`, giới hạn tối đa 10 vòng lặp khi học một Style Skill mới.
*   **Kho Style Skill bất biến và dễ tra cứu:** Lưu trữ kỹ thuật dựng kèm nhật ký vòng lặp (`iterations.jsonl`), trích xuất mốc cắt/vùng neo từ video tham khảo (`extract_ref_cues.py`), khóa cứng phiên bản theo từng video và tra cứu qua chỉ mục phẳng (`registry/*.yaml`).
*   **Chuẩn hóa đầu vào có kiểm tra schema:** Người dùng cung cấp mô tả cơ bản; hệ thống ánh xạ vào `spec.yaml` và `meta.yaml`, bắt buộc hỏi lại người dùng khi thiếu dữ liệu bắt buộc thay vì tự điền đoán.
*   **Linh hoạt thứ tự Audio/Visual/Beat theo từng scene:** Mỗi cảnh tự khai báo quyền quyết định thời lượng (`audio`, `visual` hoặc `beat`) và biên dịch thành khung hình xác định trước khi kết xuất.
*   **Quản lý tài nguyên tách khỏi Git và duyệt bản quyền theo lô:** Lưu tệp nhị phân tại thư mục dùng chung ngoài Git (`$MEDIA_STORE_ROOT`), ưu tiên ảnh thật (kèm bản proxy thu nhỏ để xem nháp mượt) và nhạc no-copyright có ghi nguồn/giấy phép trước khi rơi về phương án AI.
*   **Tiêu chí nghiệm thu MVP:** Hoàn tất Phase 0 cho các module lõi và xuất thành công ít nhất **1 video dọc 9:16 dài 30–60 giây** ở `1080x1920`, sử dụng đồng thời chế độ `audio`-first và `visual`-first, ít nhất 1 `match-cut` trên ảnh thật đã duyệt và 1 đoạn hình vẽ toán học từ Manim CE.

## Non-Goals

*   **Không xây giao diện web app / CMS riêng cho MVP:** Toàn bộ tương tác diễn ra qua chat với Antigravity và xem trước trong Remotion Studio.
*   **Chưa xuất định dạng ngang 16:9 trong MVP:** Chỉ tập trung làm chủ 9:16; sử dụng tọa độ tương đối/tham số hóa để không cản trở việc mở rộng 16:9 sau này.
*   **Không chạy đồng thời nhiều tác vụ AI nặng GPU trên phần cứng local hiện tại:** Luân phiên tải giữa GPU VRAM và CPU RAM để tránh tràn bộ nhớ trên RTX 3050 / Dual 1080Ti.
*   **Không xây hệ thống tự động cấp phát/điều phối đa đám mây (GCP/Vast.ai/Colab) trong MVP:** Chỉ giữ cấu trúc adapter tách biệt để cắm thêm sau khi pipeline chạy ổn định.
*   **Không tự động hóa pipeline AI tạo nhạc nền trong MVP:** Sử dụng kho nhạc no-copyright và SFX cục bộ được tuyển chọn sẵn có ghi nhận bản quyền.

## Open Questions

Không còn câu hỏi mở chưa giải quyết. 3 câu hỏi trước đó đã được chốt:
*   **OQ1 (Đã chốt):** Dùng `blaze-voice-ai/vienue-v3-turbo-enhanced` (nạp bản snapshot ONNX ngoại tuyến từ `$MEDIA_STORE_ROOT/models/vienue-v3-turbo-enhanced`, chạy `HF_HUB_OFFLINE=1`) kết hợp `faster-whisper` (word-level forced alignment trên CPU) làm bộ TTS mặc định cho Phase 0; loại bỏ hoàn toàn `edge-tts` khỏi thiết kế.
*   **OQ2 (Đã chốt):** Lưu trữ tệp nhị phân tại thư mục dùng chung độc lập ngoài Git cấu hình qua biến môi trường `$MEDIA_STORE_ROOT` (giá trị mặc định trong `.env.example`: `E:/Videos/AI_Generated`).
*   **OQ3 (Đã chốt):** Khóa cứng phiên bản Style Skill theo từng video (`skills/<style_id>/v<N>/`); chỉ nâng cấp sang phiên bản mới khi người dùng yêu cầu tường minh.

## Critical User Journeys (CUJs)

### CUJ 1: Học và đóng gói một Style Skill mới từ video tham khảo (`match-cut` giữ tâm vật thể)

*   **Given**: Người dùng có 1–3 đoạn video tham khảo (`.mp4`) minh họa kỹ thuật `match-cut` (vật thể/logo giữ nguyên vị trí khung hình qua nhiều cảnh cắt nhanh) và dự án đã cấu hình sẵn Remotion Studio.
*   **When**: Người dùng đặt tệp tham khảo vào `$MEDIA_STORE_ROOT/refs/<style_id>/` và mô tả kỹ thuật qua chat. Hệ thống chạy `extract_ref_cues.py` tách mốc chuyển cảnh và khung bao vùng neo, dựng bản nháp trong `skills/_drafts/<style_id>/` kèm nhật ký `iterations.jsonl`, tự kiểm tra keyframe tĩnh và xuất bản xem trước `DRAFT` trên Remotion Studio để người dùng phản hồi (tối đa 10 vòng).
*   **Then**: Khi người dùng duyệt, hệ thống đóng gói kỹ thuật thành phiên bản bất biến `skills/<style_id>/v1/` gồm `SKILL.md`, `meta.yaml`, `schema.ts`, mã nguồn tham số hóa, đăng ký vào `skillRegistry.ts` (Style Gallery) và cập nhật `registry/skills_index.yaml`.

### CUJ 2: Chuyển mô tả thô thành đặc tả chuẩn hóa (Hỏi lại khi thiếu dữ liệu)

*   **Given**: Người dùng có ý tưởng, bản nháp kịch bản và phác thảo storyboard ngắn bằng ngôn ngữ tự nhiên.
*   **When**: Người dùng gửi mô tả thô qua chat để tạo tập video mới; Agent đối chiếu với Pydantic schema của `spec.yaml` và `meta.yaml`.
*   **Then**: Hệ thống sinh `spec.yaml` và `meta.yaml` cho dự án, đồng thời cập nhật `registry/content_index.yaml`. Nếu thiếu trường bắt buộc (ví dụ: cảnh nào dùng Manim, cảnh nào theo `audio`/`visual`/`beat`, thiếu từ neo `anchor_words`), Agent dừng lại và hỏi cụ thể từng điểm thiếu thay vì tự suy diễn.

### CUJ 3: Kiểm chứng module công cụ độc lập ở Phase 0

*   **Given**: Các adapter Phase 0 (`vieneu_tts_adapter.py`, `whisper_aligner.py`, `real_image_manager.py`, `music_sfx_catalog.py`) đã có hợp đồng tệp đầu ra chuẩn hóa.
*   **When**: Người dùng chạy kiểm thử độc lập từng module bằng CLI hoặc bộ test `pytest` (sử dụng fixture ngoại tuyến cho test tự động và chạy tuần tự trên CPU/GPU).
*   **Then**: Từng module tạo đúng tệp hợp đồng (`audio.wav` + `alignment.json`, `assets_manifest.yaml` + proxy, bản nhạc/SFX gắn tag) mà không cần chạy toàn bộ Remotion hay Manim; việc thay đổi sang adapter TTS khác (`ZipVoice-Vietnamese-2500h` hoặc Cloud API) chỉ cần tạo cùng định dạng `audio.wav` + `alignment.json`.

### CUJ 4: Dựng nháp `DRAFT`, duyệt ảnh theo lô và kết xuất `FINAL`

*   **Given**: `spec.yaml` của tập video đã khóa (gồm cảnh `audio`-first, cảnh `visual`-first, cảnh `match-cut` dùng ảnh thật và ít nhất 1 cảnh hình vẽ toán học bằng Manim CE).
*   **When**: Trình biên dịch tạo `timeline.json`, Manim CE sinh clip nháp (`540x960`), `real_image_manager.py` tạo ảnh proxy (`540px`) và ảnh `contact sheet` đánh số để người dùng duyệt tất cả ứng viên ảnh trong 1 tin nhắn (ví dụ: `S1:B, S2:A`). Sau khi người dùng xác nhận bản dựng `DRAFT` (tùy chọn xem 3 biến thể nhịp nhanh/vừa/chậm) trên Remotion Studio, người dùng ra lệnh kết xuất `FINAL`.
*   **Then**: Hệ thống chạy cổng kiểm tra trạng thái `approved` và giấy phép cho toàn bộ ảnh/nhạc, chuyển sang ảnh gốc độ phân giải đầy đủ, render lại cảnh Manim ở `1080x1920`, kiểm tra keyframe tĩnh dấu tiếng Việt và vùng an toàn 9:16, kết xuất `final_1080x1920.mp4` qua Remotion rồi chuẩn hóa âm lượng `-14 LUFS` bằng FFmpeg.

## Technical Plan (Architecture)

### 1. Kiến trúc tổng thể & Luồng dữ liệu

Hệ thống hợp nhất toàn bộ logic xử lý nghiệp vụ về **Python** để loại bỏ phân mảnh ngôn ngữ, chỉ giữ **Remotion (TypeScript/React)** làm lớp hiển thị và kết xuất đọc `timeline.json`.

```mermaid
flowchart TD
    U["Người dùng (Chat + Mô tả thô + Remotion Studio)"] --> A["Agent (Antigravity)<br/>Schema Mapper • Style Distiller • Still Self-Check"]

    subgraph GIT["Kho Git (Code, Schemas, Templates, Pinned Skills)"]
        SPEC["projects/video_id/spec.yaml + meta.yaml + state.yaml + assets_manifest.yaml"]
        REG["registry/content_index.yaml + skills_index.yaml"]
        SKILLS["skills/style_id/vN/ (Immutable Pinned Versions)"]
        TL["projects/video_id/timeline.json"]
    end

    subgraph PY["Lớp Lõi Python (Schemas, Adapters, Compiler, Manim)"]
        TTS["vieneu_tts_adapter.py + whisper_aligner.py / mock<br/>(48kHz WAV + faster-whisper Caption JSON)"]
        IMG["real_image_manager.py<br/>(Contact Sheet + 540px Proxy + Manifest)"]
        CUE["extract_ref_cues.py<br/>(FFmpeg Shot + OpenCV Anchor ROI)"]
        COMP["timeline_compiler.py<br/>(Audio/Visual/Beat -> Frame Cue Graph)"]
        MANIM["Manim CE cache_runner.py<br/>(DRAFT 540x960 / FINAL 1080x1920)"]
    end

    subgraph REM["Lớp Hiển thị Remotion (Thin View Layer)"]
        STAT["skillRegistry.ts (Static Map)<br/>SafeZoneHud • Bundled Fonts"]
        COMP_REM["MasterVideo.tsx (<Series> + <Audio> Ducked + <OffthreadVideo>)"]
        POST["FFmpeg Post-Render loudnorm (-14 LUFS)"]
    end

    subgraph MEDIA["External Media Store ($MEDIA_STORE_ROOT via NTFS Junction)"]
        REFS["refs/style_id/*.mp4"]
        ASSETS["assets/originals/ + assets/proxies/"]
        AUDIO["audio/music_nocopyright/ + audio/sfx/"]
        CACHE["cache/tts/ + cache/manim/"]
        OUT["renders/video_id/draft_*.mp4 & final_1080x1920.mp4"]
    end

    U --> REFS
    REFS --> CUE
    CUE --> SKILLS
    A --> SPEC
    A --> REG
    SPEC --> TTS
    SPEC --> IMG
    TTS --> CACHE
    IMG --> ASSETS
    IMG --> SPEC
    SPEC --> COMP
    CACHE --> COMP
    COMP --> TL
    TL --> MANIM
    MANIM --> CACHE
    TL --> COMP_REM
    SKILLS --> STAT
    STAT --> COMP_REM
    ASSETS --> COMP_REM
    AUDIO --> COMP_REM
    CACHE --> COMP_REM
    COMP_REM --> POST
    POST --> OUT
    COMP_REM --> U
```

### 2. Phân tách lưu trữ: Kho Git vs. `$MEDIA_STORE_ROOT`

*   **Kho Git (`e:/Project/explaination_videos`):** Chỉ lưu mã nguồn, schema Pydantic, template, chỉ mục nhẹ và phiên bản skill văn bản/code (đường dẫn nội bộ chuẩn hóa POSIX):
    *   `core/schemas/models.py`: Mô hình Pydantic duy nhất định nghĩa hợp đồng cho toàn bộ `spec.yaml`, `meta.yaml`, `state.yaml`, `assets_manifest.yaml`, `alignment.json`, `timeline.json`.
    *   `core/providers/`: Các module Python Phase 0 độc lập (`tts/`, `image/`, `audio/`).
    *   `core/compiler/`: `timeline_compiler.py` biên dịch `spec.yaml` + `alignment.json` + `assets_manifest.yaml` → `timeline.json`.
    *   `core/manim/`: `base_config.py` và `cache_runner.py`.
    *   `core/remotion/`: Lớp hiển thị Remotion mỏng gồm `src/index.ts`, `src/draftIndex.ts`, `src/Root.tsx`, `src/MasterVideo.tsx`, `src/SafeZoneHud.tsx`, `src/fonts.ts`, `src/skillRegistry.ts` (`remotion.config.ts` đặt ở gốc repo). Liên kết `core/remotion/public/media` là **Windows NTFS Directory Junction** trỏ tới `$MEDIA_STORE_ROOT` (được đưa vào `.gitignore`).
    *   `core/scripts/`: `doctor.py`, `sync_registry.py`, `extract_ref_cues.py`, `render_pipeline.py`.
    *   `skills/_drafts/<style_id>/` và `skills/<style_id>/v<N>/`: Vùng thử nghiệm (kèm `iterations.jsonl`) tách biệt với kho Style Skill đã phát hành bất biến.
    *   `projects/<video_id>/`: Gồm **2 tệp đặc tả do người dùng/Agent biên soạn** (`spec.yaml`, `meta.yaml`) và **3 tệp trạng thái/biên dịch tự sinh** (`state.yaml`, `assets_manifest.yaml`, `timeline.json`).
    *   `registry/content_index.yaml` & `registry/skills_index.yaml`: Chỉ mục phẳng được `sync_registry.py` tổng hợp tự động từ các `meta.yaml`.
*   **Kho nhị phân ngoài Git (`$MEDIA_STORE_ROOT`, mặc định `E:/Videos/AI_Generated`):** Dùng chung cho nhiều dự án, ánh xạ vào Remotion HTTP server qua `staticFile("media/...")`:
    *   `refs/<style_id>/`: Video tham khảo gốc (`*.mp4`).
    *   `assets/originals/` và `assets/proxies/`: Ảnh thật gốc (`>= 1080px` cho cảnh chính) và bản proxy `540px` dùng khi preview `DRAFT`.
    *   `audio/music_nocopyright/` và `audio/sfx/` (kèm `audio/index.yaml`): Nhạc nền không bản quyền và hiệu ứng âm thanh có tag + `beat_markers_ms` (nếu có).
    *   `cache/tts/<sha256>/` và `cache/manim/<sha256>_<tier>/`: Bộ nhớ đệm âm thanh, `alignment.json` và clip Manim.
    *   `renders/<video_id>/`: Tệp đầu ra `draft_v1_fast.mp4`, `draft_v2_normal.mp4`, `draft_v3_slow.mp4` (`540x960`), ảnh keyframe kiểm định, và `final_1080x1920.mp4`.

### 3. Lớp lõi Python, Giao diện Skill tối giản & Phase 0 Providers

*   **Xóa bỏ ranh giới đa ngôn ngữ phức tạp:** Không duy trì TypeScript interface song song cho các module Python. Mọi provider và compiler viết bằng Python, giao tiếp qua **tệp JSON/YAML trên đĩa được Pydantic kiểm tra**. Remotion chỉ đọc duy nhất `timeline.json`.
*   **Giao diện Skill tối giản cho Agent (`Simple Agent Skill Interface`):** Khi sử dụng lại kỹ thuật dựng, Agent không phải viết mã kết nối TS↔Python mà chỉ điền 1 khối khai báo phẳng trong `spec.yaml`:
    *   `style_ref`: `"<style_id>@v<N>"` (ví dụ `"match_cut_anchor@v1"`).
    *   `params`: Từ điển JSON phẳng khớp với `schema.ts` của skill đó (đọc hướng dẫn từ `SKILL.md`).
*   **Phase 0 Atomic Providers:**
    *   **`TTSAdapter` (`vieneu_tts_adapter.py`, `whisper_aligner.py`, `mock_tts_adapter.py`):**
        *   *Hợp đồng đầu ra:* `audio.wav` (48 kHz PCM 16-bit) + `alignment.json` lưu trực tiếp theo định dạng `Caption` của `@remotion/captions` (`[{ text, startMs, endMs, timestampMs, confidence }]`).
        *   *Triển khai mặc định Phase 0:* `vieneu_tts_adapter.py` chạy **100% ngoại tuyến** bằng **`blaze-voice-ai/vienue-v3-turbo-enhanced`** (nạp trực tiếp snapshot ONNX từ `$MEDIA_STORE_ROOT/models/vienue-v3-turbo-enhanced` kèm `HF_HUB_OFFLINE=1`, không cần tải lại từ Hugging Face hay cấu hình `HF_TOKEN` trên máy đã export model). Hỗ trợ 25 giọng mẫu cài sẵn hoặc zero-shot voice cloning. Vì model local không trả về mốc từ sẵn, `whisper_aligner.py` dùng `faster-whisper` (`INT8` trên CPU) trích xuất timestamp từng từ (`word_timestamps=True`) và ánh xạ `spoken_text` ↔ `display_text` cho các câu có thuật ngữ AI tiếng Anh.
        *   *Kiểm thử ngoại tuyến & mở rộng:* `mock_tts_adapter.py` đọc fixture vàng trên đĩa để `pytest` chạy nhanh mà không cần tải model nặng; sau Phase 0 có thể hoán đổi sang `ZipVoice-Vietnamese-2500h` hoặc Cloud API cùng hợp đồng đầu ra.
    *   **`ImageAdapter` (`real_image_manager.py`):**
        *   *Nguồn Phase 0:* Nhập trực tiếp từ thư mục thả tệp cục bộ hoặc API ảnh có giấy phép rõ ràng (Wikimedia Commons / Openverse / Pexels), tự động tạo bản nén `540px` vào `assets/proxies/`, sinh `contact sheet` đánh số (`S1:A`, `S1:B`...) để người dùng duyệt hàng loạt trong 1 tin nhắn.
        *   *Cổng bản quyền & chất lượng:* `assets_manifest.yaml` bắt buộc lưu `source_url`, `license_type`, `status` (`pending_review | approved | rejected | ai_fallback`) và tọa độ neo chuẩn hóa `0..1` (`anchor: { x, y, scale }`). Hệ thống chặn biên dịch `FINAL` nếu còn tài nguyên chưa có trạng thái `approved`, thiếu giấy phép, hoặc ảnh gốc nhỏ hơn `1080px` cho cảnh toàn màn hình.
    *   **`MusicSfxCatalog` (`music_sfx_catalog.py`):** Tra cứu nhạc no-copyright và SFX theo tag trong `audio/index.yaml`. Việc ghép và tự động giảm âm lượng nhạc nền khi có giọng nói thực hiện trực tiếp bằng thẻ `<Audio>` trong Remotion theo đường bao âm lượng từ `timeline.json`; bước chuẩn hóa độ lớn `-14 LUFS` (`TP=-1.5`, `LRA=11`) chạy 1 lần duy nhất bằng FFmpeg sau khi kết xuất `final_1080x1920.mp4`.
*   **Cấp tệp vào Remotion (NTFS Junction):** `doctor.py` tạo và kiểm tra liên kết `core/remotion/public/media -> $MEDIA_STORE_ROOT`. Trong `timeline.json`, đường dẫn tài nguyên lưu dạng tương đối `media/assets/...` để Remotion nạp qua `staticFile()` mà không vi phạm chính sách chặn `file://` của Chromium.
*   **Phân bổ tài nguyên CPU RAM / GPU VRAM:** Chạy tuần tự trên GPU (Remotion render nặng hoặc suy luận TTS/alignment khi có PyTorch CUDA) để không tràn 4 GB VRAM của RTX 3050; mặc định chạy `VieNeu-TTS-v3-Turbo` (ONNX), `faster-whisper` (`INT8`), Manim Cairo, FFmpeg và `timeline_compiler.py` tuần tự trên CPU RAM.

### 4. Hợp đồng Timeline (`timeline.json`), Remotion + Manim CE & Proxy Preview

1.  **Biên dịch `timeline.json` (`audio` / `visual` / `beat`):**
    *   **`<Series>` cho MVP:** Sử dụng Remotion `<Series>` (cắt thẳng không chồng frame) ở MVP để bảo đảm `startFrame` trong `timeline.json` khớp tuyệt đối với mốc âm thanh và SFX, tránh sai số chồng khung hình của `<TransitionSeries>`.
    *   **Quyền quyết định thời lượng (`timing_authority`):**
        *   `"audio"`: Lấy tổng thời lượng từ `audio.wav` cộng đệm đầu/cuối (`padding_ms`), làm tròn lên (`math.ceil`) sang số nguyên frame; ánh xạ `anchor_words` từ `alignment.json` sang `cue_frames`.
        *   `"visual"`: Khóa thời lượng theo `duration_ms` của cảnh hình ảnh/Manim. Áp dụng `overflow_policy`: `"fail"` (dừng và báo số mili-giây giọng bị tràn) hoặc `"speed_up"` (tự tăng tốc âm thanh bằng FFmpeg `atempo` tối đa `1.12x` và co lại `alignment.json` tương ứng).
        *   `"beat"`: Neo mốc cắt trực tiếp vào `beat_markers_ms` khai báo trong `spec.yaml` hoặc `audio/index.yaml`.
2.  **Hợp đồng Manim CE (`base_config.py` + `cache_runner.py`):**
    *   Chạy dọc chuẩn `frame_width=9.0`, `frame_height=16.0`, truyền tham số độ phân giải và tốc độ khung hình tường minh qua CLI (`-r 540,960 --fps <fps>` cho `DRAFT` và `-r 1080,1920 --fps <fps>` cho `FINAL`) cùng biến môi trường `MANIM_PARAMS_JSON`.
    *   Cảnh toán học nền tối toàn khung hình xuất dạng **`.mp4` thường** (ổn định trên Chromium Windows); cảnh cần đè trong suốt lên ảnh thật xuất WebM VP9 Alpha (`-t --format=webm`) và Remotion đọc với prop `<OffthreadVideo transparent />` (có tùy chọn chuỗi PNG dự phòng).
    *   Khóa cache tính theo `sha256(scene_code + base_config_hash + font_hash + params_json + quality_tier + fps)`.
3.  **Remotion Entry Point, Static Skill Registry & Safe-Zone HUD:**
    *   Bổ sung đầy đủ `remotion.config.ts` và `core/remotion/src/index.ts` (`registerRoot`).
    *   `core/remotion/src/skillRegistry.ts` ánh xạ tĩnh `"match_cut_anchor@v1"` → React component (và metadata demo cho skill Manim) để không dùng dynamic `import()` làm lỗi Webpack/Rspack bundler. Thư mục nháp `skills/_drafts/` nạp qua entry point riêng `draftIndex.ts` để lỗi cú pháp khi thử nghiệm không làm sập Remotion Studio chính.
    *   `SafeZoneHud.tsx` hiển thị lớp phủ vùng che chuẩn trên khung `1080x1920`: 130px trên cùng, 420px đáy dưới (~22% cho chú thích/tiến trình), và 160px cạnh phải (~15% cho cụm nút tương tác).
    *   Font tiếng Việt dùng `@fontsource/be-vietnam-pro` và `@fontsource/inter` cho Remotion, đồng bộ tệp `.ttf` cho cấu hình `XeLaTeX` + `fontspec` của Manim.
4.  **Cơ chế Proxy Preview (`DRAFT` vs. `FINAL`):**
    *   **`DRAFT`:** Remotion chạy `--scale=0.5` (`540x960`), ảnh dùng `assets/proxies/` (`540px`), Manim dùng cache `540x960`, **giữ nguyên FPS gốc** (30 hoặc 60 FPS). Mặc định hoặc theo lệnh của người dùng, `render_pipeline.py` hỗ trợ xuất **3 biến thể nhịp cắt** (`fast: 0.85x`, `normal: 1.0x`, `slow: 1.15x` hệ số thời lượng/tốc độ chuyển cảnh) thành `draft_v1_fast.mp4`, `draft_v2_normal.mp4`, `draft_v3_slow.mp4`.
    *   **`FINAL`:** Chỉ chạy sau khi người dùng chốt bản edit và `assets_manifest.yaml` đạt trạng thái `approved`. Chuyển sang `assets/originals/` và Manim `1080x1920`, chạy kiểm định 3 fixture bằng `remotion still` ở `1080x1920`, kết xuất tệp trung gian `.tmp.mp4` rồi đổi tên (ngăn tạo tệp lỗi dở dang nếu tiến trình bị ngắt ngang; nếu tệp đích đang bị trình phát khác khóa trên Windows, lưu sang tệp có hậu tố timestamp), cuối cùng chạy FFmpeg `loudnorm` `-14 LUFS`.

### 5. Kho Style Skill, Trích xuất Reference & Khóa phiên bản

*   **Học từ video tham khảo (`extract_ref_cues.py`):** Script dùng FFmpeg phát hiện mốc cắt cảnh và OpenCV (`opencv-python-headless`) theo dõi khung bao vùng vật thể neo do người dùng chọn ở khung hình đầu để xuất `ref_cues.json`, làm dữ liệu đầu vào trước khi Agent viết mã skill trong `skills/_drafts/<style_id>/` (lưu lịch sử vào `iterations.jsonl`, tối đa 10 vòng).
*   **Khóa phiên bản (`skills/<style_id>/v<N>/`):** Thư mục phiên bản đã phát hành là bất biến và dự án gắn `style_ref: "<style_id>@v<N>"`. Việc khóa phiên bản giữ nguyên mã nguồn và schema của skill cũ (còn tính đồng nhất môi trường phụ thuộc vào `package-lock.json` và phiên bản Remotion/Manim của kho).

### 6. Chuẩn hóa đầu vào, Khôi phục phiên chat & Chẩn đoán Windows (`doctor.py`)

*   **Khôi phục trạng thái (`state.yaml`) & Chỉ mục (`registry/*.yaml`):** `state.yaml` lưu giai đoạn hiện tại và danh sách scene đã duyệt để mọi phiên chat mới đọc lại được ngay; `sync_registry.py` cập nhật `registry/content_index.yaml` và `registry/skills_index.yaml`.
*   **`core/scripts/doctor.py`:** Chạy kiểm tra trước khi dựng: Node.js, Python `.venv`, Manim CE, `XeLaTeX` + `dvisvgm` (chạy biên dịch thử 1 chuỗi tiếng Việt có dấu `ế/ộ/ử/ặ`), xác nhận duy nhất 1 binary `ffmpeg` qua `where.exe ffmpeg`, liên kết NTFS `core/remotion/public/media -> $MEDIA_STORE_ROOT`, quyền ghi `$MEDIA_STORE_ROOT`, và báo cáo trạng thái GPU/CUDA (dạng cảnh báo thông tin, không chặn Phase 0 CPU).

## Alternatives Considered

### Alternative A: Bỏ Manim hoàn toàn khỏi MVP (Chỉ dùng Remotion + SVG/KaTeX)

*   **Pros**: Chỉ phải bảo trì một hệ sinh thái duy nhất (Node/TypeScript/Chromium), bỏ qua bước cài đặt Python/Cairo/XeLaTeX và không có độ trễ biên dịch clip trung gian.
*   **Cons**: Việc dựng các hình vẽ toán học, biến đổi đồ thị và hoạt họa trực giác kiểu 3Blue1Brown bằng SVG/Canvas thuần tốn nhiều công sức hơn và thiếu các nguyên thủy toán học có sẵn của Manim.
*   **Reason for Rejection**: Manim là công cụ code-native chuyên dụng cho hoạt họa toán học và hình vẽ trực giác; cần giữ Manim ngay từ MVP cho các đoạn ngắn cần hình vẽ, đồng thời khắc phục độ trễ bằng cách cô lập thành Cached Asset Generator có cache theo `sha256` và bản Proxy `540x960`.

### Alternative B: Bỏ giai đoạn thử nghiệm Local (Phase 0), gọi thẳng Cloud API từ ngày đầu

*   **Pros**: Không vướng giới hạn phần cứng RTX 3050 / Dual 1080Ti (Pascal `sm_61`) và tiếp cận ngay chất lượng giọng/ảnh từ các dịch vụ thương mại.
*   **Cons**: Phát sinh chi phí API liên tục trong giai đoạn cấu trúc pipeline còn chưa ổn định và làm mất động lực chuẩn hóa lớp hợp đồng tài nguyên để quay về tự vận hành local khi có phần cứng mạnh hơn.
*   **Reason for Rejection**: Giai đoạn Phase 0 giúp kiểm chứng từng module atomic và khóa cứng hợp đồng tệp đầu vào/đầu ra trước khi chi tiền gọi Cloud API trả phí, đồng thời giữ lộ trình chạy local dài hạn.

### Alternative C: Bỏ Remotion để dùng 100% Python (Manim + MoviePy / FFmpeg)

*   **Pros**: Hợp nhất toàn bộ hệ thống về 1 ngôn ngữ Python duy nhất, loại bỏ Node.js, Chromium và Remotion bundler.
*   **Cons**: Mất trình xem trước tương tác Remotion Studio (tua 30/60 FPS, thanh trượt Zod, bật/tắt Safe-Zone HUD) và mất hệ sinh thái HTML/CSS/React cho phụ đề tiếng Việt, UI mockup và `match-cut`.
*   **Reason for Rejection**: Cần giữ tốc độ duyệt ý tưởng trực quan của Remotion Studio; giải quyết xung đột 2 ngôn ngữ bằng cách chuyển toàn bộ logic lõi sang Python và chỉ giữ Remotion làm lớp hiển thị mỏng đọc `timeline.json`.

### Alternative D: Tách đủ 6 tệp template thủ công riêng biệt và lưu `preview.mp4` tĩnh trong Git

*   **Pros**: Mỗi bước trong quy trình có tệp riêng tách bạch và người dùng mở được `.mp4` trực tiếp không cần bật Remotion Studio.
*   **Cons**: Chỉnh một câu kịch bản phải cập nhật đồng thời nhiều tệp dẫn đến lệch dữ liệu; lưu tệp `.mp4` trong Git làm phình `.git` nhanh và bản preview dễ bị cũ so với mã nguồn.
*   **Reason for Rejection**: Gom phần nhập liệu của người dùng vào `spec.yaml` và `meta.yaml` có Pydantic kiểm tra (hỏi lại khi thiếu dữ liệu), tách 3 tệp trạng thái máy tự sinh, lưu video tham khảo gốc (`refs/*.mp4`) tại `$MEDIA_STORE_ROOT`, và dùng `<Composition>` trong Remotion Studio làm Style Gallery.

### Alternative E: Khóa cứng toàn hệ thống theo thứ tự `audio`-first

*   **Pros**: Đơn giản hóa bộ biên dịch timeline vì mọi cảnh đều lấy thời lượng từ một nguồn duy nhất là tệp âm thanh.
*   **Cons**: Hạn chế các kỹ thuật dựng đòi hỏi nhịp hình ảnh hoặc nhịp trống nhạc cố định trước khi viết/thu lời thoại.
*   **Reason for Rejection**: Thứ tự âm thanh và hình ảnh cần linh hoạt theo yêu cầu trình bày của từng cảnh; xử lý đồng bộ bằng `timing_authority` (`audio` | `visual` | `beat`) trên từng scene biên dịch qua `timeline.json`.

### Alternative F: Tham chiếu trực tiếp phiên bản mới nhất của Style Skill (Live Import)

*   **Pros**: Khi cải thiện một hiệu ứng trong kho `skills/`, tất cả dự án cũ tự động nhận bản cập nhật mới nhất mà không cần nâng cấp thủ công.
*   **Cons**: Thay đổi tham số hoặc hành vi chuyển động của một Style Skill có thể làm vỡ bố cục hoặc đổi nhịp cắt của các video cũ khi cần kết xuất lại.
*   **Reason for Rejection**: Mỗi video khóa cứng phiên bản Style Skill (`style_ref: "<style_id>@v<N>"` trỏ tới thư mục bất biến) và chỉ chuyển sang phiên bản mới khi người dùng yêu cầu tường minh.

### Alternative G: Dùng `edge-tts` (WebSocket online của Microsoft Edge) cho Phase 0

*   **Pros**: Tốn ít dung lượng cài đặt (<50 MB RAM) và trả về sẵn `WordBoundary` mà không cần chạy thêm bước alignment.
*   **Cons**: Gọi tới endpoint không chính thức qua Internet, dễ bị ngắt kết nối hoặc trả lỗi `NoAudioReceived` trên các câu ghép tiếng Việt dài có ký tự đặc biệt, và ngữ điệu đọc kém tự nhiên hơn `VieNeu-TTS-v3-Turbo`.
*   **Reason for Rejection**: Sau thử nghiệm thực tế, chất lượng giọng `VieNeu-TTS-v3-Turbo` tự nhiên hơn và chạy ngoại tuyến hoàn toàn ổn định; loại bỏ `edge-tts` và thay bằng `VieNeu-TTS-v3-Turbo` (ONNX) + `faster-whisper`.

## Non-Functional Requirements

*   **Hiệu năng & Tài nguyên:** Vòng duyệt ý tưởng chạy ở độ phân giải Proxy `540x960` (giữ nguyên FPS gốc); kết xuất `1080x1920` chỉ chạy khi xác nhận bản cuối. Không chạy đồng thời nhiều tác vụ nặng GPU; tái sử dụng kết quả TTS và Manim qua cache khóa `sha256`. Gom bước kiểm định ảnh tĩnh và 3 biến thể nhịp cắt vào một lượt duyệt để giảm số vòng lặp chat chỉnh sửa thủ công.
*   **Lưu trữ & Độ ổn định Windows:** Toàn bộ tệp nhị phân đặt tại `$MEDIA_STORE_ROOT`; Git chỉ quản lý mã nguồn, schema và manifest văn bản. Chuẩn hóa đường dẫn POSIX nội bộ, kiểm tra xung đột `ffmpeg` qua `doctor.py`, và ghi tệp kết xuất qua `.tmp.mp4` để tránh tạo tệp lỗi dở dang khi quá trình render bị ngắt.
*   **Bảo mật & Bản quyền:** Khóa API đọc từ `.env` (gitignored), không lưu trong mã nguồn hoặc `spec.yaml`. Cổng kiểm tra trước `FINAL` chặn xuất bản nếu còn tài nguyên trong `assets_manifest.yaml` thiếu `source_url`, `license_type`, hoặc chưa có trạng thái `approved`.
*   **Khả năng phục hồi & Tương thích:** Thử nghiệm Style Skill mới cô lập trong `skills/_drafts/` qua entry point `draftIndex.ts`. Tệp đặc tả mang `schemaVersion`; các phiên bản skill đã phát hành không bị ghi đè.

## Risks & Mitigations

| Rủi ro / Điểm lỗi thực tế | Tác động | Cách phát hiện & Giảm thiểu |
| :--- | :--- | :--- |
| **Sai lệch word alignment hoặc độ trễ suy luận của `VieNeu-TTS-v3-Turbo` + `faster-whisper`** | Mất đồng bộ phụ đề/nhịp cắt hoặc chậm vòng lặp dựng nháp. | Lưu cache đĩa mọi tệp `.wav` và `alignment.json` theo `sha256(text + voice + model_id)`; đối chiếu độ chênh tổng thời lượng với `ffprobe` (`< 150ms`); kiểm tra định dạng token từ `faster-whisper` với `display_text`; dùng `MockTTSAdapter` ngoại tuyến cho bộ test tự động. |
| **Chromium chặn `file://` khi đọc tệp từ `$MEDIA_STORE_ROOT`** | Remotion Studio và render CLI lỗi không tải được ảnh, âm thanh, clip Manim. | Dùng NTFS Junction `core/remotion/public/media -> $MEDIA_STORE_ROOT` + `staticFile()`; `doctor.py` tự kiểm tra và tạo lại liên kết trước khi chạy Studio/render. |
| **Lỗi font tiếng Việt / `dvisvgm` / kênh alpha VP9 của Manim trên Windows** | Mất dấu tiếng Việt (`ế/ộ/ử/ặ`), lỗi biên dịch LaTeX hoặc mất nền trong suốt. | Đóng gói `@fontsource/be-vietnam-pro` + `Inter` cho Remotion và tệp `.ttf` cho `XeLaTeX`; `doctor.py` chạy biên dịch thử 1 chuỗi tiếng Việt thật; mặc định cảnh Manim nền tối dùng `.mp4` thường, chỉ bật `-t --format=webm` + `<OffthreadVideo transparent />` khi cần đè lớp. |
| **OpenCV (`extract_ref_cues.py`) trôi tâm neo trên video mẫu phức tạp** | Tọa độ `anchor: {x, y, scale}` cho `match-cut` bị lệch giữa các cảnh. | Không tự dò mù toàn khung: người dùng/Agent chỉ định vùng ROI ở khung đầu tiên; xuất ảnh kiểm tra để chỉnh tay trực tiếp trên tham số Zod nếu cần. |
| **Lỗi khóa tệp `EPERM`/`EBUSY` trên Windows khi ghi đè `.mp4` đang mở** | Quá trình render `DRAFT`/`FINAL` thất bại ở bước ghi tệp cuối. | Ghi ra tệp tạm `.tmp.mp4` trước khi đổi tên; nếu tệp đích đang bị tiến trình khác khóa, tự động lưu sang tên có hậu tố timestamp thay vì xóa hoặc làm mất kết quả render. |
| **Phình dung lượng thư mục cache `$MEDIA_STORE_ROOT/cache/`** | Đầy ổ đĩa `E:` sau nhiều tập render `1080x1920`. | Gắn lệnh dọn cache cũ theo tuổi/dung lượng (`python core/scripts/clean_cache.py`) giữ lại tối thiểu các tài nguyên của tập đang mở. |

## Future Improvements

*   **Mở rộng định dạng ngang 16:9 (YouTube dài):** Bổ sung preset khung hình `1920x1080` và Safe-Zone ngang trên cùng hệ tọa độ tương đối của Style Skill.
*   **Kích hoạt chạy song song Local & Điều phối máy phụ / Cloud GPU:** Mở chạy song song các tác vụ inference nặng trên Dual 1080Ti hoặc Cloud GPU (Vast.ai / Colab / GCP) khi cần tăng tốc độ sản xuất hàng loạt.
*   **Tích hợp sâu TTS tiếng Việt SOTA local & Forced Alignment:** Đưa `VieNeu-TTS-v3-Turbo` / `ZipVoice-Vietnamese-2500h` kết hợp `WhisperX` / `PhoWhisper` thành adapter mặc định ngoại tuyến sau khi Phase 0 hoàn tất.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

Triển khai tuần tự qua **4 pha tăng dần**, mỗi pha kết thúc bằng một cổng kiểm chứng chạy được độc lập.

### Phase 0: Cấu hình Repo, Chẩn đoán Windows, Schema Pydantic & Atomic Providers

#### 1. `.gitignore`, `.env.example`, `package.json`, `tsconfig.json`, `vitest.config.ts`, `eslint.config.mjs`, `pyproject.toml` & Python `__init__.py` Packages (Create)
*   **Type / Scope**: Build, Lint, Test & Environment Configuration
*   **Proposed Changes**:
    *   `.gitignore`: Bỏ qua `node_modules/`, `.venv/`, `.env`, `core/remotion/public/media`, `__pycache__/`, `.pytest_cache/`, `*.mp4`, `*.wav`, `*.mp3`, `*.webm`.
    *   `.env.example`: `MEDIA_STORE_ROOT=E:/Videos/AI_Generated`, `DEFAULT_FPS=30`, `TTS_PROVIDER=vieneu-v3-turbo-enhanced`, `VIENEU_MODEL_DIR=${MEDIA_STORE_ROOT}/models/vienue-v3-turbo-enhanced` (đúng theo slug repo gốc), `VIENEU_OFFLINE=1`, `WHISPER_ALIGN_MODEL=small`, `WHISPER_MODEL_DIR=${MEDIA_STORE_ROOT}/models/whisper`.
    *   `package.json`: Khai báo dependencies (`react`, `react-dom`, `remotion`, `@remotion/cli`, `@remotion/zod-types`, `@remotion/captions`, `@remotion/media-utils`, `@fontsource/be-vietnam-pro`, `@fontsource/inter`, `zod`), devDependencies (`@types/react`, `typescript`, `vitest`, `eslint`, `@eslint/js`, `typescript-eslint`), và scripts: `studio`: `"remotion studio"`, `studio:draft`: `"remotion studio core/remotion/src/draftIndex.ts"`, `compositions`: `"remotion compositions"`, `lint`: `"eslint ."`, `test`: `"vitest run"`.
    *   `tsconfig.json`, `vitest.config.ts`, `eslint.config.mjs`: Cấu hình strict TypeScript, ESLint 9 flat config và Vitest cho `tests/unit/`.
    *   `pyproject.toml`: Khai báo Python `>=3.11`, dependencies (`manim`, `vieneu`, `faster-whisper`, `pydantic>=2.0`, `pyyaml`, `pillow`, `opencv-contrib-python-headless`, `python-dotenv`, `pytest`, `ruff`) và `[tool.pytest.ini_options] pythonpath = ["."]`.
    *   Tạo các tệp `__init__.py` rỗng tại `core/`, `core/schemas/`, `core/providers/`, `core/providers/tts/`, `core/providers/image/`, `core/providers/audio/`, `core/compiler/`, `core/manim/`.

#### 2. `core/schemas/models.py` (Create)
*   **Type / Scope**: Python Canonical Pydantic Schemas (Single Source of Truth)
*   **Proposed Changes**: Định nghĩa schema và hàm kiểm tra trả về danh sách trường thiếu (dạng câu hỏi tường minh cho Agent):
    *   `CaptionItem`: `text: str` (các từ từ vị trí thứ 2 trở đi giữ dấu cách đầu `" word"` theo chuẩn `@remotion/captions`), `startMs: int`, `endMs: int`, `timestampMs: int | None`, `confidence: float | None`.
    *   `SfxCue`: `cue_id: str`, `tag: str`, `at_word: str | None = None`, `offset_ms: int = 0`, `volume: float = 0.8`.
    *   `SceneSpec`: `scene_id: str`, `timing_authority: Literal["audio", "visual", "beat"]`, `overflow_policy: Literal["fail", "speed_up"] = "fail"`, `engine: Literal["remotion", "manim"]`, `style_ref: str` (regex `^[a-z0-9_]+@v\d+$`), `voice_id: str | None = None`, `rate: float = 1.0`, `ref_audio: str | None = None`, `transparent: bool = False`, `spoken_text: str | None = None`, `display_text: str | None = None`, `padding_ms: int = 150`, `duration_ms: int | None = None`, `beat_markers_ms: list[int] = []`, `anchor_words: list[str] = []`, `asset_ids: list[str] = []`, `sfx_cues: list[SfxCue] = []`, `params: dict[str, Any] = {}`.
    *   `ProjectSpec` (`spec.yaml`): `schema_version: str = "1.0"`, `video_id: str`, `fps: Literal[30, 60] = 30`, `default_voice_id: str = "Thiện Minh"`, `default_rate: float = 1.0`, `default_ref_audio: str | None = None`, `bgm_track_id: str | None = None`, `scenes: list[SceneSpec]`.
    *   `ProjectMeta` (`meta.yaml`): `video_id: str`, `title: str`, `status: Literal["idea", "draft", "final"]`, `content_tags: list[str]`, `style_tags: list[str]`, `tools: list[str]`, `references: list[str]`.
    *   `ProjectState` (`state.yaml`): `video_id: str`, `current_stage: Literal["ideation", "spec_locked", "assets_review", "draft_preview", "final_rendered"]`, `approved_scenes: list[str]`, `last_draft_paths: list[str]`, `updated_at: str`.
    *   `AnchorBox`: `x: float` (`0.0..1.0`), `y: float` (`0.0..1.0`), `scale: float` (`0.2..3.0`).
    *   `AssetItem` & `AssetManifest` (`assets_manifest.yaml`): `AssetManifest(video_id: str, items: list[AssetItem])`; mỗi `AssetItem` gồm `asset_id: str`, `scene_id: str`, `candidate_label: str | None = None`, `category: Literal["real_verified", "ai_generated", "placeholder"]`, `status: Literal["pending_review", "approved", "rejected", "ai_fallback"]`, `source_url: str`, `license_type: Literal["cc0", "cc_by", "pexels", "unsplash", "wikimedia", "owned", "ai_generated"]`, `width: int`, `height: int`, `anchor: AnchorBox | None = None`, `original_relpath: str`, `proxy_relpath: str`.
    *   `TimelineBgm`, `TimelineAsset`, `TimelineSfx`, `TimelineScene` & `Timeline` (`timeline.json`): `Timeline(video_id: str, fps: int, tier: Literal["DRAFT", "FINAL"], total_frames: int, bgm: TimelineBgm | None, scenes: list[TimelineScene])` với `TimelineBgm(src: str, normal_volume: float = 0.25, ducked_volume: float = 0.08, attack_frames: int = 6, release_frames: int = 12)` và `TimelineScene(scene_id: str, start_frame: int, duration_in_frames: int, engine: Literal["remotion", "manim"], style_ref: str, audio_src: str | None, captions: list[CaptionItem], cue_frames: dict[str, int], assets: list[TimelineAsset], manim_clip_src: str | None, sfx: list[TimelineSfx], params: dict[str, Any])`.
    *   Các schema cấu hình đĩa bổ sung: `AudioIndex` (`audio/index.yaml`), `RefCues` (`ref_cues.json`), `ManimMeta` (`meta.json`), `SkillMeta` (`skills/<style_id>/v<N>/meta.yaml`), và `RegistryIndex` (`registry/*.yaml`).

#### 3. `core/scripts/doctor.py` (Create)
*   **Type / Scope**: Python Windows Environment Preflight
*   **Proposed Changes**: Chạy kiểm tra và trả exit code `0` khi đạt các điều kiện: (1) Node/npm, Python `.venv`, Manim CE; (2) `XeLaTeX` và `dvisvgm` (biên dịch thử chuỗi tiếng Việt `ế/ộ/ử/ặ`); (3) `where.exe ffmpeg` trả về đúng 1 binary (cảnh báo nếu trùng); (4) `$MEDIA_STORE_ROOT`, `$VIENEU_MODEL_DIR` (có đủ tệp ONNX snapshot) và `$WHISPER_MODEL_DIR` tồn tại và đọc/ghi được; (5) Tự động tạo/kiểm tra NTFS Junction qua `subprocess.run(["cmd", "/c", "mklink", "/J", "core\\remotion\\public\\media", media_store_root])` (không dùng `os.symlink`); (6) In thông tin GPU/CUDA (chỉ thông báo, không làm fail Phase 0 CPU).

#### 4. `core/providers/tts/` (`base.py`, `vieneu_tts_adapter.py`, `whisper_aligner.py`, `mock_tts_adapter.py`) (Create)
*   **Type / Scope**: Phase 0 Atomic TTS & Alignment Modules
*   **Proposed Changes**:
    *   `base.py`: Định nghĩa CLI chuẩn (`--text`, `--voice-id`, `--rate`, `--out-dir`) và hàm Python trả về `(wav_relpath, alignment_relpath, duration_ms)`.
    *   `vieneu_tts_adapter.py`: Khi `VIENEU_OFFLINE=1`, gán cục bộ `os.environ["HF_HUB_OFFLINE"] = "1"` trong module này (không đặt toàn cục cho tiến trình để tránh chặn tải lần đầu của `faster-whisper`) và gọi `Vieneu(mode="v3turbo", backbone_repo=VIENEU_MODEL_DIR, onnx_dir=f"{VIENEU_MODEL_DIR}/onnx_update")` (đúng theo slug repo gốc `vienue-v3-turbo-enhanced`), hỗ trợ preset voice hoặc `ref_audio` zero-shot cloning, xuất `audio.wav` 48 kHz PCM lưu cache theo `sha256` tại `$MEDIA_STORE_ROOT/cache/tts/`.
    *   `whisper_aligner.py`: Nạp `WhisperModel(WHISPER_ALIGN_MODEL, device="cpu", compute_type="int8", download_root=WHISPER_MODEL_DIR)`, chạy `word_timestamps=True` trên `audio.wav`, tính `timestampMs = (startMs + endMs) // 2`, giữ khoảng trắng đầu `" "` cho từ không phải đầu tiên, đối chiếu và sửa lệch token giữa ASR và `display_text` bằng `difflib.SequenceMatcher` + nội suy tuyến tính cho các đoạn không khớp, và kiểm tra chênh lệch tổng thời lượng với `ffprobe` (`< 150ms`).
    *   `mock_tts_adapter.py`: Đọc fixture `.wav` + `alignment.json` mẫu ngoại tuyến cho bộ test tự động.

#### 5. `core/providers/image/real_image_manager.py` & `core/providers/audio/music_sfx_catalog.py` (Create)
*   **Type / Scope**: Phase 0 Atomic Image & Audio Modules
*   **Proposed Changes**:
    *   `real_image_manager.py`: Hỗ trợ các lệnh con CLI `ingest --video <id> --scene <scene_id> --files ...` và `approve --video <id> --picks "S1:B,S2:A"`. Nhập ảnh ứng viên vào `$MEDIA_STORE_ROOT/assets/originals/`, tạo bản nén `540px` vào `$MEDIA_STORE_ROOT/assets/proxies/` bằng Pillow, xuất `contact sheet` đánh số (`S1:A`, `S1:B`), và cập nhật `assets_manifest.yaml` (gồm `candidate_label`, `status`, kích thước gốc, `anchor: AnchorBox`).
    *   `music_sfx_catalog.py`: Đọc `$MEDIA_STORE_ROOT/audio/index.yaml`, lọc BGM no-copyright và SFX theo tag, trả về đường dẫn tương đối `media/audio/...` kèm `beat_markers_ms` (nếu có).

#### 6. Phase 0 Tests: `tests/phase0/` (`test_models.py`, `test_tts_and_aligner.py`, `test_image_and_audio.py`, `test_doctor.py`) (Create)
*   **Type / Scope**: Phase 0 Contract & Unit Tests
*   **Proposed Changes**: Kiểm thử Pydantic schema báo đúng trường thiếu (trả danh sách câu hỏi), `MockTTSAdapter` và hàm căn chỉnh `difflib.SequenceMatcher` + leading-space của `whisper_aligner.py`, `real_image_manager.py` (`540px` proxy + contact sheet + duyệt `"S1:B"`), `music_sfx_catalog.py` tra cứu tag, và `doctor.py` kiểm tra điều kiện môi trường.

**Phase 0 Checkpoint:** Chạy `python core/scripts/doctor.py`, `ruff check .` và `pytest tests/phase0/` đều exit code `0`.

---

### Phase 1: Timeline Compiler, Registry Sync, Reference Extractor & Manim CE Runner

#### 7. `core/compiler/timeline_compiler.py` (Create)
*   **Type / Scope**: Python Timeline Compiler
*   **Proposed Changes**: CLI `python core/compiler/timeline_compiler.py --video <video_id> --tier draft|final --pace 0.85|1.0|1.15`. Đọc `spec.yaml`, `alignment.json` và `assets_manifest.yaml`, xuất kết quả vào **cả** `projects/<video_id>/timeline.json` và bản sao `$MEDIA_STORE_ROOT/timelines/<video_id>[_<variant>].json` để Remotion `staticFile()` đọc được qua junction:
    *   Tính `start_frame` và `duration_in_frames` tuần tự cho `<Series>` (không chồng frame).
    *   Xử lý `timing_authority`: `"audio"` (`ceil((duration_ms + padding_ms) * fps / 1000)`), `"visual"` (khóa theo `duration_ms`; nếu `overflow_policy == "speed_up"` và tỷ lệ tràn `<= 1.12x` thì chạy FFmpeg `atempo` co âm thanh + `CaptionItem`, nếu `> 1.12x` hoặc `overflow_policy == "fail"` thì thoát mã lỗi `1` kèm số ms dư), `"beat"` (tính thời lượng từ `beat_markers_ms[-1] - beat_markers_ms[0]` và xuất `cue_frames`).
    *   Tham số `--pace` (`0.85 | 1.0 | 1.15`) nhân tỷ lệ đồng bộ lên `padding_ms`, `duration_ms` của cảnh `visual` và `cutIntervalFrames` của `match_cut_anchor`.
    *   Ánh xạ đường dẫn tương đối `media/assets/proxies/...` (`DRAFT`) hoặc `media/assets/originals/...` (`FINAL`).
    *   Cổng chặn `FINAL`: thoát mã lỗi `1` nếu có tài nguyên chưa `approved`, thiếu `license_type`, hoặc ảnh toàn khung hình có `width < 1080`.

#### 8. `core/scripts/sync_registry.py` & `core/scripts/extract_ref_cues.py` (Create)
*   **Type / Scope**: Metadata Indexer & Reference Video Cue Extractor
*   **Proposed Changes**:
    *   `sync_registry.py`: Quét `projects/*/meta.yaml` và `skills/*/*/meta.yaml` để cập nhật `registry/content_index.yaml` và `registry/skills_index.yaml`.
    *   `extract_ref_cues.py`: CLI `--video <path> --roi x,y,w,h --scene-threshold 0.35 --output <ref_cues.json>`. Dùng FFmpeg bộ lọc `select='gt(scene,0.35)'` lấy mốc cắt cảnh và `cv2.legacy.TrackerCSRT_create()` (`opencv-contrib-python-headless`) theo dõi vùng ROI từ khung đầu tiên trên `$MEDIA_STORE_ROOT/refs/<style_id>/*.mp4`, xuất `ref_cues.json`.

#### 9. `core/manim/base_config.py`, `core/manim/fonts/BeVietnamPro-Regular.ttf` & `core/manim/cache_runner.py` (Create)
*   **Type / Scope**: Python Manim CE Cached Asset Generator & Bundled TeX Font
*   **Proposed Changes**:
    *   `base_config.py`: Cấu hình dọc `frame_width=9.0`, `frame_height=16.0` và `TexTemplate(tex_compiler="xelatex", output_format=".xdv")` trỏ tới `core/manim/fonts/BeVietnamPro-Regular.ttf`.
    *   `cache_runner.py`: Phân giải `style_ref` (`<style_id>@v<N>`) theo quy ước `skills/<style_id>/v<N>/impl/scene.py::MainScene`, tính mã băm `sha256(scene_code + base_config_hash + font_hash + params_json + tier + fps)`, truyền biến môi trường `MANIM_PARAMS_JSON`, gọi Manim CLI `-r 540,960 --fps <fps>` (`DRAFT`) hoặc `-r 1080,1920 --fps <fps>` (`FINAL`). Xuất `.mp4` mặc định cho nền tối (hoặc `-t --format=webm` khi `transparent=True`) vào `$MEDIA_STORE_ROOT/cache/manim/` và ghi `meta.json`.

#### 10. Phase 1 Tests: `tests/phase1/` (`test_timeline_compiler.py`, `test_manim_cache_runner.py`, `test_registry_and_cues.py`) (Create)
*   **Type / Scope**: Phase 1 Compiler, Manim Cache & Registry Tests
*   **Proposed Changes**: Kiểm thử biên dịch cả 3 chế độ `timing_authority` (bao gồm `beat_markers_ms` rỗng/1 phần tử), `--pace`, `visual` overflow `> 1.12x` fail dưới `speed_up`, cổng chặn `FINAL` cho từng điều kiện lỗi (`pending_review`, thiếu `license_type`, `width < 1080`), cache hit/miss + vô hiệu hóa cache khi đổi `fps`/`params_json`/`font_hash`, và `sync_registry.py`/`extract_ref_cues.py`.

**Phase 1 Checkpoint:** Chạy `ruff check .` và `pytest tests/phase1/` đều exit code `0`.

---

### Phase 2: Remotion Thin View Layer & Initial Pinned Style Skills

#### 11. `remotion.config.ts` (repo root) & `core/remotion/src/` (`index.ts`, `draftIndex.ts`, `Root.tsx`, `fonts.ts`, `SafeZoneHud.tsx`, `skillRegistry.ts`, `MasterVideo.tsx`) (Create)
*   **Type / Scope**: TypeScript / React Remotion View Layer
*   **Proposed Changes**:
    *   `remotion.config.ts`: Đặt tại gốc repo, cấu hình `Config.setEntryPoint("core/remotion/src/index.ts")` và `Config.setPublicDir("core/remotion/public")`.
    *   `index.ts` & `draftIndex.ts`: Entry point chính gọi `registerRoot(RemotionRoot)` và entry point riêng cho `skills/_drafts/` để cô lập mã nháp.
    *   `fonts.ts`: Nạp `@fontsource/be-vietnam-pro` và `@fontsource/inter` (bộ font cục bộ hỗ trợ dấu tiếng Việt nhằm tránh fallback font hệ thống).
    *   `SafeZoneHud.tsx`: Lớp phủ bật/tắt vùng che cố định trên khung `1080x1920` (top `130px`, bottom `420px`, right `160px`).
    *   `skillRegistry.ts`: Định nghĩa `SkillComponentProps` (`scene: TimelineScene`, `fps: number`, `tier: "DRAFT" | "FINAL"`) và bản đồ tĩnh ánh xạ `"match_cut_anchor@v1"` → `MatchCutAnchor`, `"manim_math_short@v1"` → trình phát `<OffthreadVideo>` đọc `manim_clip_src` (truyền `transparent` khi `scene.transparent === true`).
    *   `Root.tsx`: Đăng ký `<Composition id="MasterVideo">` dùng `calculateMetadata` nhận `inputProps: { timelinePath: string }` (mặc định `"media/timelines/ep001_mvp_sample.json"`), tải `timeline.json` qua `staticFile(props.timelinePath)` để trả về `{ durationInFrames: tl.total_frames, fps: tl.fps, props: { timeline: tl } }`, cùng các composition `<Composition id="SkillFixturePreview">` và Style Gallery từ `skillRegistry.ts`.
    *   `MasterVideo.tsx`: Nhận `timeline` đã nạp từ `Root.tsx`, dựng `<Series>` các scene, phát giọng nói + BGM (tự giảm âm lượng theo tham số `TimelineBgm`: `0.25` → `0.08`, attack `6` frames, release `12` frames) + SFX bằng `<Audio>`, và hiển thị phụ đề tiếng Việt bằng `@remotion/captions`.

#### 12. `skills/match_cut_anchor/v1/` & `skills/manim_math_short/v1/` (Create)
*   **Type / Scope**: Immutable Pinned MVP Style Skills (`v1`)
*   **Proposed Changes**:
    *   `skills/match_cut_anchor/v1/` (`meta.yaml`, `SKILL.md`, `schema.ts`, `impl/MatchCutAnchor.tsx`): `schema.ts` khai báo Zod props (`images: array`, `cutIntervalFrames: number`, `zoomScale: number`, `ease: string`); component nhận ảnh kèm `anchor: AnchorBox` (`x/y: 0.0..1.0`, `scale: 0.2..3.0`) giữ cố định tâm vật thể qua các nhịp cắt nhanh.
    *   `skills/manim_math_short/v1/` (`meta.yaml`, `SKILL.md`, `schema.ts`, `impl/scene.py`): Khai báo `MainScene` đọc `MANIM_PARAMS_JSON` gồm các khóa (`title: str`, `formula_latex: str`, `highlight_color: str`, `duration_sec: float`) vẽ đồ thị/công thức tiếng Việt theo tỷ lệ 9:16.

#### 13. `templates/` (`spec.template.yaml`, `meta.template.yaml`, `skill_meta.template.yaml`) & `registry/` (`content_index.yaml`, `skills_index.yaml`) (Create)
*   **Type / Scope**: Standardized Input Templates & Initial Registries
*   **Proposed Changes**: Tạo rõ từng tệp `templates/spec.template.yaml`, `templates/meta.template.yaml`, `templates/skill_meta.template.yaml` để Agent ánh xạ từ mô tả thô, và khởi tạo 2 tệp chỉ mục YAML rỗng `registry/content_index.yaml`, `registry/skills_index.yaml` cho `sync_registry.py`.

#### 14. Phase 2 Tests: `tests/unit/` (`skill_registry.test.ts`, `match_cut_anchor.test.ts`) (Create)
*   **Type / Scope**: Phase 2 TypeScript & Remotion Component Tests
*   **Proposed Changes**: Kiểm tra `skillRegistry.ts` ánh xạ hợp lệ tất cả `style_ref` đã đăng ký và Zod validation của `skills/match_cut_anchor/v1/schema.ts`.

**Phase 2 Checkpoint:** Chạy `npx tsc --noEmit`, `npm run lint`, `npm run compositions` và `npm test` đều exit code `0`.

---

### Phase 3: Render Orchestrator, Sample Episode & E2E Verification

#### 15. `core/scripts/render_pipeline.py` & `core/scripts/clean_cache.py` (Create)
*   **Type / Scope**: Python End-to-End Orchestrator & Cache Retention CLI
*   **Proposed Changes**:
    *   `render_pipeline.py`: CLI `python core/scripts/render_pipeline.py <video_id> --mode draft|final [--variants] [--still-check]`:
        1. Chạy `doctor.py`, gọi `TTSAdapter` + `cache_runner.py` (Manim CE), và gọi `timeline_compiler.py`.
        2. Khi bật `--still-check`: chạy `npx remotion still SkillFixturePreview <out.png> --frame=15 --props=<fixture_json>` ở `1080x1920` cho 3 fixture (chữ ngắn, câu tiếng Việt nhiều dấu `ế/ộ/ử/ặ`, ảnh lệch tỷ lệ).
        3. Chế độ `DRAFT`: gọi `npx remotion render MasterVideo <out_mp4> --scale=0.5 --props='{"timelinePath":"media/timelines/<video_id>.json"}'` (giữ nguyên FPS gốc); khi bật `--variants`, biên dịch lần lượt `--pace 0.85|1.0|1.15` để xuất `draft_v1_fast.mp4`, `draft_v2_normal.mp4`, `draft_v3_slow.mp4` vào `$MEDIA_STORE_ROOT/renders/<video_id>/`.
        4. Chế độ `FINAL`: gọi `npx remotion render MasterVideo <tmp_mp4> --scale=1 --props='{"timelinePath":"media/timelines/<video_id>.json"}'`, sau đó chạy FFmpeg `loudnorm` 2-pass (`I=-14:TP=-1.5:LRA=11`) với `-c:v copy -c:a aac -b:a 192k -ar 48000` xuất `$MEDIA_STORE_ROOT/renders/<video_id>/final_1080x1920.mp4` (nếu tệp đích bị khóa trên Windows thì lưu sang hậu tố timestamp).
    *   `clean_cache.py`: CLI dọn cache cũ trong `$MEDIA_STORE_ROOT/cache/` theo tuổi hoặc giới hạn dung lượng, giữ nguyên tệp tham chiếu bởi các tập đang mở.

#### 16. `projects/ep001_mvp_sample/` (`meta.yaml`, `spec.yaml`, `state.yaml`, `assets_manifest.yaml`, `setup_fixtures.py`) & `tests/e2e/test_render_pipeline.py` (Create)
*   **Type / Scope**: End-to-End MVP Verification Project & E2E Test
*   **Proposed Changes**:
    *   `ep001_mvp_sample`: Kịch bản 30–60 giây định dạng 9:16 kết hợp cảnh `audio`-first, cảnh `visual`-first, `match_cut_anchor@v1` và `manim_math_short@v1`, kèm `setup_fixtures.py` tạo ảnh/BGM mẫu vào `$MEDIA_STORE_ROOT` để chạy E2E ngoại tuyến.
    *   `tests/e2e/test_render_pipeline.py`: Kiểm thử luồng `setup_fixtures.py` → `render_pipeline.py` ở chế độ `DRAFT` (xác minh tệp xuất và `ffprobe`).

**Phase 3 Checkpoint:** Hoàn tất toàn bộ lệnh trong mục **Verification Plan** bên dưới.

### Verification Plan

*   **Preflight & Environment**: `python core/scripts/doctor.py` trả về exit code `0` trên Windows (xác nhận Node, Python `.venv`, Manim CE, `XeLaTeX` + `dvisvgm` biên dịch thành công chuỗi tiếng Việt, `$VIENEU_MODEL_DIR`, `$WHISPER_MODEL_DIR`, và NTFS junction `core/remotion/public/media`).
*   **Build & Static Analysis**: `npx tsc --noEmit`, `npm run lint`, `ruff check .` và `npm run compositions` đều trả về exit code `0`.
*   **Contract & Unit Tests**:
    *   `pytest tests/phase0/ tests/phase1/`: Vượt qua toàn bộ kiểm thử hợp đồng từ Phase 0 và Phase 1.
    *   `npm test` (`vitest`): Vượt qua các bài test của `skillRegistry.ts` và `match_cut_anchor@v1`.
*   **E2E Integration (MVP Acceptance)**:
    1.  Chạy `python projects/ep001_mvp_sample/setup_fixtures.py` khởi tạo tài nguyên mẫu trong `$MEDIA_STORE_ROOT`.
    2.  Chạy `python core/scripts/render_pipeline.py ep001_mvp_sample --mode draft --variants --still-check` xác nhận sinh 3 tệp `draft_v1_fast.mp4`, `draft_v2_normal.mp4`, `draft_v3_slow.mp4` (`540x960`, `30 FPS`), và `npm run studio` tải composition `MasterVideo` với `0` lỗi console/runtime ở `30 FPS`.
    3.  Kiểm tra trực quan 3 ảnh PNG tĩnh xuất từ `SkillFixturePreview` (`1080x1920`) bởi Agent/người dùng để xác nhận không cắt dấu chồng tiếng Việt và nằm trong Safe-Zone 9:16.
    4.  Chạy `python core/scripts/render_pipeline.py ep001_mvp_sample --mode final` tạo `$MEDIA_STORE_ROOT/renders/ep001_mvp_sample/final_1080x1920.mp4`, xác nhận bằng `ffprobe` đạt `1080x1920`, `30 FPS` và kiểm tra độ lớn âm thanh bằng FFmpeg `loudnorm` pass đo nằm trong ngưỡng `-14.0 ± 1.0 LUFS`, `TP <= -1.5 dBTP`.

--------------------------------------------------------------------------------

*Drafted with EGM*
