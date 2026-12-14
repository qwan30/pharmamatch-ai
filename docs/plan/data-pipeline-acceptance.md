# Ma trận nghiệm thu Data Pipeline

[Kế hoạch tích hợp](data-pipeline-plan.md) · [Golden Dataset](golden-dataset-plan.md) · `docs/spec-data-pipeline.md` §§9, 12-15

Đây là danh mục test cần xây. Mọi hàng DAT và DQ bắt đầu ở `not_started` tại mốc kế hoạch. Các lệnh `dp-*`, `dataset`, `eval`, `eval-report` và `load` là **giao diện đề xuất**. Không coi bảng này là biên bản chạy.

## 1. Cách ghi kết quả và tái chạy

**Đã có trong repo.** Khi bắt đầu triển khai trên stack tách biệt, chạy `make bootstrap`, `make up`, `make migrate`, `make seed`, `make health` theo thứ tự. Trước bước đầu tiên, Lead đặt lịch chạy nối tiếp sau WP04 trên stack đã bàn giao hoặc dùng máy cô lập. [Wrapper](../../scripts/wp01/local.py) ghim project `pmwp01` và cổng 55431. Worktree hay biến môi trường Compose riêng chưa bảo đảm cô lập. Kiểm project, cổng, volume và credential. Khi chưa có phiên an toàn, chỉ chạy kiểm tra offline. Không chạy đồng thời các suite thay đổi membership. Lưu bằng chứng riêng theo SHA và locale trước lần chạy tiếp theo. Trước bàn giao chạy `make lint`, `make test`, `make test-contract`, `make test-integration`, `make test-security`, `make test-faults`, `make test-e2e` và `make recovery` khi liên quan. Cuối cùng `make down` chỉ trên stack mình tạo. Trên Windows dùng `./scripts/wp01/dev.ps1` cho tác vụ tương ứng. Giữ bằng chứng nền `artifacts/wp01/` và `artifacts/verify/`.

**Đề xuất cho giai đoạn code.** Lead thêm wrapper PowerShell tương đương cho các lệnh sau. `dp-up` chỉ khởi động stack data local, `dp-down` chỉ dừng stack đó. Cài dependency và kiểm digest riêng trước khi chạy fixture không truy cập mạng ngoài. Không có bước tải, gửi, triển khai hoặc ghi nghiệp vụ thật ngầm định.

```sh
make dp-bootstrap
make dp-up
make dp-health
make dp-lint
make dp-test
make dp-test-contracts
make dp-test-integration
make dp-test-faults
make dp-dbt-build
make dp-test-warehouse
make dp-verify DP=dp01
make dp-verify DP=all
make dp-release-check
make dp-down
```

Mỗi hàng dưới đây dùng `make dp-verify DP=dpNN` theo cột chủ trì, thay NN bằng số gói hai chữ số. Runner ghi riêng từng ID và từng phạm vi fixture, tích hợp local, thật, hosted/cloud. Bằng chứng nêu trong cột cuối nằm dưới `artifacts/data/dpNN/`, lưu bản bất biến theo run dưới `artifacts/data/runs/<run_id>/dpNN/`. Mọi lần chạy cần bản ghi trong `docs/data/dp-execution-ledger.md` có ID, chủ trì, SHA, hash cấu hình, corpus, lệnh chính xác, exit code, kỳ vọng, quan sát, digest đầu ra, lỗi, phụ thuộc, người kiểm và bước tiếp. Giữ tệp hạn chế trong kho có quyền, trỏ tới bản lược bỏ an toàn.

Chỉ dùng `not_started`, `in_progress`, `implemented_local`, `verified_local`, `pending_dependency`, `blocked_source`, `blocked_permission`, `blocked_environment`, `blocked_review`, `failed`, `hosted_verified`, `release_verified` theo từng phạm vi. Lệnh kiểm phạm vi trả khác 0 khi ca bắt buộc trong phạm vi lỗi hoặc không chạy, luôn liệt kê phần bên ngoài còn chờ. `dp-release-check` trả khác 0 nếu còn bất kỳ yêu cầu bắt buộc nào chờ, lỗi hoặc thiếu bằng chứng. Bổ sung liên kết vào `docs/release-checklist.md` sau khi tiếp nhận thay đổi, giữ nguyên toàn bộ mã AT, INV và bằng chứng trước đó.

