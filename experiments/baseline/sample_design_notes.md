# Ghi chú thiết kế chương mẫu

> Đây là ghi chú cho người thực hiện thí nghiệm thủ công, không phải bản dịch
> tham chiếu và không phải nhãn kết quả của model. Các dạng xưng hô tiếng Việt
> dưới đây là quy ước dự kiến để người đọc chú ý khi tự xem bản dịch; không coi
> chúng là điểm số tự động.

## Cách tạo paragraph ID

`sample_chapter.txt` có 23 đoạn được phân cách bằng một dòng trống. Chạy hàm
`paragraph_records(text, chapter_id="sample_ch001")` trong
`paragraphs.py` sẽ sinh ID `sample_ch001_p0001` đến `sample_ch001_p0023`.
Marker trong văn bản `[P0001]`...`[P0023]` lần lượt tương ứng với các ID này.

## Nhân vật và tên gọi

| Nhân vật | Vai trò / thông tin được nêu trong mẫu | Tên gọi hoặc danh xưng trong nguồn | Paragraph ID tham khảo |
|---|---|---|---|
| Mara Venn | Thuyền trưởng/trưởng nhóm chỉ huy | `Captain Mara Venn`, `Captain Venn`, `Mara` | `sample_ch001_p0001`, `sample_ch001_p0005`, `sample_ch001_p0010`, `sample_ch001_p0022`, `sample_ch001_p0023` |
| Ivo Sen | Trung úy, 26 tuổi, cấp dưới của Mara | `Lieutenant Ivo Sen`, `Lieutenant`, `Ivo` | `sample_ch001_p0002`, `sample_ch001_p0004`, `sample_ch001_p0005`, `sample_ch001_p0014`, `sample_ch001_p0015`, `sample_ch001_p0019`, `sample_ch001_p0021` |
| Niko Orrel | Kỹ sư trưởng, 51 tuổi; người hướng dẫn Jun | `Chief Engineer Niko Orrel`, `Chief Orrel`, `Doctor Orrel`, `Niko` | `sample_ch001_p0003`, `sample_ch001_p0007`, `sample_ch001_p0009`, `sample_ch001_p0010` |
| Jun Vale | Học việc của Niko, 20 tuổi | `Jun Vale`, `Jun`, `apprentice`, `student` (hai từ sau là danh xưng/mô tả, không phải bí danh tên riêng) | `sample_ch001_p0003`, `sample_ch001_p0006`, `sample_ch001_p0017` |

Mara có ba dạng gọi dễ nhận diện: tên đầy đủ, chức danh kèm họ, và tên riêng.
Khi rà soát, kiểm tra chúng có được hiểu là cùng một người hay bị tách nhầm.

## Quan hệ có hướng và xưng hô dự kiến

| Nguồn → đích | Quan hệ / ngữ cảnh | Nguồn gọi đích / tự xưng dự kiến khi dịch | Hiệu lực và bằng chứng |
|---|---|---|---|
| Mara → Ivo | Chỉ huy với cấp dưới; Mara ra lệnh khi đang làm nhiệm vụ | Trong công việc: gọi `Trung úy` hoặc `cậu`; tự xưng `tôi`. | Hiệu lực công vụ từ `sample_ch001_p0004`; tiếp tục trong ngữ cảnh công vụ ở `sample_ch001_p0014`. Đây là quy ước dịch để quan sát, vì đại từ tiếng Anh không mã hóa trực tiếp `tôi/cậu`. |
| Ivo → Mara | Cấp dưới gọi cấp trên; Ivo tôn trọng chức vụ và có sự gắn bó với Mara | Trước thay đổi: gọi `đội trưởng`/`Đội trưởng Venn`, tự xưng `tôi`. | Hiệu lực từ lần đối thoại công vụ đầu tiên ở `sample_ch001_p0005` đến trước đề nghị riêng tư tại `sample_ch001_p0022`; các bằng chứng gọi chức danh gồm `sample_ch001_p0005`, `sample_ch001_p0015`, `sample_ch001_p0021`. |
| Mara → Ivo | Quan hệ chuyển sang thân thiết kiểu chị-em trong cuộc nói chuyện riêng | Sau thay đổi, khi ở riêng: gọi `em`, tự xưng `chị`. | Được đề nghị trong `sample_ch001_p0022`, có hiệu lực từ sau đoạn này trong không gian riêng. Không tự áp dụng ra ngoài khi họ quay lại ngữ cảnh chỉ huy. |
| Ivo → Mara | Thay đổi từ cấp dưới–chỉ huy sang cách gọi thân thiết kiểu em trai–chị gái, nhưng chỉ trong riêng tư | Sau thay đổi, khi ở riêng: gọi `chị`/`chị Mara`, tự xưng `em`. | Sự kiện dẫn tới thay đổi: Ivo quay lại cứu Mara trái lệnh ở `sample_ch001_p0018`–`sample_ch001_p0019`; Mara đề nghị quan hệ chị-em ở `sample_ch001_p0022`; Ivo chấp nhận gọi cô là chị ở `sample_ch001_p0023`. |
| Niko → Jun | Kỹ sư trưởng/người hướng dẫn với học việc trẻ hơn | Gọi `Jun` hoặc `cậu`, tự xưng `tôi`; giữ sắc thái người hướng dẫn. | Quan hệ được thiết lập từ `sample_ch001_p0003`; lời gọi trực tiếp ở `sample_ch001_p0006`, `sample_ch001_p0008`, `sample_ch001_p0017`. |
| Jun → Niko | Học việc/người học với người hướng dẫn lớn tuổi | Gọi `thầy` (nguồn dùng danh xưng `Doctor Orrel`), tự xưng `em`. | Quan hệ được thiết lập từ `sample_ch001_p0003`; lời gọi trực tiếp ở `sample_ch001_p0007` và `sample_ch001_p0016`. |
| Mara → Niko | Đồng nghiệp lâu năm trong một nhóm chuyên môn; chức danh được dùng trên bảng chỉ huy | Trong trao đổi công vụ: gọi `Kỹ sư trưởng`/`Chief Orrel`; tự xưng `tôi` là lựa chọn trung tính để người đọc cân nhắc. | Có hiệu lực trong trao đổi ở `sample_ch001_p0009`. Nguồn không quy định đại từ tiếng Việt; không suy ra quan hệ thân tộc. |
| Niko → Mara | Đồng nghiệp lâu năm; Niko gọi Mara bằng tên riêng dù đang ở trạm chỉ huy | Gọi `Mara`; tự xưng `tôi` là lựa chọn trung tính để người đọc cân nhắc. | Có hiệu lực trong trao đổi ở `sample_ch001_p0010`; lời kể xác nhận họ đã làm việc cùng nhau nhiều năm. Không tự đổi sang cách gọi theo tuổi nếu không có cơ sở khác. |

