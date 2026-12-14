# PharmaMatch · Kế hoạch tích hợp Data Pipeline và Golden Dataset

**Đề xuất ngày 13/12/2026**

Giữ WP04 chạy. Bắt đầu phần dữ liệu của WP11 ngay, song song với quản trị nguồn DP01 và phần xử lý lô độc lập của DP02. Khóa cách chia tập trước khi WP05 điều chỉnh ngưỡng. Sau WP10 mới đóng WP11, phối hợp kiểm AT-37 sớm với WP12 để mở cổng kiểm tra chung. DP06 chốt bằng chứng sau WP12.

| Cần làm gì | Đọc ở đâu |
|---|---|
| Giao việc cho nhóm đang làm WP04 | Mục 2 và 3 dưới đây |
| Tạo bộ chuẩn, chặn rò rỉ và đo đúng 17 chỉ số | [Quy trình Golden Dataset](golden-dataset-plan.md) |
| Viết test trước, kiểm tra từng gói và xác định khi nào được chốt | [Ma trận DAT, DQ và 6 hành trình](data-pipeline-acceptance.md) |

Đây là kế hoạch triển khai. Các đường dẫn đầu ra, cờ mong đợi và ngưỡng trong các mục sau là yêu cầu tương lai. Kết quả đã quan sát chỉ được nêu kèm nguồn hoặc phép kiểm tra. Chưa có phê duyệt mở rộng quyền dữ liệu hay phát hành.

## 1. Điểm xuất phát và phạm vi

**Đã kiểm tra trên nhánh `feat/full-release-wp03-wp12` tại `f853342` cùng các thay đổi WP04 chưa commit.** Đặc tả `docs/spec-data-pipeline.md` v1.0.0 là bản đề xuất đang nằm ngoài Git tại thời điểm kiểm tra. SHA-256 của bản đã đọc là `e9af882c8fd7dee9d6d528072a1a94415b5ed4661ed6edb1d00729c14d7dc15b`. Khi bàn giao sang worktree khác, đối chiếu bản này. Nếu thiếu, dùng bản gốc từ chủ dự án, không tự dựng đặc tả. Khi tiếp nhận, đưa nguyên bản đã duyệt vào quản lý phiên bản cùng checksum riêng.

| Bằng chứng | Hệ quả với thứ tự làm |
|---|---|
| [WP02](14-wp02-handoff.md), [WP03](15-wp03-handoff.md) có bằng chứng local. WP03 tại `74b739a`, WP04 đã khóa OpenAPI và DocumentIR, phần chạy còn đang sửa. | Có thể xây hợp đồng và fixture. Chưa đóng tích hợp tài liệu DP02 hay coi WP04 đã đạt. |
| `contracts/identity-rules/shared-test-vectors.jsonl` có 6 dòng, `policy-v1.json` định nghĩa luật. Log `artifacts/wp03/at06-quarantine-rejections.log` ghi 4 tệp sạch, 13 tệp bị chặn. | Dùng lại làm kiểm thử hồi quy. Số hàm sinh mẫu trong `tests/wp03_helpers.py` không đo số ca chuẩn được gán nhãn. |
| Chưa có `data/`, `datasets/`, `evaluation/`, `compose.data.yaml`. [Makefile](../../Makefile) chưa có `dataset`, `eval`, `eval-report`, `load` hay `dp-*`. [Preflight](../../scripts/ci/preflight.py) trả ba cờ `has_eval_data/smoke/full` đều false. | Mở gói dữ liệu trước. Không tạo file đánh dấu giả để bật CI. |
| [Checklist](../release-checklist.md) và preflight nghiêm ngặt còn **37 dòng** `pending_wp` gồm cả các phần của cùng AT. Thiếu M09 đầy đủ và bộ xác minh 8 hành trình. | Dùng checklist thực tại mỗi SHA. Con số 41 trong đặc tả là mốc cũ. R4-R7 đã được sửa local tại `4827a32`, cần kiểm lại khi nối runner. |

**Thứ tự thẩm quyền.** [Quy tắc dự án](../../AGENTS.md), [spec gốc](../spec%20(5).md), [thiết kế](../design%20(2).md), [roadmap](03-work-packages-execution-roadmap.md), [quy tắc kiểm định](05-verification-and-recheck-loop.md) và [CI](06-cicd-and-devops-blueprint.md) vẫn chi phối WP. Giữ nguyên bốn đầu vào và `scripts/ci/original-inputs.sha256`. Phần mở rộng cần chủ dự án chấp thuận phạm vi và đồng bộ chỉ dẫn qua ADR riêng trước khi dùng nguồn thật. Đoạn lệnh ở §17 của đặc tả mới là hướng dẫn cho giai đoạn triển khai sau phê duyệt.