### Giao diện vận hành cần kiểm trên Windows và Linux

Lead tích hợp giữ `scripts/data/bootstrap.ps1`, `bootstrap.sh`, `verify.py` và entrypoint `pharmamatch-data`. Các nhóm cài đặt lệnh trong module của mình. Đối chiếu tham số chi tiết ở §13.1. Với mỗi lệnh phải có help, ca thành công, ca từ chối hoặc lỗi, mã thoát và log đã lược bỏ dữ liệu nhạy cảm.

| Chủ trì | Lệnh con sau `pharmamatch-data` | Phép kiểm |
|---|---|---|
| DP01 | `source list`, `source validate`, `intake`, `acquire --dry-run`, `acquire --execute` | Dry-run không I/O mạng, nêu nguồn, kỳ và chi phí dự kiến. Chế độ thực thi cần quyền. Bootstrap không tự tải. |
| DP02/03 | `profile`, `replay --dry-run`, `backfill`, `publish --candidate ... --expected-pointer-version ...` | Phạm vi và manifest tường minh, đối soát trước khi ghi, sai phiên bản hoặc thiếu quyền bị từ chối. |
| DP03 | `catalog propose --release ... --tenant ...` | Tạo đề xuất đã kiểm danh tính, không tự commit, truy vết qua biên nhận Go. |
| DP04/05/06 | `lineage --release ... --record-key ...` | Từ một dòng BI đến file, ô, quyết định và các bản con. Lọc theo quyền. |
| DP06/WP11 | `dataset freeze`, `dataset verify`, `verify --scope ...`, `release-check --manifest ...` | Không ghi đè phiên bản đã khóa. Sửa byte, thiếu điều kiện hoặc giả mạo người tạo đều bị từ chối. |

## 2. 36 kịch bản và phép thử phân biệt đạt/trượt

