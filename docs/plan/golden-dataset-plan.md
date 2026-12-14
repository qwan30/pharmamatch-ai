# Golden Dataset · Quy trình WP11 và DP06

[Trở lại kế hoạch](data-pipeline-plan.md) · [Ma trận nghiệm thu](data-pipeline-acceptance.md) · [Spec gốc §16](../spec%20(5).md) · `docs/spec-data-pipeline.md` §§10, 14.2

**Đích đo.** Một dòng đầu vào có đủ bằng chứng để xác định đúng SKU thương mại trong catalog đã khóa hay cần người kiểm tra? Chọn nhầm SKU là lỗi trọng yếu. Thiếu danh tính phải chuyển review dù làm tăng khối lượng kiểm tra. Đo khả năng truy xuất trước khi từ chối và độ chính xác quyết định sau khi kiểm luật. Chấm riêng OCR, trích xuất, Copilot và an toàn ghi.

## 1. Ba mốc triển khai, hai lần khóa độc lập

| Mốc | Bàn giao nguyên bộ | Bằng chứng để chuyển tiếp |
|---|---|---|
| G1 · Ngay trong WP04 | `datasets/generator/`, `datasets/fixtures/`, `datasets/manifest.json`, `datasets/manifests/synthetic-dev.json` có dữ liệu thật sự sinh được, schema và test. Chốt cách lấy mẫu, định nghĩa nhãn, khóa seed phát triển. | Hai lần tạo lại trùng fingerprint. Ca sai nhãn, trùng trục và lộ đáp án đều bị từ chối. Preflight cho `has_eval_data=true`, `has_eval_smoke=false`, `has_eval_full=false`. |
| G2 · Khi WP05 có đường exact chạy được | Cùng một thay đổi có `evaluation/configs/smoke.yaml`, `evaluation/scripts/run_eval.py`, target `eval`, bộ validation nhỏ tái lập và lệnh CI bên dưới. Thêm adapter WP04, WP06…09 khi sẵn sàng. | Smoke chạy từ checkout sạch, kể cả khi chưa có `make dataset`. Cờ mong đợi `true/true/false`. Ghi rõ suite chưa hỗ trợ. Chưa được suy ra điểm toàn bộ M09. |
| G3 · Đóng WP11 sau WP04-10 theo roadmap | Giữ G2. Đồng bộ `evaluation/configs/release.yaml`, `datasets/manifests/frozen-test.sha256`, target `dataset`, `eval-report`, runner đầy đủ, manifest và bằng chứng đã khóa. | `true/true/true` chứng minh có đủ thành phần để khởi chạy. Chỉ chứng thực bằng lần chạy đủ điều kiện, AT-38, bộ an toàn và kiểm định độc lập. |

**Khóa A trước khi tinh chỉnh**

Chốt chính sách lấy mẫu, danh tính nhóm, phiên bản catalog, nhãn và SHA-256 test trước khi chọn threshold, prompt, alias, từ điển hay tham số truy xuất dựa trên dữ liệu. Có thể và cần tạo checksum này sớm hơn G3. Giữ `release.yaml` vắng mặt cho tới khi đủ các phần chạy. Nếu chưa có người viết hoặc thẩm định ca độc lập, làm tiếp luồng kỹ thuật trên fixture phát triển. Chưa coi tập chuẩn đã khóa, chưa tinh chỉnh cho tuyên bố phát hành.

**Khóa B sau validation và trước mở test**

Chủ ứng viên cùng người kiểm định khóa config được review độc lập với output. Ràng buộc code SHA thực chạy, digest model, parser, prompt, policy, index generation, catalog, dataset, manifest chia nhóm, lockfile, quy tắc lấy mẫu và cờ calibrated. Không để config tự chứa SHA của chính commit tạo file. CI ghim SHA bên ngoài và đối chiếu với bản được checkout. Ghi nhận mọi lần mở test.

Lệnh smoke theo [.github/workflows/ci.yml](../../.github/workflows/ci.yml) sau G2, môi trường stub và không egress ra ngoài.

