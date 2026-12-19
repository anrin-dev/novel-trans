# Hướng dẫn chuẩn bị dataset cho Novel-Trans

> Hướng dẫn A–Z chi tiết hơn về lập kế hoạch, quyền sử dụng nguồn, thu thập,
> gán nhãn, tiền xử lý, chia tập và kiểm định nằm trong
> [DATASET_DEVELOPMENT_GUIDE.md](../DATASET_DEVELOPMENT_GUIDE.md).

Tài liệu này dành cho người mới tham gia dự án. Mục tiêu là tạo một bộ dữ liệu nhỏ nhưng có nguồn gốc rõ ràng, được gán nhãn nhất quán và đủ tin cậy để kiểm thử:

1. Hệ thống có nhận diện đúng nhân vật và quan hệ không?
2. Tri thức đã được người dùng xác nhận có giúp bản dịch dùng cách xưng hô phù hợp hơn không?
3. Quy trình AI đề xuất, con người duyệt có tiết kiệm công biên tập không?

**Chưa cần thu thập hàng nghìn chương hoặc huấn luyện mô hình.** Hãy bắt đầu bằng một tập pilot có thể kiểm tra thủ công.

## 1. Dataset tối thiểu nên có gì?

Dataset nghiên cứu nên tách thành ba phần:

- **Văn bản nguồn:** chương tiếng Anh, thứ tự đoạn, mã tác phẩm và thông tin nguồn/quyền sử dụng.
- **Bản dịch tham chiếu:** bản tiếng Việt được phép sử dụng, hoặc bản dịch do nhóm tự thực hiện cho phần đánh giá. Không bắt buộc phải dịch toàn bộ tác phẩm.
- **Nhãn chuẩn do người đọc kiểm tra:** nhân vật, bí danh, quan hệ, cách xưng hô, bằng chứng trong văn bản và thời điểm thông tin có hiệu lực.

Đây là dataset để **đánh giá hệ thống và kiểm thử quy trình KB**, không mặc nhiên là dữ liệu huấn luyện mô hình.

## 2. Bắt đầu từ đâu?

### Bước 1 — Chọn tác phẩm và xác nhận quyền sử dụng

Chọn tác phẩm:

- Có văn bản tiếng Anh đủ sạch và nguồn truy xuất được.
- Có hội thoại, nhiều nhân vật và thay đổi quan hệ/xưng hô để phù hợp bài toán.
- Có giấy phép cho phép đúng mục đích sử dụng của nhóm, hoặc có sự cho phép của chủ sở hữu.

Ghi rõ quyền sử dụng và điều kiện phân phối trong manifest trước khi tải dữ liệu vào dự án. “Tìm thấy trên Internet” không đồng nghĩa với “được phép sao chép, lưu trữ, đưa vào Git hay chia sẻ”. Nếu chưa rõ quyền, chỉ lưu metadata cần thiết để nghiên cứu và hỏi người phụ trách trước khi lưu/chia sẻ toàn văn.

### Bước 2 — Làm pilot ba chương liên tiếp

Chỉ lấy ba chương liên tiếp để thử quy trình từ đầu đến cuối. Kiểm tra:

- Chương có bị thiếu, trùng, đảo thứ tự hay lẫn nội dung điều hướng trang không.
- Đoạn văn và lượt thoại có còn đúng thứ tự không.
- Nhân vật và tên gọi có thể phân biệt được không.
- Người gán nhãn có hiểu giống nhau các trường quan hệ/xưng hô không.

Sau pilot, sửa quy tắc gán nhãn rồi mới mở rộng. Quy mô khởi đầu hợp lý cho demo là khoảng 10–20 chương, tùy thời gian và quyền sử dụng.

### Bước 3 — Chốt quy tắc trước khi gán nhãn hàng loạt

Tạo một trang quy ước ngắn và ghi rõ cách xử lý:

- Tên chuẩn và bí danh; không tạo nhân vật mới chỉ vì một tên gọi chưa xác định.
- Quan hệ có hướng: `A -> B` và `B -> A` có thể có cách gọi khác nhau.
- Phân biệt thông tin được văn bản xác nhận với suy đoán của người đọc.
- Ghi bằng chứng nguyên văn và vị trí chương/đoạn cho mỗi nhãn quan trọng.
- Ghi mốc chương mà quan hệ hoặc cách xưng hô **bắt đầu có hiệu lực**; cập nhật khi truyện cho biết quan hệ thay đổi.
- Không dùng thông tin tiết lộ ở chương sau để gán rằng nhân vật đã biết điều đó ở chương trước.

## 3. Công cụ nên dùng

| Công việc | Công cụ gợi ý | Ghi chú |
|---|---|---|
| Đọc và kiểm tra văn bản | VS Code hoặc trình soạn thảo văn bản cục bộ | Giữ bản gốc chỉ đọc; không sửa âm thầm nội dung nguồn. |
| Pilot và rà soát nhãn | LibreOffice Calc | Dùng bảng tính cục bộ để dễ lọc, so sánh và sửa; mỗi loại nhãn nên có sheet riêng. |
| Lưu dataset có cấu trúc | JSONL hoặc CSV | JSONL phù hợp bản ghi lồng nhau; CSV phù hợp bảng phẳng và rà soát thủ công. |
| Xem SQLite khi cần | DB Browser for SQLite hoặc `sqlite3` | Dùng để kiểm tra dữ liệu đã nhập vào ứng dụng; SQLite hiện tại chưa thay thế bộ nhãn nghiên cứu. |
| Chuyển đổi/kiểm tra tự động | Python có sẵn trong môi trường dự án | Chỉ viết script sau khi định dạng và quy tắc đã ổn định; không thêm thư viện mới nếu chưa được thống nhất. |

Ưu tiên công cụ chạy cục bộ. Không tải bản quyền chưa rõ hoặc dữ liệu riêng tư lên dịch vụ annotation, dịch máy hay lưu trữ đám mây khi chưa được phép. Chưa cần dùng Label Studio hay dịch vụ trả phí cho pilot; nếu về sau cần, xác nhận quyền, bảo mật và khả năng xuất dữ liệu trước.

## 4. Cấu trúc thư mục

Các thư mục đã có trong dự án:

- `data/raw/`: bản nguồn đầu vào. Được `.gitignore` loại khỏi Git; không thay đổi quy tắc này nếu chưa thống nhất với nhóm.
- `data/samples/`: mẫu nhỏ đã được phép chia sẻ, dùng cho phát triển và kiểm thử.
- `data/annotations/`: nhãn chuẩn và quy tắc gán nhãn. Chỉ đưa vào Git phần được phép phân phối; nhãn có trích dẫn nguyên văn cũng có thể chứa nội dung có bản quyền.
- `data/outputs/`: kết quả hệ thống và đầu ra thí nghiệm; được `.gitignore` loại khỏi Git.
- `data/database/`: SQLite của ứng dụng, không dùng làm bản gốc dataset.

Không lưu API key, tài khoản, hay thông tin nhạy cảm trong các thư mục này. Trước khi commit, kiểm tra quyền sử dụng và `git status`; đừng giả định rằng `annotations/` hoặc `samples/` tự động được loại khỏi Git.

## 5. Định dạng dữ liệu đề xuất

### 5.1 Manifest tác phẩm

Lưu một dòng cho mỗi tác phẩm, ví dụ `data/annotations/manifest.csv`:

```csv
work_id,title,source_url,source_language,target_language,license_or_permission,access_date,notes
work_001,"[tên tác phẩm]","[URL hoặc mô tả nguồn]",en,vi,"[giấy phép/cho phép/phạm vi]",YYYY-MM-DD,"[ghi chú]"
```

Không ghi thông tin chưa xác minh như thể đó là giấy phép. Nếu URL hoặc toàn văn không được phép chia sẻ, giữ chúng trong hồ sơ nội bộ phù hợp thay vì đưa vào bản public.

### 5.2 Văn bản chương