| ID | Chủ trì, điểm nối | Dữ liệu hoặc thao tác → kết quả bắt buộc | Bằng chứng |
|---|---|---|---|
| DAT-01 | DP01 | Ma trận quyền thiếu, hết hạn, mâu thuẫn, duyệt từng hành động → từ chối cả fetch, xử lý, chia sẻ và chuyển model ngoài phần hợp lệ | `rights-review.json` |
| DAT-02 | DP01 · quyền nguồn | Hai nguồn thật độc lập, đăng ký và mua sắm chính thức → đọc được byte gốc, URL, thời gian, schema, độ phủ, hash. Chỉ fixture thì chờ | `source-inventory.json`, `real-source-proof.md`, `acquisition-receipts.jsonl` |
| DAT-03 | DP01 | Adapter giả lập timeout, 429, 403, redirect sai, sai MIME, quá cỡ → retry có trần đúng loại, không vượt quyền | `adapter-tests.log` |
| DAT-04 | DP01 · DP02 | Hai lần thu cùng byte → hai receipt, một nội dung, số quan sát logic và tổng không đổi | `receipt-replay.json` |
| DAT-05 | DP01 · DP03 | Đăng ký gốc, đính chính thiếu ngày, bản xuất một phần và RFQ → chưa suy ra còn hiệu lực, thu hồi hay trúng thầu | `source-profile.json` |
| DAT-06 | DP02 | Nạp DAG không gọi mạng, chạy Airflow local với pool giới hạn → ID nhỏ trong XCom, timeout/retry và output có thể truy lại | `dag-run.json` và ảnh UI thực |
| DAT-07 | DP02 | Thay một byte, sai schema Arrow, mất locator → cách ly trước dùng. Bản đúng có hash và disposition mỗi dòng | `bronze-silver-manifests.json` |
| DAT-08 | DP02 | Chạy lại cùng input/config rồi đổi parser hoặc input → không nhân fact, cursor hợp lệ, ứng viên mới chỉ khi đổi đầu vào logic | `replay-comparison.json` |
| DAT-09 | DP02 | Backfill manifest cũ trong khoảng giới hạn → đúng thời gian hiệu lực và quan sát, không thay pointer mới hơn | `backfill-report.json` |
| DAT-10 | DP02 | Ngắt trước/sau commit, cho hai writer tranh chấp → chỉ thấy bản đầy đủ, fence cũ thua, retry sau commit trả cùng release | `publication-faults.log` |
| DAT-11 | DP02 · WP03/04 | Tệp hợp lệ, cấm, PDF mixed, công thức, scan → đúng route và evidence, tệp cấm không đến parser/provider. Tách lần thử nguồn thật | `document-route-report.json` |
| DAT-12 | DP02 · WP03 | Ngắt worker và Airflow, tạo tải hữu hạn → phục hồi một kết quả, giao dịch Go biệt lập vẫn chạy | `isolation-recovery.log` |
| DAT-13 | DP03 | Thay header, dòng lỗi, trùng, số hàng không biết → chặn drift, đối soát mọi dòng biết được, khai báo phần chưa biết | `profile.json`, `quality-results.json` |
| DAT-14 | DP03 | Đơn vị, phân số, dấu phân cách, VAT chưa rõ → giữ raw, chuyển đổi chính xác, không so khác cơ sở | `normalization-parity.json` |
| DAT-15 | DP03 · WP05 | Cùng đăng ký nhưng thiếu hoặc khác pack → không xác minh SKU, giữ bất định lịch sử | `identity-crosswalk-report.json` |
| DAT-16 | DP03 · WP05 | Sai thành phần, hàm lượng, dạng, hãng, phóng thích hoặc pack → chặn xung đột. WP05 cần ≥200 vector G01…G11 đủ PASS, UNKNOWN, CONFLICT, NOT_APPLICABLE. JSON chuẩn Go/Python giống từng byte. Thử thêm curated và nguồn thật riêng | `gate-parity.json` |
| DAT-17 | DP03 · WP06 | Hai người sửa cùng dòng → chỉ một revision thắng, sửa có bằng chứng buộc rematch, không ghi đè luật | `review-evidence.json` |
| DAT-18 | DP03 · WP02/05/06 | Preview, chọn, commit, ngắt và resume → đúng một thay đổi qua Go. Từ chối sai tenant, thu hồi quyền, stale revision, đổi payload cùng key. Truy một nguồn thật đến SKU khi đủ quyền | `catalog-import-reconciliation.json` |
| DAT-19 | DP04 | dbt build từ manifest đã ghim → unique, not-null, FK và singular test đạt. Truy ngược fact đến file và dòng | `dbt-manifest.json`, `dbt-run-results.json`, `lineage-report.json` |
| DAT-20 | DP04 | Đổi hãng, revision đến muộn, trùng giờ, thu hồi → SCD2 không chồng, as-of đúng, không tính hai lần | `history-check.json` |
| DAT-21 | DP04 | Tạo, replay, thêm, sửa muộn, hủy, đổi chiều, thiếu ngày rồi full rebuild → trùng hash logic và tổng. Chạy riêng fixture và nguồn đủ quyền | `incremental-vs-full.json` |
| DAT-22 | DP04 | Dùng phép tính tay mục 4, đăng lại khác byte/website và thêm dòng khác pack, thuế, tiền tệ → đúng mẫu số, tổng, lý do loại | `metric-reconciliation.json` |
| DAT-23 | DP04 | Hai reader ghim release trong lúc đổi pointer → không trộn bản DuckDB. Compile/test profile BigQuery, tách kết quả cloud | `warehouse-manifest.json`, `query-benchmark.json` |
| DAT-24 | DP05 | Đối chiếu các bộ lọc, tập rỗng, số 0, giá trị chưa biết → SQL và measure thực thi khớp. Chờ phần chưa chạy được | `bi-metric-check.json` |
| DAT-25 | DP05 · môi trường | Import vào Power BI thật, thử quan hệ, lọc, drill-through và refresh → khớp release. Chỉ có SQL thì chưa đạt | `report-import-instructions.md`, project và ảnh thực |
| DAT-26 | DP05 · WP07/08 | Thêm PO, tồn, invoice mô phỏng → tổng thầu giữ nguyên, export có nguồn và cảnh báo, tách tenant | `export-manifest.json` |
| DAT-27 | DP05 · WP09/10 | Export đã duyệt hoặc adapter đọc có giới hạn → ghim release, từ chối sai quyền. Nếu có Copilot phải qua allowlist, không SQL hay ghi | `serving-auth.log` |
| DAT-28 | DP06 · người duyệt | Truy nhãn thật đến nguồn, người duyệt độc lập, phân xử và mức nhận dạng → loại weak label khỏi test, báo số chưa giải quyết | `label-audit.json` |
| DAT-29 | DP06 · WP11 | Giao bất kỳ trục, bản sao, lộ nhãn hay sửa hash đều làm test âm thất bại đúng lý do. Bản khóa đạt 0 overlap | `leakage-report.json` |
| DAT-30 | DP06 · WP11 | Chạy ứng viên thật được phép trên tập thật đã khóa, đủ chỉ số, mẫu số, CI, coverage và báo cáo synthetic riêng | `real-eval-report.md`, `corpus-manifest.json` |
| DAT-31 | DP06 · WP11 | 597/598 cụm, cầu nối qua abstain, lỗi ECE, lỗi thành phần khi OFF → tái tính cận từng đường, giữ OFF khi thiếu, kiểm thêm OOD, margin, index và rollback theo Golden §4 | `calibration.json` |
| DAT-32 | DP06 | Tệp synthetic chứa PII nghi vấn và secret giả → cách ly trước provider, export hay CI, log sạch. Thu hồi rồi thử đọc và restore → mọi hậu duệ bị khóa | `revocation.json` |
| DAT-33 | DP06 · WP12 | Gây drift, trễ, hỏng object và mất telemetry. Restore tách biệt → cảnh báo đúng, kiểm hash, pointer, lineage, SQL và import, đo RPO/RTO | `data-ops-metrics.json`, `restore-drill.json` |
| DAT-34 | DP06 | Chạy lặp cùng máy, cache và input đã ghi → số đo ingestion, OCR, build, truy vấn và nhập Go có mẫu gốc | `benchmark.json` |
| DAT-35 | DP06 · WP12 | Xóa runner, đổi SHA, config, producer, digest hoặc ảnh staging → chặn. Run hosted cần kiểm nguồn, job thành công và artifact đúng | `data-release-manifest.json` |
| DAT-36 | DP06 · tất cả | Chạy đủ 6 hành trình mục 4 trên cùng ứng viên, nối từ nguồn thật đến BI, nhập Go và đánh giá. Không còn lỗi hoặc điều kiện bắt buộc chờ | `expanded-journeys.md`, `independent-review.md` |