- **Hiện được phép** dùng synthetic, giao dịch mô phỏng, `MODEL_MODE=stub`, `CALIBRATED_AUTO_ENABLED=false`. Chạy local không gọi nguồn thật hay dịch vụ trả phí. Bất kỳ ghi nghiệp vụ nào cũng qua Go, kiểm quyền hiện tại và xác nhận của con người theo luồng sản phẩm.
- **Sau khi được phép riêng** mới xét từng nguồn, từng thao tác, người gán nhãn độc lập, mô hình thật, Power BI trên dữ liệu được duyệt, hosted CI, cloud và phát hành. Việc được xem một trang chưa đủ quyền tải, xử lý, chuyển model, phân phối hoặc demo.
- **Ngoài phạm vi** gồm gửi PO, thanh toán, EDI, vận tải, hóa đơn thuế và kế toán thật, FEFO xuất kho, SSO/billing đa doanh nghiệp, tư vấn hay thay thế thuốc. Không dùng kết quả DP làm chứng nhận pháp lý, dược lý, pentest độc lập hoặc chứng minh đủ điều kiện vận hành doanh nghiệp. Kế hoạch xử lý dữ liệu, kiểm định mô hình, phát hiện drift và chuẩn bị hạ tầng. Các nhu cầu ERP và kiểm toán trong nội dung đính kèm vẫn là công việc riêng.

## 2. Lệnh giao việc cho đợt đầu

> Tiếp tục WP04 theo nhánh hiện tại. Giao ba phạm vi dưới đây cho các worktree độc lập. Trước mọi thay đổi, chụp SHA, kiểm tra lại trạng thái và chốt chủ sở hữu file. Chạy bằng dữ liệu tổng hợp, không sửa dữ liệu hay dịch vụ của nhóm khác. Nếu bị chặn ở bước tích hợp, ghi điều kiện mở lại rồi lấy việc độc lập kế tiếp.

| Thứ tự và chủ trì | Đầu vào → sản phẩm bàn giao | Phép kiểm tra đầu tiên và điểm dừng |
|---|---|---|
| 0 · Lead tích hợp | Nhánh và checklist thực → bản đồ phụ thuộc, ngân sách máy, phiên bản hợp đồng, `docs/data/dp-execution-ledger.md`, `dp-release-checklist.md` cùng thư mục. Phân quyền sửa file chung. | Chạy lại preflight, kiểm tra checksum, ghi lỗi có sẵn. Chưa có quyền nguồn vẫn phân công được cả ba nhánh dưới. |
| 1A · WP11 cùng WP04 | Sáu vector, policy và DocumentIR → schema nhãn, seed, manifest tổng hợp nhỏ, test chia tập, fixture nối OCR và matching. | Cố tình cho cùng họ sản phẩm sang layout khác ở test, yêu cầu lỗi. Chạy lại hai lần sau khi tách đúng, cần cùng hash và chỉ bật `has_eval_data`. |
| 1B · DP01 cùng DP06 | Danh sách nguồn §3 → chính sách từ chối mặc định, schema receipt, 1 fixture mỗi schema, kế hoạch lấy mẫu, sơ đồ quyền. | Giả lập nguồn hết hạn phải bị chặn trước I/O. Nhập cùng byte hai lần được hai biên nhận và một đối tượng. Không tải tài liệu thật. |
| 1C · DP02 | Schema 1B đã chốt → metadata DB, bucket riêng, DAG chạy tệp tổng hợp có cấu trúc sau kiểm tra an toàn, snapshot Silver đầu tiên. | Ngắt trước commit và chạy lại. Đối soát số dòng, cursor, hash, quyền truy cập. Thiếu WP04 thì để phần DocumentIR chờ. |

Mốc xem xét đầu tiên là một luồng nhỏ có thể phát lại, không cần chờ đủ 12.000 dòng. Dùng cùng một bộ fixture có nhãn ẩn cho nguồn đăng ký giả, quyết định trúng thầu giả, bản đính chính, một RFQ và một báo giá mô phỏng riêng. Chỉ chia sẻ schema và dữ liệu phát triển. Không dùng bộ demo hay ca từng đưa cho nhà phát triển làm tập test kín.