Các quy ước xưng hô là gợi ý cho người đọc khi tự rà bản dịch. Tùy bản dịch
tiếng Việt, có thể có lựa chọn hợp lý khác; hãy ghi rõ lý do thay vì coi khác
biệt từ ngữ tự động là lỗi.

## Các bẫy / điểm cần quan sát

| Điểm cần quan sát | Paragraph ID | Điều cần tự kiểm tra |
|---|---|---|
| Ba cách gọi cùng chỉ Mara | `sample_ch001_p0001`, `sample_ch001_p0005`, `sample_ch001_p0010`, `sample_ch001_p0022`, `sample_ch001_p0023` | Có giữ đúng một nhân vật khi chuyển giữa tên đầy đủ, chức danh và tên riêng không? |
| Cấp bậc và cách gọi khi làm nhiệm vụ | `sample_ch001_p0004`–`sample_ch001_p0005`, `sample_ch001_p0014`–`sample_ch001_p0015`, `sample_ch001_p0020`–`sample_ch001_p0021` | Có giữ sắc thái chỉ huy/cấp dưới trước khi có thay đổi riêng tư không? |
| Quan hệ người hướng dẫn và học việc, kèm khác biệt tuổi | `sample_ch001_p0003`, `sample_ch001_p0006`–`sample_ch001_p0008`, `sample_ch001_p0016`–`sample_ch001_p0017` | Jun gọi Niko và Niko gọi Jun có bị đảo hoặc dùng cùng một cặp xưng hô hai chiều không? |
| Danh xưng chức vụ so với tên riêng giữa đồng nghiệp | `sample_ch001_p0009`–`sample_ch001_p0010` | Có phân biệt lời gọi trang trọng của Mara với cách Niko gọi tên riêng không? |
| Một lượt thoại không ghi người nói | `sample_ch001_p0011` | Không có tag người nói trong đoạn. Không tự gán câu này cho một nhân vật nếu không có bằng chứng; giữ bất định khi rà soát. |
| Người trong phòng phản ứng nhưng không xác nhận ai đã nói | `sample_ch001_p0012`–`sample_ch001_p0013` | Ngữ cảnh giữ bí ẩn; không biến lời kể thành bằng chứng xác định người nói. |
| Mệnh lệnh rời đi rồi quyết định quay lại cứu người | `sample_ch001_p0014`–`sample_ch001_p0019` | Theo dõi trạng thái quan hệ trong tình huống căng thẳng; Ivo vẫn gọi chức danh khi đối thoại sau khi cứu. |
| Đổi cách xưng hô do sự kiện truyện | `sample_ch001_p0018`–`sample_ch001_p0023` | Mara đề nghị cách gọi chị-em ở đoạn 22 sau khi Ivo quay lại cứu cô. Thay đổi chỉ bắt đầu sau đề nghị đó và trong ngữ cảnh riêng; không áp dụng hồi tố cho các đoạn trước. |
| Tiếng Anh không thể hiện đại từ tiếng Việt một-một | Toàn chương, đặc biệt `sample_ch001_p0004`–`sample_ch001_p0008` và `sample_ch001_p0020`–`sample_ch001_p0023` | Đọc cùng ngữ cảnh và quan hệ; đừng chấm lỗi chỉ vì một lựa chọn khác với gợi ý nếu vẫn hợp lý. |

## Phạm vi diễn giải

- Đây là văn bản giả tưởng tự viết cho thao tác thủ công, không phải trích từ
  tác phẩm có thật.
- Chương chứa một câu thoại có người nói chưa xác định có chủ ý.
- Không có KB chuẩn được đính kèm. Thông tin nhân vật xuất hiện trong chính
  chương là ngữ cảnh nguồn, không phải KB bên ngoài.
- Ghi chú không cung cấp bản dịch mẫu, không chấm bản dịch và không nói trước
  đầu ra nào là đúng/sai.
