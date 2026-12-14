# PharmaMatch AI · Báo cáo triển khai WP01–WP12

## Kết quả ngày 14/12/2026

**Chưa đủ điều kiện phát hành.** Nhánh `feat/full-release-wp03-wp12` có mã mới trong thư mục làm việc sau commit `4465bbd`. Các phép đo dưới đây dùng dữ liệu giả lập, `MODEL_MODE=stub`, `CALIBRATED_AUTO_ENABLED=false`. Không gửi đơn cho nhà cung cấp, không thanh toán, không triển khai lên cloud.

## Tiến độ xác minh sau sửa phân trang ngày 14/12/2026

**Đã hoàn thành, kiểm thử cùng phiên bản và đánh giá độc lập toàn bộ luồng WP01–WP12 ở phạm vi máy cục bộ. Còn một tiêu chí nghiệm thu mở là AT-38 cùng các cổng bên ngoài (dữ liệu thẩm định bởi con người, model thật, Langfuse, WCAG thủ công, hosted CI, cloud).** Cả 8 hành trình trình duyệt (`vi` và Copilot `en`) đều đạt trong phạm vi đã bật (`full_ready=false`, còn 1 dòng `AT-38` đang mở). Phần bàn giao ngày 13/12 ở cuối tài liệu chỉ dùng để đối chiếu lịch sử.

### Đã làm và đã kiểm tra

| Hạng mục | Kết quả |
|---|---|
| Bộ kiểm thử cùng phiên bản sau sửa phân trang | [Kiểm tra chất lượng](artifacts/wp12/same-rev-quality.log) đạt Go `-race`, 94 AI, 105 Web, 12 hợp đồng và 2 `scope.test.mjs`; [Tích hợp](artifacts/wp12/same-rev-integration.log) đạt toàn bộ WP01–WP11 (gồm 4 WP04, 5 WP05, 4 WP06, 6 WP07, 4 WP08, 6 WP09, 2 WP10, 1 WP11); [Bảo mật](artifacts/wp12/same-rev-security.log) đạt 9 ca + 12 ca con; [Tiêm lỗi](artifacts/wp12/same-rev-faults.log) đạt 3 ca; [Dữ liệu + Go parity](artifacts/wp12/same-rev-data.log) đạt 226 ca, bỏ qua 7 ca cần `DP_INTEGRATION=1`. |
| Đồng bộ lại chỉ mục Qdrant & Smoke | Đã rebuild xong chỉ mục tổ chức A trên cùng phiên bản ([after-review.json](artifacts/wp12/after-review.json)): tổ chức A đạt `gen-128`, `538/538` SKU (`ACTIVE`, `stale: false`); tổ chức B đạt `gen-26`, `25/25` SKU (`ACTIVE`, `stale: false`). Giữ nguyên 54 tác vụ dead-letter của tổ chức A để phân tích (`20` `MATCH_POLICY_MISMATCH`, `27` `INDEX_COUNT_MISMATCH`, `3` `MATCH_INFRA_ERROR`, `4` `INDEX_CHECKSUM_MISMATCH`). [Kiểm tra nhanh](artifacts/wp12/same-rev-smoke.json) đạt. |
| 8 hành trình trình duyệt (VI & EN) | [Luồng tiếng Việt](artifacts/wp12/same-rev-e2e-vi.log) đạt cả 8 hành trình; [Luồng Copilot/AI tiếng Anh](artifacts/wp12/same-rev-e2e-en.log) đạt; toàn bộ 8 tệp `artifacts/verify/*/test-results.json` đều `passed`, `0` lỗi console và `0` lỗi axe-core WCAG 2.2 AA tự động. |
| 10 ảnh phát hành, Giám sát & Bảo mật | [10 ảnh Docker](artifacts/wp12/release-images-latest/summary.json) từ `infra/docker/*.Dockerfile` đều dựng lại sau sửa phân trang (52 giây) và chạy user non-root (`1000:1000` / `65534:65534`). [Giám sát](artifacts/wp12/obs-snapshot.json) đạt `10/10` unit test, `9/9` đích Prometheus `up`, `6` bảng điều khiển / `37` truy vấn (`trace_redaction`, `readiness`, `application_metrics` đạt), Core/AI giữ HTTP `200` khi tắt stack giám sát. [OSV](artifacts/wp12/osv-latest.log) `0` CVE trên 5 tệp khóa (`873` gói); `gitleaks dir` thoát `0` trên cả 20 thư mục nguồn theo dõi; [7 cổng CI/Plan](artifacts/wp12/plan-latest.log) và 14 test `release_gate` đều đạt. |
| Đánh giá độc lập & Bàn giao WP08–WP12 | `@reviewer` hoàn tất 5 báo cáo độc lập ([WP08](artifacts/wp08/independent-review.md)–[WP10](artifacts/wp10/independent-review.md) `PASS`, [WP11](artifacts/wp11/independent-review.md)–[WP12](artifacts/wp12/independent-review.md) `CONDITIONAL_PASS`) và đã lưu tài liệu bàn giao [20-wp08](docs/plan/20-wp08-handoff.md) đến [24-wp12](docs/plan/24-wp12-handoff.md). |

### Chưa làm xong (cổng bên ngoài và thẩm định con người)

1. **Hoàn tất AT-38 (bị chặn ngoài phạm vi máy cục bộ):** Còn thiếu `>= 100` ca ghép giả lập do con người biên soạn độc lập và `>= 30` mẫu chứng từ được thẩm định độc lập, đóng băng `datasets/manifests/frozen-test.sha256`, `evaluation/configs/release.yaml`, khóa API model thật (`MODEL_MODE=real`) và mã băm chấm điểm độc lập. `CALIBRATED_AUTO_ENABLED` giữ `false`, `full_ready` giữ `false`, và [kiểm tra phát hành](artifacts/wp12/preflight-live.err) tiếp tục chặn `--strict-release`.
2. **Giám sát sản xuất & truy vết ngoài:** Trong ảnh chụp [obs-snapshot.json](artifacts/wp12/obs-snapshot.json) còn 5 bảng điều khiển chưa có chuỗi dữ liệu (`Copilot p95 time to first token`, `Retrieval p95 duration`, `Policy safety regression · 1 means unsafe`, `Firing alerts`, `Failed trace exports per minute`); chưa kết nối Langfuse bên ngoài.
3. **Thẩm định thủ công, CI từ xa & triển khai cloud:** Còn thiếu đánh giá WCAG 2.2 AA thủ công bằng công nghệ hỗ trợ, CI từ xa trên GitHub cho SHA được push, và triển khai GCP/GKE thực tế (cần ủy quyền riêng).