Giữ một bản gốc chỉ đọc; xử lý trên bản làm việc. Mỗi chương nên có `work_id`, `chapter_id`, số chương, tiêu đề và các đoạn theo thứ tự. Có thể lưu mỗi đoạn thành một bản ghi JSONL:

```json
{"work_id":"work_001","chapter_id":"work_001_ch001","chapter_number":1,"paragraph_id":"p0001","text":"[đoạn nguồn]","speaker_id":null}
```

Chỉ gán `speaker_id` khi người nói xác định được từ văn bản; dùng `null` nếu chưa rõ. Không gộp hoặc viết lại hội thoại theo phỏng đoán. Nếu cần chuẩn hóa dấu xuống dòng hay dấu ngoặc kép, ghi lại quy tắc và giữ nguyên bản nguồn.

### 5.3 Nhân vật và quan hệ

ID phải ổn định xuyên suốt tác phẩm, không dựa vào thứ tự xuất hiện:

```json
{"work_id":"work_001","character_id":"c001","canonical_name":"[tên chuẩn]","aliases":["[bí danh]"],"notes":"[chỉ thông tin có bằng chứng]"}
{"work_id":"work_001","source_character_id":"c001","target_character_id":"c002","relation_type":"[loại quan hệ]","source_calls_target":"[cách A gọi B]","source_calls_self":"[cách A tự xưng]","valid_from_chapter":3,"evidence_chapter":3,"evidence_paragraph_id":"p0012","evidence_quote":"[trích dẫn ngắn đúng nguyên văn]","status":"confirmed","annotator_id":"ann01","confidence":"high"}
```

Trường quan hệ trên mô tả góc nhìn của `source_character_id`: cách nhân vật nguồn tự xưng và gọi nhân vật đích. Tạo bản ghi có chiều ngược lại nếu cần mô tả cách gọi từ phía nhân vật kia. Nếu mốc bắt đầu chưa rõ, không tự đoán; để trống theo quy ước của nhóm và ghi lý do.

Giữ nhãn **được văn bản xác nhận** riêng với giả thuyết hoặc đề xuất của mô hình. Không tính dự đoán của AI là ground truth trước khi người đọc kiểm tra.

### 5.4 Bản dịch tham chiếu

Chỉ lưu bản dịch có quyền sử dụng phù hợp. Liên kết đoạn dịch với đoạn nguồn bằng ID, không chỉ dựa vào số dòng trong file:

```json
{"work_id":"work_001","chapter_id":"work_001_ch001","paragraph_id":"p0001","translation":"[bản dịch được phép dùng]","translator_or_source":"[người dịch/nguồn]","review_status":"reviewed"}
```

Nếu nhóm tự dịch để đánh giá, ghi người dịch, người rà soát và quy trình tạo bản dịch. Không trộn bản dịch chưa rà soát với bản dịch chuẩn mà không phân biệt trạng thái.

## 6. Quy trình gán nhãn

1. **Đọc liên tục theo chương**, không chỉ đọc các câu trích rời rạc. Ghi nhân vật mới, bí danh và lần xuất hiện đầu tiên.
2. **Lập bảng nhân vật** với ID ổn định; ghi bằng chứng cho bí danh hoặc thông tin nhân vật.
3. **Ghi quan hệ có hướng** chỉ khi văn bản hỗ trợ. Phân biệt quan hệ xã hội, thân thuộc, chức vụ và cách xưng hô nếu schema của nhóm yêu cầu các trường đó riêng biệt.
4. **Ghi câu bằng chứng và vị trí**. Trích đoạn ngắn nhất đủ để người khác kiểm tra; đừng chép cả chương vào trường evidence.
5. **Ghi mốc hiệu lực và trạng thái tri thức**. Phân biệt chương cung cấp bằng chứng với chương quan hệ bắt đầu có hiệu lực trong diễn biến.
6. **Đánh dấu không chắc chắn** thay vì ép chọn nhãn. Dùng một tập giá trị thống nhất, ví dụ `high`, `medium`, `low`, kèm ghi chú nếu còn mơ hồ.
7. **Rà soát chéo**: người thứ hai kiểm tra toàn bộ pilot hoặc ít nhất một phần đáng kể; thảo luận bất đồng và cập nhật quy ước trước khi mở rộng.