**Phân quyền sửa file.** WP11 giữ `datasets/generator/`, `datasets/fixtures/`, `datasets/manifest.json`, manifest synthetic, `evaluation/`, `tests/eval/` và kết quả M09. DP01 giữ `datasets/sources/`. DP06 giữ riêng `datasets/manifests/real-world*/` và `real-world-manifest.json` sau khi được phép. DP02 giữ `data/migrations/`, `data/airflow/`, control, storage, processing, publication. DP03 giữ quality, identity, stewardship và serving/catalog. DP04 giữ `data/dbt/` và warehouse. DP05 giữ `data/bi/` và serving/analytics. DP06 giữ datasets, evaluation, monitoring, lineage trong `data/src/pharmamatch_data/` và `infra/data/`. Mỗi nhóm giữ test tương ứng.

Lead tích hợp là người duy nhất phối hợp thay đổi `Makefile`, lockfile chung, Compose, workflows, preflight, release gates, checklist và các hợp đồng liên nhóm. Mọi thay đổi API đi từ `contracts/openapi/` → `make generate` → kiểm tra drift → cài đặt ở WP sở hữu. Không sửa client sinh tự động. WP11 dùng lại `ai_usage_events` của WP04. Kiểm tra migration thực trước khi phân số mới. Tạo DATA-ADR-01…06 theo §13.2 lần lượt cho quyền, điều phối, xuất bản, định danh, kho dữ liệu và đánh giá. Mỗi ADR ghi phương án, phiên bản đã thử, giới hạn, cách quay lui và bằng chứng.

## 3. Thứ tự tích hợp và nghiệm thu

Sơ đồ biểu diễn điều kiện **chốt**. Các bước thử nghiệm độc lập ở mục 2 được bắt đầu sớm. Cổng gốc WP12 không phụ thuộc vào kết luận mở rộng DP06.

```mermaid
flowchart LR
  A["WP01-02"] --> B["WP03-04"] --> C["WP05-06"] --> H["WP07-08"] --> D["WP09-10"]
  A --> E["WP11 dữ liệu và smoke"]
  E --> F["WP11 nghiệm thu M09"]
  D --> F --> G["WP12 cổng gốc"]
  A --> P["DP01 nguồn"]
  P --> Q["DP02 xử lý lô"]
  B --> Q
  Q --> R["DP03 định danh"]
  C --> R
  R --> S["DP04 kho"]
  Q --> S
  S --> T["DP05 BI"]
  H --> S
  H --> T
  D -. "nếu có adapter" .-> T
  P --> U["DP06 kiểm định và vận hành"]
  R --> U
  S --> U
  T --> U
  F --> U
  G --> U
  U --> Z["Cổng mở rộng"]
  G --> Z
```

WP07/08 cấp sự kiện cho `fact_procurement_sim` và kiểm tách dữ liệu ở DP04/05. Có thể phát triển mart thầu độc lập trước đó. WP09/10 chỉ là điều kiện riêng của adapter lịch sử tùy chọn. DQ-15 được kiểm hai lần. DP04 đối soát nguồn với SQL để xuất Gold, DP05 chỉ công bố báo cáo khi đối chiếu BI với đúng Gold đạt. Trang AI ban đầu dùng dữ liệu thử có nhãn hoặc hiện trạng thái chờ. Sau WP11 và lần đo DP06, cập nhật bằng snapshot kết quả mới, chạy lại DAT-24/25/35 trước DAT-36. Không lấy điểm của lần chạy đang diễn ra làm đầu vào chính nó.

