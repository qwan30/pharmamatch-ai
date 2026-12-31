# PharmaMatch AI · Định vị sản phẩm và thay đổi cho bản demo B2B

**Quyết định sản phẩm** · Giữ Documents. Kể câu chuyện từ góc nhìn người thu mua. Dùng cùng một yêu cầu mua để cho thấy các phòng ban phối hợp khi đơn hàng gặp vấn đề.

**Phạm vi** · Chốt hướng trình bày và tiêu chí để rà giao diện. Việc đánh giá mức hoàn thành của từng chức năng thuộc đợt kiểm chứng riêng. [Đặc tả nghiệp vụ](../spec%20%285%29.md) và [thiết kế](../design%20%282%29.md) vẫn là căn cứ triển khai.

## 1. Sản phẩm dành cho ai?

> PharmaMatch AI giúp đội thu mua dược phẩm đối chiếu báo giá với đúng mặt hàng, chọn nguồn trong hạn mức và theo dõi phần còn thiếu đến khi nhận hàng, đối soát hóa đơn. Người phụ trách có thể truy ngược quyết định về dòng chứng từ gốc.

Người dùng chính trong demo là **nhân viên thu mua của một tổ chức có kho**. Họ quyết định mua mặt hàng nào, từ ai, bao nhiêu và vì sao. Người kiểm tra dữ liệu, người duyệt, kho và kế toán cùng xử lý những phần khác nhau của giao dịch. Tổ chức mua hàng là phía sử dụng sản phẩm. Nhà cung cấp là bên gửi báo giá và giao hàng.

Điểm đáng giới thiệu với người tuyển Applied AI là cách xử lý một dòng báo giá chưa đáng tin. AI hỗ trợ trích xuất và tìm mã hàng ứng viên. Người kiểm tra đối chiếu bằng chứng. Nếu còn mâu thuẫn định danh, dòng đó không được dùng để lập đơn. Go Core kiểm tra điều kiện và tính tiền. Con người xác nhận đề xuất trước khi tạo nháp và thực hiện phê duyệt riêng.

## 2. Chốt giữ gì, thay đổi gì?

Phản hồi từ Marketing đặt ra một câu hỏi về cách giới thiệu sản phẩm. Nếu chỉ xem [ảnh Dashboard của Admin](../media/01-dashboard.png), người xem có nhận ra ai đang làm gì và phải quyết định điều gì tiếp theo? Chính sách truy cập và quy trình mua hàng cần được xác nhận với người phụ trách từng nghiệp vụ.

| Khu vực | Quyết định | Tiêu chí để kiểm tra bản tiếp theo |
|---|---|---|
| Documents | Giữ tên, mục điều hướng và chức năng theo quyền hiện hành. Khi giới thiệu, mở Documents từ dòng báo giá hoặc hóa đơn liên quan. | Người xem chỉ ra được chứng từ nào cung cấp giá, dòng nào cần kiểm tra và hành động nào có thể thực hiện. |
| README và demo | Đặt câu hỏi của Buyer và kết quả quyết định trước phần liệt kê tính năng. Giữ video dài, kiến trúc và benchmark cho người muốn tìm hiểu sâu. | Nhìn phần mở đầu, người xem nêu được người dùng, vấn đề, kết quả và giới hạn mô phỏng. |
| Dashboard | Giữ tổng quan tổ chức. Tách cách đọc “tình hình chung” và “việc tôi cần xử lý”. Ưu tiên liên kết đến danh sách có bộ lọc phù hợp với quyền. | Mỗi con số có đơn vị, phạm vi và nơi xem chi tiết. Chỉ ghi “của tôi” khi có dữ liệu phân công hoặc điều kiện xác định trách nhiệm. |
| Trang nghiệp vụ | Dùng lại các trang hiện có. Giữ ngữ cảnh khi chuyển từ yêu cầu sang báo giá, đơn mua, phiếu nhận và hóa đơn. | Từ một sai lệch, người dùng tìm được bản ghi liên quan, nguyên nhân, vai xử lý và bước tiếp theo. |
| Báo cáo AI | Đưa chỉ số kỹ thuật vào phần đánh giá hoặc vận hành. Trên màn hình Buyer, ưu tiên dữ liệu nguồn và lý do giữ lại một dòng. | Có thể giải thích bằng ngôn ngữ nghiệp vụ vì sao không được chọn một mặt hàng, kể cả khi hai tên rất giống nhau. |

**Ví dụ về Dashboard.** Ảnh trong README hiển thị 1.102 dòng chờ kiểm tra, 2 đơn chờ duyệt và 14 hóa đơn sai lệch. Tỷ trọng 98,6% đếm theo số mục. Nó không đo khối lượng lao động hay mức độ khẩn cấp. Giữ các số đếm theo loại. Với người mua, ưu tiên câu hỏi “Yêu cầu nào chưa mua đủ và vì sao?”. Với kế toán, ưu tiên “Hóa đơn nào bị chặn và đang chờ chứng từ gì?”.