## 3. 17 quy tắc chất lượng

Mỗi kết quả trong `quality-results.json` ghi `rule_id`, snapshot, run, chủ trì, thời gian, tử số, mẫu số, ngưỡng, mức độ, kết luận và mẫu lỗi đã lược bỏ dữ liệu nhạy cảm. **DQ-01…12 và 15…17 chặn xuất bản trong phạm vi áp dụng.** Chỉ cho phép một phần nếu chính sách đã duyệt trước quy định rõ, không thiếu nguồn bắt buộc và đối soát được phần loại. Không đổi phạm vi sau khi xem kết quả.

| ID | Chủ trì | Điều kiện | Ca kiểm |
|---|---|---|---|
| DQ-01 | DP01 | 100% tài sản được phép đúng hành động tại thời điểm dùng | DAT-01, DAT-32 |
| DQ-02 | DP02 | 100% tệp đúng hash và đủ manifest | DAT-07, DAT-10 |
| DQ-03 | DP03 | 0 thay đổi schema chưa duyệt, sai kiểu hay cắt ngầm | DAT-07, DAT-13 |
| DQ-04 | DP03 | Input đã biết = nhận + cách ly/từ chối + chủ động loại/trùng, mỗi lần xuất hiện đúng một nhóm | DAT-04, DAT-13 |
| DQ-05 | DP04 | 0 trùng khóa ở grain công bố | DAT-08, DAT-19 |
| DQ-06 | DP04 | 0 FK bắt buộc mồ côi | DAT-19 |
| DQ-07 | DP03 | 100% trường trọng yếu đã nhận có bằng chứng và toàn bộ trường non-null đã nhận của WP04 cũng vậy | DAT-11, DAT-17 |
| DQ-08 | DP03 | 0 số tiền/lượng vô lý hay so sánh sai đơn vị, giữ riêng ngữ nghĩa điều chỉnh | DAT-14, DAT-22 |
| DQ-09 | DP03 | 0 SKU xác minh hoặc đề xuất thiếu danh tính hay có xung đột | DAT-15, DAT-16, DAT-18 |
| DQ-10 | DP04 | 0 khoảng chồng, hai bản hiện hành hay tổng sai do thay thế | DAT-20, DAT-21 |
| DQ-11 | DP06 | 0 rò rỉ nhóm/nội dung, checksum khóa khớp | DAT-29 |
| DQ-12 | DP06 | 0 dữ liệu cấm trong export, log, provider, cache hoặc tenant khác | DAT-18, DAT-27, DAT-32 |
| DQ-13 | DP06 | Freshness theo SLA đã khóa. Gắn nhãn manual, stale, unknown và chặn sản phẩm hiện thời vi phạm | DAT-33 |
| DQ-14 | DP06 | Null, danh mục mới, parse lỗi, unmatched theo nguồn so ngưỡng phiên bản từ train/vận hành. Mở issue, dừng khi nghiêm trọng | DAT-13, DAT-33 |
| DQ-15 | DP04/05 | Tổng nguồn, bản hiện hành, SQL và BI khớp tại đúng grain, scale | DAT-22, DAT-24 |
| DQ-16 | DP02/04 | Input, code và config giống nhau cho cùng digest logic và metric nghiệp vụ | DAT-08, DAT-21 |
| DQ-17 | DP02 | Khi đang phục vụ có đúng một bản hiện hành đã kiểm, không công bố dở hoặc writer cũ | DAT-10, DAT-23 |

