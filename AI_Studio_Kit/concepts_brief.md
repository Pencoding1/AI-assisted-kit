# Agent-First 9:16 Video Production Pipeline & Style Skill Library

* **Author:** pencoding1
* **Date:** 2026-11-25

## Overview

Hệ thống sản xuất video giải thích AI/kỹ thuật định dạng dọc 9:16 (TikTok, YouTube Shorts, Facebook Reels, Instagram Reels) dành cho một nhà sáng tạo độc lập tại Việt Nam, kết hợp phong cách kể chuyện nhịp nhanh kiểu Veritasium với diễn giải trực giác kiểu 3Blue1Brown.

Người dùng tương tác qua chat với Agent (Antigravity) trên kho mã nguồn cục bộ, xem trước trực quan trên Remotion Studio, không xây giao diện web riêng cho phiên bản đầu (MVP). Mục tiêu cốt lõi là tự động hóa tối đa khâu kỹ thuật để người dùng tập trung vào ý tưởng và phản hồi định hướng thay vì chỉnh sửa kỹ thuật lặp lại. Hệ thống gồm 4 trụ cột:
1. **Lớp Tool Provider trừu tượng (Phase 0 Atomic Modules):** Chuẩn hóa hợp đồng đầu vào/đầu ra cho các công cụ nặng phần cứng (TTS, ảnh, nhạc) với 2 nhánh adapter (`Self-Hosted: Compute Engine + Algorithm` và `Managed API: CloudProvider`), kiểm chứng độc lập trên local trước khi gọi Cloud API trả phí.
2. **Kho Style Skill phát triển dần:** Lưu trữ kỹ thuật dựng dưới dạng hướng dẫn + mã nguồn tham số hóa + video tham khảo nguồn (`refs/`) + bản preview sống trên Remotion Studio, được tối ưu qua tối đa 10 vòng phản hồi.
3. **Content Metadata & Template chuẩn hóa (Schema-Backed):** Người dùng nhập mô tả gọn, Agent ánh xạ sang 1–2 file đặc tả sống có schema kiểm tra và **bắt buộc hỏi lại khi thiếu trường dữ liệu thay vì tự đoán**.
4. **Pipeline dựng mô-đun kết hợp Remotion + Manim:** Remotion làm Master Compositor, Manim làm Cached Asset Generator cho hình vẽ và hoạt họa toán học; linh hoạt chọn thứ tự Audio-First hoặc Visual-First theo từng scene qua file trung gian `timeline.json`.

## Analysis

Tổng hợp phản biện từ 7 lăng kính Goldfish (`egm-design`, `egm-codebase-details`, `egm-zoom-out`, `egm-comprehension`, `egm-implementation-readiness`, `egm-structural`, `egm-inventive-catalyst`) và các quyết định điều chỉnh của tác giả:

### 1. Điểm yếu, rủi ro đã nhận diện và cơ chế xử lý

1. **Bẫy phần cứng Local-First (Dual 1080Ti Pascal `sm_61` + RTX 3050) & Tách lớp Tool Provider:**
   * GTX 1080Ti thiếu Tensor Cores và BF16; RTX 3050 có VRAM hạn chế dễ OOM nếu chạy nhiều tác vụ GPU cùng lúc.
   * **Hướng xử lý đã chốt:** Xây dựng **Phase 0** gồm các module atomic kiểm chứng độc lập trên local để khóa cứng **Capability Interface** (đầu vào/đầu ra chuẩn) trước khi nối pipeline và gọi Cloud API trả phí. Phía sau interface tách rõ 2 nhánh adapter: *Self-Hosted (`Compute Engine` + `Algorithm`)* để tiếp tục mở rộng local/cloud-GPU khi có phần cứng mạnh hơn, và *Managed API (`CloudProvider`)* cho chạy sản phẩm thực tế.
   * **Phân bổ tài nguyên CPU vs. GPU:** Hạn chế chạy đồng thời nhiều module nặng phần cứng ở giai đoạn đầu (nhưng không khóa chết khả năng chạy song song khi nâng cấp phần cứng). Luân phiên tải giữa VRAM GPU (tác vụ render/inference nặng) và RAM CPU (Manim Cairo, FFmpeg audio/concat, biên dịch timeline) để tránh nghẽn cục bộ.

