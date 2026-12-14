# Chạy Airflow cục bộ với nguồn tổng hợp

Đây là phép thử DP02 cho một lô cấu trúc đã duyệt. Dùng Docker Linux x86-64, Python 3.12, uv và tar. Chạy tại thư mục gốc sau khi `make dp-bootstrap`, `make dp-up` và `make dp-health` đã thành công. Không chạy song song với một phiên xuất bản khác của cùng lô.

```sh
uv run --project data --frozen --no-sync python scripts/data/airflow.py bootstrap
uv run --project data --frozen --no-sync python scripts/data/airflow.py test
```

Bootstrap lấy image Python theo digest khi cần và tải wheel Linux theo [lockfile có SHA-256](../../data/orchestration/requirements.txt). Thư mục cache mặc định là `.local/airflow`. Có thể đặt `DP_AIRFLOW_CACHE` sang ổ đĩa khác có quyền ghi riêng và được Docker Desktop chia sẻ. Khi thay dependency, tạo lại lock bằng lệnh sau và kiểm tra lại cả hai bước trên.

```sh
echo apache-airflow-core==3.4.1 | uv pip compile - --python-platform x86_64-manylinux_2_36 --python-version 3.12 --generate-hashes --no-build --no-header --no-annotate -o data/orchestration/requirements.txt
```

## Phạm vi thực thi

- Lệnh test chạy [dag.test()](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/debug.html) trong container chỉ đọc, tắt mạng, dùng SQLite tạm riêng cho metadata. Giới hạn một CPU, 900 MiB và 128 tiến trình. Việc nạp DAG được kiểm tra thêm bằng cách chặn DNS và kết nối socket.
- DAG `dp_warehouse_publish` chỉ khởi chạy thủ công. Pool `dp_publisher` có một slot, mỗi lần chạy dùng một task tại một thời điểm. Không tự động chạy bù. Mỗi phiên có thư mục yêu cầu riêng. Container được ghi dấu yêu cầu, chỉ đọc hồi đáp và không thấy khóa truy cập, thư mục dữ liệu hay Docker socket.
- Host chỉ chạy `python -m pharmamatch_data.cli run` trên các fixture đã khóa. Truy cập PostgreSQL control và MinIO của stack data đi qua host. Worker có 360 giây cho một lần chạy, task có 420 giây và DAG có 15 phút. Task cấu hình một lần thử lại khi hết giờ. Dữ liệu sai, thiếu quyền, mã thoát khác 0 hoặc receipt không hợp lệ chặn ngay. Kiểm soát đồng thời xuyên container do khóa PostgreSQL và con trỏ phiên bản bảo đảm.
- Host kiểm tra XCom duy nhất là UUID của release đã trả về rồi đọc lại hai manifest và đối chiếu snapshot qua tài khoản data. Kết quả ở `artifacts/data/runs/<id>/dag-run.json`, log cùng thư mục. Khi gặp `Private batch rejected`, kiểm tra lại `make dp-health`, trạng thái lô đang chạy và quyền nguồn. Dùng CLI cục bộ để chẩn đoán trong phạm vi đã duyệt, không đưa stderr của worker lên Airflow.
- Để kiểm tra chạy lặp, giữ nguyên mã và cấu hình, chạy test hai lần. Hai DAG run phải khác ID, cùng release và snapshot. Khi workspace thay đổi trong lúc chạy, chờ mã ổn định trước khi chạy lại.

## Giới hạn bằng chứng

Chế độ này tạo DagRun thật và kiểm tra trạng thái task, cấu hình pool và XCom trong SQLite. Chưa chứng minh tranh chấp slot qua scheduler, phục hồi sau sự cố scheduler, hành vi retry của executor khi vận hành, hoặc ảnh giao diện Airflow. Metadata tạm chấm dứt cùng container. DAT-06 và DAT-12 vẫn cần đối chiếu độc lập với yêu cầu đầy đủ. Không có lịch tự động, nguồn thật, OCR, ghi vào hệ thống nghiệp vụ hay quyền phát hành production.