**Chưa đưa vào phạm vi** · Đổi tên hay tách Documents theo từng phòng, cấp thêm quyền, tạo ứng dụng cho mỗi vai, xây phân hệ Marketing, mở rộng thành ERP toàn tập đoàn hoặc đổi kiến trúc AI chỉ vì một nhận xét về ảnh. Nếu một màn hình đã đáp ứng tiêu chí, dùng lại màn hình đó.

## 3. Documents kết nối các nghiệp vụ như thế nào?

| Đầu vào trong Documents | Câu hỏi cần trả lời | Kết quả sau khi xác minh |
|---|---|---|
| Báo giá nhà cung cấp | Đây có đúng mã hàng, quy cách, đơn giá và thời hạn không? | Dòng chào giá đủ điều kiện để so sánh khi chọn nguồn. Báo giá tự nó không tạo nhu cầu mua. |
| Danh sách cần mua | Kho nào cần bao nhiêu và còn thiếu bao nhiêu? | Dòng yêu cầu mua, từ đó có thể chọn nguồn và xác nhận tạo nháp. |
| Hóa đơn nhà cung cấp | Hàng tính tiền có khớp đơn mua và số thực nhận không? | Đối soát với đơn và phiếu nhận. Giữ lại sai lệch để xử lý. Không tạo yêu cầu mua mới từ hóa đơn. |
| Chưa xác định loại chứng từ | Tệp này thể hiện nhu cầu, chào giá hay nghĩa vụ cần đối soát? | Chờ người dùng xác nhận loại trước khi thực hiện nghiệp vụ. |
| Dòng chưa xác định được mặt hàng | Thiếu bằng chứng gì? | Sửa có căn cứ rồi đối chiếu lại, hoặc loại dòng có ghi lý do. Không bỏ qua xung đột để xác nhận. |

Giữ liên kết tới đúng phiên bản và dòng nguồn. Quyền mở hồ sơ giao dịch không mặc nhiên bao gồm quyền tải mọi tệp gốc. Khi rà quyền, đối chiếu từng hành động với chính sách hiện hành, bao gồm truy cập sau đổi tổ chức hoặc thu hồi vai trò. Tách việc kiểm tra này khỏi quyết định giữ mục Documents. Một ảnh chụp menu không xác lập được có hay không có rò rỉ dữ liệu.

## 4. Ca demo chính · Vì sao đặt 10 khi kho cần 12?

**Dữ liệu mô phỏng từ một lượt thử pm-v2.** Kho cần 12 hộp, tồn khả dụng bằng 0. Nhà cung cấp có 20 hộp. Hạn mức cho lần chọn nguồn này là 950.000 ₫. Giá mỗi hộp 88.000 ₫, thuế 5%, vận chuyển 10.000 ₫ cho dòng hàng.

Mua 10 hộp tốn **934.000 ₫**, gồm 880.000 ₫ tiền hàng, 44.000 ₫ thuế và 10.000 ₫ vận chuyển. Còn 16.000 ₫. Mua 11 hộp tốn 1.026.400 ₫, vượt hạn mức. Không gọi 16.000 ₫ là tiền tiết kiệm. Đó là hạn mức chưa dùng.

| Thời điểm | Chưa phân bổ | Đã đặt, chưa nhận | Trách nhiệm và hành động cần thấy |
|---|---:|---:|---|
| Buyer mở yêu cầu | 12 | 0 | Kiểm tra kho, số lượng, quy cách và giá từ Documents. |
| Đơn 10 hộp đã được duyệt và gửi mô phỏng | 2 | 10 | Buyer theo dõi phần còn thiếu. Kho theo dõi đơn đã gửi. |
| Kho nhận 6, hóa đơn ghi 10 | 2 | 4 | Kho xác minh 4 hộp chưa giao. Kế toán thấy lý do chặn chấp nhận hóa đơn. |
| Kho nhận thêm 4 | 2 | 0 | Kế toán đối soát lại. Buyer quay về yêu cầu ban đầu và xử lý 2 hộp chưa đặt. |

**Điểm quan trọng nhất khi bàn giao.** Sau lần nhận đầu, 4 hộp đang chờ giao và 2 hộp chưa đặt thuộc hai việc khác nhau. Mua thêm cả 6 hộp có thể đặt trùng 4 hộp. Khi hóa đơn khớp, đơn 10 hộp có thể đã xử lý xong trong khi yêu cầu 12 hộp vẫn còn việc.

Bảng mô tả trạng thái mong đợi nếu không có điều chỉnh khác. Kiểm tra cả số lượng còn lại sau khi đối soát, quyền của từng tài khoản và khả năng quay lại đúng yêu cầu. Chỉ xác nhận những bước có bằng chứng trên cùng ca. Với bước chạy qua API, ghi rõ phương thức khi trình diễn.