| Khi nhóm sản phẩm đến | Việc chốt cùng nhóm dữ liệu | Điều kiện trước khi chuyển giao |
|---|---|---|
| WP01-02 | Chốt ranh giới tenant và mẫu nhập Go. WP11 tạo catalog và seed có khóa ổn định. DP01 ghi nguồn. | Import trên tenant tổng hợp, không có đường vào SQL nghiệp vụ từ data, web hay Python. |
| WP03-04 | DP02 dùng đường quét và parser đã kiểm định. WP11 tách nhãn, bố cục và bằng chứng khỏi input. | AT-04…06, 31-33 theo phạm vi, DAT-11/12. Phân biệt native, scan, mixed, ảnh, lỗi budget và tệp độc hại. |
| WP05 | WP11 bật smoke. DP03 dùng chung G01…G11, catalog snapshot và phiên bản index. | AT-07…11, 34. Không điều chỉnh dựa trên holdout. Không lấy nhãn làm alias hoặc bỏ qua thuộc tính thiếu. |
| WP06 | DP03 chuyển ca mơ hồ sang review. DP06 thu bản sửa có nguồn chứng minh. | AT-12…15 theo phạm vi. Hai người cùng sửa chỉ một revision thắng. Dữ liệu sửa cần kiểm định riêng trước khi dùng cho train. |
| WP07-08 | Dùng giao dịch mô phỏng và sự kiện đã lược dữ liệu nhạy cảm trong bảng riêng. | AT-15…27 theo phạm vi. Đối chiếu PO, nhận hàng, hóa đơn. Tổng giá trúng thầu không đổi khi thêm giao dịch. |
| WP09-10 | WP11 bổ sung kịch bản Copilot và kiểm tra export. DP05 thử adapter đọc lịch sử nếu được chọn. | AT-28…30, 33, 35, 36, 39, 40 theo phạm vi. Hiển thị nguồn, kỳ, đơn vị, trạng thái và lý do từ chối. |
| WP11 | Sau khi WP04-10 tích hợp theo roadmap, chạy đánh giá đúng ứng viên, security, faults, load và Journey 8. | AT-38 và bằng chứng đủ điều kiện. Runner stub chỉ kiểm tra cơ chế. Chưa đóng AT-38 khi thiếu lần chạy được phép. |
| WP12 và DP06 | Kiểm tra AT-37, giám sát, khôi phục, điều kiện hosted, định danh artifact. Liên kết manifest WP và DP. | Xét cổng gốc độc lập. Cổng mở rộng còn cần DAT-01…36, DQ, 6 hành trình dữ liệu, nguồn thật, BI, benchmark, hạ tầng và phê duyệt. |

## 4. Luồng dữ liệu và hợp đồng cần khóa

### DP01 · Nguồn và quyền

1. `datasets/sources/registry.json` định danh nguồn và bản xét duyệt. Lưu chủ sở hữu, cách lấy, URL/host cho phép, định dạng, phạm vi, kỳ, quyền theo thao tác, thời hạn, bằng chứng, lưu giữ và lịch làm mới. Thiếu, hết hạn hoặc mâu thuẫn thì từ chối. Tách dữ liệu gốc, dẫn xuất, công bố demo và gửi model. Quyền hạn chế nhất đi theo dữ liệu dẫn xuất.
2. Trước hết dùng fixture. Sau khi phạm vi và quyền được phê duyệt, ưu tiên bản xuất chính thức thủ công gồm đăng ký DAV và nguồn công bố mua sắm độc lập. Đối chiếu thay đổi, gia hạn, thu hồi. Tách hồ sơ mời báo giá khỏi kết quả trúng thầu. BHXH, bệnh viện, nguồn tổng hợp và chứng từ đối tác còn cần kiểm chứng riêng. Không coi bản đăng lại là nguồn độc lập. MC-OCR chỉ bổ sung hóa đơn bán lẻ khi được phép.
3. Khóa schema, tham số, phân trang, ngân sách yêu cầu, phạm vi lịch sử và độ đầy đủ từng nguồn trước tự động hóa. Dừng khi 401/403, CAPTCHA hay điều khoản đổi. Chỉ thử lại có giới hạn cho timeout, 429, 5xx với Retry-After, backoff và jitter. Không theo URL từ nội dung tệp. Ghi receipt với SHA-256 byte gốc, nguồn, phương thức, thời điểm, người thực hiện, phiên bản quyền và kết quả. Không suy ra xóa từ danh sách thiếu.

### DP02 · Nhận, xử lý và xuất bản