2. **Xung đột giữa thứ tự Audio/Video tự do và Timeline xác định của Remotion:**
   * Remotion yêu cầu `durationInFrames` xác định lúc build. Cho phép mỗi scene tự chọn audio-first hoặc visual-first mà không có lớp trung gian sẽ gây trôi khung hình dây chuyền.
   * **Hướng xử lý đã chốt:** Áp dụng hợp đồng biên dịch trung gian `timeline.json` (Cue Graph), trong đó mỗi scene khai báo `timing_authority: "audio" | "visual" | "beat"` cùng các điểm neo ngữ nghĩa (`anchor_words`).

3. **Tích hợp 2 runtime Remotion (Node/TS/Chromium) và Manim (Python/Cairo/LaTeX):**
   * Hai hệ thống khác hệ tọa độ, FPS mặc định và tốc độ vòng lặp sửa lỗi.
   * **Hướng xử lý đã chốt:** Giữ cả hai trong MVP nhưng phân vai rõ: **Remotion làm Master Compositor** (cắt ghép, fast-cut, đồng vị *match-cut*, chữ động, phụ đề, camera), **Manim Community Edition làm Cached Asset Generator** chuyên cho hình vẽ và hoạt họa toán học dạng clip ngắn, khóa cứng chuẩn `1080x1920`, cùng FPS, cache theo `sha256(code + params)` và đóng gói font/XeLaTeX tiếng Việt.

4. **Tối đa ý tưởng, giảm tối đa phản hồi kỹ thuật (Khắc phục trần 10 vòng & Agent mù 60fps):**
   * Phản hồi văn bản thủ công dễ gây dao động tham số và mệt mỏi trước vòng 10.
   * **Hướng xử lý đã chốt:**
     * Tách *cấu trúc chuyển động* (code) khỏi *tham số tinh chỉnh* (`@remotion/zod-types`).
     * Agent chạy vòng tự kiểm định trước khi gửi người dùng: tách keyframe/anchor từ video mẫu trước khi code, chụp filmstrip bằng `remotion still` kết hợp Vision self-check (vùng an toàn 9:16, không cắt dấu tiếng Việt, đúng tâm đồng vị trên 3 fixture).
     * Agent xuất sẵn **3 biến thể tốc độ/nhịp cắt** trong 1 lần preview để người dùng tập trung phản hồi ý tưởng thay vì chỉnh thông số kỹ thuật.

5. **Phân tách tệp nhị phân khỏi Git, bản quyền tài nguyên và đặc thù tiếng Việt/Windows:**
   * Git chỉ lưu code, template, schema và manifest nhẹ. Toàn bộ tệp nhị phân (video tham khảo `refs/*.mp4`, ảnh thật, audio, cache Manim, bản render) nằm ngoài Git trong thư mục lưu trữ cục bộ có manifest ghi nguồn, giấy phép (`source_url`, `license_type`) và trạng thái duyệt của người dùng.
   * Đóng gói font tiếng Việt cục bộ (`Be Vietnam Pro`, `Inter`), bắt buộc lưới **9:16 Safe-Zone HUD** trong Remotion Studio, chuẩn hóa `alignment.json` (timestamp từng từ tiếng Việt), và chạy script `doctor` kiểm tra đường dẫn/FFmpeg/font trên Windows.

### 2. Mâu thuẫn hệ thống & Giải pháp sáng tạo (TRIZ)