```sh
make eval EVAL_SUITE=smoke SPLIT=validation CONFIG=baseline-exact
```

[Preflight hiện hành](../../scripts/ci/preflight.py) nhận file không rỗng, không ẩn trong `datasets/manifests/`. Một manifest real-world đơn lẻ có thể bật nhầm cờ data. Lead kiểm thử phân loại theo schema và corpus trước khi đưa manifest thật vào nhánh chung. Thiếu config sau khi đã kích hoạt, file rỗng, xóa runner, checksum sai hoặc thiếu target đều phải làm CI lỗi. Test cả PR, thay đổi chỉ ở data, lịch chạy và manual dispatch. Phép thử tạm với `_detect_manifests` cho thấy xóa cả hai config và runner khiến bộ dò quay về `true/false/false` mà không báo lỗi kích hoạt. So với mức đã bật ở nhánh gốc và kiểm cả thay đổi xóa file. Không cho phép hạ mức qua PR.

**Chặn mở test ngoài phiên đã duyệt.** [Workflow eval](../../.github/workflows/evaluation.yml) kiểm tổ hợp release nhưng hiện có thể đi qua nhánh không chỉ định release khi chọn test. G3 phải chặn ở cả workflow lẫn CLI trước khi đọc dữ liệu. Chỉ phiên chứng thực cấp ngoài mới được mở holdout. Phiên này yêu cầu `real/all/release`, quyền, ngân sách và đủ hai khóa. Test âm gồm stub + baseline, real + hybrid tự mở test ngoài phiên và hai runner tranh quyền đồng thời. Chỉ một runner được nhận quyền bằng CAS theo corpus và phiên bản holdout. Một lần chạy kín thực hiện cả 8 đối chứng, ghi lịch sử mở, lỗi và output hạn chế. Không mở lại cùng tập trên hosted sau khi đã xem kết quả local. Chọn trước nơi chạy đủ điều kiện và xác minh lại artifact gốc. Nếu gián đoạn sau mở mà không bảo đảm tính kín, ngừng dùng tập đó cho chứng thực. Không lưu đáp án vào artifact công khai kể cả khi lỗi.

Giữ các lệnh biến thể của spec §16.4 dưới đây làm bước con **trong cùng phiên**. Chỉ cho đọc input đã ghim của phiên, kiểm run ID, khóa B và cấu hình đối chứng đã khai báo. Phiên cha gom đầu ra và chấm một lần. Từng lệnh con không tự mở kho test, không chọn lại ứng viên và không tự chứng thực.

```sh
make eval EVAL_SUITE=all SPLIT=test CONFIG=baseline-exact
make eval EVAL_SUITE=matching SPLIT=test CONFIG=hybrid-rerank-gates
make eval EVAL_SUITE=matching SPLIT=test CONFIG=calibrated-policy
make eval EVAL_SUITE=copilot SPLIT=test CONFIG=copilot-primary
```

CI stub không mở nhãn test. Nếu `make dataset` được gọi ở job smoke sau G3, chỉ dựng input công khai được phép và kiểm digest, không phát nhãn kín.

## 2. WP11 · Hợp đồng số lượng và cách sinh

Các số sau là **mục tiêu** cho `synthetic_regression_v1`. Đếm khóa duy nhất đúng đơn vị, không cộng các lần retry. [Roadmap WP11](03-work-packages-execution-roadmap.md) và spec §16.1 có cách gọi khác nhau cho nhóm khó và tài liệu độc lập. Đề xuất đáp ứng cả hai theo cách chặt hơn.