## 4. Sáu hành trình phải tái hiện

Dùng fixture để kiểm cơ chế trước. Các bước yêu cầu nguồn thật, model thật hoặc quyền thật giữ trạng thái chờ đến khi đủ bằng chứng. Không thay 8 hành trình ứng dụng, 40 AT và 14 INV.

1. **Nguồn → kho.** Đọc receipt, SHA nguồn, Airflow, Parquet, DQ, dbt, Gold. Chạy lại cùng tệp, thêm một lần nhận byte giống hệt. Số receipt tăng, fact và tổng giữ nguyên.
2. **Danh tính → nhập Go.** Cùng đăng ký có một pack xác minh được, một pack thiếu và một dòng xung đột. Trình bằng chứng cho người duyệt, chỉ đề xuất dòng đầu. Kiểm preview, chunk, replay, tenant khác và lịch sử SKU. Tái hiện bằng nguồn thật được phép cho DAT-18.
3. **Giá → BI.** Phép thử synthetic gồm hai dòng, mỗi dòng 1 hộp 100 đơn vị cùng SKU và cơ sở net, giá 95.000 và 98.000 VND. Giá đơn vị 950 và 980, trung vị 965, tổng suy ra 193.000 VND. Bản sao không tăng tổng. Đính chính dòng sau thành 97.000 cho tổng 192.000. Hủy dòng đó còn 95.000. Dòng VAT chưa rõ vẫn ở bảng quan sát, loại khỏi nhóm so giá. Thử bộ lọc rỗng và truy đến nguồn. Tìm nhóm thật đủ điều kiện riêng, không có thì báo thiếu.
4. **Backfill → phục hồi.** Ghim reader cũ, chạy correction muộn và writer tranh chấp, ngắt ở hai phía commit. Khôi phục DB control, registry, object, manifest, dbt và pointer vào môi trường dùng một lần. So fingerprint, tổng, truy vết, BI SQL và import. Ghi RPO, RTO đo được.
5. **Benchmark → quyết định.** Kiểm checksum và group membership trước mở test, đối chiếu exact và ẩn mã, ca nhầm pack/hàm lượng, coverage, CI, trạng thái calibrated và giao diện. Giữ riêng báo cáo synthetic và thật, không chấp nhận stub cho phát hành.
6. **Quyền → thu hồi.** Chặn hành động chưa được duyệt, xác nhận data worker không truy cập SQL nghiệp vụ. Thu hồi nguồn, truy toàn bộ bản con gồm BI, nhãn, backup, cache và đề xuất, kiểm đọc lại sau restore. Ghi vấn đề với Go nếu đã nhập, không tự xóa bản ghi nghiệp vụ.

