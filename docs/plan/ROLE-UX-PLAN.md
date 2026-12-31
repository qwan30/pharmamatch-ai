# PharmaMatch AI · Kế hoạch UI/UX và luồng công việc theo vai trò

**Trạng thái** · Kế hoạch để duyệt, chưa triển khai. Căn cứ [PRODUCT-BRIEF](./PRODUCT-BRIEF.md), [đặc tả §1-2, §4, §9-11](../spec%20%285%29.md) và [thiết kế §4, §7](../design%20%282%29.md). Các đường dẫn màn hình dưới đây theo giao diện kết nối Go của pm-v2. Tên màn hình trong đặc tả có thể mang tiền tố khác.

**Quyết định ưu tiên** · Bắt đầu từ yêu cầu mua của Buyer. Giữ Documents trong Workspace và Dashboard cho người có quyền. Dùng lại trang nghiệp vụ của từng vai. Việc đầu tiên cần thử trên bản sẽ tích hợp là đi từ yêu cầu mua sang đơn, phiếu nhận, hóa đơn rồi quay lại đúng yêu cầu. Chỉ sửa đoạn làm người dùng mất dấu hồ sơ, hiểu sai số liệu hoặc không biết ai cần làm tiếp.

**Đọc nhanh** · [Điểm vào của 10 vai](#2-khung-điều-hướng-và-điểm-vào) · [Luồng từng vai](#3-luồng-theo-vai-và-thay-đổi-cần-thử) · [Điểm nối dữ liệu](#4-những-điểm-nối-cần-kiểm-tra-trước-khi-đề-xuất-api-mới) · [Ca nghiệm thu](#5-ca-nghiệm-thu-xuyên-vai) · [Checkpoint](#6-checkpoint-nhận-bàn-giao-từ-thread-kiểm-chứng) · [Thứ tự thực hiện](#7-thứ-tự-triển-khai-đề-xuất-sau-khi-được-giao-code)

## 1. Phạm vi đối chiếu và cách ra quyết định

| Mốc | Đã đối chiếu | Cách sử dụng |
|---|---|---|
| `main` tại `fbe5d1d` | Brief, đặc tả, thiết kế, ảnh README và video có phụ đề | Dùng làm mốc truyền thông. Ảnh Admin không đại diện cho mọi nhân viên. |
| `codex/pm-v2` tại cùng HEAD, 179 mục thay đổi cục bộ lúc rà | Đọc cả tệp mới chưa theo dõi, nhánh giao diện kết nối Go, API, quyền, test và ảnh lưu | Mốc để tái sử dụng. So mỗi commit HEAD sẽ bỏ sót màn hình mới. |
| Ứng viên `798a15f` | Bản đối chiếu 182 đường dẫn, có điều chỉnh bổ sung. Đợt kiểm chứng 13 nội dung CV đang làm dở | Dùng chứng cứ theo đúng phiên bản và phạm vi. Kết quả tiếp theo thuộc checkpoint C0-C4. Không coi đây là bản đã đưa vào main. |

**Quy ước đọc kế hoạch**

- **Giữ** · Đã có trong mã hoặc bằng chứng được chỉ định. Không tạo hạng mục xây lại.
- **Chỉnh** · Thay đổi UX đề xuất dựa trên quan sát tĩnh hoặc ảnh. Chỉ triển khai nếu còn tái hiện sau C0.
- **Xác minh** · Chưa đủ cơ sở về dữ liệu, quyền hoặc hành vi khi chạy. Ghi câu hỏi, chủ thể quyết định và cách đóng. Không suy ra tính năng chưa được xây.
- **Checkpoint** · Tiếp nhận kết quả của luồng kiểm chứng riêng. Không khởi động lại công việc đó trong kế hoạch này.

**Danh mục nguồn để kiểm tra lại.** Đường dẫn tương đối trong bảng tính từ gốc worktree pm-v2. Tệp mới ở đó có thể chưa tồn tại trên main. Viết tắt `UI` là `apps/web/components/`, `Core` là `services/core/internal/`, `E` là `artifacts/verify/resume-evidence-20261220/` tại workspace chính.

| Mã | Nơi đối chiếu | Điều đã quan sát, giới hạn |
|---|---|---|
| S1 | `Core/platform/db/tenant.go` hàm Permissions, `Core/tenant/{master,change}.go`, `services/core/cmd/seed/main.go` | Quyền theo vai và theo thao tác. Tài khoản seed manager là Admin ở Hà Nội. Không có vai Manager riêng. |
| S2 | `UI/client.tsx` đoạn chọn tổ chức, `UI/nav.tsx` hàm servicePage và logo, `UI/shell.tsx`, `apps/web/features/settings/foundation.tsx` | Sau đổi ngữ cảnh, nhánh nội bộ tới Settings, logo thường tới Catalog. Menu demo dùng cơ chế khác. |
| S3 | `UI/documents/{index,matches,portal}.tsx`, `UI/review/index.tsx`, `Core/review/apply.go`, `services/core/queries/review.sql` | Có hàng đợi, nhận việc 15 phút, đối chiếu nguồn, Apply, xử lý chứng từ cổng nhà cung cấp. Apply trả mã kết quả. |
| S4 | `UI/procurement/{purchase-requests,sourcing,purchase-orders,approvals}.tsx`, `Core/procurement/orders.go`, `docs/plan/25-buyer-sourcing.md` | Có chọn nguồn ngay trên PR, phương án theo hạn mức, lịch sử, liên kết dòng gốc, danh sách PO đã tạo, phê duyệt theo bước. |
| S5 | `UI/fulfillment/{receiving,inventory,invoices,pilot}.tsx`, `apps/web/lib/core.generated.ts`, `Core/tenant/master.go` | Có phiếu nhập, lô, trả hàng, đối soát và thử nghiệm kế toán. Có bộ lọc theo PO ở API. Không mặc định UI đã nhận bộ lọc qua URL. |
| S6 | `UI/reporting/{index,exports,impact}.tsx`, `services/core/queries/reporting.sql`, `UI/operations/{index,trace}.tsx` | Số liệu tổ chức, báo cáo, xuất, nhật ký, tác vụ, truy vết, dữ liệu nghiên cứu. |
| S7 | `UI/catalog/index.tsx`, `UI/copilot/{index,weekly,decision-packet}.tsx`, `Core/copilot/research_tools.go`, `docs/plan/26-p0-reliability.md` đến `28-procurement-intelligence.md` | Có kiểm tra danh mục, xử lý giá, phân tích tuần có điều kiện và công cụ quan sát. Phân biệt mã đã viết với tùy chọn đang bật. |
| S8 | `tests/integration/test_buyer_journey.py`, `.agents/skills/verify-pharmamatch/scripts/buyer-sourcing.ts`, ảnh `artifacts/verify/{procurement-sourcing-approvals,three-way-invoice-reconcile}/mobile.png` | Có ca mua 10/12. Chọn nguồn qua trình duyệt, phần sau có API và Admin. Hai ảnh di động là ví dụ bố cục riêng. |
| S9 | `E/pending-final.json`, `E/completion-audit.md`, `E/regression-coverage.md`, `E/journeys/english-procurement-1224-090321/test-results.json` | Ứng viên, kiểm thử F01-F27, lượt chạy riêng. Cập nhật từ hồ sơ mới nhất khi tiếp tục checkpoint. |

## 2. Khung điều hướng và điểm vào

### 2.1 Sau khi chọn tổ chức, bấm logo hoặc quay về trang đầu

**Lần đầu theo đặc tả §4.1** · Admin thiết lập tổ chức, kho, chính sách và thành viên. Catalog kiểm tra dữ liệu và xác minh trạng thái chỉ mục. Buyer thấy Dashboard với hướng dẫn khi chưa có dữ liệu và lối vào Documents hoặc tạo PR. Xác minh tín hiệu hoàn thành hướng dẫn đang có. Nếu chưa xác định được, giữ Dashboard làm mốc cho Buyer và dùng lối tắt vào PR, không đoán từ việc danh sách trống.

**Những lần làm việc sau, đề xuất theo S1-S2** · Chọn cùng một đích hợp lệ cho các thao tác về trang đầu theo bảng dưới. Giữ liên kết sâu nếu còn đúng tổ chức và quyền. Khi đổi tổ chức, xóa ngữ cảnh hồ sơ cũ, lấy lại quyền rồi chọn đích mới. Nút Back không được làm hiện lại dữ liệu tổ chức trước. Không chuyển tất cả người dùng qua Dashboard.

| Vai đơn lẻ | Đích đề xuất | Việc đầu tiên | Giới hạn cần giữ |
|---|---|---|---|
| Buyer | `/purchase-requests` | Tìm yêu cầu mở hoặc mới phân bổ một phần | Không tự duyệt. |
| Reviewer | `/review` | Xem việc đang giữ hoặc nhận dòng tiếp theo | Quyền Apply không bao gồm quyền lập PO. |
| Catalog | `/catalog` | Kiểm tra SKU, bí danh và phiên bản | Không có quyền chung để mở Documents hoặc Apply. |
| Approver | `/approvals` | Xem bước đang chờ và điều kiện duyệt | Không tự động có Dashboard hay quyền điều phối đơn. |
| Warehouse | `/receipts` | Ghi nhận hàng theo PO đủ điều kiện | Không coi danh sách phiếu đã tạo là toàn bộ hàng đang về. |
| Finance | `/invoices` | Xử lý hóa đơn thiếu liên kết hoặc sai lệch | Chấp nhận hóa đơn không tạo thanh toán. |
| Admin | `/dashboard` | Xem tình hình tổ chức, truy cập quản trị | Tuân thủ phân tách nhiệm vụ kể cả khi có nhiều quyền. |
| Auditor | `/audit` | Truy hành động theo hồ sơ | Không ghi nghiệp vụ, không tự chạy đánh giá hay thử lại job. |
| Operator | Điểm vào giới hạn theo quyền máy chủ | Thông báo phạm vi nếu chưa có quyền tác vụ | Chỉ vào `/operations/jobs` khi thực sự có quyền. Không mặc định cấp quyền tenant. |
| SupplierPortal | `/documents` ở chế độ cổng riêng | Nộp và theo dõi chứng từ của đúng nhà cung cấp | Chỉ `portal.submit`. Không dùng điều hướng nội bộ. |

Dashboard hiện dựa trên `report.procurement.read` của Admin, Auditor, Buyer và Finance. Duy trì đường vào cho bốn vai này. **Quản lý** là nhu cầu xem số liệu tổng hợp của người được cấp quyền. Không tạo thêm vai Manager hay Marketing. Tài khoản dịch vụ không có giao diện tương tác.

**Nhiều vai** · Đề xuất giữ trang nghiệp vụ hợp lệ gần nhất trong cùng tổ chức. Lần đầu có nhiều đích, cho chọn từ những trang hiện truy cập được. Không dùng thứ tự mảng vai, không mạo danh vai khác và không cộng quyền portal với quyền nội bộ. Nếu chưa có trang hợp lệ, hiển thị tên tổ chức, lý do, đổi tổ chức và đăng xuất. Chốt hành vi lần đầu với Admin trước khi làm. Không lưu mã giao dịch của tổ chức cũ làm trang mặc định.

### 2.2 Cấu trúc dùng chung trên giao diện BuyOps

| Vị trí | Nội dung và tương tác đề xuất |
|---|---|
| Thanh trên | Giữ tổ chức, ngôn ngữ, mô phỏng, tìm kiếm theo phạm vi. Kiểm tra cả logo, nút cài đặt, tìm kiếm và URL gõ tay của portal. |
| Thanh bên | Giữ nhóm Workspace và Documents đúng vị trí theo quyền. Đánh dấu trang hiện tại. Không thêm mười dashboard hay bản sao menu theo phòng ban. |
| Đầu danh sách | Tên việc, bộ lọc đang dùng, phạm vi đếm, cách xóa lọc. Tách “Chờ xử lý của tổ chức”, “Tôi đã nhận” và “Đủ điều kiện duyệt”. Không gắn nhãn cá nhân cho dữ liệu chung. |
| Đầu chi tiết | Số nghiệp vụ dễ đọc, trạng thái, kho, đối tác, phiên bản quan trọng và nút hành động chính. Kèm lý do khi bị chặn, vai tiếp theo và liên kết tới đúng hồ sơ nếu được phép. Không bịa người đã nhận việc. |
| Thân trang | Kết luận và sai lệch trước, bảng dòng và nguồn tiếp theo, nhật ký kỹ thuật sau cùng. Giữ nguyên mã lỗi trong phần chi tiết. Dùng chữ và biểu tượng cùng màu trạng thái. |
| Quay lại | Khôi phục bộ lọc, vị trí và dòng vừa mở nếu còn hợp lệ. Sau ghi thành công, lấy dữ liệu mới. Nếu mục rời hàng đợi, thông báo kết quả rồi chuyển tiêu điểm về mục kế tiếp. |

**Dashboard tổ chức** · Giữ KPI và hàng đợi hiện tại. Thử thay khối lặp tỷ trọng hàng đợi bằng các lối vào công việc theo quyền nếu người dùng không tìm được bước tiếp theo. Hiển thị đơn vị riêng cho dòng, đơn, hóa đơn, lô. Không lấy tổng hỗn hợp làm thứ tự ưu tiên. Chỉ mở danh sách đã lọc khi tập bản ghi khớp nghĩa KPI. Ví dụ, truy vấn tổng quan đếm cả `EXCEPTION` và `CORRECTION_REQUIRED`, nhưng tab hóa đơn hiện có `EXCEPTION`. Kiểm tra trạng thái thực và khả năng lọc trước khi nối hai màn hình. Nếu chưa khớp, dùng “Mở danh sách hóa đơn” và không hứa hiển thị đúng số đang đếm.

### 2.3 Documents · giữ một mục, làm rõ ba kết quả

Giữ danh sách, tải lên, cách ly, quét, trạng thái xử lý, kiểm tra dòng và xem bản gốc theo quyền. Đặt loại chứng từ, đối tác, tình trạng và việc tiếp theo trước thông tin kỹ thuật của tệp. Nếu chưa rõ loại, yêu cầu xác minh trước khi áp dụng. Khi bị cách ly hoặc từ chối, chỉ cho thao tác hợp lệ và nêu lý do an toàn. Không tạo bản sao chứng từ trong từng phân hệ.

| Loại | Trước khi áp dụng | Sau khi áp dụng và vai nhận việc |
|---|---|---|
| Báo giá | Đối chiếu SKU, giá, hiệu lực, số ngày giao, phí mỗi dòng và thuế còn thiếu | Thông báo số chào giá mới, cập nhật, loại trừ. Buyer dùng khi chọn nguồn. Không tự tạo nhu cầu. |
| Danh sách mua | Xác nhận kho và ngày cần, số lượng theo quy cách | Mở PR nếu có quyền. Buyer kiểm tra nhu cầu và phân bổ. |
| Hóa đơn | Giữ số và ngày hóa đơn. Ô PO hiện nhập UUID tùy chọn. Thử thay bằng tìm theo số PO, lọc nhà cung cấp và kho, dùng ID nội bộ. Nếu chưa chắc, cho để trống. | Tạo hóa đơn nháp rồi chuyển Finance liên kết hoặc đối soát. Người không có quyền đọc hóa đơn chỉ nhận kết quả phù hợp. Không chuyển hóa đơn thành PR. |

Kiểm tra `review.apply` khi chứng từ sẵn sàng. Finance có quyền hóa đơn nhưng vai đơn lẻ không có `review.apply` trong S1. Cho phép theo dõi công đoạn đúng quyền. Kiểm thử khi Apply đã thành công nhưng người dùng tải lại hoặc bấm lần nữa.

**T8 · Loại chứng từ** · S3 chặn `UNKNOWN` tại Core với `409 INVALID_STATE`. Kiểm tra cả thao tác từ UI và API, không phát sinh chào giá, PR hay hóa đơn khi chưa xác định loại. Xác minh ai được xác nhận loại và có đường sửa hợp lệ hay chưa. Nếu chưa có, nêu rõ vướng mắc cho người phụ trách, không tạo nút xác nhận giả. Dùng ba mẫu đã xác minh độc lập để thử ba đầu ra trong bảng và trường hợp phát lại.

## 3. Luồng theo vai và thay đổi cần thử

### R1 · Buyer - từ nhu cầu đến phần còn thiếu

**Giữ S3-S4, S7-S8** · PR có bộ lọc `PARTIALLY_ALLOCATED`, số còn lại, chọn nguồn và danh sách PO. Phương án đã có hạn mức, chi phí, tồn kho, lý do thiếu, lịch sử giá, lựa chọn nguồn và đường dẫn `/documents/{id}#row-{rowId}`. Giữ cách chọn thủ công và đề xuất Copilot có xác nhận.

1. Vào PR, giữ tìm kiếm và tab trạng thái. Thử thêm lọc kho bằng `warehouseId` sẵn có trên API nếu bản đích chưa có. Đưa số còn phải chọn nguồn, ngày cần nếu có và lý do gần nhất lên trước thông tin kỹ thuật. Không trừ tồn kho lần hai khỏi nhu cầu ròng.
2. Mở PR, so cùng SKU và quy cách. Trên phương án, đưa “Mua được 10/12 hộp · thiếu 2 do hạn mức” lên trước bảng. Dòng dưới là tổng tới kho, hạn mức, số còn lại và nguồn. Với nhiều SKU, hiển thị theo dòng và số dòng thiếu. Không cộng hộp khác quy cách thành một tỷ lệ đáp ứng.
3. Thuế, phí chưa biết khác số 0 đã xác nhận. Khi không có phương án đối chứng cùng lượng, thay tiêu đề “Tiết kiệm dự kiến” bằng “Chưa có phương án cùng số lượng để so sánh”. Nếu phương án đắt hơn, ghi rõ phần tăng. Không đặt lại thuật toán chọn nguồn.
4. Xem nguồn, quay lại giữ ngữ cảnh, xác nhận một hay nhiều nháp theo nhà cung cấp. Báo giá hoặc nhu cầu thay đổi thì buộc xem lại phương án mới. Không tự gửi. Sau tạo, nêu rõ PO nào đã tạo và dòng nào còn thiếu. Chặn gửi lặp khi đang chờ.
5. Gửi duyệt, theo dõi từ chối hoặc mất hiệu lực, xem lý do và sửa theo thao tác hợp lệ. Sau duyệt, gửi mô phỏng và theo dõi đến khi có thể đóng PO. **Chỉnh** chiều PO về PR qua `sourceRequestId` khi có. Đơn không có PR nguồn không hiển thị liên kết giả.

**Nhánh quản lý nguồn hàng** · Giữ `/suppliers`, `/offers`, `/offers/compare` trong `UI/catalog/{suppliers,offers}.tsx`. Khi chưa có nguồn hợp lệ, chỉ ra nguyên nhân và đường quay lại kiểm tra nhà cung cấp, ánh xạ SKU, lượng tối thiểu hoặc hiệu lực. Buyer có thể đề xuất ánh xạ. Người có `alias.approve` xác minh độc lập. Phân biệt so sánh báo giá rời với việc phân bổ theo PR có hạn mức. Không tự đưa chào giá chưa xác minh vào phương án.

**Nghiệm thu** · Buyer quay về đúng PR sau đối soát, phân biệt phần chưa đặt với hàng đang về. Nếu đủ quyền và quy tắc cho phép, có thể chọn nguồn cho phần còn lại hoặc hủy phần chưa phân bổ có lý do. Không tự tăng hạn mức hay tạo nhu cầu mới.

### R2 · Reviewer - chứng từ và dòng cần xác minh

**Giữ S3** · Documents → `/review?documentId=…` → `/review/{taskId}`. Đã có bộ lọc việc đang giữ, ba vùng nguồn / hiệu chỉnh / ứng viên, lý do, nhận việc, trả việc, chuyển cấp, loại dòng và đối chiếu lại.

- Ưu tiên “Sai hàm lượng”, “Thiếu quy cách” hoặc “Đơn giá chưa rõ” trước mã quy tắc. Hiển thị giá trị nguồn cạnh ứng viên, vị trí ô hoặc trang và phiên bản. Ghi rõ vì sao không được xác nhận.
- Khi nhận việc, hiển thị thời điểm hết hạn từ máy chủ. Hết hạn hoặc có người nhận trước thì tải trạng thái mới, không ghi đè. Việc đã chuyển cấp phải phân biệt với việc cá nhân đang giữ.
- Có bằng chứng thì sửa, ghi lý do, đối chiếu lại. Thiếu nguồn thì chuyển xử lý hoặc loại dòng theo chính sách. Không cho bỏ qua xung đột. Sau dòng cuối, quay về chứng từ và hiển thị lý do còn chặn hoặc hành động Apply đúng loại.
- Khi xem toàn bộ hàng đợi có cả chứng từ portal đang giữ. Phân biệt “Xác minh lần nộp” với “Xác minh SKU”. Giải quyết lần nộp không đồng nghĩa đã duyệt mọi dòng.

**Nghiệm thu** · Hai người cùng nhận một dòng chỉ một người sửa được. Bộ lọc chứng từ được giữ khi quay lại. Kiểm tra riêng quyền sửa trường định danh quan trọng theo đặc tả, không suy từ một cờ `review.decide`.

### R3 · Catalog - chất lượng mã hàng

**Giữ S1, S3, S7** · Danh mục, chi tiết SKU, nhập và xem trước, bí danh, phiên bản, trạng thái chỉ mục. Từ Review mở ứng viên theo SKU. Thay đổi dữ liệu gốc theo quyền và quy tắc kiểm duyệt, quay lại dòng cần đối chiếu bằng phiên bản mới.

**Chỉnh** · Ưu tiên định danh, quy cách và trường còn thiếu trước thông số chỉ mục. Tại chi tiết Review, đường dẫn Documents hiện được dựng trong phần tiêu đề. Với Catalog đơn lẻ thiếu `document.read`, chỉ dùng bằng chứng được phép trong task. Không đưa tới liên kết bị từ chối, không ngầm cấp quyền gốc. Nếu thiếu căn cứ thì bàn giao Reviewer có quyền.

**Nghiệm thu** · Catalog không Apply thay Reviewer. Không tự duyệt bí danh mình đề xuất. Kiểm tra trường hợp chỉ mục chưa cập nhật, SKU thay phiên bản và kết quả cũ trong Review. Rebuild hiện đòi `org.manage`, tách khỏi quyền xem trạng thái.

### R4 · Approver - duyệt đúng phiên bản, đúng người

**Giữ S1, S4, S5** · Hàng đợi đã có thẻ đơn, trạng thái theo trang, bước duyệt, `canApprove`, lý do bị chặn, mở PO và hộp xác nhận. Duyệt điều chỉnh và trả kho đang ở các tab Inventory, không trộn chúng vào danh sách PO.

**Chỉnh** · Trên di động, đưa thẻ chờ duyệt và lý do lên trước ba biểu đồ. Nếu rỗng, hiển thị trạng thái rỗng ngay sau bộ lọc và thu gọn biểu đồ. Trên máy tính giữ dải tổng hợp, ghi rõ phạm vi trang. Thẻ gồm mã PO, nhà cung cấp, kho, tổng tiền, bước hiện tại và phiên bản. Mở chi tiết rồi quay lại đúng hàng đợi. Bổ sung lối tắt sang tab điều chỉnh hoặc trả hàng nếu có quyền và sau khi kiểm tra hỗ trợ mở tab trực tiếp.

**Luồng** · Kiểm tra phiên bản → duyệt hoặc từ chối có lý do → chuyển bước kế tiếp hoặc trả về Buyer. Đơn đủ ngưỡng hai cấp phải có hai người độc lập. Khi đơn thay đổi hoặc báo giá mất hiệu lực, nêu rõ bước cần làm lại. Đọc danh sách bằng `procurement.read` không cho phép duyệt. Kiểm tra cả `po.approve`, điều kiện máy chủ và ràng buộc người tạo, sửa, gửi, duyệt trước đó.

**Nghiệm thu** · Thử tự duyệt, hai người mở cùng phiên bản, duyệt lặp, từ chối, duyệt lần hai ở ngưỡng chính sách. Không nhảy bước hoặc gửi đơn từ màn hình duyệt. Thử riêng quyết định kho bằng `inventory.approve`.

### R5 · Warehouse - nhận từng đợt và quản lý lô

**Giữ S4-S5** · `/receipts`, trang `/receiving/{id}`, modal tạo phiếu từ PO đã gửi hoặc nhận một phần, ghi sổ và hủy nháp. Inventory đã có tồn, lô, biến động, điều chỉnh và trả hàng.

1. Tách “Đơn chờ nhận” khỏi “Phiếu đã tạo” bằng lối vào danh sách PO lọc trạng thái. Nếu đến từ một PO, hiển thị rõ đơn và kho trước khi nhập. Hiện modal có thể chọn đơn hợp lệ đầu tiên. Khi PO đích đã thay đổi, dừng và yêu cầu chọn lại, tránh chuyển ngầm sang đơn khác.
2. Tại dòng nhận, đặt mã hàng, quy cách, số đặt, đã nhận và còn có thể nhận cạnh ô nhập đợt này. Thu lô, hạn dùng, tình trạng. Chỉ hiển thị số dư có nguồn đáng tin cậy theo mục 4. Số đang chờ giao khác tồn khả dụng.
3. Sau ghi sổ, thông báo số phiếu, trạng thái PO, lô và hành động tiếp theo. Nếu hai nhân viên ghi đồng thời, tải lại số còn nhận khi Core từ chối. Không tự phát lại lệnh. Hàng cách ly, hỏng, hết hạn không gộp vào khả dụng.
4. Nếu trả hoặc điều chỉnh, chọn đúng lô hoặc phiếu, nhập lý do và gửi phê duyệt độc lập. Sau quyết định, kiểm tra biến động và trạng thái, không giả định đã ghi sổ ngay khi gửi.

**Nghiệm thu** · Với PO 10 hộp, nhận 6 rồi 4 đúng hai phiếu. Chặn nhận vượt và ghi lặp. Không hiển thị 2 hộp chưa phân bổ của PR như số nhà cung cấp nợ giao. Kiểm tra cả lô bị giữ và trả hàng khi có giao dịch đồng thời.

### R6 · Finance - hóa đơn đến trước hàng

**Giữ S3, S5** · Danh sách theo trạng thái, liên kết PO, đối soát, danh sách chênh lệch, phân bổ vào dòng nhập, xử lý sai lệch cho phép, chấp nhận hoặc từ chối và pilot nội bộ sau chấp nhận.

**Chỉnh** · Đầu chi tiết hiển thị số hóa đơn, nhà cung cấp, PO, tổng tiền, lý do chặn và bước tiếp theo. Đặt kết quả đối soát trước pilot. Ảnh mobile S8 của hóa đơn đã chấp nhận cho thấy khối thử nghiệm chiếm phần đầu và có thông báo tiếng Anh trong giao diện Việt. Thu gọn mã kỹ thuật, giữ nhãn mô phỏng, kiểm tra lại cả hai ngôn ngữ.

- Chưa có liên kết → chọn đúng PO của nhà cung cấp → chạy đối soát. Nếu có chứng từ nguồn, mở đúng Documents khi có quyền.
- Mỗi dòng hiển thị “Đặt / Thực nhận hợp lệ / Hóa đơn”, đơn vị và chênh lệch. Khi hóa đơn ghi 10, nhận 6, nêu “4 hộp chưa có phiếu nhận phù hợp” và liên kết tới phiếu của PO. Nếu chưa đủ dữ liệu, dùng lý do Core, không suy từ tổng tiền hoặc số đã phân bổ.
- Với `QTY_OVER_RECEIPT` không miễn trừ, yêu cầu xác minh thực nhận. Sau lần nhận tiếp theo, chạy lại đối soát. Chỉ cho xử lý ngoại lệ theo `waivable`, trạng thái và quyền. Chấp nhận khi đủ điều kiện. Không cho phép chi tiền.

**Nghiệm thu** · Hóa đơn bị chặn, đối soát lại sau lần nhận 4 hộp rồi chấp nhận đúng một lần. Thử sai SKU, đơn giá, tính trùng và phiếu chưa ghi sổ. API pilot chỉ mô phỏng, lỗi hoặc thử lại không đổi kết quả chấp nhận.

### R7 · Admin - quản trị tổ chức và vận hành AI

**Giữ S1-S2, S6** · Dashboard → báo cáo hoặc Settings với kho, thành viên và chính sách. Jobs → tìm theo định danh → chi tiết truy vết → thử lại khi hợp lệ. Evaluations dành cho quyền `evaluation.manage`.

**Chỉnh** · Tách thao tác quản trị khỏi các lối vào mua hàng. Trước thay đổi vai hoặc chính sách, hiển thị tổ chức, đối tượng và nội dung thay đổi. Khi xung đột phiên bản, buộc đọc lại. Với tác vụ lỗi, hiển thị bước lỗi, lần thử và khả năng thử lại trước mã truy vết. Không đưa nội dung nhạy cảm vào thông báo. Giữ nhãn dữ liệu tổng hợp và mẫu số trong đánh giá.

**Nghiệm thu** · Đổi tổ chức, quay lại bằng Back và thu hồi quyền khi màn hình đang mở đều không cho ghi bằng quyền cũ. Không tự phê duyệt. Thử lại job không áp dụng chứng từ lần hai. Không dùng quyền Admin để thay cho bằng chứng từng vai.

### R8 · Auditor - lần theo giao dịch

**Giữ S1, S6** · `/audit` có tìm kiếm và bộ lọc hành động. Báo cáo mua hàng, chất lượng AI, Impact, xuất và xem job theo quyền. Màn hình chạy Evaluations có điều kiện riêng.

**Chỉnh** · Cho tra từ mã PO hoặc hành động qua cơ chế tìm hiện có sau khi xác minh trường được hỗ trợ. Hiển thị người thực hiện, thời điểm, hành động, phiên bản và liên kết được phép. Nếu chưa truy được chuỗi giữa các thực thể, cho xem từng sự kiện với nhãn phạm vi. Không ghép sự kiện dựa vào thời gian gần nhau. Phân biệt người tạo tệp xuất và quyền đọc báo cáo.

**Nghiệm thu** · Lần theo đơn mẫu tới quyết định duyệt và hai lần nhận bằng mã có căn cứ. Không hiển thị nút sửa, duyệt, retry, ghi số liệu nghiên cứu hoặc chạy evaluation. Không tải bản xuất của người khác. Kiểm tra che dữ liệu và ngày giờ theo tổ chức.

### R9 · Operator - hỗ trợ kỹ thuật có giới hạn

**Xác minh S1-S2, S6** · Operator có trong danh sách vai hợp lệ. Hàm cấp quyền đang rà không cấp `job.inspect` hoặc `job.retry` cho Operator đơn lẻ. Demo có thể khác. Đích mặc định của vai này chờ xác minh cơ chế ủy quyền.

**Thiết kế có điều kiện** · Chưa có quyền thì cho thấy phạm vi hỗ trợ hiện tại và đường quay lại. Nếu có ủy quyền hợp lệ, dùng Jobs và Trace hiện hữu trong phạm vi đó. Tách xem, thử lại và mở chứng từ. Khi quyền hết hạn, dừng thao tác và làm mới. Việc xây cơ chế ủy quyền mới cần quyết định riêng của chủ nền tảng.

**Nghiệm thu** · Không truy cập mặc định vào chứng từ hoặc job tenant. Nếu chưa có đường cấp quyền được phê duyệt, chỉ nghiệm thu nhánh bị giới hạn và đánh dấu nhánh ủy quyền chờ xác minh.

### R10 · SupplierPortal - nộp chứng từ mô phỏng

**Giữ S1-S3** · Danh tính nhà cung cấp được ràng buộc phía máy chủ. `/documents` hiển thị giao diện riêng, lịch sử lần nộp, lỗi, trùng và thử lại. Hàng đợi nội bộ xử lý bản giữ qua Review.

**Chỉnh** · Ưu tiên mã lần nộp, thời gian, trạng thái và việc có thể làm. Phân biệt đang chờ kiểm tra với thất bại có thể thử lại. Không lộ tên hoặc mã của bên khác khi trùng. Rà nút Settings trên thanh trên và các đường đi bằng bàn phím, tìm kiếm, Back. Giữ đổi tổ chức hợp lệ và đăng xuất.

**Nghiệm thu** · Cùng mã khác nội dung, cùng nội dung khác mã và nhận dạng mơ hồ đều theo quy tắc máy chủ. Chỉ cho xác minh rồi chuyển quét khi loại xung đột cho phép. Từ chối có lý do. Không tạo thêm pipeline khi phát lại. Portal không xem tài liệu nội bộ hay dữ liệu nhà cung cấp khác.

## 4. Những điểm nối cần kiểm tra trước khi đề xuất API mới

| Mã | Đã có ở pm-v2 | Thay đổi tối thiểu và điều kiện dừng |
|---|---|---|
| L1 · Documents → kết quả | Apply trả số dòng, `createdOfferIds`, `updatedOfferIds`, `createdPurchaseRequestId`, `createdInvoiceId`. Nhánh thành công đóng hộp thoại. | Sau thành công, hiển thị kết quả đúng loại và lối đi có quyền. Nhiều offer thì dẫn danh sách nếu bộ lọc hỗ trợ. Sau tải lại phải có nguồn đọc bền vững mới khôi phục liên kết. Không gọi Apply lần nữa chỉ để truy vấn. |
| L2 · PR ↔ PO | PR có `purchaseOrders`, `remainingPacks`, liên kết PO. PO có `sourceRequestId`, từng dòng có `sourceRequestLineId`. | Giữ chiều đang có. Nối chiều ngược khi có mã và quyền. Không suy một PO duy nhất cho PR nhiều nguồn. Không gán nhầm PR cho đơn tạo độc lập. |
| L3 · PO ↔ phiếu, hóa đơn | API `goods-receipts`, `invoices` có lọc `purchaseOrderId`. Giao diện có liên kết từ phiếu và hóa đơn về PO. | Bổ sung chiều từ PO tới danh sách đã lọc nếu còn thiếu. Kiểm tra BFF, query, phân trang và khôi phục bộ lọc. Không mở phiếu theo ID dòng nhận. |
| L4 · Số đã nhận theo dòng | `PurchaseOrderLine.qtyPacks`, `GoodsReceiptLine.poLineId`, `InvoiceAllocation.receiptLineId`, chi tiết sai lệch. `PurchaseOrderDetail` không trực tiếp trả tổng nhận theo dòng trong kiểu đã rà. | Xác minh nguồn Core cho số đã ghi sổ, đủ điều kiện và còn có thể nhận. Kiểm tra nhiều phiếu, lô giữ, trả hàng, thay phiên bản. Không lấy một trang, số đã phân bổ hóa đơn hay trạng thái PO làm số thực nhận. Thiếu nguồn thì hiển thị “Chưa đủ dữ liệu” và danh sách phiếu, ghi yêu cầu dữ liệu riêng. |
| L5 · Dashboard → hàng đợi | Review hỗ trợ `documentId`, `assignedToMe` theo thời hạn. PR, PO, hóa đơn, lô có bộ lọc khác nhau. Các tab dùng state cục bộ ở nhiều màn hình. | Chỉ chọn bộ lọc có căn cứ. Kiểm tra thay URL, tải lại, Back và phạm vi đếm tại nhiều trang. Không chế thêm tổng, hàng đợi cá nhân hoặc trạng thái. |
| L6 · Copilot → Buyer | Có đề xuất xác nhận và phân tích tuần. `weeklyAccess` kiểm tra bốn quyền đọc procurement, catalog, inventory, document. | Phân biệt quyền phân tích, quyền tạo nháp và quyền duyệt. Kiểm tra cờ nghiên cứu và quyền trước khi mời dùng. Bản tuần chỉ tư vấn. Mở PR tương ứng, tính lại trên dữ liệu hiện hành trước xác nhận. Thiếu kho, ngày hoặc bằng chứng thì hỏi lại hoặc báo thiếu. |

**Ràng buộc cho giai đoạn code sau này** · Tận dụng hợp đồng sẵn có. Nếu thiếu trường, mô tả nguồn, phạm vi tenant, đơn vị, phiên bản, quyền và ca kiểm thử rồi mới đề xuất thay đổi OpenAPI, sinh lại client và kiểm tra drift. Go Core sở hữu ghi nghiệp vụ, tiền VND nguyên, quyền hiện hành, phiên bản, idempotency và audit. Web giữ token trên máy chủ, khóa bộ nhớ đệm theo tổ chức. Không tính lại quyết định nghiệp vụ ở UI, không thêm dịch vụ, không sửa file sinh tự động.

## 5. Ca nghiệm thu xuyên vai

**Dữ liệu chính** · Một PR 12 hộp, tồn khả dụng 0, nguồn có 20 hộp, đơn giá 88.000 ₫, thuế 5%, phí một dòng 10.000 ₫, hạn mức 950.000 ₫. Giữ mã PR, dòng, chứng từ và revision, offer, PO và revision, hai phiếu, lô và hóa đơn. Các bước dùng cùng tổ chức, tài khoản phân vai độc lập. Dùng đúng ca kiểm thử cũ làm mốc số học. Khi cần bổ sung thao tác qua UI, chỉ bổ sung phần chưa có bằng chứng phù hợp.

| Bước | Vai và thao tác | Kết quả để kiểm tra | Tình huống ngược |
|---|---|---|---|
| U1 | Buyer mở báo giá đã xác minh, truy nguồn từ PR | Đúng dòng, giá, quy cách, thuế và phí. Quay lại đúng PR. | Mẫu riêng sai hàm lượng hoặc thiếu bằng chứng không trở thành dòng hợp lệ. |
| U2 | Buyer xem phương án và xác nhận | 10 hộp, 934.000 ₫, dư hạn mức 16.000 ₫, 2 hộp chưa phân bổ. Chỉ tạo nháp. | 11 hộp tốn 1.026.400 ₫. Dữ liệu đổi phải tính lại. Nhấn hai lần không nhân đôi. |
| U3 | Buyer gửi duyệt, Approver duyệt, Buyer gửi mô phỏng | Đúng phiên bản, actor và trạng thái. Mã gửi mô phỏng có thể truy lại. | Tự duyệt bị từ chối. Dùng ca riêng kiểm tra ngưỡng 20 triệu theo chính sách mẫu, hai người duyệt độc lập. |
| U4 | Warehouse nhận 6 hộp | PO còn 4 chờ giao, PR còn 2 chưa phân bổ. Phiếu nháp không tính là đã nhận. | Lập phiếu cho nhầm đơn, ghi vượt số lượng và phát lại lệnh. |
| U5 | Finance đối soát hóa đơn 10 hộp | Chặn chấp nhận do thực nhận 6. Nêu bước cần Kho xác minh. | Không cho bỏ qua lỗi cứng. Buyer không thể chấp nhận. |
| U6 | Warehouse nhận thêm 4, Finance đối soát lại | Đủ 10 trên hai phiếu, chấp nhận đúng một lần, `paymentInitiated=false`. | Phiếu mới chưa ghi sổ, hóa đơn trùng hoặc quyền bị thu hồi phải bị xử lý đúng điều kiện. |
| U7 | Buyer tải lại PO, quay về PR. Auditor tra hồ sơ | Còn 2 chưa phân bổ nếu không có thay đổi khác. Chỉ đóng PO khi Core cho phép. Nhật ký đúng người và phiên bản. | Không đặt lại 4 hộp đã giao. Đóng PO không tự đóng phần PR chưa đáp ứng. |

**Ca phụ độc lập** · T1 Catalog và Reviewer xử lý xung đột với hai phiên nhận việc. T2 Kho và Approver điều chỉnh hoặc trả lô, từ chối tự duyệt. T3 Admin thay đổi membership trong phiên, kiểm tra hai tenant và Back. T4 Auditor chỉ đọc, Operator không có grant, tài khoản nhiều vai vẫn bị ràng buộc. T5 SupplierPortal nộp trùng → Reviewer xử lý → kiểm tra đúng một pipeline. T6 Copilot tắt/bật theo cấu hình được phép, đề xuất hết hạn, không sửa bằng quyền cũ. T7 Một PR chia hai nhà cung cấp, nhiều phiếu và nhiều trang. Dùng ca riêng, không trộn mã với U1-U7.

### Tiêu chí giao diện cho mọi bước

- **1440 px** · Giữ sidebar, dải tổng hợp và không gian ba cột khi đủ chỗ. **1024 px** · Thu sidebar, hai vùng hoặc tab. **375-390 px** · Mở danh sách việc trước biểu đồ, tóm tắt một cột, bảng cuộn trong khung, hành động chính dễ chạm. Không cắt mã hàng, quy cách, tiền, lý do chặn hoặc vai tiếp theo. Bám ngưỡng chi tiết của thiết kế §4.3.
- **Trạng thái** · Phân biệt đang tải, không có bản ghi, không có kết quả lọc, không có quyền, thiếu dữ liệu và lỗi dịch vụ. Không biến lỗi thành số 0. Có thao tác xóa lọc, tải lại an toàn hoặc quay về. Khi mất kết nối lúc ghi, đọc lại kết quả trước khi cho gửi tiếp.
- **VI/EN và tiếp cận** · Kiểm tra số VND, đơn vị hộp và đơn vị cơ sở, ngày, trạng thái và thông báo mô phỏng. Tab, Enter, Escape, trả tiêu điểm sau modal, thông báo thay đổi trạng thái và tiêu điểm dòng nguồn. Dùng lại kịch bản trình duyệt và axe, ghi kiểm tra bàn phím thủ công riêng.
- **Bằng chứng** · Ghi phiên bản, cờ, tenant và vai tổng hợp, mã giao dịch, màn hình trước/sau, thao tác trình duyệt hay API, kết quả và trường hợp bị chặn. Không lưu token, URL tải có chữ ký hay dữ liệu thật. Đo thời gian người dùng riêng với thời gian chạy máy.

## 6. Checkpoint nhận bàn giao từ thread kiểm chứng

**Chủ sở hữu C0-C4** · Luồng “Complete Codex goal objective” do người dùng tiếp tục. Các mốc dưới đây là đầu vào cần tiếp nhận. Không chạy lại, sửa kết quả hay thay đổi phạm vi của luồng đó trong nhiệm vụ lập kế hoạch.

| Mốc | Bằng chứng đã có khi rà | Điều kiện đóng trong tương lai | Ảnh hưởng tới UX |
|---|---|---|---|
| C0 · Chọn bản đích | S9 ghi candidate cục bộ và hồi quy cùng revision. Worktree khác bản ứng viên. | Ghi SHA hoặc bản xuất có hash, phạm vi đã tích hợp, cờ và thay đổi sau lần rà. Kiểm tra lại S1-S7 trên bản đích. | Bắt buộc trước khi chốt danh sách sửa. Không yêu cầu push để đánh giá cục bộ. |
| C1 · Hành trình trình duyệt | VI 8/8, 58 bước, 42 lượt axe. EN chuẩn 7/8. Replay riêng sourcing EN đạt 3 bước và 4 lượt axe. | Nhận kết luận theo từng lần chạy, giữ riêng replay. Ghi phần còn mở nếu chưa có cả suite cùng phiên bản, trace, Edge hoặc kiểm tra thủ công. | Chỉ bổ sung bước còn thiếu hoặc bị thay đổi. Không kết luận EN đã đạt toàn bộ từ replay. |
| C2 · Nghiệp vụ và quyền | F01-F09, F13-F20 có bằng chứng các luồng riêng, gồm Buyer VI/EN, Impact, weekly và portal. | Đối chiếu từng U/T với mã hồ sơ, actor, phiên bản và phương thức. Chỉ đánh dấu trọn ca khi chứng cứ nối được cùng hồ sơ. | Thiếu bằng chứng đa vai dẫn tới việc xác minh, chưa phải yêu cầu xây lại. |
| C3 · Độ tin cậy và nghiên cứu | Đã có đo tải, lỗi, phục hồi, đánh giá và kiểm tra cục bộ. Thời gian fixture Impact được đặt trước. | Nhận kết quả cuối theo phạm vi đo và giới hạn. Dữ liệu thực, đánh giá model, nghiên cứu người dùng và AT-38 phụ thuộc điều kiện riêng. | Không dùng con số tốc độ, tỷ lệ tự động hay tiết kiệm thời gian làm thông điệp sản phẩm khi chưa đủ căn cứ. Không chặn phác thảo UX. |
| C4 · Báo cáo và phát hành | 13 nội dung CV đang được kiểm chứng, có báo cáo trung gian. | Nhận trạng thái cuối của từng nội dung, bản dự kiến giới thiệu và những cổng còn mở. Tích hợp, xuất bản và triển khai theo ủy quyền riêng. | Chỉ cập nhật README, video và số liệu sau khi khớp bản được giới thiệu. Không tự kết luận phát hành. |

**Phiếu đối chiếu dùng lại khi thread hoàn tất** · Mỗi dòng gắn một bước U/T hoặc một điểm nối L. Ghi “Đã đáp ứng” khi đúng vai, phạm vi và hành vi. “Cần chỉnh” phải có cách tái hiện. “Chưa đủ bằng chứng” nêu đúng phép kiểm tra còn thiếu.

| Mã | Bản đích, vai, màn hình | Quan sát và bằng chứng | Kết luận tạm thời | Hành động tiếp |
|---|---|---|---|---|
| U1 | pm-v2, Buyer, Sourcing | S8 kiểm tra mở và focus đúng dòng nguồn | Đã đáp ứng riêng chiều mở dòng trong lượt này | Kiểm tra giữ ngữ cảnh khi quay lại trên C0. |
| U6 | pm-v2, nhận hàng và đối soát | S8 có API dùng Admin | Chưa đủ bằng chứng cho hai tài khoản trên UI | Tìm bằng chứng C2 trước khi viết thêm test. |
| R4 | pm-v2, Approvals, mobile | S8 có ba biểu đồ trước thông báo hết việc | Cần chỉnh nếu còn tái hiện | Rà trạng thái rỗng và có đơn trên C0. |

## 7. Thứ tự triển khai đề xuất sau khi được giao code

| Đợt | Người phụ trách đề xuất | Phạm vi và đầu ra | Điều kiện chuyển tiếp |
|---|---|---|---|
| A · Đối chiếu và thử cách kể | BA + QA + người phụ trách portfolio | Nhận C0, lập bảng U/T và S1-S9. Thử ảnh Buyer và câu mở đầu trong brief trước khi sửa UI. | Phân biệt rõ việc tài liệu, UX, dữ liệu và quyền. Bỏ mọi mục trùng. |
| B · Điều hướng | Web + Core rà quyền | Điểm vào, quay lại, lối tắt của Dashboard và giới hạn portal. Giữ Documents. | Đúng cả vai đơn, đa vai, không có quyền và đổi tổ chức. T3-T5. |
| C · Quyết định mua | Buyer + Web + Core | R1-R4, L1-L2, L5. Chỉnh kết luận phương án và trải nghiệm duyệt. | U1-U3, T1, T7, T8. Ca hết hạn và tranh chấp không tạo thêm đơn. |
| D · Nhận và đối soát | Kho + Finance + Web + Core | R5-R6, L3-L4, quay về PR và kiểm tra số dư. | U4-U7, T2, T7. Có chứng cứ đúng đơn, phiếu, số lượng và actor. |
| E · Quản trị và AI | Admin + QA + nhóm AI | R7-R10, L6. Rà cả trace, báo cáo và giới hạn nghiên cứu. | T3-T6, không phát sinh quyền mới. |
| F · Demo và hồi quy | QA + người phụ trách portfolio | Rà lại đầy đủ U1-U7, T1-T8 theo thay đổi. Chuẩn bị demo 90 giây theo brief. | Nhận C1-C4 theo phạm vi. Phân biệt kết quả kỹ thuật, đánh giá người dùng và phát hành. |

**Phép thử ở đợt A** · Cho người xem ngoài đội thu mua xem phần mở đầu không kèm lời giải. Hỏi ai đang quyết định, vì sao chỉ mua 10 và ai xử lý 2 hộp còn thiếu. Sau cảnh nhận hàng, hỏi thêm 4 hộp đang về khác gì 2 hộp chưa đặt. Ghi câu trả lời đúng theo từng câu trên tổng người xem, điểm nhầm và ảnh đã dùng. Thử lại sau đổi chú thích hoặc thứ tự ảnh. Nếu chỉ thay cách kể đã giải quyết vấn đề, đóng mục truyền thông. Kiểm tra khả năng thao tác với người làm nghiệp vụ riêng.

**Khi triển khai sau này** · Tận dụng harness trong `.agents/skills/verify-pharmamatch/scripts/` và bài kiểm thử liên thông S8. Với mỗi thay đổi, ghi ca lỗi trước, thử lại đúng vai và kiểm tra các vai bị ảnh hưởng. Trên stack cô lập, dùng `make bootstrap`, `make up`, `make migrate`, `make seed`, kiểm tra sinh mã nếu đổi hợp đồng, rồi `make lint`, `make test`, `make test-contract`, `make test-integration`, `make test-security`, `make test-e2e`, `make down`. Ghi chứng cứ mới dưới `artifacts/wp01` và `artifacts/verify` tách riêng từng phiên bản. Có đánh giá độc lập trước khi gộp. Giữ dữ liệu tổng hợp, `MODEL_MODE=stub`, `CALIBRATED_AUTO_ENABLED=false`. Không gửi đơn, kết nối kế toán thật hoặc thanh toán.

### Năm quyết định nghiệp vụ chưa được tự giả định

| Người xác nhận | Câu hỏi cần chốt | Tạm thời |
|---|---|---|
| Trưởng thu mua | Ai sở hữu 2 hộp chưa phân bổ và khi nào được hủy hoặc mua một phần? | Gắn với PR, giữ giới hạn của lần chọn nguồn. Không tự giao người hoặc tăng hạn mức. |
| Chủ dữ liệu và Catalog | Ai được sửa trường định danh quan trọng, xem dòng, mở và tải bản gốc? | Kiểm quyền hiện hành và đối chiếu đặc tả. Không mở quyền vì một liên kết. |
| Kho và Finance | Lô cách ly, trả hàng, nhận thiếu được tính thế nào khi xác định số đủ điều kiện? | Dựa trên Core và đối soát, không tính thay trên giao diện. |
| Admin và chủ nền tảng | Trang đầu của người nhiều vai và phạm vi ủy quyền Operator là gì? | Chỉ dùng đích và quyền được xác nhận. |
| Chủ quy trình duyệt | Ai chịu trách nhiệm sau từ chối, chứng từ sai hoặc phê duyệt mất hiệu lực? | Hiển thị vai và hành động hợp lệ, không giả lập người nhận hay thời hạn. |

**Thuật ngữ** · PR là yêu cầu mua nội bộ. PO là đơn mua cho nhà cung cấp. SKU là mã mặt hàng theo quy cách. Apply là áp dụng các dòng đã xác minh vào nghiệp vụ tương ứng. Đối soát ba bên đối chiếu đơn mua, thực nhận và hóa đơn. Tenant là tổ chức đang được chọn.