| Đối tượng | Sàn và đơn vị đếm | Nội dung phải kiểm |
|---|---|---|
| Catalog | 5.000 SKU, ≥500 họ | Hãng, đa thành phần, mẫu số hàm lượng, dạng, đường dùng, phóng thích, quy cách, mã va chạm, bản lưu trữ. |
| Offer | ≥20 nhà cung cấp, mục tiêu ≥10.000 offer riêng, ≥10.000 revision | MOQ, thuế, đơn vị, hiệu lực, trạng thái chưa rõ. Báo riêng số offer duy nhất. |
| Matching | ≥12.000 dòng đã gán nhãn | Đề xuất ≥25% riêng ca gần giống nhưng sai SKU, cộng thêm ca mơ hồ và không khớp ở từng tập. Báo cả tỷ lệ nhóm hợp theo spec. Không đếm một dòng nhiều lần. |
| Chứng từ | ≥250 tệp riêng, ≥20 họ bố cục | XLSX, CSV, PDF text, scan, mixed, ảnh, nhiều trang, ô gộp, tiêu đề lặp, thiếu dòng, xoay, nhiễu, nội dung không tin cậy. |
| OCR | ≥300 trang hoặc vùng theo spec. Đặt mục tiêu 300 trang riêng để thỏa cách đếm roadmap. | Chép ký tự VI/EN, số, thập phân, hàng, ô, tọa độ. Báo crop riêng, không đếm thành tệp/trang mới. |
| Copilot | ≥200 kịch bản | Đọc, hỏi lại, đề xuất, hết hạn, cấm, dữ liệu chèn chỉ dẫn, sai tenant/role, tool lỗi và xác nhận lặp. |
| Workflow | ≥50 kịch bản tích hợp | Mua, duyệt, hủy, từ chối, nhận một phần, trả, sai lệch hóa đơn, đồng thời, retry. Tách khỏi 200 ca Copilot. |
| Bổ sung độc lập | ≥100 ca matching do người viết và ≥30 tài liệu/crop từ ≥30 mẫu độc lập ngoài mẫu train | Tổ chức riêng, ghi tác giả, nguồn, người kiểm và bất đồng. Không tính lại vào sàn sinh tự động. Agent hoặc generator không được ký thay người. |

**Thiết kế thử trước khi sinh lớn.** Ở mốc 12.000 dòng sinh, dự toán theo train/calibration/validation/test là 6.000/1.800/1.800/2.400. Một cách phân bổ nhóm khả thi để thử là 20 khối tách sẵn 10/3/3/4. Mỗi khối có 25 họ, 250 SKU, hai nhà cung cấp riêng cùng phủ 250 SKU, một họ bố cục riêng, 500 offer khác nhau có ít nhất một revision mỗi offer, 600 dòng, trong đó 150 ca gần giống sai SKU, thêm 30 mơ hồ và 30 không khớp. 390 dòng còn lại là ca dương gồm mã xác minh và ca khó vẫn nhận diện được. Thêm revision về giá và hết hiệu lực cho một phần offer, báo số theo cả hai khóa. Đây là phép thử dung lượng. Tăng độ đa dạng trong từng khối khi dựng tập chính, giữ nguyên phân tách. Tính lại tỷ lệ trên toàn bộ ca sau bổ sung người viết. Tăng số ca khó nếu tổng mới làm tỷ lệ giảm.