## 5. Điều kiện CI và thứ tự chốt

**Lead CI và DP06 sở hữu DAT-35.** Mở rộng `scripts/ci/preflight.py`, workflow và `ci-verdict`. Một nhánh đã bật phải có schema, lockfile, runner và lệnh thực thi. So với trạng thái ở base SHA và cả file xóa. Khi chưa triển khai chỉ báo tình trạng chờ. Khi đã bật, thiếu bất kỳ phần nào, kết quả bị skip, hủy hoặc thiếu artifact đều phải chặn.

| Thay đổi đơn lẻ cần thử | Các job tối thiểu sau khi kích hoạt |
|---|---|
| `data/`, `infra/data/`, `compose.data.yaml`, `scripts/data/`, `datasets/sources/` | Toàn bộ kiểm tra DP local phù hợp và hồi quy WP dùng chung hợp đồng. Kiểm riêng parser WP03/04, định danh WP05/06, xuất WP10, CI và vận hành WP12 khi có liên quan. |
| `datasets/`, `evaluation/`, `tests/eval/`, policy, parser, prompt, index, model | Smoke G2 trở đi, test chống rò rỉ và gate, hồi quy WP tương ứng và kiểm DP nếu dùng cùng dữ liệu hoặc contract. |
| `.github/workflows/evaluation.yml`, preflight, validator, Makefile, lockfile, thay đổi chéo, lịch chạy | Tự kiểm định tuyến, các job WP/DP đã bật, exit code và bằng chứng. Test loại bỏ cả config và runner, đổi điều kiện workflow và trường hợp chỉ sửa script. |

Fixture CI không truy cập dịch vụ ngoài. Chạy lint/type, schema và adapter, nạp DAG, Airflow local, dbt compile/build/test, replay và incremental parity, privacy, quyền và manifest. Actions ghim SHA, quyền tối thiểu. Dữ liệu hạn chế chỉ trên runner và kho artifact được phép riêng, không token ở PR fork. Không giao lịch chạy thường kỳ quyền mở test hoặc gọi provider. Tách xác minh hosted và cloud khỏi job local.

**Gỡ phụ thuộc AT-37/38.** WP11 dùng scope đã cài và Journey 8. [Runner](../../.agents/skills/verify-pharmamatch/scripts/verify.ts) chặn `all` khi còn bất kỳ dòng `pending_wp`. WP12 chuẩn bị và thử restore AT-37 sớm, song song với phần hoàn thiện WP11. QA lưu nonzero khi thử cổng còn thiếu, không coi đây là pass. Chỉ đóng từng dòng AT khi có bằng chứng. Khi 8 scope full đã cài và kiểm riêng, manifest đủ điều kiện `full_ready` và không còn pending, chạy toàn bộ trên đúng SHA. Kiểm lại cả WP11 và WP12 bằng bằng chứng đã ghim, không mở lại holdout. Thay SHA ứng viên phải đánh giá lại theo quy trình khóa, không tái gắn báo cáo cũ.

**Không tạo vòng lặp SHA.** Hiện runner và preflight đọc checklist trong checkout. Trước khóa B, Lead CI cần bổ sung một cơ chế nhất quán cho `verify.ts`, `scope.mjs`, `preflight.py` và `deploy.yml`, có review và test âm. Nếu chưa có cơ chế này thì giữ chặn, không sửa tay cờ hoặc lược bỏ dòng.

1. Trước khi khóa ứng viên, kiểm riêng năng lực 8 scope trên dữ liệu phát triển và kiểm đường lỗi. Commit manifest khả năng chạy và ánh xạ từng cặp AT/phạm vi đến vị trí bằng chứng ổn định. `full_ready` chỉ phản ánh đủ runner, không tự đóng bất kỳ AT nào.
2. Trên chính SHA đã khóa, QA đối chiếu từng phạm vi bằng kết quả riêng của các suite, gồm AT-37 và AT-38. Sinh bản đối chiếu ngoài commit có hash checklist gốc, SHA, digest cấu hình, lệnh, ngữ cảnh, producer, artifact và kết quả từng hàng. Không dựa vào kết quả `all` để tạo điều kiện chạy chính `all`.
3. Runner, preflight nghiêm ngặt và deploy phải xác minh cùng bản đối chiếu từ nguồn tin cậy. Thiếu bằng chứng, thiếu scope, còn pending thực tế, producer không hợp lệ, SHA khác hay artifact bị thay thì chặn. Không cho file tùy ý ghi đè checklist. Sau kiểm riêng mới chạy `all` và yêu cầu bằng chứng `all` thành công tại cổng phát hành. Không commit sửa trạng thái rồi gắn báo cáo vào SHA mới.