## Bằng chứng theo hạng mục

| Phạm vi | Bằng chứng tại máy |
|---|---|
| WP05 · Chỉ mục danh mục | Khi số dòng vượt 500, worker cũ chỉ đọc trang đầu. [Bốn ca lỗi](artifacts/wp12/live-business-integration.log) dẫn đến kiểm tra lại phân trang. Worker mới đọc tối đa 200 dòng mỗi trang, theo con trỏ UUID và kiểm tra SHA-256 của toàn bộ SKU đang hoạt động. Core từ chối thay chỉ mục nếu mã băm thay đổi dù số lượng vẫn khớp. [11 ca kiểm thử](artifacts/wp12/paging-green.log), [5 ca tích hợp](artifacts/wp12/live-paging-wp05.log) và [khôi phục hai tổ chức](artifacts/wp12/paging-recovery.json) đều đạt. |
| WP08 · Nhập hàng và hóa đơn | [Nhập hàng](artifacts/wp08/at21-at22-receiving-and-over-receipt.log) theo hai đợt 12 và 8 hộp. [Đối soát](artifacts/wp08/at15-at25-at26-at27-at01-reconcile-and-rls.log) chặn Buyer với 403, cho phép Finance chấp nhận, giữ `paymentInitiated=false` và chặn đóng đơn khi còn hàng trả hoặc hóa đơn chưa xử lý. Cả 70 bảng trong phạm vi đều bắt buộc RLS. |
| WP09 · Copilot | [Kiểm thử công cụ](artifacts/wp09/receipt-live.log) bao phủ 10 công cụ và hai ngôn ngữ. [Quy tắc phân bổ](artifacts/wp09/allocation-edits.log) bảo vệ kho, mã hàng, phiên bản, quy cách, báo giá và số lượng trên đơn liên kết với yêu cầu mua. [Kiểm tra với API](artifacts/wp12/live-targeted.log) bao gồm phát lại yêu cầu xác nhận. |
| WP10 · Giao diện và báo cáo | [CSV và XLSX](artifacts/wp10/live-exports.log) kiểm tra quyền tải, bộ lọc, dấu mô phỏng và vô hiệu hóa công thức. [Trình duyệt tiếng Việt](artifacts/wp12/live-e2e.log) và [tiếng Anh](artifacts/wp12/browser-en-3776cf/journey.log) kiểm tra phát lại sự kiện, chuyển sang truy vấn định kỳ khi mất kết nối và xác nhận bản nháp ở 375 px. Kiểm tra khả năng tiếp cận tự động chưa thay thế đánh giá thủ công. |
| WP11 · Đánh giá | [Kiểm thử dữ liệu](artifacts/wp12/latest-data.log) đạt 224, bỏ qua 9. [So sánh tám phương pháp](artifacts/eval/comparison/da68cbff1f2c49569dfb4073bdbc10ba/manifest.json) dùng tập phát triển gồm 5.000 SKU, 10.000 báo giá và 12.000 dòng ghép. Trong 2.400 dòng kiểm thử, nhánh định danh đã xác minh ra 760 quyết định, không ghi nhận sai sót. Chỉ có 4 nhóm độc lập, cận dưới Clopper–Pearson một phía 95% là 47,29%. Kết luận `NOT_ELIGIBLE`. |
| WP12 · Vận hành | [Diễn tập khôi phục](artifacts/wp12/drills/103178eb40194ef3b038e27ea4969c72.json) trên schema 13 mất 625,625 giây, khớp 1.364 tệp, dựng lại hai chỉ mục và chạy lại hai tác vụ. Bản sao lưu đã tạo trước đó 481,76 giây. Cả 81 số dư kho khớp với 114 biến động. [Giám sát](artifacts/wp12/obs-snapshot.json) có 8 đích và 6 bảng điều khiển. [Năm lượt tải tệp](artifacts/wp12/live-worker-traces.log) được đối chiếu từ API qua bộ điều phối đến phản hồi của worker. [7 quy trình vận hành](docs/runbooks/) và [12 quyết định kiến trúc](docs/adr/) đã có trong dự án. |

## Tải thử và độ trễ

[Đo bằng k6](artifacts/wp11/load/49ecdf6cf83542208647034f5f437dad/k6-load-report.json) trong 45 phút 35 giây trên Docker 12 CPU, 7,36 GiB RAM, 427 SKU hiển thị và ba tài khoản giả lập. Cả 10.188 lượt đọc đều hợp lệ, không có lỗi HTTP hoặc phản hồi 429. Trong 84 mẫu giám sát, tổng số tác vụ nằm chờ cao nhất bằng 0. Giữa hai lần lấy mẫu vẫn có thể có tác vụ chờ.

| Giai đoạn | Lượt đọc/giây | Danh mục p95/p99 (ms) | Đơn mua p95/p99 (ms) | Tồn kho p95/p99 (ms) |
|---|---:|---:|---:|---:|
| 20 người dùng, 10 phút | 3,99 | 39,4 / 51,5 | 22,7 / 34,6 | 15,7 / 24,9 |
| 25 người dùng, 1 phút | 4,98 | 50,0 / 56,8 | 23,3 / 31,1 | 18,5 / 22,4 |
| 20 người dùng, 30 phút | 3,98 | 46,5 / 67,6 | 25,3 / 45,5 | 18,0 / 35,5 |