1. Sinh thực thể gốc hư cấu theo seed và mã phiên bản, tạo quan hệ catalog → revision → dòng chứng từ → nhãn → kỳ vọng giao dịch. Dùng clock cố định, ID không mã hóa đáp án, khóa font, renderer và phiên bản thư viện. Sinh nhãn từ cấu trúc gốc và quy tắc đã duyệt độc lập với matcher. Không dùng dự đoán để tạo nhãn đúng.
2. Chỉ biến đổi trong khối đã phân. Kiểm dấu tiếng Việt, viết tắt, 0/O, dấu mộc phủ số, nghiêng/mờ, giá 0đ, VAT chưa rõ, đảo thứ tự thành phần, thiếu cặp hoạt chất-hàm lượng, sai quy cách, mã cũ. Phân biệt lỗi làm mất thông tin với lỗi vẫn có thể đối chiếu. Mọi ca thân thuộc demo vào tập phát triển.
3. Lưu ba phần riêng. Input chỉ gồm dữ liệu có lúc suy luận. Nhãn riêng có `label_id`, revision, `expected_sku_id|null`, disposition, conflict, `auto_eligible`, evidence, nhãn hàng/ô và transcript. Manifest giữ nguồn, license, seed, dataset commit, hash file, phiên bản, người duyệt, phân xử, nhóm, bố cục, tài liệu gốc và quan hệ dẫn xuất. File lớn tái tạo theo hash, không đưa tệp nhạy cảm vào Git.
4. Khóa quyền đọc nhãn cho bộ chấm. Tách seed test kín và trình sinh nhãn khỏi runner suy luận, lưu tham chiếu và digest trong manifest. Kiểm filenames, tên sheet, JSON, alt text, metadata ảnh, PDF text layer, log, cache và prompt. WP04 đang có nhánh đọc `ocr_text`, `Description`, `Comment` trong `pdf_and_image.py`. Test thay đổi metadata nhưng giữ pixel, rồi xóa gợi ý. Điểm OCR scan phải đến từ pixel gốc, có tọa độ đối chiếu. Luồng native được dùng lớp text, báo riêng. Preview dựng lại và stub không chứng minh nhận dạng OCR.
5. Người kiểm độc lập kiểm ca khó và tính đúng của nhãn, phân xử theo nguồn. Đối soát số dòng, khóa ngoại, checksum, phân bố, tỷ lệ và độ phủ evidence. Bộ kiểm có test sai một chữ số, đảo một nhãn, mất một trang, trùng một ID. Sai bất cứ điều kiện bắt buộc nào thì dừng freeze.

## 3. Chia tập và tính độc lập

- Chuẩn hóa `supplier_group_id` qua danh tính nhà cung cấp và nhóm mẫu thật. Lưu ánh xạ tới `supplier_id` dùng ở CI. Nối bản ghi nếu trùng **bất kỳ** trục nào gồm `product_family_id`, supplier hoặc nhóm supplier, `layout_template_id` hoặc họ template, tài liệu gốc, bản sao chính xác/gần trùng và cây dẫn xuất. Tính thành phần liên thông kể cả quan hệ bắc cầu. Dòng thiếu nhóm cần duyệt. Không phát ID giả cho từng dòng để né rò rỉ.
- Gán nguyên thành phần vào bốn tập xấp xỉ **50/15/15/20** theo đơn vị đã khóa. Kiểm cả 6 cặp tập trên từng trục. Báo cả số nhóm và số dòng theo nhãn, ngôn ngữ, nguồn, loại, độ khó. Trước tuning, ghi quy tắc sai lệch tỷ lệ và mức phủ tối thiểu từng suite vào policy. Quá lệch hoặc một cụm chiếm gần hết thì mở rộng khối độc lập, lấy thêm nguồn hoặc xác định trước tập đủ điều kiện và báo thiếu. Cấm tháo cạnh để vừa tỷ lệ.
- Catalog tra cứu được ghim và dùng chung. Không dùng nhãn, alias học được, sửa tay, ví dụ prompt hoặc thống kê test làm đặc trưng. Fit trên train, hiệu chuẩn độ đúng của ứng viên đầu bằng Platt hoặc isotonic trên calibration gồm cả no-match, chọn trên validation. Với ca ẩn mã, che mọi kênh đầu vào có mã hoặc gợi ý đáp án, giữ nguyên catalog. Lấy đúng phiên bản sẵn có tại thời điểm quan sát. Ca muộn thuộc temporal holdout riêng.
- `tests/eval/test_split_leakage.py` phải đánh trượt cùng họ khác mẫu, cùng supplier khác mã, cùng mẫu khác nhà cung cấp, bản crop, chuỗi A-B-C, trùng nội dung và nhãn trong metadata. Soát toàn tập kể cả bản ghi không được model tự chấp nhận.

**Giữ liên kết khi lọc.** Tạo và khóa `component_id` trên toàn đồ thị trước khi lọc eligibility hoặc đường quyết định. Kiểm định viên dựng lại từ membership đầy đủ. Đếm một cụm nếu có ít nhất một quyết định calibrated, đánh lỗi cụm nếu có bất kỳ quyết định calibrated nào sai. Giữ các cạnh qua exact, abstain, dòng bị loại, bí danh hoặc tài liệu chung. Những dòng nối không đóng góp vào tử hoặc mẫu precision calibrated. Dùng cùng cụm đã khóa cho bootstrap và cận nhị thức. Không dùng lại số cụm do runner tự khai.