## 5. Thứ tự thực hiện sau khi đối chiếu bản đang kiểm chứng

1. **Chọn đúng phiên bản để giới thiệu.** Đối chiếu bản dự định đưa cho người xem với các bằng chứng đã có. Dùng lại luồng, ảnh và kiểm thử phù hợp. Đánh dấu riêng phần đã có trên bản thử nghiệm, phần đã tích hợp và phần chưa xác minh.
2. **Sửa cách giới thiệu trước.** Dùng câu mở đầu bên dưới khi phiên bản được giới thiệu có ca tương ứng. Đặt ảnh quyết định mua hàng làm ảnh chính cho Buyer. Chú thích rõ ảnh Admin là tổng quan tổ chức. Đưa ví dụ AI ghép sai quy cách vào phần kiểm tra nguồn, ghi rõ nếu dùng mẫu khác.
3. **Rà hành trình bằng tài khoản đúng vai.** Mở cùng mã yêu cầu và theo các liên kết qua từng bước. Nếu người dùng phải tự nhớ mã, tìm lại hồ sơ hoặc không biết ai xử lý tiếp, ghi nhận đúng điểm vướng và sửa tại đó. Kiểm tra thao tác ngoài quyền và thay đổi dữ liệu trước xác nhận.
4. **Đo khả năng hiểu và hiệu quả riêng.** Cho người ngoài nhóm xem phần mở đầu mà không thuyết minh. Hỏi ai đang làm gì, vì sao mua 10 và ai tiếp tục xử lý. Với nhân viên nghiệp vụ, so sánh thời gian đến nháp hợp lệ, số ca hoàn tất, lỗi và công sửa trên các ca tương đương. Không dùng thời gian chạy máy để suy ra thời gian người dùng tiết kiệm.

### Đoạn mở đầu gợi ý cho README

> A pharmacy buyer needs 12 packs. The supplier has 20. Why order only 10?
>
> PharmaMatch AI helps purchasing teams verify supplier quotes against the product catalog, check total cost against a spending limit, and trace a purchase through approval, receiving and invoice reconciliation. Follow one simulated order to see why four packs are still due from the supplier while two still need sourcing.

### Kịch bản 90 giây đề xuất

| Thời lượng | Hình ảnh chính | Điều cần làm rõ |
|---|---|---|
| 0-15 giây | Buyer mở yêu cầu 12 hộp và phương án 10 hộp | Hạn mức áp cho quyết định này. |
| 15-35 giây | Từ phương án mở đúng dòng trong Documents | Giá và quy cách đến từ đâu, lúc nào cần người xác minh. |
| 35-50 giây | Buyer xác nhận nháp, người có thẩm quyền duyệt | Phân biệt đề xuất, xác nhận và phê duyệt. Gửi chỉ là mô phỏng. |
| 50-75 giây | Kho nhận 6, hóa đơn ghi 10, kho nhận thêm 4 | Kế toán thấy lý do chặn rồi đối soát lại. Không phát sinh thanh toán. |
| 75-90 giây | Quay lại yêu cầu đầu tiên | Buyer vẫn cần xử lý 2 hộp. |

## 6. Điều đã chốt và điều còn mở

### Trợ lý vận hành và ưu tiên xử lý

PharmaMatch có thể trình bày một lớp trợ lý vận hành thống nhất cho Buyer, Warehouse và Finance. Copilot chỉ gọi các tool đã được allowlist, trả kèm nguồn và thời điểm dữ liệu, rồi dừng ở proposal trước mọi thao tác ghi. Tài liệu và báo giá được OCR thành các trường có evidence anchor. Dòng thiếu bằng chứng, chưa xác định hoặc mâu thuẫn đi vào hàng review.

Hai quy tắc vận hành mới được giữ ở lớp nghiệp vụ thuần để dễ kiểm thử. `RankPurchasePriority` xếp các nhu cầu mở theo thiếu tồn khả dụng, mức tối thiểu bắt buộc và rủi ro cận hạn, với lý do và tie-break ổn định. `BuildWorkflowReminders` biến trạng thái PO, review và invoice exception thành nhắc việc có mức độ, đồng thời nâng mức khi quá hạn. Các hàm này chỉ tạo đề xuất đọc, không tự tạo PO, phê duyệt, nhận hàng hay điều chỉnh tồn kho.

Chương trình khuyến mãi vẫn để ngoài phạm vi vì sản phẩm chưa có POS hoặc dữ liệu bán lẻ. Tư vấn bệnh nhân theo triệu chứng tiếp tục bị loại khỏi phạm vi sản phẩm.

