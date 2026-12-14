# Kiểm tra bản nháp danh mục DP03

Sau khi `make dp-run` tạo bản tổng hợp trong kho riêng, thay `<uuid>` bằng `release_id` vừa nhận. Chạy từ thư mục gốc.

```sh
uv run --project data --frozen --no-sync python -m pharmamatch_data.cli catalog propose --release <uuid> --tenant synthetic-local
```

`synthetic-local` là vùng thử nghiệm cố định. Lệnh chỉ đọc bản hiện hành có quyền xử lý cục bộ. Mỗi lần chạy đều kiểm tra lại con trỏ và quyền, dựng lại Silver từ hồ sơ gốc và đối chiếu hash. Tệp nằm trong `artifacts/data/proposals/synthetic-local/<uuid>/` và chỉ phục vụ kiểm tra ngoại tuyến.

- `manifest.json` ghi lý do loại từng dòng, khóa đề xuất, hash yêu cầu, vị trí dòng trong CSV và tham chiếu bằng chứng. `expected_sku_revision` và `go_receipt` còn trống. Chưa có xác nhận người dùng.
- `draft-0001.csv` và các phần kế tiếp dùng đúng 13 cột WP02. Từng tệp có tối đa 5.000 dòng dữ liệu và 2 MiB, tính cả tiêu đề, dấu nháy và ký tự xuống dòng. Khi không có dòng đủ điều kiện, chỉ ghi manifest. Lần chạy lại từ chối ghi đè nếu tệp khác nội dung.
- Chỉ lập bản nháp cho dòng đăng ký có ngày quyết định và ngày hiệu lực phù hợp tại thời điểm quan sát, đủ bằng chứng thương mại trong fixture. Đính chính hoặc thu hồi, kể cả thiếu ngày, chặn đăng ký liên quan. RFQ và kết quả thầu không sinh SKU hay chào giá.

Quy ước cục bộ của fixture dùng `Example A` đến `Example C` làm mã thành phần tổng hợp, lấy SKU làm mã họ tạm thời và quy đổi quy cách hộp sang tổng viên theo hai thừa số đã đối chiếu. Không suy diễn loại bao bì trung gian. Trạng thái chỉ là `DRAFT`, danh sách mã định danh đã xác nhận để trống. Kết quả so khớp trong Silver chỉ có ý nghĩa trên fixture. Mọi bản nháp đều chưa qua WP05 và chưa xác minh hiệu lực hiện tại.

## Kiểm thử

```sh
uv run --project data --frozen --no-sync python -m pytest -q data/tests/quality/test_catalog.py
```

Để kiểm tra với Go, dùng phiên bản trong `services/core/go.mod`, có sẵn các module trong cache. Đặt `DP_GO_PREFLIGHT=1` trước khi chạy lệnh trên. Trên PowerShell dùng `$env:DP_GO_PREFLIGHT = '1'`. Ca này chạy `go test -overlay` trên gói catalog và kiểm tra `readSpreadsheet` cùng `previewRows` thực tế. Không sửa mã Go đang được theo dõi. Nếu chưa bật cờ, ca này được ghi là bỏ qua.

DAT-18 vẫn chờ kiểm tra quyền tenant qua Go, G01–G11, so sánh phiên bản hiện hành, chọn dòng và xác nhận của người có quyền, commit theo lô, tiếp tục sau gián đoạn và đối chiếu biên nhận. Không đưa tệp này vào doanh nghiệp thật.