Lệnh tương ứng từ root khi bộ xác minh đã sẵn sàng, chạy nối tiếp.

```sh
corepack pnpm@9.15.9 --dir .agents/skills/verify-pharmamatch verify --enabled
corepack pnpm@9.15.9 --dir .agents/skills/verify-pharmamatch verify procurement-copilot-and-ai-ops
corepack pnpm@9.15.9 --dir .agents/skills/verify-pharmamatch verify all
```

### Cổng cuối

- **WP11 và WP12.** Theo [roadmap](03-work-packages-execution-roadmap.md), kiểm hợp đồng, security, faults, load k6 với máy đã ghi, warm-up 2 phút, tải ổn định 10 phút, ramp 1/5/20 và soak 30 phút. Bằng chứng WP11 ở `artifacts/wp11/`. WP12 chạy lại AT-37 và đối chiếu CI đúng SHA. Không công nhận kết quả hosted từ máy local.
- **Đánh giá phát hành sau cấp quyền.** Chỉ sau khi được phép chạy model thật với ngân sách, có G3 và quyền mở test, mới dùng `make dataset`, `make eval EVAL_SUITE=all SPLIT=test CONFIG=release`, `make eval-report RUN_ID=<id>`. Chạy `python scripts/ci/release_gate.py validate-eval --eval-manifest artifacts/eval/release-evidence.json --expected-commit <sha> --candidate-config evaluation/configs/release.yaml`. Kiểm thêm membership độc lập như quy trình Golden Dataset. Mặc định local chỉ smoke trên validation.
- **WP và DP.** Đối chiếu [R4-R7](10-plan-recheck.md) về kiểu và miền chỉ số, nhóm độc lập, nguồn gốc workflow/run/job/artifact và ảnh staging thực đã thử. Giữ manifest 10 dịch vụ gốc. Manifest data riêng ghi SHA, config, lockfile, quyền, snapshot, quality, dbt, BI, eval và bằng chứng của cùng ứng viên. Gắn digest của cả hai vào bản mở rộng, từ chối ghép kết quả khác ứng viên. Chạy `py -3.12 scripts/ci/preflight.py --repo-root . --strict-release` và verifier DP, không thay thế lẫn nhau.
- **Hạ tầng.** Chạy local `terraform validate`, quét IaC, xác minh cấu hình GCS/BigQuery, quyền tối thiểu, workload identity, retention và hạn mức. Chỉ sau phê duyệt mới xác minh phí, tài khoản, staging, sao lưu và truy cập cloud thật. Không tự apply, publish hay deploy.

| Kết luận theo §15.2 | Bằng chứng tối thiểu |
|---|---|
| `LOCAL_CODE_IMPLEMENTED` | Đủ code, hợp đồng, lệnh và test có thể chạy, không placeholder. Khi mới có fixture, chỉ ghi từng ca `verified_local` đã thực sự chạy. |
| `LOCAL_DATA_PLATFORM_VERIFIED` | Hạ tầng local thực, mọi test áp dụng đạt và đã nhập nguồn thật được phép. |
| `REAL_WORLD_BENCHMARK_VERIFIED` | Nhãn thật kiểm độc lập, holdout đủ mẫu, model thật, chỉ số và an toàn đạt. |
| `HOSTED_VERIFIED` | Đúng SHA trên runner độc lập, kết quả và producer hợp lệ, review đủ điều kiện. |
| `FULL_EXPANDED_RELEASE_VERIFIED` | Cổng gốc và DP đạt cùng ứng viên, DAT/DQ đầy đủ, BI thực, benchmark thật, staging/cloud bắt buộc, review độc lập và người có thẩm quyền ký. Không còn yêu cầu bắt buộc chờ hoặc lỗi. |