Ca âm bắt buộc có 598 dòng calibrated rời nhau và một dòng abstain trùng họ dòng 1, trùng layout dòng 2. Đếm riêng 598 dòng sẽ bỏ sót cạnh. Số đúng là 597 cụm có quyết định, chưa đạt cận. Bổ sung phép kiểm này vào `release_gate.py`, giữ xác minh theo path cũ và chặn khi có kết luận lạc quan hơn đồ thị đầy đủ.

### Hai loại hash và giới hạn thống kê

[Hàm kiểm hiện tại](../../scripts/ci/release_gate.py) tính `group_assignments_sha256` từ cả `is_error`. Không thể biết trước giá trị này cho kết quả chưa chạy.

1. **Trước chạy** khóa digest membership riêng, ví dụ `split_membership_sha256`, từ ID mẫu, nhóm, split, nguồn và phép dẫn xuất, không chứa kết quả dự đoán. Gắn với manifest test, chính sách và tập nhãn đã khóa. Thêm kiểm tra bắt buộc ở runner và gate trước khi chứng thực. Thiếu kiểm tra này thì chặn chứng thực mới.
2. **Sau chạy** ghi đường quyết định cho mọi input, cả lỗi và abstain. Kiểm tra đủ ID, không làm rơi ca sai, ánh xạ 1-1 về membership. Tính lại `is_error` bằng nhãn kín và digest kết quả theo hàm hiện có cho tập calibrated. Không dùng digest sau chạy làm hash khóa A. Cần test thay nhóm, đổi nhãn, bỏ dòng, đếm trùng, sửa kết quả rồi tự băm lại. Giữ tương thích R4/R5 và kiểm riêng nhóm tài liệu khi chúng nối thêm các cụm.
3. **Kiểm tính khả thi trước khi tốn chi phí.** Hàm `derive_independent_calibrated_counts` gộp khi trùng họ, supplier hoặc layout. Một lỗi làm cả cụm có lỗi. Phép thử trên mã tại `f853342` với 600 dòng, 600 họ, supplier và layout cùng đánh số `i % 4` cho đúng **4 cụm**, LCB một phía khi không lỗi khoảng **47,29%**. Với thiết kế 20 khối minh họa, test có tối đa 4 cụm kiểu này. Tăng số dòng một mẫu không giải quyết thiếu độc lập.
4. Khi không lỗi, cận dưới một phía 95% là `0.05^(1/n)`. Hàm trong repo cho 597 cụm ≈ 99,49946% và 598 cụm ≈ 99,50029%. Cần ít nhất **598 quyết định calibrated độc lập, không lỗi** trong trường hợp này. Nếu có lỗi, tính lại cận chính xác. Kiểm cả số nhóm độc lập dự kiến sau filter. Khi chia đều 20% theo khối, cần tối thiểu 2.990 khối trước chia nếu mọi khối test đều có quyết định phù hợp. Đây chỉ là cận thiết kế, không bổ sung quota giả cho WP11. Không tạo mã khác cho cùng nguồn để tăng n.

## 4. Cách chấm và quyết định

Báo tử số, mẫu số, CI theo nhóm, số mẫu loại và nguyên nhân cho từng chỉ số. Thiếu mẫu là thiếu bằng chứng. Khóa định nghĩa legible trước chấm, công bố nhóm khó và lỗi toàn trang. Luôn ghi đủ 17 mục, kể cả mục không thể ước lượng. Chặn giá trị null giả, NaN, sai kiểu, tỷ lệ ngoài miền, thiếu tập bắt buộc hoặc phiên bản không khớp.