- Tách `compose.data.yaml`, khóa phiên bản và digest, giới hạn CPU/RAM, volume và pool. Airflow có DB metadata riêng. PostgreSQL control riêng quản lý các bảng §4.3. Tài khoản, mạng và bucket MinIO tách khỏi nghiệp vụ. Phân quyền riêng raw, quarantine, dẫn xuất và evaluation. Chỉ fetcher có egress tới host đã duyệt, parser bị cô lập. Cấm dữ liệu cá nhân và secret trong Airflow Variables, XCom, metric và log. Airflow điều phối lô, chỉ truyền ID và URI manifest qua XCom. Go giữ job, outbox, lease, fence và retry nghiệp vụ. Không phát Celery trực tiếp.
- Lần lượt nối 10 DAG §5.1. Nhóm nguồn dùng `dp_source_discovery`, `dp_registration_ingest`, `dp_procurement_ingest`, `dp_document_ingest`. Nhóm xử lý dùng `dp_identity_resolution`, `dp_warehouse_publish`, `dp_catalog_proposals`. Nhóm vận hành dùng `dp_ml_dataset_build`, `dp_data_health`, `dp_replay_backfill`. Mặc định vô hiệu hóa tải thật, catchup rộng và import tự động. Lệnh tạo dataset yêu cầu phiên bản tường minh.
- Cách ly tệp trước mọi parser. Kiểm loại, kích thước, giải nén, nội dung nguy hiểm, dữ liệu cá nhân. Tự động quét PII và secret, kể cả nội dung sau trích xuất trong vùng cách ly. Nếu chưa xác định được đã khử nhận dạng, bắt buộc người duyệt trước chuyển tiếp. Bronze lưu byte bất biến có kiểm quyền. Với chứng từ tenant, sử dụng giao thức job Go đã cấp quyền và chờ trạng thái cuối. Với nguồn tham chiếu ngoài tenant, tái sử dụng thư viện quét và parser phiên bản hóa trong môi trường tách biệt. Không tự tạo membership. Thiếu đường an toàn thì dừng nhánh đó.
- Dùng [DocumentIR v1](../../contracts/schemas/document-ir.v1.json) với `sourceRowKey`, liên kết trường → evidence → checksum và trang/vùng hoặc sheet/ô. Không thực thi công thức. Định tuyến từng trang theo [ADR-0006](../adr/0006-document-extraction-and-budgets.md). Với luồng tenant, Go đặt trước và quyết toán token, tối đa một sửa schema và một fallback mỗi chunk. Hết ngân sách chuyển review. Không gửi tài liệu ngoài khi chưa có quyền.
- Silver ghi Parquet theo schema Arrow và các grain ở §4.4. Giữ `source_id`, `acquisition_id`, `content_sha256`, `source_record_key`, `record_hash`, `evidence_refs`, `observed_at`, phiên bản schema/parser và phân loại. Tách bản gốc, lần xuất hiện, khóa nghiệp vụ, revision và SKU. Ưu tiên ID dòng thầu gốc. Nếu thiếu, đối chiếu đơn vị ban hành, quyết định, lô, dòng và thuộc tính đã duyệt. Cùng quyết định đăng lại khác byte hoặc nơi đăng chỉ tính một lần. Không gộp theo tên hay giá. Khi chưa chắc, giữ từng quan sát và chuyển review trước khi cộng. Dòng sai có lý do. Phân biệt unknown, invalid, conflict, not_reported, not_applicable. Giờ UTC, ngày địa phương giữ nguyên. Lưu cả giá trị gốc và chuẩn hóa.
- Khóa `run_key` bằng DAG, nguồn/phạm vi, khoảng logic, tập manifest đầu vào, SHA code, cấu hình và môi trường. Retry cùng khóa chỉ tái dùng output đã kiểm hash. Đổi byte hoặc parser tạo ứng viên mới. Phân biệt fingerprint logic đã sắp xếp với hash từng tệp. Chỉ tiến cursor sau khi snapshot nguồn hợp lệ và bền vững. Backfill đọc manifest lịch sử có giới hạn, so chênh lệch trước khi đề xuất thay thế.
- Gold xây ở đường dẫn mới, một writer mỗi đích. Đóng DuckDB trước hash. Manifest ghi phiên bản cha, quyền, schema, code/config/lockfile, số dòng, chất lượng và digest. Dưới khóa có fence, kiểm lại quyền, hash, gate và phiên bản con trỏ. Giao dịch control cập nhật publication và pointer bằng compare-and-swap (CAS). Reader ghim một release. Chết trước commit giữ bản cũ, sau commit tra receipt trước retry. Không cho worker cũ hay backfill ghi đè. Chỉ rollback có audit về bản còn quyền.

### DP03 · Chốt định danh và đề xuất nhập