Mỗi người dùng nghỉ 5 giây giữa hai lượt. Máy cũng chạy kiểm thử mã và đánh giá ngoại tuyến trong thời gian đo. Kết quả áp dụng cho ảnh Core `56df4c4fcb15` trước khi dựng lại chức năng liên kết yêu cầu mua. Chưa đo giới hạn công suất hoặc tải đồng thời trên kho 5.000 SKU.

- [Trước tối ưu](artifacts/wp11/load/22cb617c950e4ea596b917fa8c297bee/matching.json) và [sau tối ưu](artifacts/wp11/load/fe7ef13bd1ee435385f4a534518ed79d/matching.json) trên 5.000 SKU, một truy vấn mỗi lần, 30 lần đo sau lần gọi đầu. P95 định danh giảm từ 279,573 xuống 25,960 ms. P95 truy xuất kết hợp giảm từ 2.327,338 xuống 639,767 ms. Dữ liệu nằm trong bộ nhớ. Phép đo này loại trừ mạng, PostgreSQL và Qdrant.
- [Đợt xử lý năm tệp](artifacts/wp11/load/9a3b73b9a67748d4b059ca6e4143ec39/workers.json) xác minh 300 dòng trong ba bảng tính. API nhận tệp sau 281–437 ms. Mỗi bảng tính hoàn tất sau 16,765–25,890 giây. Hai PDF ảnh chuyển sang kiểm tra thủ công vì chất lượng OCR. Đây là một đợt đo riêng, chưa đủ để suy ra p95 cho tệp thực tế.
- [Phương pháp và lệnh chạy lại](scripts/load/README.md) phân biệt tải đọc API, xử lý chứng từ và thời gian tính toán ghép mã.

## Xác minh vận hành tại máy

- [13 dịch vụ và kiểm tra nhanh](artifacts/wp12/live-paging.log) đạt sau khi sửa phân trang. [Lượt tích hợp sau sửa phân trang](artifacts/wp12/live-catalog-integration.log) đạt 32 ca cùng các kiểm tra nền về cô lập tổ chức, giao dịch và hợp đồng API. [Bảo mật](artifacts/wp12/live-security.log) có 9 ca và 12 kiểm tra con đạt. [Tiêm lỗi worker và broker](artifacts/wp12/live-faults.log) có 3 ca đạt. [8 hành trình trình duyệt](artifacts/wp12/live-e2e.log) đạt trong phạm vi được bật, còn một tiêu chí hoãn. Các lượt bảo mật, tiêm lỗi và trình duyệt đầy đủ chạy trước khi sửa phân trang.
- [Kiểm tra trace](artifacts/wp12/live-ai-traces.log) xác nhận các bước trích xuất, ghép mã và Copilot trong Tempo. Khi [địa chỉ nhận OTLP không phản hồi](artifacts/wp12/receiver-outage.log), giao dịch và nhật ký kiểm toán vẫn ghi thành công. [Nhật ký cảnh báo](artifacts/wp12/trace-recovery.log) ghi nhận sự cố truyền trace và trạng thái khôi phục. Chưa kết nối Langfuse bên ngoài.
- [Ảnh chụp tài nguyên](artifacts/wp12/snapshot.json) gồm CPU, bộ nhớ của 13 container và dung lượng hệ thống tệp của PostgreSQL trong Docker. Trong [37 truy vấn Grafana](artifacts/wp12/obs-snapshot.json), 34 có mẫu. Ba mục chưa có mẫu là độ trễ token đầu tiên, p95 truy xuất trực tiếp và hồi quy chính sách đã hiệu chỉnh. Dữ liệu ngoại tuyến dùng recall ở 10 ứng viên. Cận dưới 95% tính theo nhóm độc lập, khác với độ chính xác theo dòng. [Thử nghiệm lỗi ghi nhật ký](artifacts/wp12/business-rls-final.log) xác nhận giao dịch bị hủy và lỗi chỉ được đếm một lần.
- [Mười ảnh đóng gói](artifacts/wp12/release-images-latest/) dùng tài khoản không phải root. Kết quả dựng ảnh này có trước bản sửa phân trang. Chưa xuất bản ảnh hoặc triển khai. [Hướng dẫn giám sát](infra/observability/README.md) nêu rõ cách thu mẫu cục bộ và giới hạn của dữ liệu.

## Điều kiện phát hành còn mở