| Mâu thuẫn cốt lõi | Nguyên tắc chuyển đổi | Giải pháp không đánh đổi (Ideal Final Result) |
| :--- | :--- | :--- |
| Linh hoạt Audio-First / Visual-First theo từng scene **vs.** Remotion cần tổng số frame cố định, không trôi nhịp | **Intermediary** + **Inversion** | Biên dịch `storyboard` sang `timeline.json` (Cue Graph) qua `timing_authority: "audio" \| "visual" \| "beat"`; Remotion và Manim đọc khung hình từ file đã biên dịch. |
| Độ khớp cao với video tham khảo (đồng vị) **vs.** Giảm tối đa số lần người dùng phải phản hồi kỹ thuật | **Preliminary Action** + **Extraction** | Tự động tách mốc cắt và tọa độ neo từ video mẫu trước khi code; Agent tự kiểm tra filmstrip qua Vision + 3 fixture và trình 3 biến thể tham số để người dùng chọn hướng ý tưởng trong 1–3 vòng. |
| Chuẩn hóa local trước khi đốt tiền Cloud API **vs.** Giới hạn phần cứng Dual 1080Ti/3050 hiện tại | **Intermediary** + **Segmentation** | Phase 0 xây từng module atomic sau Capability Interface chuẩn; luân phiên tải CPU/GPU, chưa ép chạy song song nặng trên local, giữ nguyên đường mở rộng chạy song song local khi nâng cấp phần cứng và đổi sang CloudProvider cho production bằng cấu hình. |
| Sức mạnh hoạt họa toán học của Manim **vs.** Tốc độ xem trước 60fps của Remotion Studio | **Segmentation** + **Content-Addressed Cache** | Cô lập Manim thành bộ xuất clip ngắn có cache theo `sha256(code + params)` ở chuẩn `1080x1920`, cùng FPS; Remotion ghép dưới dạng `<OffthreadVideo>`. |
| Người dùng tự duyệt ảnh thật **vs.** Không làm tắc luồng dựng tự động | **Segmentation** + **Beforehand Cushioning** | Dựng bản nháp chuyển động ngay bằng placeholder đúng tỷ lệ trong khi gom ứng viên ảnh thật + license vào bảng liên hệ (contact sheet đánh số) để duyệt hàng loạt trong 1 tin nhắn. |

## Goals vs. Non-Goals

* **In-Scope Goals (MVP):**
  * **Phase 0 (Atomic Tool Modules):** Chuẩn hóa Capability Interface cho các công cụ sinh tài nguyên (TTS + word alignment, tìm/tạo ảnh, nhạc/SFX) và kiểm chứng độc lập từng module trước khi ghép pipeline.
  * Làm chủ định dạng dọc **9:16 (`1080x1920`)** kèm lớp lưới Safe-Zone cho TikTok/Shorts/Reels và bộ font tiếng Việt đóng gói cục bộ.
  * Xây dựng **1–2 file đặc tả sống có schema kiểm tra** cho mỗi video + kho `meta.yaml` nhẹ để tra cứu; Agent ánh xạ từ mô tả cơ bản của người dùng và **bắt buộc hỏi lại khi thiếu trường dữ liệu thay vì tự đoán**.
  * Phân vai **Remotion (Master Compositor) + Manim (Cached Asset Generator cho hình vẽ/toán học ngắn)**, đồng bộ qua `timeline.json` hỗ trợ cả Audio-First và Visual-First.
  * Xây dựng kho Style Skill phát triển dần (`skills/_drafts/` -> `skills/`), lưu video tham khảo nguồn ngoài Git (`refs/*.mp4`) và dùng Remotion Studio làm Style Gallery sống (kèm xuất 3 biến thể để duyệt ý tưởng).
  * Quản lý tài nguyên tách khỏi Git, ưu tiên ảnh thật (có duyệt tay theo lô + ghi nguồn/license) và nhạc no-copyright trước khi dùng AI generation.
  * Kiểm chứng MVP bằng việc xuất hoàn chỉnh **1–3 video dọc 9:16 (30–60 giây)**.

* **Out-of-Scope Non-Goals (MVP):**
  * Không xây giao diện web app/CMS quản lý riêng (tương tác qua chat với Agent + Remotion Studio).
  * Chưa xuất định dạng ngang 16:9 trong MVP (chỉ thiết kế tọa độ tương đối/tham số hóa để mở rộng sau).
  * Không ép chạy song song nhiều module AI nặng phần cứng trên máy local ở giai đoạn đầu (chỉ giữ kiến trúc mở để bật chạy song song khi có phần cứng đủ mạnh).
  * Không xây hệ thống điều phối đa đám mây phức tạp (tự động cấp phát/thu hồi máy chủ GCP/Vast.ai/Colab) ngay trong MVP.

## Alternatives Weighed