**Đã chốt trong tài liệu này** · Người xem theo chân Buyer, Documents là nơi tiếp nhận và truy nguyên chứng từ, Dashboard phục vụ tổng quan, còn quyết định và xử lý sai lệch diễn ra ở trang nghiệp vụ. Dùng một ca xuyên suốt để giải thích mối quan hệ giữa các vai.

**Đang kiểm chứng riêng** · Tại thời điểm đối chiếu, `main` ở `fbe5d1d`. Worktree `pm-v2` có thay đổi cục bộ. Bản ứng viên `798a15f` có các điều chỉnh bổ sung và đang được dùng để kiểm chứng 13 nội dung CV. Tránh gộp kết quả của ba trạng thái này. Một bước đã có kiểm thử riêng có thể được dùng làm bằng chứng cho chính bước đó. Việc trình diễn trọn ca bằng nhiều tài khoản, hiệu quả AI thực tế và kết luận phát hành cần bằng chứng đúng phạm vi. Xem [checklist phát hành](../release-checklist.md) và [đề cương đánh giá theo tuần](./procurement-study-protocol.md). Thí nghiệm theo tuần với hạn mức 500 triệu đồng có phạm vi khác ca một yêu cầu 950.000 ₫.

**Quy tắc khi chốt thay đổi giao diện** · Với mỗi tiêu chí ở mục 2, ghi phiên bản, vai, màn hình, kết quả quan sát và bằng chứng. Dùng ba trạng thái “Đã đáp ứng”, “Cần chỉnh” hoặc “Chưa đủ bằng chứng”. Chỉ tạo đầu việc triển khai khi đã chỉ ra điểm vướng cụ thể. Nếu chưa có bằng chứng, ưu tiên kiểm tra lại.

| Tình huống sau khi rà | Cách xử lý |
|---|---|
| Thao tác đã có trên bản giới thiệu nhưng người xem không nhận ra | Chỉnh lời dẫn, chú thích ảnh hoặc thứ tự trình diễn. |
| Bản ứng viên đã có, bản giới thiệu chưa có | Ghi rõ phiên bản và theo dõi tích hợp. Tránh triển khai trùng. |
| Có màn hình nhưng mất liên kết giữa các bước | Ghi đúng hai bản ghi cần nối và vai cần truy cập. |
| Chỉ thấy bài kiểm thử hoặc ảnh rời | Xác minh lại trên cùng giao dịch trước khi kết luận về luồng đầy đủ. |

**Giới hạn demo** · Dữ liệu tổng hợp, `MODEL_MODE=stub`, `CALIBRATED_AUTO_ENABLED=false`, không gửi đơn hoặc thanh toán thật. Đây là dự án portfolio độc lập. Quy trình trong ví dụ không mô tả quy trình nội bộ của Buymed.

### Câu hỏi cần xác nhận với người làm nghiệp vụ

- **Buyer** · Sau khi tạo đơn một phần, ai chịu trách nhiệm theo dõi nhu cầu còn lại?
- **Trưởng thu mua** · Khi nào được mua một phần và hạn mức áp cho lần chọn nguồn hay cả yêu cầu?
- **Kho** · Khi giao thiếu, ai xác minh số hàng đang về và cập nhật ngày dự kiến?
- **Kế toán** · Hóa đơn đến trước hàng được giữ chờ hay yêu cầu điều chỉnh? Ai được xử lý tiếp?
- **Chủ dữ liệu** · Vai nào cần xem dòng bằng chứng, tải bản gốc và khi nào quyền đó hết hiệu lực?

### Tài liệu tham chiếu

- [Buymed](https://www.buymed.com/) và [câu chuyện thu mua](https://www.buymed.com/impact-story-1) cung cấp bối cảnh công khai về tổ chức mua và nguồn cung.
- [Dynamics 365 Invoice Capture](https://learn.microsoft.com/en-us/dynamics365/finance/accounts-payable/invoice-capture-workspace) minh họa cách liên kết dữ liệu trích xuất với chứng từ gốc. [SAP My Inbox](https://help.sap.com/docs/sap_s4hana_cloud/0e602d466b99490187fcbb30d1dc897c/c3dd425f2be1431abc0469a53174786d.html) minh họa cách gắn hồ sơ với việc duyệt.
- [OWASP Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) hướng dẫn kiểm tra quyền trên từng yêu cầu. [JD Applied AI Engineer](https://itviec.com/viec-lam-it/sr-ai-engineer-python-git-ci-cd-attractive-salary-buymed-1957?lab_feature=preview_jd_page) cung cấp bối cảnh cho phần trình diễn kỹ thuật.

**Thuật ngữ** · SKU là mã mặt hàng theo quy cách cụ thể. PR là yêu cầu mua nội bộ. PO là đơn mua cho nhà cung cấp. Đối soát ba bên là so đơn mua, thực nhận và hóa đơn.