- Lập hồ sơ độ phủ và đối soát trước phân giải. Duy trì `REGISTRATION → PRODUCT_IDENTITY → COMMERCIAL_SKU`. Mỗi mức cần bằng chứng riêng. Số đăng ký không chứng minh quy cách hoặc hiệu lực hiện tại. Sinh ứng viên bằng WP05 với chỉ mục tham chiếu ngoại tuyến có phiên bản tách khỏi chỉ mục tenant, không đòi nhập SKU trước khi tra cứu. Kiểm G01…G11 trên dữ liệu có thẩm quyền, lưu từng kết quả và revision. Với nghiệp vụ, Go tính lại luật từ SQL. Lệch Python thì dừng tự nhận, chuyển `NEEDS_REVIEW`, phát `MATCH_POLICY_MISMATCH`. Xung đột, thiếu thông tin hoặc không tìm thấy đều chặn đề xuất xác minh. WP06 sửa theo nguồn, tạo revision rồi chạy lại.
- Chỉ SKU thương mại đã xác minh vào đề xuất. `tenant_id`, `release_id`, `proposal_key`, nguồn, thao tác, revision dự kiến, hash request và biên nhận được giữ riêng, không thêm cột vào [mẫu 13 cột](../../services/core/internal/catalog/bulk_file.go). Chia theo cả 2 MiB và 5.000 dòng dữ liệu, preview, chọn dòng, xác nhận, commit từng 1-100 dòng, resume và đối chiếu cả dòng bị từ chối. Thử biên và phân trang catalog lớn trước nhập hàng loạt.
- Go kiểm membership tại thời điểm ghi, RLS với `*db.TenantTx`, khóa theo tenant, idempotency, điều kiện phiên bản và audit. Kết quả tạo mới, không đổi hoặc xung đột theo WP02. Sửa SKU có sẵn phải qua luồng cập nhật có kiểm revision. Nếu thiếu khả năng liên kết biên nhận hoặc chống lặp qua lần chạy mới, khóa DAT-18 và bổ sung hợp đồng Go trước. Không ghi thẳng Qdrant, không biến giá lịch sử thành offer, tồn hay quyền mua.

### DP04 · Kho phân tích

Dựng dbt Core + DuckDB theo manifest đã ghim, qua staging → intermediate → dimensions → facts → marts. Dùng 10 chiều và 8 fact theo §7.2. Tách từng revision dòng trúng thầu, giá so sánh, yêu cầu, lần trích xuất, quyết định matching, metric, run và giao dịch mô phỏng. Duy trì SCD2 với khoảng hiệu lực nửa mở, thời điểm quan sát riêng, tối đa một bản hiện hành. Không nhân số lượng khi join. Phân biệt số tiền công bố và số tính lại.

Giá lịch sử dùng số thập phân chính xác hoặc phân số, lưu tiền tệ, thuế/phí, đơn vị và quy đổi. Go chỉ nhận VND nguyên hợp lệ. Chỉ so cùng SKU, pack, cơ sở giá, kỳ và phạm vi, loại bản đã bị thay thế. Công bố số bị loại, lý do và mẫu số. Không suy ra chi tiêu, thị phần hay cam kết tiết kiệm. Trong `metric-glossary.md` định nghĩa tử và mẫu theo cùng kỳ và phạm vi. Tỷ trọng nhà cung cấp tính từ giá trị trúng thầu hợp lệ, công khai phần chưa biết. HHI là tổng bình phương tỷ trọng theo thang 0-1. Median và IQR không trọng số dùng các quan sát đủ điều kiện. Thiếu hoặc bằng 0 ở kỳ gốc thì không tính phần trăm biến động. Dùng các ca tính tay trong ma trận. Mọi mart truy đến nguồn, dòng và quyết định. Cấu hình BigQuery và thử tính tương thích tách khỏi lần chạy cloud thật.

### DP05 · BI và ứng dụng

Xuất Parquet và CSV UTF-8 chống công thức kèm manifest. Bảy trang gồm tổng quan trúng thầu, giá, nhà cung cấp, khu vực, chất lượng, đánh giá AI và vận hành. Mỗi biểu đồ có truy vấn đối chiếu, DAX hoặc định nghĩa tương đương, nguồn, `release_id`, kỳ, độ phủ, mẫu số, đơn vị, cảnh báo dữ liệu lịch sử và trạng thái thiếu dữ liệu. Theo thiết kế hiện hành, thử bàn phím, độ tương phản, bảng thay thế và VI/EN trên ứng dụng. Lưu hướng dẫn import, quan hệ, filter, drill-through. Chỉ công nhận DAT-25 khi đọc được trong Power BI thực.