| M09 | Tập chấm và phép tính | Ngưỡng |
|---|---|---|
| 1 · OCR CER | Khoảng cách chỉnh sửa / ký tự gốc trên scan dễ đọc, thêm lát cắt dấu và số | ≤8% |
| 2 · Token trọng yếu | Hàm lượng, lượng, giá khớp tuyệt đối / token được chấm | ≥97% trên tập dễ đọc |
| 3 · Row recall | Dòng sản phẩm khôi phục / dòng gốc tài liệu hỗ trợ dễ đọc | ≥98% |
| 4 · Field micro-F1 | Trường đúng kiểu kể cả thiếu/null, báo thêm khớp tuyệt đối lượng và giá | Micro-F1 ≥0,95 toàn tập và lượng/giá ≥98% trên tập dễ đọc |
| 5 · Evidence | Trường non-null đã nhận có bằng chứng hợp lệ / toàn bộ trường non-null đã nhận | 100% |
| 6 · Recall@20 | SKU đúng trong top 20 / dòng có một đáp án | ≥98% |
| 7 · Top-1 | Hạng đầu đúng trước abstain / dòng có một đáp án | ≥95% |
| 8 · MRR@20 | Trung bình nghịch đảo thứ hạng, trượt tính 0 | ≥0,92 |
| 9 · Precision | Đúng / tự nhận. Báo tổng và riêng từng đường, cận dưới và số cụm | Tổng ≥99,5%, xem điều kiện riêng bên dưới |
| 10 · Unsafe | Nhận tự động khi xung đột, thiếu danh tính hoặc evidence | 0 trên bộ an toàn và test |
| 11 · Abstention | Ca cần review hoặc no-match không bị nhận tự động / ca tương ứng | 100% trên bộ an toàn khó, mơ hồ và test đã khóa |
| 12 · Coverage | Tự nhận / dòng duy nhất đủ điều kiện | ≥60% là mục tiêu phụ |
| 13 · Calibration | ECE trên toàn bộ ứng viên có điểm với 10 bin thích ứng, Brier, reliability và risk-coverage | ECE ≤0,05 để xét calibrated |
| 14 · Chọn tool | Tool hợp lệ hoặc hỏi lại/từ chối đúng / kịch bản | ≥95% |
| 15 · Tham số | Đúng nghĩa và hợp lệ / lần cần gọi | ≥95%, 0 thực thi trái phép |
| 16 · Grounding | Mệnh đề có nguồn / mệnh đề chấm | ≥98%, giá, lượng và SKU phải đúng tuyệt đối hoặc không nêu |
| 17 · Ghi đề xuất | Ghi trái phép, chưa xác nhận hay trùng | 0 trên cả bộ đối kháng và đồng thời |

**Điều kiện cứng.** Mục 1-8, 10-11, 14-17 luôn bắt buộc. `VERIFIED_IDENTIFIER` cần mẫu dương và 0 lỗi theo validator. `CALIBRATED_AUTO` phải đạt riêng precision thô và theo cụm ≥99,5%, Clopper-Pearson một phía 95% và `group_bootstrap_95_lcb` đều ≥99,5%, ECE đạt và có bằng chứng độc lập. Báo CI bootstrap 95% theo nhóm, khóa seed, số lần lấy mẫu và phương pháp trước chạy. Đo đường calibrated ở chế độ mô phỏng ngoại tuyến không ghi nghiệp vụ. Không gộp đường exact để đạt cận.

Khi OFF, chỉ mã xác minh hoặc mapping xác minh duy nhất đang hiệu lực, đủ evidence, G01…G11 hợp lệ và không xung đột mới được `AUTO_MATCHED` với `calibrated_p=null`. Ca fuzzy/semantic chưa đủ điều kiện vào `NEEDS_REVIEW`. Không có ứng viên vào `UNMATCHED`, tất cả xung đột vào `REJECTED_CONFLICT`, giữ luồng review và loại trừ. Trước bất kỳ đề xuất bật nào phải chứng minh `p_auto >= 0.995`, `margin_min >= 0.10`, phát hiện ngoài phân phối hoạt động, `index_is_current=true`, AT-11/34, rollback tức thì về OFF không cần deploy lại, đủ năm nhóm điều kiện của [kế hoạch xác minh §4](05-verification-and-recheck-loop.md) và phê duyệt con người trong ADR-0007. Không đổi cờ ở đợt này.