Không tự suy diễn giới tính, quan hệ hay người nói từ tên gọi nếu văn bản không xác nhận. Trường hợp không rõ có thể để `unknown`/`null` theo quy ước đã thống nhất.

## 7. Chia tập và đánh giá

- Không chia ngẫu nhiên các câu/đoạn của cùng một cảnh sang train và test; cách này dễ làm rò rỉ bối cảnh.
- Với đánh giá **khả năng tổng quát hóa sang tác phẩm mới**, tách theo tác phẩm: tác phẩm kiểm thử không xuất hiện trong tập phát triển.
- Nếu chỉ có một tác phẩm, giữ các chương test thành một khối liên tiếp, tách khỏi phần dùng để phát triển quy tắc. Nêu rõ kết quả chỉ phản ánh tác phẩm đó.
- Với kiểm thử **tiến trình theo chương**, giới hạn KB theo thời điểm mà hệ thống được phép biết. Nếu thử nghiệm cố ý dùng thông tin các chương sau, ghi rõ đây là kịch bản khác; kiểm tra bản dịch không làm lộ thông tin mà nhân vật chưa biết ở thời điểm đó.
- Chốt trước tiêu chí đánh giá và phiên bản dữ liệu. Không chỉnh nhãn test để làm kết quả mô hình đẹp hơn.

Chỉ số khởi đầu phù hợp đề tài:

- Trích xuất: Precision, Recall, F1 cho nhân vật/quan hệ; đánh giá xưng hô theo cặp có hướng.
- Bản dịch: số lỗi xưng hô trên 1.000 từ, được người đọc chấm dựa trên mốc quan hệ và ngữ cảnh.
- Human-in-the-loop: tỷ lệ đề xuất được chấp nhận/sửa/từ chối và thời gian hoàn thành tác vụ.

Khi chạy thí nghiệm, ghi tên và phiên bản mô hình, prompt, tham số, phiên bản dataset, tập chương, ngày chạy và người đánh giá. So sánh các phương pháp trên cùng dữ liệu và điều kiện.

## 8. Kiểm tra chất lượng trước khi dùng

- [ ] Có manifest và thông tin quyền sử dụng cho từng nguồn.
- [ ] Thứ tự chương/đoạn đúng; không trùng hoặc thiếu dữ liệu ngoài dự kiến.
- [ ] ID tác phẩm, chương, đoạn và nhân vật không bị tái sử dụng nhầm.
- [ ] Mọi quan hệ quan trọng có bằng chứng truy ngược được.
- [ ] Quan hệ hai chiều không bị nhầm góc nhìn.
- [ ] Mốc chương và trạng thái bất định được ghi nhất quán.
- [ ] Bản dịch tham chiếu có nguồn/người dịch và trạng thái rà soát.
- [ ] Tập test được giữ riêng; không dùng để chỉnh prompt/quy tắc.
- [ ] Không có khóa API hoặc dữ liệu chưa được phép trong vùng sẽ commit/chia sẻ.

## 9. Kế hoạch làm việc tuần đầu

1. Chọn một tác phẩm và xác minh quyền.
2. Tạo manifest, thống nhất ID và quy tắc đặt tên file.
3. Lấy ba chương liên tiếp vào vùng làm việc cục bộ.
4. Kiểm tra văn bản, giữ nguyên thứ tự và chia thành đoạn có ID.
5. Hai người cùng gán nhãn pilot hoặc một người gán, người khác rà soát.
6. Ghi lại các bất đồng; sửa quy ước và dữ liệu pilot.
7. Chốt phạm vi mở rộng, tập test và cách đánh giá trước khi gán thêm.

Khi pilot hoàn tất, hãy rà soát schema của dataset với schema ứng dụng. Backend hiện có thể lưu tiêu đề và văn bản chương; chưa nên giả định rằng nó đã quản lý manifest, nhãn quan hệ hay bản dịch tham chiếu.