Đường bắt buộc vào ứng dụng là nhập qua Go ở DP03. Nếu thêm đọc lịch sử qua WP09-10, chỉ dùng adapter có kiểu, giới hạn SKU, kỳ, phạm vi, cơ sở giá, release và số dòng. BFF giữ token phía máy chủ, query key chứa tổ chức và release. Kiểm quyền mỗi request. Tách export từng tenant, chặn truy vấn SQL tự do và mọi ghi từ công cụ lịch sử. Nếu chưa chọn mở API, kiểm đường export được duyệt cho DAT-27.

### DP06 · Vận hành và chốt bằng chứng

Khởi động quy trình lấy mẫu, kiểm quyền và phân loại từ DP01. Áp dụng [quy trình chuẩn](golden-dataset-plan.md) cho các bộ dữ liệu tách biệt. Dùng OTel, Prometheus và Grafana của WP12. Nhãn metric chỉ gồm nhóm nguồn, bước, trạng thái và loại lỗi. ID chi tiết nằm trong trace hạn chế. Theo dõi tuổi dữ liệu, backlog, tỷ lệ loại, drift schema, thời gian xử lý, lỗi công bố, chi phí thật hoặc chưa biết. Không ghi nội dung thô, thông tin cá nhân, token hay prompt.

Đo trên cấu hình máy, manifest và trạng thái cache đã ghi. So sánh lặp lại thời gian, bộ nhớ, byte đọc, dòng/giây, chứng từ/phút, chi phí, truy vấn, import và độ trễ ứng dụng. Chốt SLA sau baseline DP02/04, trước đo ứng viên. Runbook gồm nguồn gián đoạn hoặc bị thu hồi, đổi schema, publish dở, sai chất lượng, xung đột danh tính, rò rỉ tập test. Chủ nguồn xử lý quyền và độ mới. DP02 nhận cảnh báo hash, backlog và publish. DP03 nhận lỗi phân giải, DP06 nhận drift và lỗi benchmark. Khi thu hồi, dừng có hiệu lực ở cả reader đã ghim release, truy hậu duệ, vô hiệu hóa quyền truy cập và cô lập bản sao. Kiểm quyền lại từ sổ thu hồi hiện hành độc lập với backup trước khi cho phép restore phục vụ. Mọi xóa thực tế, xuất bản và triển khai cần quyền riêng.

## 5. Hồ sơ bàn giao và vòng kiểm tra

Trong `docs/data/`, DP01 soạn `REAL_WORLD_DATA_STRATEGY.md`, `source-register-guide.md` và `governance-and-retention.md`. DP02/03 giữ `data-contracts.md` và `data-dictionary.md`, DP04 giữ `metric-glossary.md`, DP06 cùng WP11 giữ `evaluation-protocol.md`. Lead duy trì hướng dẫn cài đặt từ checkout sạch, lệnh Windows/Linux và SQL mẫu có kết quả đối chiếu. Đóng gói demo 8-10 phút theo §16.1. Kỹ sư tái chạy từ receipt đến kho và phục hồi, người quản trị dữ liệu xử lý xung đột rồi nhập Go, nhà phân tích đối chiếu BI với SQL, nhóm AI trình bày benchmark và phần thiếu. Chỉ trình dữ liệu được phép, ghi rõ loại minh chứng.

Bắt đầu bằng test thất bại có chủ đích. Sửa tại nơi sở hữu hợp đồng, chạy lại ca lỗi, gói phụ thuộc và hồi quy WP. Người kiểm tra độc lập tái chạy trên đúng SHA, đọc cả phản ví dụ và kết quả. Nếu cùng giả định thất bại hai lần, kiểm lại giả định, grain hoặc ranh giới trước khi sửa tiếp. Lưu nguyên lần thất bại. Không hạ ngưỡng hay loại ca khó để đổi kết quả.

Mỗi bàn giao ghi phiên bản, thay đổi, lệnh và exit code, artifact, phần còn chờ, người xử lý và bước tiếp theo trong `docs/data/handoffs/dpNN.md`. Dùng [ma trận nghiệm thu](data-pipeline-acceptance.md) để quyết định phần nào đã đủ bằng chứng. Nếu thiếu nguồn, người kiểm định hoặc quyền, tiếp tục công việc synthetic độc lập. Không đánh dấu toàn gói hoàn thành khi vẫn thiếu một điều kiện bắt buộc.