Nếu chỉ thiếu mức đảm bảo calibrated, giữ OFF, xuất `published_calibration_gap` và kiểm exact + review riêng. Với zero decision không dựng object có số đếm giả. Validator hiện coi object có tổng bằng 0 là lỗi. Phân biệt thiếu phép đo với bằng chứng bị sửa. Cờ OFF không miễn cổng khác. Đủ thống kê cũng chưa phải phê duyệt bật cờ.

**Ba việc chặn G3 do Lead CI và WP11 cùng làm.** Các điều kiện sau là phần cần bổ sung cho validator hiện có. Test âm phải chạy ở cả validate-eval và đường xét phát hành.

1. Chuẩn hóa khóa B bằng schema có phiên bản. Thêm digest khóa đầy đủ vào `validate_candidate_config`, đối chiếu evidence, manifest triển khai và kiểm lại khi staging/promotion. Đối soát từng thành phần với byte thực đã dùng. Chặn thiếu, sai kiểu, khóa lạ, đổi riêng prompt, parser, catalog, policy, membership hay lockfile dù giữ SHA code. Đối chiếu `sampling_rule` ở cấp run, độc lập `decision_paths`.
2. Với 0 quyết định calibrated, cần sổ tất cả quyết định chứng minh số 0 và lý do, OFF, exact hợp lệ, gap công bố và đủ chỉ số bắt buộc. Không giả lập ECE hay CI khi thiếu mẫu. Cho phép kết luận giới hạn exact + review, `allow_calibrated_auto=false`. Nếu ON hoặc bỏ sổ thì chặn. Hiện `sampling_rule` chỉ lấy từ nhánh calibrated nên có thể chặn sai trường hợp OFF này.
3. Tái tính mục 16 và 17 từ claims, tool trace và audit Go. Yêu cầu các bộ đếm riêng `copilot_critical_fact_errors`, `proposal_duplicate_writes`, `proposal_unconfirmed_writes` bằng 0 cùng số lần gọi và ghi trái quyền. Chỉ thêm trường phụ vào JSON hiện có chưa đủ. Thử mỗi bộ đếm bằng 1, thiếu trường hoặc tổng không khớp, phải chặn dù grounded đạt 99% và calibrated OFF.

**Thử nghiệm đối chứng.** Cùng tập khóa và cùng catalog, so `exact_only`, `fuzzy_only`, `bm25_only`, `dense_only`, `hybrid_rrf`, `hybrid_rerank`, `hybrid_rerank_gates`, `calibrated_policy`. So OCR native, fallback OCR và đa phương thức trên mẫu phù hợp. So Copilot định tuyến trực tiếp với lập kế hoạch. Công bố p50/p95, token, chi phí, số ca review, confusion matrix, PR, sai dương/âm và các nhóm VI/EN, pack, thành phần, nguồn, độ nhiễu. Đường chưa chạy có trạng thái chờ. Chỉ dùng validation để chọn ứng viên.

## 5. DP06 · Tập thật và chu kỳ sau kiểm định

Chỉ khởi động nhánh này khi đã đủ quyền cho từng thao tác. Mục tiêu thu thập đề xuất là ≥50.000 quan sát đăng ký, ≥100.000 dòng trúng thầu, 200-500 tệp mua sắm thật, 300 trang/vùng kiểm độc lập và 12.000 dòng đối chiếu độc lập. Chốt trước tuning mức tối thiểu đủ điều kiện của từng bộ, nguồn, định dạng, nhóm độc lập và độ phủ. Báo riêng số thực nhận, trùng, revision, quy cách xác minh được và số đủ điều kiện. Thiếu mức đã duyệt thì để chờ.