**AT-38** cần tối thiểu 100 ca ghép giả lập do con người biên soạn độc lập và 30 mẫu chứng từ được thẩm định độc lập theo [kế hoạch dữ liệu](docs/plan/golden-dataset-plan.md). Đã thu thập [60 ảnh công khai từ 30 mẫu Hyperbots](https://huggingface.co/datasets/hyperbots-inc/synthetic-varied-templates/tree/a69449e18a4e6b542c810fa189ddca66885bb612), giấy phép [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Kết quả trên ảnh gốc và ảnh suy giảm](artifacts/wp11/public-layouts/af4f62ce39194bf28a05353a97326ef3.json) kiểm tra khả năng từ chối an toàn. Các ảnh đã xem được tách khỏi tập kiểm thử kín. Chưa có bằng chứng thẩm định độc lập hoặc số đo độ chính xác OCR.

[Quy trình tiếp nhận](evaluation/README.md) kiểm tra nguồn gốc, phân tách nhóm, người duyệt và mã băm trước khi đóng băng tập kiểm thử và chấm điểm độc lập. Cổng [nghiêm ngặt](artifacts/wp12/preflight-live.err) vẫn chặn phát hành. [Danh sách nghiệm thu](docs/release-checklist.md) giữ AT-38 ở trạng thái chờ và `full_ready=false`. Không dùng kết quả stub để bật tự động phê duyệt. Triển khai, cung cấp bí mật thật và công bố vẫn cần ủy quyền riêng.

**Kiểm tra kỹ thuật.** [Lượt kiểm tra nền](artifacts/wp12/catalog-quality.log) sau sửa phân trang gồm Go race, 94 kiểm thử AI, 105 kiểm thử web và 12 kiểm thử hợp đồng. [Tạo lại hợp đồng](artifacts/wp12/latest-generate.log) khớp cả 34 tệp. [OSV](artifacts/wp12/osv-latest.log) không ghi nhận cảnh báo trong năm tệp khóa sau khi nâng `golang.org/x/net` lên 0.64.0. [Bảy kiểm tra kế hoạch và CI](artifacts/wp12/plan-latest.log), [18 kiểm thử cổng phát hành](artifacts/wp12/gate-regression.log) và [10 kiểm thử giám sát](artifacts/wp12/obs-snapshot-tests.log) đều đạt.

---

<details>
<summary>Bản bàn giao ban đầu lúc 21 giờ 35 ngày 13/12/2026, giữ để đối chiếu lịch sử</summary>

- **Ngày tổng hợp:** `2026-12-13` (giờ địa phương `21:35+07:00`)
- **Repository:** `D:/projects/buymed-project`
- **Nhánh tích hợp hiện tại:** `feat/full-release-wp03-wp12` (tách từ nền WP02 `d3fe62f`, giữ nguyên `main` tại `f6946e0`)
- **Commit gần nhất đã verify xong trọn vẹn:** `3e39e67` (**WP07** hoàn tất)
- **Commit mới nhất trên nhánh:** `0abcc2f` (**WP08** đóng băng OpenAPI contracts & ADR-0011)
- **Trạng thái hiện tại trong working tree:** Code **WP08** (DB migration `0008`, Go Core, TLA+, Next.js UI, Python/Playwright tests) đã được viết nhưng **chưa chạy migrate/build/test live trên Docker**; đồng thời có bộ **Data Pipeline / Eval (`data/`, `datasets/`, `evaluation/`)** đang ở trạng thái uncommitted/untracked trong working tree.

---

## 1. Tóm Tắt Nhanh (Executive Summary)

| Hạng mục | Đã hoàn thành / Đã đo (`measured`) | Chưa xong / Còn thiếu |
|---|---|---|
| **Work Packages (WP01–WP12)** | **WP01 – WP07** hoàn tất, đã test real-stack, qua **Independent Review (`PASS`)** và commit | **WP08** (mới xong contract + viết code chưa test/commit), **WP09**, **WP10**, **WP11**, **WP12** |
| **Readiness Findings (`R4`–`R7`)** | **R4, R5, R6, R7** đã sửa & commit (`4827a32`), `release_gate.py self-test` PASS (`14/14`) | Cần giữ tương thích khi tích hợp thêm `WP11` / `WP12` |
| **PostgreSQL Tables (Spec §5.3: 66 bảng)** | **52 bảng FORCE RLS** đã migrate & test (`0001`–`0007`) + `users` (tổng 53); `0008` thêm **11 bảng** (đã pass `rls_ddl_lint.py`, chưa migrate) -> 64 bảng | **7 bảng chưa có** (`copilot_threads`, `copilot_messages`, `copilot_tool_runs`, `action_proposals`, `report_exports`, `eval_runs`, `eval_results`) + cần đối soát 2 tên bảng (`source_allocations` vs `sourcing_allocations`, `po_approvals` vs `po_approval_steps`) |
| **Acceptance Scenarios (`AT-01`–`AT-40`)** | Đã đóng **WP01–WP07** (chỉ còn **17 dòng `pending_wp`** trong [docs/release-checklist.md](file:///D:/projects/buymed-project/docs/release-checklist.md)) | **17 dòng `pending_wp`**: 9 dòng WP08 (`AT-01` WP08, `AT-15` invoice, `AT-21..AT-27`), 4 dòng WP09 (`AT-28..AT-30`, `AT-36`), 2 dòng WP10 (`AT-35`, `AT-40`), 1 dòng WP11 (`AT-38`), 1 dòng WP12 (`AT-37`) |
| **End-to-End Journeys (`verify-pharmamatch`)** | **5/8 journey đã chạy thật & PASS** (`auth-and-tenant-isolation`, `catalog-and-indexing`, `document-ingestion-ocr`, `entity-resolution-review`, `procurement-sourcing-approvals`) | **Journey 6, 7, 8 chưa hoàn chỉnh**; `manifest.json` hiện đang gây lỗi `preflight.py` do gộp tên card `06-receiving-inventory-reconciliation.md` thay vì tách `06-receiving-lots-inventory.md` & `07-three-way-invoice-reconcile.md` |
| **ADRs (`0001`–`0012`)** | Đã có **11/12 ADR** (`0001`–`0004`, `0006`–`0012`) | Thiếu **1 ADR**: `0005` (ví dụ `0005-copilot-bounded-tool-execution.md` cho WP09) |
| **Operational Runbooks** | Chưa có | Thiếu **7/7 runbooks** trong `docs/runbooks/` (WP12) |
| **Observability & Infra (`infra/`)** | `compose.yaml` + `.github/workflows/{ci,evaluation,deploy}.yml` đã có | Thiếu thư mục `infra/` (OTel/Prometheus/Grafana dashboards + alerts, Terraform, K8s/GKE overlays, 10 Dockerfiles chuẩn release), thiếu `scripts/{backup,restore,smoke}` (WP12) |
| **AI Golden Dataset & Evaluation (WP11)** | Có bộ **smoke/dev** trong `datasets/`, `data/`, `evaluation/` (`release_eligible: false`, `CALIBRATED_AUTO_ENABLED=false`) | Chưa có full release config (`evaluation/configs/release.yaml`), `evaluation/scripts/run_sealed.py`, `datasets/manifests/frozen-test.sha256`, chưa chạy 8-variant full eval (`AT-38`) & load test (`make load`) |
| **Trạng thái Runtime hiện tại** | — | **Docker Compose (`pmwp01`, 13 containers) đang `Exited (255)`** sau server restart (`docker info` chưa lên); `verify_plan_and_cicd.py` đang `6/7 PASS, 1 FAIL` do lỗi `manifest.json` nói trên |

---

## 2. Chi Tiết Những Phần Đã Làm Được (`WP01` – `WP07` + `R4`–`R7`)

### 2.1. Các Commit Đã Chốt & Xác Thực Trên `feat/full-release-wp03-wp12`
1. **WP01 & WP02 (Nền tảng & Danh mục — `d3fe62f`):**
   - Multi-tenant OIDC (Keycloak), BFF server-side token session (`apps/web/server/identity/`), PostgreSQL 16 `FORCE ROW LEVEL SECURITY` + `SET LOCAL ROLE pharmamatch_app`, RBAC, Idempotency (`If-Match` + `Idempotency-Key`), Append-only `audit_events`.
   - Catalog SKUs, revisions, components, pack levels, verified identifiers, suppliers, offers, resumable bulk CSV/XLSX import, Linters Layer 02 (`rls_ddl_lint.py`, `go_boundaries.go`, `py_ast_guard.py`, `web_token_guard.mjs`).
2. **Stage 0 & Readiness R4–R7 (`2f76081`, `4827a32`):**
   - Khắc phục lỗi proxy host (`HTTP_PROXY=127.0.0.1:60551`) bằng `NO_PROXY=127.0.0.1,localhost` trong [dev.ps1](file:///D:/projects/buymed-project/scripts/wp01/dev.ps1) và [local.py](file:///D:/projects/buymed-project/scripts/wp01/local.py).
   - Khắc phục xong **R4, R5, R6, R7** trong [release_gate.py](file:///D:/projects/buymed-project/scripts/ci/release_gate.py), [preflight.py](file:///D:/projects/buymed-project/scripts/ci/preflight.py), [evaluation.yml](file:///D:/projects/buymed-project/.github/workflows/evaluation.yml), [deploy.yml](file:///D:/projects/buymed-project/.github/workflows/deploy.yml). `release_gate.py self-test` hiện **PASS 14/14**.
3. **WP03 — Xử lý bất đồng bộ bền vững & Quarantine Scanner (`dcaf3da`, `74b739a`):**
   - **6 bảng RLS** (`documents`, `document_pages`, `jobs`, `job_attempts`, `file_scan_results`, `outbox_events` -> 30 FORCE RLS), helpers `SECURITY DEFINER` (`pm_due_tenants`, `pm_job_tenant`, `pm_document_tenant`) không dùng `BYPASSRLS`.
   - Go Dispatcher (`cmd/dispatcher`), strict fencing `lease_until > clock_timestamp()` (`409 STALE_FENCE` kể cả trước khi reconciler chạy), MinIO private streaming + HMAC capability URLs (`internal/storage`), SSE `/api/v1/events`, mô hình TLA+ (`formal/tla/JobOutboxLeaseFencing.tla`).
   - Celery `worker-scan` (Redis `broker`, `task_acks_late=True`) + sandbox quét file cô lập không mạng/không credential (`sandbox_scanner.py`: EICAR, zip-bomb, macro OOXML, PDF JS/OpenAction/Launch/EmbeddedFile, pixel-bomb).
   - Kết nối UI `/documents`, `/operations/jobs`, `/api/events`.
   - **Đã chứng minh live (`PASS`):** `AT-06`, `AT-31` (`SIGKILL` worker + post-commit replay), `AT-32` (`409 STALE_FENCE` + broker `FLUSHDB` redrive), `AT-01` (documents/URLs/SSE), [independent-review.md](file:///D:/projects/buymed-project/artifacts/wp03/independent-review.md) (**PASS**), handoff [15-wp03-handoff.md](file:///D:/projects/buymed-project/docs/plan/15-wp03-handoff.md).
4. **WP04 — Xử lý tài liệu AI, OCR Router & Ngân sách Token (`f853342`, `de0fcf6`):**
   - **7 bảng RLS** (`document_runs`, `document_artifacts`, `document_headers`, `extracted_rows`, `row_revisions`, `ai_daily_budgets`, `ai_usage_events` -> 37 FORCE RLS).
   - Contract `DocumentIR v1` ([contracts/schemas/document-ir.v1.json](file:///D:/projects/buymed-project/contracts/schemas/document-ir.v1.json)).
   - Pipeline `worker-extract`: CSV/XLSX `openpyxl(read_only=True, data_only=True)` chống thực thi công thức, router PDF native / scanned OCR / mixed / ảnh xoay (`90/180/270`), evidence anchors (`bboxMilli`/cellRef), gắn cờ prompt-injection (`AT-30` doc), `ModelGateway` giữ chỗ ngân sách nguyên tử theo ngày & bounded `<=1` repair / `<=1` fallback (`AT-33`).
   - Kết nối UI 3 cột tại `/documents/:id` + bảng AI Usage tại `/operations/jobs`.
   - **Đã chứng minh live (`PASS`):** `AT-04`, `AT-05`, `AT-30` (doc), `AT-33`, [independent-review.md](file:///D:/projects/buymed-project/artifacts/wp04/independent-review.md) (**PASS**), handoff [16-wp04-handoff.md](file:///D:/projects/buymed-project/docs/plan/16-wp04-handoff.md).
5. **WP05 — Đối khớp Dược phẩm Lai & 11 Cổng Định danh (`a5a0858`, `bee2672`):**
   - **4 bảng RLS** (`catalog_index_generations`, `match_runs`, `match_candidates`, `match_decisions` -> 41 FORCE RLS).
   - **221/221 vector kiểm thử chéo Go/Python** ([contracts/identity-rules/gate-test-vectors.jsonl](file:///D:/projects/buymed-project/contracts/identity-rules/gate-test-vectors.jsonl)) cho 11 cổng định danh cứng `G01`–`G11`, kiểm tra độc lập cả trong Go (`VerifyAllGates` / `VerifyRowAgainstSKUFromSQL`, trả `422 MATCH_POLICY_MISMATCH`) và Python (exact `Decimal` + Hypothesis).
   - `worker-match`: nhánh exact verified ID (`AT-07`, 0 vector/LLM calls), 4 nhánh retrieval (BM25 + dense BGE-M3 Qdrant lọc `tenant_id` + fuzzy tiếng Việt không dấu + RRF `k=60` + cross-encoder), đánh index Qdrant theo thế hệ (`AT-34` giữ nguyên thế hệ cũ khi đứt/lệch count), chặn tuyệt đối auto-match khi `CALIBRATED_AUTO_ENABLED=false` hoặc thiếu dữ liệu/sai hàm lượng (`500 vs 650 mg`).
   - Kết nối UI Match trace & Catalog Index status/rebuild.
   - **Đã chứng minh live (`PASS`):** `AT-07`–`AT-11`, `AT-34`, `AT-01` (Qdrant), `catalog-and-indexing (wp05-index)` & `document-ingestion-ocr (full)`, [independent-review.md](file:///D:/projects/buymed-project/artifacts/wp05/independent-review.md) (**PASS**), handoff [17-wp05-handoff.md](file:///D:/projects/buymed-project/docs/plan/17-wp05-handoff.md).
6. **WP06 — Trung tâm Duyệt Con người / HITL Review Center (`f03c1f9`, `dca51b4`):**
   - **2 bảng RLS** (`review_tasks`, append-only `review_actions` với trigger chống sửa/xóa -> 43 FORCE RLS).
   - Claim lease 15 phút + CAS `If-Match` (`409 CLAIM_CONFLICT` `AT-12`), `INV-14` cấm ghi đè cổng cứng (`422 HARD_GATE_CONFLICT` kiểm trực tiếp từ SQL), sửa OCR thành immutable `row_revision + 1` rồi rematch (`AT-13`), loại bỏ dòng / chặn apply khi chưa xử lý hoặc bị loại hết (`AT-14`), apply báo giá sang `offer_revisions` không trùng lặp (`AT-15` quote slice), chặn thành viên bị thu hồi quyền ngay trong tx (`AT-36`).
   - Kết nối UI 3 pane `/review` & `/review/:taskId`.
   - **Đã chứng minh live (`PASS`):** `AT-12`, `AT-13`/`INV-14`, `AT-14`, `AT-15` (quote), `AT-36` (reviewer), `entity-resolution-review (wp06-review)`, [independent-review.md](file:///D:/projects/buymed-project/artifacts/wp06/independent-review.md) (**PASS**), handoff [18-wp06-handoff.md](file:///D:/projects/buymed-project/docs/plan/18-wp06-handoff.md).
7. **WP07 — Mua sắm, Tìm nguồn, Phê duyệt SoD & Gửi đơn Mô phỏng (`49fcb3f`, `3e39e67`):**
   - **9 bảng RLS** (`purchase_requests`, `purchase_request_lines`, `sourcing_plans`, `sourcing_allocations`, `purchase_orders`, `po_revisions`, `po_lines`, `po_approval_steps`, `dispatch_attempts` -> 52 FORCE RLS).
   - Apply `PURCHASE_LIST` tạo `purchase_requests` (`AT-15` slice), split sourcing (`AT-16`), khóa `FOR UPDATE` theo thứ tự UUID chặn over-allocation đồng thời (`AT-17`), tính toán tiền **số nguyên VND** không dùng float, `po_revisions` bất biến + `snapshot_hash` + Separation of Duties (chặn tự duyệt `403`, từ `>= 20.000.000 VND` bắt buộc 2 người duyệt khác nhau `AT-18`), vô hiệu hóa duyệt khi sửa PO hoặc báo giá nguồn hết hạn (`AT-19`), `SimulationSupplierAdapter` chỉ tạo mã giả lập `SIM-PO-*` và reconcile timeout không trùng (`AT-20`).
   - Kết nối UI `/purchase-requests`, `/purchase-orders`, `/approvals` kèm banner `SIMULATION - no real supplier contacted`.
   - **Đã chứng minh live (`PASS`):** `AT-15` (purchase list), `AT-16`–`AT-20`, `AT-01` (PO), `procurement-sourcing-approvals (wp07-procurement)`, [independent-review.md](file:///D:/projects/buymed-project/artifacts/wp07/independent-review.md) (**PASS**), handoff [19-wp07-handoff.md](file:///D:/projects/buymed-project/docs/plan/19-wp07-handoff.md).

---

## 3. Hiện Trạng Chi Tiết Của WP08 (Đang Làm Dở)

- **Phần ĐÃ LÀM xong (chưa tích hợp/test hết):**
  - **Contracts (`0abcc2f` — đã commit):** `contracts/openapi/core.yaml` (24 operations WP08 + `SUPPLIER_INVOICE` apply), 4 event schemas, `docs/adr/0011-receiving-inventory-and-reconciliation.md`, generated Go/TS/Python clients, `test-contract` PASS (`9/9`).
  - **Database (`0008_receiving_inventory_invoicing.sql` — trong working tree):** 11 bảng FORCE RLS (`goods_receipts`, `inventory_lots`, `receipt_lines`, `stock_balances`, `stock_movements` bất biến, `inventory_adjustments`, `inventory_returns`, `supplier_invoices`, `invoice_lines`, `invoice_allocations`, `reconciliation_issues`). Đã pass `rls_ddl_lint.py` (0 lỗi).
  - **TLA+ (`formal/tla/ProcurementStockLedger.tla` & `.cfg` — trong working tree):** Đã viết model kiểm tra sổ kho & nhận hàng.
  - **Go Core (`services/core/internal/{receiving,inventory,invoicing}`, `apply.go`, `orders.go`, `master.go`, `tenant.go`):** Đã viết toàn bộ logic nghiệp vụ; đã chạy `go_boundaries.go` (0 lỗi), `golangci-lint run ./...` (**0 issues**), `go test -race` PASS cho `invoicing`, `procurement`, `review` (`receiving` và `inventory` hiện chưa có file `*_test.go` unit test riêng).
  - **Next.js Web (`apps/web/components/fulfillment/*`, `fulfillment-ui.test.ts`):** Đã nối toàn bộ routes `/receiving`, `/receipts`, `/inventory`, `/invoices`, nút `Close PO`, modal `SUPPLIER_INVOICE` apply, SSE listeners. Đã PASS `vitest` (**18/18 files, 103/103 tests**), `typecheck`, `lint` (`web_token_guard`), `next build`.
  - **Tests (`tests/integration/test_wp08_receiving_inventory_invoicing.py`, `.agents/skills/verify-pharmamatch/scripts/supply_chain.ts`):** Đã viết test suite WP08 (`ruff` & `tsc` pass).
- **Phần CHƯA LÀM của WP08 (cần làm tiếp để đóng WP08):**
  1. **Sửa lỗi `preflight.py` / `verify-pharmamatch/manifest.json`:** `preflight.py:25-34` bắt buộc tách đúng tên 2 cards `06-receiving-lots-inventory.md` và `07-three-way-invoice-reconcile.md` (hiện đang gộp thành `06-receiving-inventory-reconciliation.md` làm `preflight.py` và `verify_plan_and_cicd.py` bị FAIL).
  2. Cập nhật `scripts/wp01/stack.py` (`recovery()` 52 -> **63 FORCE RLS tables**, hook `test_wp08_receiving_inventory_invoicing.py`) & `scripts/wp01/checks.py` (`supply_chain.ts`).
  3. Khởi động lại Docker Desktop, rebuild `core` & `web`, chạy `up`, `migrate` (v8), `seed`, `recovery`, `lint`, `test`, `test-contract`, `test-integration` (`AT-15` closeout, `AT-21`–`AT-27`, `AT-01`), `test-security`, `test-faults`, `test-e2e`.
  4. Lưu bằng chứng `artifacts/wp08/*`, `artifacts/verify/{receiving-lots-inventory,three-way-invoice-reconcile}/`, chạy **Independent Review** (`artifacts/wp08/independent-review.md`), cập nhật `docs/release-checklist.md` (đóng 9 dòng WP08 còn lại) + `docs/plan/20-wp08-handoff.md`, rồi commit WP08.

---

## 4. Những Phần Chưa Làm (`WP09` – `WP12` & Dọn Dẹp Kiến Trúc)

### 4.1. WP09 — AI Procurement Copilot (`0%` đã làm)
- **Database (`0009_copilot.sql`):** Chưa có 4 bảng `copilot_threads`, `copilot_messages`, `copilot_tool_runs`, `action_proposals`.
- **Contracts & ADR:** Chưa có 10 tool JSON schemas (`contracts/schemas/tools/*.json`), endpoints `/copilot/*` trong `core.yaml`/`internal.yaml`/`ai.yaml`, `docs/adr/0005-copilot-bounded-tool-execution.md`, và `CopilotActionProposal.tla`.
- **AI Service (`services/ai`):** Chưa có bounded LangGraph graph (`<=3` steps, `<=6` tools, `<=2` parallel, 45s timeout, token cap), streaming SSE, evidence citations, và defense trước prompt injection trong chat.
- **Go Core:** Chưa có RBAC/RLS tool execution gateway và cơ chế `ActionProposal` (TTL 5 phút, `409 PROPOSAL_STALE`, confirm tối đa 1 `DRAFT` PO, thu hồi quyền khi proposal đang mở `AT-36`, double-confirm idempotency `AT-39`).
- **Web UI:** `/copilot` hiện vẫn là route demo (`<Insights />`), chưa nối vào `<Shell>` cho chế độ `!session.demo`.
- **Tests & E2E:** Chưa có `tests/integration/test_wp09_copilot.py` (`AT-28`, `AT-29`, `AT-30`, `AT-33`, `AT-36`, `AT-39`) và verify card `08-procurement-copilot-and-ai-ops.md`.

### 4.2. WP10 — Hoàn Thiện Toàn Bộ Frontend, Reports, Exports, i18n & Accessibility (`0%` riêng cho WP10)
- **Database (`0010_reporting_exports.sql`):** Chưa có bảng `report_exports`.
- **Connected UI còn sót trên `apps/web/components/client.tsx`:** Hiện mới nối 8 nhóm route (`/catalog|suppliers|offers`, `/documents`, `/review`, `/purchase-requests|purchase-orders|approvals`, `/receipts|receiving|inventory|invoices`, `/operations/jobs`). Các route sau trong `!session.demo` **vẫn rớt về trang tóm tắt/Foundation hoặc demo**:
  - `/dashboard` (Tổng quan KPI từ dữ liệu thật)
  - `/reports` (`/reports/procurement`, `/reports/ai-quality`) & `/exports` (export bất đồng bộ có watermark và chống formula injection `AT-35`)
  - `/audit` (Audit log viewer nối Core `/api/v1/audit-events`)
  - `/operations/evaluations` (hiển thị kết quả M09 eval)
  - `/copilot` (nối ở WP09)
- **UX & Resilience (`AT-40`):** Cần hoàn thiện kiểm tra SSE `Last-Event-ID` reconnect + fallback polling, xóa sạch cache/SSE khi switch org/Back, kiểm responsive `375px..1920px` + WCAG 2.2 AA và full i18n VI/EN cho toàn bộ các trang mới.

### 4.3. WP11 — Golden Dataset, AI Evaluation & System Verification (`~35%` đã có ở mức Smoke/Data Pipeline)
- **Đã có sẵn trong working tree (chưa commit, là bộ Data Pipeline/Eval):**
  - `data/` (105 files: Python ingestion, Dagster `dp_warehouse_publish.py`, dbt models & tests, BI queries/DAX).
  - `datasets/` (`synthetic-dev.json` 80 SKUs / 160 matching cases / 20 copilot, `documents=0`, `ocr_pages=0`, `release_eligible: false`).
  - `evaluation/` (`configs/smoke.yaml`, `scripts/run_eval.py`, `scripts/report.py`), `artifacts/data/development-v3/` (957 files), `artifacts/eval/18ca84afdd56412d881b419cfd7c2ccd/` (chỉ là kết quả `smoke` nhỏ).
- **Chưa làm của WP11:**
  - `0011_evaluation.sql`: 2 bảng `eval_runs`, `eval_results` trong Core DB + API `/api/v1/eval/runs`.
  - Mở rộng `datasets/` đạt quy mô full Golden Dataset (5k SKUs, 10k offers, 12k matching rows w/ `>=25%` hard negatives, 250 docs, 300 OCR pages, 200 Copilot, 50 workflows) với group-disjoint split `50/15/15/20` và khóa `datasets/manifests/frozen-test.sha256` + `test_split_leakage.py` PASS toàn phần.
  - Tạo `evaluation/configs/release.yaml` và `evaluation/scripts/run_sealed.py` (hiện `preflight.py` báo `has_eval_full: false`), chạy full 8-variant evaluation (`AT-38`, ghi nhãn trung thực `MODEL_MODE=stub`, giữ `CALIBRATED_AUTO_ENABLED=false`).
  - Chạy đầy đủ `make test-security`, `make test-faults` (bao gồm các kịch bản WP04–WP10), và `make load` (k6/locust benchmark p95/throughput).
  - Đối soát 2 tên bảng thiếu trong `db/migrations` so với spec §5.3 (`source_allocations` vs `sourcing_allocations`, `po_approvals` vs `po_approval_steps`) nếu script kiểm tra strict yêu cầu đúng tên bảng.

### 4.4. WP12 — Observability, Infrastructure, Backup/DR, Runbooks & Final Gate (`~5%`)
- **Observability:** Chưa có `infra/observability/` (OpenTelemetry Collector, Prometheus scrape/13 alert rules, 6 Grafana dashboards, Langfuse redaction + outage resilience test).
- **Dockerfiles & K8s/Terraform (`infra/` hiện MISSING):** Chưa có bộ 10 non-root `infra/docker/*.Dockerfile` chuẩn staging/prod (hiện chỉ có Dockerfile dev ở `services/*` và `apps/web`), Terraform (`infra/terraform/`), Kustomize (`infra/k8s/base` + `overlays/staging` để chạy `release_gate.py verify-rendered` theo R7).
- **Backup, Restore & Smoke (`scripts/{backup,restore,smoke}` hiện MISSING):** Chưa có drill `AT-37` (pg_dump + MinIO restore + rebuild Qdrant + đối soát job/stock + `make smoke`).
- **Tài liệu & Cổng phát hành:**
  - Thiếu **7/7 Operational Runbooks** (`docs/runbooks/`).
  - Thiếu **1 ADR** (`0005`) để đủ bộ 12 ADRs (`0001`–`0012`).
  - `docs/release-checklist.md` còn **17 dòng `pending_wp`** (phải = `0`).
  - `.agents/skills/verify-pharmamatch/manifest.json` cần đủ **8/8 features** với scope `"full"` và `full_ready: true`, chạy `pnpm verify all`.
  - Chưa chạy được cổng cuối: `preflight.py --strict-release`, `verify_plan_and_cicd.py` (`7/7`), toàn bộ `make lint test test-contract test-integration test-security test-faults test-e2e smoke`, `deslop`, và **Independent Final Review** (`artifacts/wp12/independent-review.md`).

---

## 5. Rủi Ro / Giới Hạn Ngoài Phạm Vi Code Local (`measured`)

1. **Docker Desktop & Quota hiện tại:**
   - 13 containers của `pmwp01` đang ở trạng thái `Exited (255)` do host restart; cần bật lại Docker Desktop trước khi chạy WP08.
   - Quota model Gemini của swarm hiện ở `0%` (reset `2026-12-14T11:41:51Z`), còn nhóm `claude-*` trả về HTTP `429` trên host.
2. **Giới hạn ngoài môi trường local (không tự giả lập/vượt rào):**
   - `gh auth status` báo token GitHub đã hết hạn -> **Hosted CI / PR remote gate** chưa thể kiểm tra trên GitHub.
   - Không có `OPENAI_API_KEY` -> evaluation local chạy ở `MODEL_MODE=stub` (`CALIBRATED_AUTO_ENABLED=false`), không được báo cáo thành kết quả real LLM/embedding.
   - Triển khai cloud thật (`terraform apply` / GKE deploy) nằm ngoài phạm vi thực thi local.

---

## 6. Lộ Trình Khuyến Nghị Để Chạy Tiếp Không Mất Công Sức

1. **Bước 1 (Khôi phục ngay):** Bật lại Docker Desktop -> xử lý riêng lỗi `verify-pharmamatch/manifest.json` (tách feature `06-receiving-lots-inventory` và `07-three-way-invoice-reconcile` khớp `preflight.py`) + xử lý cẩn thận nhánh Data Pipeline đang uncommitted trong working tree (tách commit riêng hoặc giữ sạch không trộn lẫn).
2. **Bước 2 (Đóng WP08):** Update `stack.py`/`checks.py` -> rebuild `core` & `web` -> chạy migrate v8 + full test suite WP08 (`AT-15`, `AT-21`–`AT-27`, `AT-01`) -> Independent Review WP08 -> commit WP08.
3. **Bước 3 (WP09 -> WP10):** Làm Copilot (`0009`, LangGraph, ActionProposal TTL 5m) rồi hoàn thiện toàn bộ Frontend (`/dashboard`, `/reports`, `/exports`, `/audit`, `/evaluations`, i18n, a11y).
4. **Bước 4 (WP11 -> WP12):** Hoàn thiện bảng `eval_runs`/`eval_results` (`0011`), chốt dataset/eval full (`release.yaml`, `run_sealed.py`, `frozen-test.sha256`), dựng `infra/` + `docs/runbooks/` + `scripts/{backup,restore,smoke}`, diễn tập `AT-37`, đưa `docs/release-checklist.md` về `0` pending và chạy `preflight.py --strict-release`.

</details>