1. **Bỏ Manim hoàn toàn khỏi MVP (chỉ dùng Remotion + SVG/KaTeX):**
   * *Bị tác giả từ chối:* Manim là công cụ code-native chuyên dụng cho hoạt họa toán học và hình vẽ trực giác; cần giữ Manim ngay từ đầu cho các đoạn ngắn cần hình vẽ, nhưng cô lập thành **Cached Asset Generator** để không làm chậm Remotion Studio.
2. **Bỏ thử nghiệm Local, chạy thẳng Cloud API từ ngày đầu:**
   * *Bị tác giả từ chối:* Tác giả muốn dùng giai đoạn thử nghiệm local (Phase 0) để chuẩn hóa lớp interface và kiểm chứng module atomic trước khi chi tiền gọi Cloud API thật, đồng thời giữ đường phát triển local dài hạn khi nâng cấp phần cứng.
3. **Tách đủ 6 file template thủ công riêng biệt cho 6 giai đoạn & lưu file `preview.mp4` tĩnh trong Git:**
   * *Bị tác giả từ chối:* Chuyển sang mô tả cơ bản của người dùng được Agent ánh xạ vào schema chuẩn (1–2 file đặc tả sống, hỏi lại khi thiếu thông tin). File `.mp4` tham khảo nguồn (`refs/`) được lưu ngoài Git; phần xem trước Style Skill dùng trực tiếp `<Composition>` sống trên Remotion Studio để tránh phình Git và lỗi thời.
4. **Khóa cứng toàn hệ thống theo Audio-First:**
   * *Bị tác giả từ chối:* Thứ tự âm thanh/hình ảnh phụ thuộc vào kỹ thuật và gu từng đoạn; giải quyết bằng `timing_authority` theo từng scene biên dịch ra `timeline.json`.

## Key Decisions & Staging for Next Steps

Các quyết định đã chốt để chuyển thẳng sang `/egm-draft`:

1. **Kiến trúc Tool Provider & Phase 0:** Chuẩn hóa Capability Interface trừu tượng (Input/Output Contract) với 2 nhánh adapter (*Self-Hosted: Compute Engine + Algorithm* và *Managed API: CloudProvider*). Kiểm chứng từng module atomic độc lập trước khi ghép pipeline; luân phiên tải CPU RAM và GPU VRAM, chưa chạy song song các tác vụ GPU nặng trên phần cứng hiện tại.
2. **Phân vai Engine:** Remotion là Master Compositor (fast-cut, match-cut, typography, phụ đề, preview); Manim CE là Cached Asset Generator cho các đoạn hình vẽ/toán học ngắn (`1080x1920`, khóa FPS, cache theo hash).
3. **Hợp đồng Timing:** Mọi scene khai báo `timing_authority: "audio" | "visual" | "beat"` và biên dịch qua `timeline.json` trước khi render.
4. **Cơ chế Template & Tương tác:** Người dùng cung cấp mô tả cơ bản -> Agent ánh xạ vào schema chuẩn (1–2 file sống/video) và **hỏi lại khi thiếu trường bắt buộc thay vì đoán**. Agent tự kiểm định kỹ thuật (Vision + 3 fixture) và xuất 3 biến thể tham số để giảm số vòng phản hồi kỹ thuật.
5. **Tách biệt tệp `.mp4` & Cơ chế Proxy Preview (`DRAFT` vs. `FINAL`):** Phân tách rõ **Reference clips (`refs/*.mp4`)** (lưu ngoài Git kèm metadata) và **Style Preview** (chạy bằng `<Composition>` sống trên Remotion Studio). Mọi bản xem trước và bản dựng nháp chạy ở chế độ **Proxy (`540x960` / `--scale=0.5`, giữ nguyên FPS gốc)** cho cả Remotion, Manim và ảnh thật; chỉ render độ phân giải đầy đủ **`1080x1920` (`FINAL`)** sau khi người dùng xác nhận chốt bản edit cuối cùng.
6. **Phạm vi kiểm chứng MVP:** Hoàn thiện Phase 0 cho các module lõi, sau đó xuất hoàn chỉnh **1 video dọc 9:16 (30–60 giây)** gồm ít nhất 1 kỹ thuật đồng vị (*match-cut*) trên ảnh thật đã duyệt và 1 đoạn hình vẽ/toán học từ Manim.