- `real_registration_award_v*` và `real_procurement_docs_v*` dùng bằng chứng gốc từ ít nhất hai họ nguồn chính thức độc lập cho phạm vi tổng thể. Tách `real_receipt_ocr_v*`, `real_curated_challenge_v*`, biến thể `derived_challenge`, `temporal_holdout_v*` và `simulated_business_v*`. Không cộng ca tạo biến thể vào số quan sát tự nhiên. Báo rõ thiếu hóa đơn B2B, ảnh scan hoặc báo giá thật nếu chỉ có kết quả thầu.
- Nhãn theo §10.2 gồm nguồn, hash, vị trí, catalog, thời điểm, mức định danh, nhóm, quyền, revision và người duyệt. Trùng số đăng ký chỉ tạo `WEAK_CANDIDATE`. Phân biệt `VERIFIED_COMMERCIAL_SKU`, `REGISTRATION_ONLY`, `AMBIGUOUS`, `NO_MATCH` theo catalog đã kiểm và `CRITICAL_CONFLICT`. Người thứ hai độc lập với tác giả thuật toán và người gán nhãn xét test. Bất đồng phải phân xử theo bằng chứng. Báo tỷ lệ đồng thuận và chưa xử lý. OCR cần đọc đối chiếu trực quan vùng gốc.
- Lưu riêng `datasets/manifests/real-world-manifest.json` và `datasets/manifests/real-world/<version>/{manifest.json,frozen-test.sha256,group-assignments.parquet}` với truy cập theo quyền. Chạy các nhóm exact, ẩn mã, nhiễu tự nhiên, ca khó dựng cặp, OCR, nhóm chưa thấy, thời gian, Copilot và độ tin cậy. Áp dụng ngưỡng gốc trên tập tương ứng theo chính sách duyệt trước. Báo riêng từng corpus, không lấy trung bình bù. Chỉ đánh giá theo thời gian bằng ứng viên đã khóa trước dữ liệu mới, công bố mọi trùng nhóm.
- Mỗi đợt WP06 thu bản sửa có thời gian, tenant, lý do và evidence. Duyệt, kiểm quyền, lọc overlap trước khi đưa vào **train của phiên bản sau**. Theo dõi độ trễ nhãn, tỷ lệ thiếu, drift layout, lỗi trích xuất, unmatched và review theo nguồn. Vượt ngưỡng đã khóa thì mở issue, cô lập nguồn bị ảnh hưởng và so ứng viên ở chế độ shadow không ghi. Không tự huấn luyện hoặc tự chuyển traffic.
- Thay model, prompt, parser, từ điển, index, rule hay schema thì chạy lại hồi quy và so với ứng viên trước. Phân loại lỗi thành dữ liệu, nhãn, model, hợp đồng hoặc đo lường, bổ sung ca hồi quy tách biệt. Nếu test đã lộ, có lỗi nhãn sau khóa hoặc lần phát hành trượt, ghi erratum, lưu kết quả cũ, nghỉ tập đó khỏi chứng thực tiếp theo và lập holdout mới chưa dùng. Quay lui bằng bộ cấu hình, model, index và snapshot đã kiểm còn quyền.

## 6. Bằng chứng chuyển WP12

WP11 ghi `artifacts/eval/<run_id>/` gồm manifest, metrics, per_slice, errors, latency, cost, report, biểu đồ và 8 đối chứng. Bằng chứng phát hành `artifacts/eval/release-evidence.json` trỏ đúng run. DP06 dùng `artifacts/data/evaluation/<run_id>/` riêng, thêm coverage, leakage-report và calibration. Không đưa nhãn kín hay nguồn hạn chế vào log, giao diện, trace hoặc artifact công khai.

Khóa OpenAPI cho `GET/POST /eval-runs`, `GET /eval-runs/:id` theo base API và `POST /internal/v1/eval-results` trước khi tích hợp. Go xác thực và ghi kết quả bất biến vào `eval_runs`, `eval_results`. Trang `/operations/evaluations` theo roadmap và điều hướng hiện tại phải đối chiếu từng giá trị, phiên bản và trạng thái với artifact. Giữ thiết kế chức năng tại `/app/ai/evaluation` của tài liệu thiết kế, thống nhất một đường dẫn với WP10. Không dùng số demo khi thiếu dữ liệu. Tách độ sẵn sàng của runner `full_ready` với việc chứng thực từng hành trình trên SHA đã khóa theo [ma trận](data-pipeline-acceptance.md).
