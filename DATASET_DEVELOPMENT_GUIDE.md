# Hướng dẫn thực hành A–Z: xây dựng dataset cho Novel-Trans

> **Đối tượng:** người mới bắt đầu, tự chuẩn bị dữ liệu và nhãn bằng công cụ cục bộ.  
> **Phạm vi:** tài liệu hướng dẫn; không chứa dữ liệu truyện thực, không tải hoặc gán nhãn dữ liệu thay người đọc.  
> **Trạng thái hiện tại của dự án:** Novel-Trans là ứng dụng hỗ trợ dịch tiểu thuyết Anh–Việt, dùng LLM để đề xuất tri thức về nhân vật/quan hệ/xưng hô, người dùng duyệt tri thức rồi dùng KB đã duyệt trong dịch. Dataset ở giai đoạn này chủ yếu phục vụ **kiểm thử và đánh giá**, không phải tập huấn luyện một mô hình dịch mới. Cơ sở cho phạm vi này là [bối cảnh dự án](docs/design/PROJECT_CONTEXT.md), [đề xuất Novel-Trans](docs/report/Proposed_NovelTrans_7112026.docx) và API chương hiện có.

## Mục lục

1. [Tổng quan dự án và dataset](#1-tổng-quan-dự-án-và-dataset)
2. [Môi trường và công cụ](#2-môi-trường-và-công-cụ)
3. [Lập kế hoạch dataset](#3-lập-kế-hoạch-dataset)
4. [Thu thập và quản lý nguồn](#4-thu-thập-và-quản-lý-nguồn)
5. [Gán nhãn](#5-gán-nhãn-annotation)
6. [Tiền xử lý](#6-tiền-xử-lý-preprocessing)
7. [Chia tập và chống rò rỉ dữ liệu](#7-chia-tập-và-chống-rò-rỉ-dữ-liệu)
8. [Kiểm định dataset](#8-kiểm-định-dataset)
9. [Tài liệu hóa dataset](#9-tài-liệu-hóa-dataset)
10. [Bàn giao dataset](#10-bàn-giao-dataset)
11. [Nguồn tham khảo](#11-nguồn-tham-khảo)

---

## 1. Tổng quan dự án và dataset

### 1.1. Dự án đang giải quyết bài toán gì?

Novel-Trans không chỉ là “dịch từng câu”. Hệ thống hướng tới:

1. Nhận văn bản chương tiếng Anh.
2. Đề xuất nhân vật, mối quan hệ và quy tắc xưng hô bằng LLM.
3. Đưa đề xuất cho người dùng xác nhận hoặc sửa.
4. Lấy phần tri thức **đã xác nhận và có hiệu lực tại chương cần dịch** để làm ngữ cảnh cho LLM dịch.

Vì vậy, đây chủ yếu là **ứng dụng LLM có truy xuất/tiêm tri thức (knowledge-grounded LLM)** và quy trình **human-in-the-loop**. Một số phần có thể được đo như bài toán trích xuất thực thể/quan hệ; đầu ra dịch được đánh giá như bài toán dịch máy. Không có bằng chứng trong mã hiện tại rằng nhóm đang huấn luyện một mô hình dịch riêng.

**Hệ quả cho dataset:** cần có ví dụ nguồn, nhãn người kiểm tra và một quy trình đánh giá lặp lại. Không cần thu thập hàng triệu câu để “đủ lớn” như khi huấn luyện mô hình từ đầu.

**Phân biệt thiết kế với phần đã triển khai:** backend hiện mới lưu tiêu đề và văn bản chương trong bảng `chapters`; schema chương chưa có trường nhãn quan hệ hay bản dịch tham chiếu ([database.py](backend/app/db/database.py), [chapter.py](backend/app/schemas/chapter.py)). Vì thế, workbook/JSONL trong hướng dẫn là định dạng nghiên cứu đề xuất, chưa phải schema ứng dụng đang chạy.

### 1.2. Dataset dùng vào việc gì?

| Thành phần | Dataset hỗ trợ điều gì? | Ví dụ cách kiểm tra |
|---|---|---|
| Văn bản nguồn và ID đoạn | Chạy thử upload, phân đoạn và xử lý chương | Có đủ đoạn, đúng thứ tự, không lẫn tiêu đề trang |
| Nhãn nhân vật/bí danh | Kiểm tra nhận diện và hợp nhất tên | “A. Vale” có được liên kết với nhân vật đã biết không? |
| Nhãn quan hệ/xưng hô | Tính chất lượng đề xuất KB | Quan hệ có bằng chứng? Cách gọi có đúng chiều và đúng mốc chương? |
| Bản dịch tham chiếu đã rà soát | Đánh giá đầu ra dịch trên cùng đầu vào | Xưng hô và nghĩa có đúng ngữ cảnh không? |
| Bản ghi thí nghiệm | So sánh baseline với KB | Có ghi model, prompt, cấu hình, phiên bản dữ liệu và người chấm không? |
| Nhật ký duyệt của người dùng | Đánh giá quy trình tương tác | Đề xuất được chấp nhận/sửa/từ chối; mất bao lâu? |

### 1.3. Những gì dataset **không** mặc định là

- Không mặc định là tập huấn luyện/fine-tune LLM.
- Không mặc định có “một bản dịch chuẩn duy nhất”; dịch văn học có thể có nhiều cách dịch hợp lý.
- Không mặc định nhãn do LLM sinh ra là nhãn đúng.
- Không mặc định một cuốn truyện đủ chứng minh hệ thống tổng quát hóa cho mọi tiểu thuyết.
- Không phải dataset ảnh/video; các khái niệm `class` của Computer Vision không áp dụng trực tiếp. Ở đây dùng **nhãn (label)** cho nhân vật, quan hệ và lỗi xưng hô.

### 1.4. Quy mô khởi đầu khả thi

Quy mô đề xuất là kế hoạch làm việc, không phải chuẩn thống kê bắt buộc:

| Giai đoạn | Phạm vi gợi ý | Mục tiêu |
|---|---:|---|
| Pilot | 3 chương liên tiếp | Thử toàn bộ cách thu thập, chia đoạn, gán nhãn, rà soát và đánh giá |
| Demo/đánh giá ban đầu | Khoảng 10–20 chương liên tiếp, nếu quyền và thời gian cho phép | Thử quy trình progressive extraction và dịch có KB |
| Tổng quát hóa theo tác phẩm | Nhiều tác phẩm có quyền sử dụng rõ ràng | Giữ riêng ít nhất một tác phẩm để kiểm tra khả năng áp dụng sang truyện khác |

Ba chương pilot chỉ giúp phát hiện vấn đề quy trình; **không đủ** để tuyên bố chất lượng chung cho mọi tiểu thuyết. Với một tác phẩm, báo cáo kết quả như nghiên cứu trường hợp (case study), nêu rõ giới hạn. Nếu mỗi tác phẩm có rất ít chương hoặc hiếm quan hệ dương tính, hãy báo số lượng mẫu/nhãn thực tế thay vì khẳng định tỷ lệ chia hay điểm số có ý nghĩa đại diện.

### 1.5. Khi nào dataset được coi là hoàn chỉnh?

Dataset sẵn sàng cho **một thí nghiệm cụ thể** khi:

- Nguồn, quyền sử dụng, phạm vi lưu trữ và phạm vi chia sẻ được ghi nhận.
- Các chương/đoạn có ID ổn định và có thể truy ngược về nguồn.
- Có quy ước gán nhãn đã thử trên pilot.
- Quan hệ và xưng hô quan trọng có bằng chứng, chiều quan hệ, mốc hiệu lực và trạng thái không chắc chắn.
- Tập đánh giá được giữ riêng khỏi việc chỉnh prompt/quy tắc.
- Bản dịch tham chiếu, nếu dùng, có nguồn/quyền và đã được rà soát.
- Có thống kê, giới hạn, hướng dẫn sử dụng, phiên bản dữ liệu và nhật ký thí nghiệm.
- Checklist ở [Chương 10](#10-bàn-giao-dataset) đã được người phụ trách kiểm tra.

**Mục đích:** bắt đầu bằng tập nhỏ nhưng có thể kiểm chứng.  
**Kiến thức nền:** dataset tốt là dataset phù hợp câu hỏi nghiên cứu, không nhất thiết là dataset lớn.  
**Công cụ:** tài liệu dự án, bảng tính và thư mục cục bộ.  
**Chuẩn bị:** chưa cần tải truyện; trước tiên xác định người phụ trách quyền sử dụng và câu hỏi đánh giá.  
**Các bước:** đọc đề xuất dự án; chọn mục tiêu đánh giá; chốt pilot; sau pilot mới ước lượng công sức mở rộng.  
**Kết quả mong đợi:** một quyết định bằng văn bản về phạm vi pilot.  
**Kiểm tra:** có thể trả lời “dataset này sẽ chứng minh điều gì?” bằng một hoặc hai câu.  
**Lỗi thường gặp:** bắt đầu thu thập thật nhiều truyện nhưng không có nhãn chuẩn hoặc câu hỏi đánh giá cụ thể.  
**Checklist:** [ ] mục tiêu rõ; [ ] có người phụ trách; [ ] chưa đưa nguồn chưa được duyệt vào dự án.

---

## 2. Môi trường và công cụ

### 2.1. Công cụ đề xuất

| Công cụ | Bắt buộc? | Dùng để làm gì? | Lý do chọn |
|---|---|---|---|
| Visual Studio Code (VS Code) | Nên có | Đọc README/JSONL/CSV, xem diff và chạy lệnh | Có sẵn trong quy trình phát triển dự án |
| LibreOffice Calc | Nên có cho pilot | Rà soát manifest, nhân vật và quan hệ theo hàng/cột | Miễn phí, chạy cục bộ; dễ lọc và so sánh nhãn |
| Python 3.12 | Chỉ cần nếu chạy validator trong tài liệu | Kiểm tra cấu trúc JSONL/ID bằng thư viện chuẩn | Khớp yêu cầu backend `>=3.12`; script hướng dẫn không cần cài package |
| Git | Nên có nếu đang làm trong repository | Kiểm tra file nào sẽ được commit, xem thay đổi tài liệu | Không dùng Git để chia sẻ dữ liệu có quyền chưa rõ |
| DB Browser for SQLite hoặc `sqlite3` | Tùy chọn | Xem database ứng dụng sau khi import | Dataset nghiên cứu không nên chỉ tồn tại trong database ứng dụng |
| Doccano | Chưa cần cho pilot | Có thể hữu ích khi nhóm lớn cần gán nhãn NER/span trên giao diện | Không giải quyết trực tiếp quan hệ có hướng, mốc thời gian và xưng hô song phương; không phải công cụ mặc định |
| SacreBLEU / COMET | Tùy chọn ở giai đoạn đánh giá dịch | Tham khảo điểm tự động | Không thay thế chấm lỗi xưng hô; COMET có thể cần model, tài nguyên và điều kiện giấy phép riêng |

**Không cài thêm thư viện vào backend chỉ để chuẩn bị pilot.** Dự án có nguyên tắc không tự thêm dependency. Validator ở Chương 8 chỉ dùng Python Standard Library. Nếu sau này muốn dùng SacreBLEU, tạo môi trường thí nghiệm tách biệt và xin nhóm duyệt trước.

### 2.2. Cài/kiểm tra VS Code trên Windows

**Mục đích:** mở tài liệu, dữ liệu cấu trúc và Terminal trong một cửa sổ.  
**Công cụ:** VS Code bản Windows, PowerShell.  
**Chuẩn bị:** quyền cài phần mềm cho tài khoản Windows.

1. Mở trang [Download VS Code for Windows](https://code.visualstudio.com/docs/setup/windows).
2. Với máy cá nhân, chọn **User Installer** phù hợp kiến trúc máy; chạy bộ cài và dùng thiết lập mặc định nếu không có yêu cầu riêng.
3. Đóng rồi mở lại PowerShell để cập nhật PATH.
4. Kiểm tra:

```powershell
code --version
```

5. Mở thư mục dự án. Thay đường dẫn ví dụ bằng vị trí thật trên máy:

```powershell
Set-Location 'E:\Kỳ 1 - Năm 4\Đồ Án III\novel-trans'
code .
```

`code --version` cần in ra số phiên bản. `code .` mở thư mục hiện tại trong VS Code.

**Lỗi thường gặp:** `code` không được nhận diện → khởi động lại Terminal sau khi cài; nếu vẫn lỗi, mở VS Code từ Start Menu và dùng **File → Open Folder...**.  
**Kết quả/kiểm tra:** thấy thư mục `novel-trans` trong Explorer của VS Code.  
**Ảnh giao diện:** chưa đính kèm screenshot thật; nếu nhóm bổ sung ảnh, chèn tại đây ảnh chụp **File → Open Folder...** đang chọn thư mục dự án, không đưa dữ liệu truyện thật vào ảnh.

### 2.3. Cài/kiểm tra LibreOffice Calc

**Mục đích:** gán nhãn pilot bằng bảng tính cục bộ, dễ nhìn hơn khi mới bắt đầu JSON.  
**Công cụ:** [LibreOffice cho Windows](https://www.libreoffice.org/download/download-libreoffice/).

1. Tải bộ cài ổn định phù hợp máy (Windows x86-64 hoặc ARM64) từ trang chính thức.
2. Mở file cài đặt đã tải và hoàn tất wizard bằng thiết lập mặc định.
3. Mở **LibreOffice Calc** từ Start Menu.
4. Tạo một bảng thử trống, nhập `work_id` vào ô A1, lưu vào một thư mục tạm do bạn tự chọn với tên `calc_check.ods`.
5. Đóng và mở lại file đó; xác nhận nội dung còn nguyên. Sau khi xác minh, tự xóa file kiểm tra nếu không cần nữa.

**Kết quả mong đợi:** Calc tạo/mở được tệp `.ods`; chưa cần thêm add-on.  
**Lỗi thường gặp:** tiếng Việt hiển thị sai sau khi mở CSV → khi nhập CSV chọn UTF-8 và kiểm tra phần xem trước; không ghi đè file nguồn.  
**Ảnh giao diện:** chưa có ảnh chụp thực tế; nếu bổ sung, đặt tại đây ảnh Calc trống với hàng tiêu đề mẫu, không chứa tên/đoạn trích tác phẩm đang nghiên cứu.

### 2.4. Cài/kiểm tra Python 3.12 (chỉ khi cần validator)

Dự án yêu cầu Python `>=3.12`; để kết quả khớp môi trường dự án, dùng Python 3.12 thay vì mặc định tải bản mới nhất.

1. Mở [Python releases for Windows](https://www.python.org/downloads/windows/) và chọn một bản Python 3.12 còn được cung cấp, Windows installer đúng kiến trúc.
2. Trong bộ cài, bật tùy chọn thêm Python launcher/`py` vào PATH nếu được hỏi. Không cần cài gói pip nào để chạy script kiểm tra ở Chương 8.
3. Mở PowerShell mới, chạy:

```powershell
py -3.12 --version
```

Kết quả cần bắt đầu bằng `Python 3.12`. Nếu lệnh `py` không có, mở lại Terminal hoặc cài lại Python Launcher theo hướng dẫn của bộ cài.

4. Trong cửa sổ PowerShell tại thư mục dự án, kiểm tra thư viện chuẩn:

```powershell
py -3.12 -c "import csv, json, pathlib, hashlib; print('Python standard library OK')"
```

Kết quả mong đợi là `Python standard library OK`. Không cần `pip install` cho script được cung cấp trong tài liệu này.

### 2.5. Cấu hình riêng tư và an toàn dữ liệu

1. Dùng tài khoản Windows và thư mục làm việc được kiểm soát; hạn chế đồng bộ tự động lên cloud nếu giấy phép/thoả thuận chưa cho phép.
2. Giữ bản gốc chỉ đọc trong vùng lưu trữ phù hợp. Không chép toàn văn bản quyền vào thư mục public của repository.
3. Không gửi nguyên văn chưa được phép lên chatbot, dịch vụ annotation, dịch máy hoặc công cụ online.
4. Không ghi API key, `.env`, thông tin cá nhân hoặc token truy cập vào manifest, prompt, ảnh chụp hay file annotation.
5. Trước khi commit, kiểm tra `git status --short`. `.gitignore` hiện loại `data/raw/*` và `data/outputs/*`, nhưng **không đồng nghĩa mọi file annotation/sample đều tự động được bảo vệ**.

**Kết quả mong đợi:** công cụ cần thiết mở được và thư mục lưu dữ liệu được nhóm chấp thuận.  
**Kiểm tra:** tạo/mở được file thử; Python 3.12 chạy được nếu định dùng validator.  
**Lỗi thường gặp:** dùng Python khác với backend; tải toàn văn lên dịch vụ ngoài; nhầm `.gitignore` là cơ chế bảo vệ bản quyền.  
**Checklist:** [ ] VS Code; [ ] Calc; [ ] Python 3.12 nếu cần; [ ] vị trí lưu an toàn; [ ] chưa cài thêm dependency backend.

---

## 3. Lập kế hoạch dataset

### 3.1. Viết câu hỏi đánh giá trước khi chọn dữ liệu

Chọn một mục tiêu chính cho pilot, ví dụ:

- **Trích xuất:** LLM tìm nhân vật/quan hệ/cách xưng hô có khớp với nhãn người đọc không?
- **Dịch:** khi đổi từ dịch zero-shot sang dịch có KB đã duyệt, số lỗi xưng hô có giảm không?
- **Quy trình:** người dùng chấp nhận, sửa hay từ chối các đề xuất; thời gian xử lý thế nào?

Có thể đánh giá cả ba trong đồ án, nhưng phải định nghĩa riêng mẫu, nhãn và chỉ số cho từng câu hỏi. Không dùng một điểm “dataset accuracy” chung chung.

### 3.2. Các đơn vị dữ liệu và khái niệm cơ bản

- **Tác phẩm (work):** một cuốn truyện/tác phẩm có mã cố định.
- **Chương (chapter):** đơn vị chứa thứ tự kể chuyện.
- **Đoạn (paragraph):** đơn vị văn bản được bảo toàn để truy vết.
- **Cảnh (scene):** nhóm đoạn liên tục cùng bối cảnh/tình huống; hữu ích khi chia test để tránh cảnh liên quan lọt sang nhiều tập.
- **Thực thể (entity):** nhân vật hoặc tên gọi được liên kết với một nhân vật.
- **Quan hệ (relation):** cạnh có hướng giữa hai nhân vật; cách A gọi B không nhất thiết giống cách B gọi A.
- **Nhãn chuẩn (gold label):** nhãn người đọc kiểm tra, có bằng chứng và trạng thái rà soát.
- **Dự đoán (prediction):** kết quả từ LLM; không được thay thế nhãn chuẩn cho tới khi người đọc duyệt.
- **Bản dịch tham chiếu (reference translation):** bản dịch dùng làm đối chiếu; có thể có nhiều cách dịch hợp lý.

### 3.3. Thiết kế bảng/sheet cho người mới

Tạo một workbook Calc `work_001_annotation_working.ods` với các sheet sau. Dùng các trường này làm đề xuất ban đầu; nhóm cần chốt quy ước trước khi gán nhãn hàng loạt.

| Sheet | Một hàng là gì? | Các cột bắt buộc gợi ý |
|---|---|---|
| `manifest` | Một tác phẩm hoặc một phiên bản nguồn | `work_id`, `title`, `source_url_or_record`, `access_date`, `license_status`, `allowed_use`, `redistribution_status`, `notes` |
| `chapters` | Một chương | `work_id`, `chapter_id`, `chapter_number`, `title`, `source_file`, `processing_status` |
| `paragraphs` | Một đoạn nguồn | `work_id`, `chapter_id`, `paragraph_id`, `paragraph_index`, `text`, `speaker_character_id`, `split_group` |
| `characters` | Một nhân vật | `work_id`, `character_id`, `canonical_name`, `aliases`, `first_seen_chapter`, `evidence_ref`, `certainty`, `annotator_id` |
| `relations` | Một quan hệ có hướng theo một khoảng hiệu lực | `work_id`, `source_character_id`, `target_character_id`, `relation_type`, `source_calls_self`, `source_calls_target`, `valid_from_chapter`, `valid_to_chapter`, `evidence_chapter`, `evidence_chapter_id`, `evidence_paragraph_id`, `evidence_quote_or_span`, `status`, `confidence`, `annotator_id`, `adjudication_note` |
| `translation_refs` | Một đơn vị nguồn và bản dịch tương ứng | `work_id`, `chapter_id`, `paragraph_id`, `translation`, `translator_or_source`, `permission_status`, `review_status` |
| `translation_reviews` | Một lỗi hoặc đánh giá trên đầu ra hệ thống | `run_id`, `chapter_id`, `paragraph_id`, `error_type`, `severity`, `evidence`, `reviewer_id` |
| `runs` | Một lần chạy thí nghiệm | `run_id`, `dataset_version`, `model_name_version`, `prompt_version`, `parameters`, `condition`, `run_date`, `reviewer_id` |

`valid_to_chapter` có thể để trống nếu quan hệ vẫn có hiệu lực tới hết phần dữ liệu quan sát được. Đừng diễn giải giá trị trống là “vĩnh viễn”. Dùng một quy ước thống nhất cho `unknown`, `not_applicable` và giá trị chưa được gán; không nhập cả ba dưới dạng ô trống.

**Không cần tạo các lớp kiểu ảnh như `cat/dog`.** Tập nhãn cần thiết có thể gồm: loại quan hệ, cách xưng hô theo hướng, trạng thái duyệt (`proposed`, `confirmed`, `rejected`, `uncertain`) và loại lỗi dịch. Chốt danh sách quan hệ vừa đủ cho câu hỏi nghiên cứu; không bắt người gán nhãn phân biệt các loại gần nghĩa nếu không có quy tắc rõ.

### 3.4. Cấu trúc thư mục làm việc đề xuất

Trong phạm vi hiện có, `data/raw/` và `data/outputs/` đã bị `.gitignore` loại khỏi Git; `data/annotations/` và `data/samples/` không tự động bị loại. Dùng cấu trúc logic dưới đây, nhưng chỉ lưu mỗi tệp ở vị trí đã được nhóm/giấy phép cho phép:

```text
novel-trans/
├── DATASET_DEVELOPMENT_GUIDE.md
├── data/
│   ├── raw/                         # bản nguồn được phép lưu, không commit
│   │   └── <work_id>/
│   │       ├── source_original/     # bản lấy từ nguồn, giữ nguyên
│   │       └── source_notes.txt     # nguồn, ngày lấy, phiên bản
│   ├── annotations/                 # manifest, quy ước, nhãn được phép lưu/chia sẻ
│   │   └── <dataset_version>/
│   │       ├── manifest.csv
│   │       ├── annotation_guidelines.md
│   │       ├── characters.csv
│   │       ├── relations.csv
│   │       ├── paragraphs.jsonl
│   │       └── dataset_card.md
│   ├── samples/                     # chỉ mẫu nhỏ có quyền phân phối rõ
│   ├── outputs/                     # dự đoán/đầu ra chạy thử, không commit
│   └── database/                    # SQLite ứng dụng, không phải bản gốc dataset
└── experiments/
    └── runs/                        # log thí nghiệm, hiện bị .gitignore loại trừ
```

Nếu không thể chia sẻ toàn văn, không đưa vào `samples/` để tiện chạy test. Có thể dùng mock text do nhóm tự viết cho test kỹ thuật, hoặc lưu ID và manifest mà không phân phối nội dung được bảo vệ. Nhãn/câu trích trong `annotations/` cũng cần kiểm tra điều kiện quyền trước khi commit.

### 3.5. Đặt tên, ID và phiên bản

- `work_id`: chữ thường ASCII, ví dụ `work_001`; không dùng tên có thể gây nhầm giữa các bản/ấn bản.
- `chapter_id`: duy nhất trong tác phẩm, ví dụ `work_001_ch001`.
- `paragraph_id`: duy nhất trong tác phẩm, nên chứa cả ID chương, ví dụ `work_001_ch001_p0001`.
- `character_id`: ổn định trong tác phẩm, ví dụ `work_001_c001`; không đổi ID khi thêm bí danh.
- `dataset_version`: ví dụ `v0.1-pilot`; tăng phiên bản khi thay schema/quy tắc hoặc sửa nhãn có ảnh hưởng kết quả.

Không dùng số hàng Calc làm ID vì sort/filter sẽ làm thay đổi vị trí.

**Kết quả mong đợi:** workbook trống có sheet và cột thống nhất, chưa có văn bản thật.  
**Kiểm tra:** nhóm khác có thể đọc tiêu đề cột mà hiểu một hàng đại diện cho điều gì.  
**Lỗi thường gặp:** đặt quan hệ vô hướng; trộn dự đoán LLM với nhãn chuẩn; không lưu phiên bản.  
**Checklist:** [ ] câu hỏi đánh giá; [ ] bảng/sheet; [ ] danh sách nhãn; [ ] ID; [ ] đường dẫn lưu hợp lệ.

---

## 4. Thu thập và quản lý nguồn

### 4.1. Chọn nguồn nào?

Ưu tiên tác phẩm đáp ứng đủ:

1. Có nguồn gốc/ấn bản xác định được.
2. Có điều khoản cho phép đúng hoạt động nhóm dự định làm (đọc, lưu cục bộ, xử lý, gửi qua API nếu cần, trình bày, chia sẻ hoặc phát hành).
3. Có đủ cảnh hội thoại và quan hệ nhân vật để kiểm tra bài toán.
4. Có văn bản đọc được, không phải ảnh scan khó kiểm tra, và có thứ tự chương rõ.
5. Có thể giữ nguồn và lịch sử xử lý trong phạm vi nhóm được phép.

Không có một website nào mặc định phù hợp cho mọi quốc gia, tác phẩm và mục đích. “Miễn phí để đọc”, “có thể tải” hoặc “có trên Internet” **không đồng nghĩa** với quyền lưu, xử lý bằng dịch vụ bên ngoài, tái phân phối hay công bố đoạn trích. Đây là hướng dẫn kỹ thuật, không phải tư vấn pháp lý. Nếu quyền không rõ, dừng ở metadata và xin người phụ trách xác nhận trước khi tải/lưu/chia sẻ.

### 4.2. Quy trình lựa chọn và ghi nhận nguồn

**Mục đích:** biết dữ liệu lấy ở đâu và có thể dùng tới đâu.  
**Kiến thức nền:** license/permission có thể phân biệt việc đọc, sao chép, chỉnh sửa, dùng thương mại, xử lý bởi bên thứ ba và phân phối lại.  
**Công cụ:** trình duyệt web, manifest Calc, thư mục được nhóm chấp thuận.  
**Chuẩn bị:** biết mục đích nghiên cứu/demonstration và phạm vi chia sẻ dự kiến.

1. Tìm nguồn từ trang tác giả, nhà xuất bản, kho dữ liệu có giấy phép rõ hoặc chủ sở hữu đã cấp phép.
2. Mở trang điều khoản của **đúng bản văn** và ghi URL, tên chủ sở hữu, tên/phiên bản license, ngày truy cập.
3. Đọc xem license cho phép các thao tác thật sự cần không. Ghi riêng:
   - lưu bản sao cục bộ?
   - xử lý tự động?
   - gửi văn bản tới nhà cung cấp LLM/API?
   - dùng trong báo cáo/slide?
   - commit hoặc chia sẻ toàn văn, nhãn và trích dẫn?
4. Nếu có điều khoản không rõ, đặt `license_status=needs_review`, không tải toàn văn vào repository và hỏi người phụ trách.
5. Sau khi được chấp thuận, thêm một dòng vào `manifest`; dùng ID thay vì tên file dài.
6. Tải qua chức năng tải chính thức của nguồn. Không vượt qua paywall, DRM, đăng nhập, captcha hay giới hạn truy cập; không tự crawl hàng loạt.
7. Lưu bản nhận được nguyên trạng vào vùng `raw` được phép. Ghi ngày, URL, tên file, phiên bản/ấn bản và người tải trong `source_notes`.
8. Tính hash SHA-256 để nhận diện đúng bản file, không nhằm chứng minh quyền:

```powershell
Get-FileHash 'E:\path\approved\source-file.txt' -Algorithm SHA256
```

9. Không chỉnh sửa bản gốc. Tạo bản làm việc riêng ở bước preprocessing.

**Kết quả mong đợi:** manifest hoàn chỉnh và một nguồn đã được duyệt hoặc được đánh dấu dừng chờ duyệt.  
**Kiểm tra:** người khác mở được đường dẫn nguồn; hiểu rõ quyền được/không được làm gì.  
**Lỗi thường gặp:** ghi “public domain” chỉ vì trang không yêu cầu đăng nhập; license của website bị hiểu nhầm là license của tác phẩm.  
**Checklist:** [ ] chủ sở hữu/nguồn; [ ] license; [ ] mục đích được phép; [ ] API/third-party được phép nếu dùng; [ ] chia sẻ được phép; [ ] hash và ngày truy cập.

### 4.3. Chấp nhận, loại bỏ và phát hiện trùng

**Chấp nhận** chương khi đúng tác phẩm/ấn bản, đúng thứ tự, nội dung đầy đủ và nguồn rõ.  
**Tạm cách ly** khi lỗi encoding, thiếu trang/đoạn, có phần quảng cáo xen giữa, bản trùng chưa phân biệt được hoặc quyền chưa rõ.  
**Loại khỏi benchmark** khi không xác định được nguồn, bị hỏng nghiêm trọng, trùng hoàn toàn với mẫu khác mà không có lý do giữ, hoặc không thể xác minh nhãn cần thiết.

Không vội xóa dữ liệu “khác thường” như chương rất ngắn, tiêu đề giống nhau hoặc đoạn thoại lặp; trước hết kiểm tra đó có phải đặc điểm thật của tác phẩm không. Ghi quyết định trong sheet `decisions` hoặc `source_notes`.

Kiểm tra trùng theo ba cấp:

1. **Trùng file byte-for-byte:** SHA-256 bằng nhau.
2. **Trùng chương sau chuẩn hóa nhẹ:** so sánh văn bản sau khi bỏ BOM, chuẩn hóa xuống dòng và khoảng trắng đầu/cuối; giữ riêng bản gốc.
3. **Trùng một phần:** tìm câu/đoạn giống nhau ở nhiều chương/tác phẩm; kiểm tra có phải tiêu đề, câu lặp có chủ ý hay nguồn tái bản.

Không tự động xóa chỉ vì hash nội dung giống nhau; báo cáo vị trí trùng và nhờ người phụ trách quyết định.

### 4.4. Tổ chức dữ liệu sau thu thập

- Tên file rõ, không dùng `final_final2.txt`.
- Lưu ghi chú tải dữ liệu bên cạnh metadata; không thay đổi bản nguồn.
- Không lưu thông tin tài khoản hoặc API key.
- Ghi rõ mỗi file là `original`, `working`, `annotated` hay `system_output`.
- Không đưa nguyên văn vào issue công khai, chat, log hoặc screenshot.

**Kết quả mong đợi:** manifest và nguồn hợp lệ được đặt đúng khu vực lưu trữ.  
**Kiểm tra:** hash có thể tính lại; không thấy file nguồn trong Git staged changes.  
**Lỗi thường gặp:** ghi đè bản gốc bằng bản đã làm sạch; lấy nhiều bản dịch không rõ quyền; đẩy nhầm file raw.  
**Checklist:** [ ] nguồn/giấy phép; [ ] đúng phiên bản; [ ] trùng lặp đã rà; [ ] original chỉ đọc; [ ] vị trí và quyền truy cập.

---

## 5. Gán nhãn (Annotation)

### 5.1. Vì sao cần gán nhãn?

Gán nhãn là việc người đọc ghi lại thông tin cần thiết theo một quy ước nhất quán. Trong Novel-Trans, nhãn giúp trả lời “LLM đề xuất có đúng không?” và “bản dịch sai xưng hô ở đâu?”. Nếu chỉ xem đầu ra LLM mà không có nhãn/bản chấm độc lập, nhóm không thể phân biệt đúng sai một cách có hệ thống.

### 5.2. Công cụ và cách tạo project pilot trong Calc

**Công cụ khuyên dùng cho pilot:** LibreOffice Calc. Doccano là lựa chọn phụ khi có lượng lớn span entity và người gán nhãn; không bắt buộc, không cần Docker hay cài thêm Python package để bắt đầu.

1. Mở Calc → **File → New → Spreadsheet**.
2. Tạo sheet theo danh sách ở Chương 3. Đổi tên tab bằng menu chuột phải trên tab sheet → **Rename Sheet**.
3. Nhập tên cột ở hàng đầu tiên. Mỗi hàng là một bản ghi, không xuống dòng để nhét nhiều nhân vật vào một ô.
4. Bật bộ lọc tại vùng tiêu đề bằng **Data → AutoFilter** (tên hiển thị có thể khác đôi chút giữa phiên bản).
5. Cố định hàng tiêu đề qua **View → Freeze Rows and Columns** nếu mục này có trong phiên bản Calc đang dùng.
6. Đặt dữ liệu định danh ở đầu hàng; bật Wrap Text cho các cột quote/notes dài. Không merge cell trong vùng dữ liệu vì sẽ khó lọc/xuất CSV.
7. Có thể thêm danh sách giá trị cho `status`, `confidence`, `error_type` bằng **Data → Validity...**. Cho phép các giá trị đã thống nhất; không nhập biến thể tự do như `Confirm`, `confirmed ` và `CONFIRMED`.
8. Lưu workbook làm việc dưới dạng `.ods`. Duy trì một bản sao lưu có phiên bản; không ghi đè raw.
9. Khi cần xuất, xuất **từng sheet** thành CSV UTF-8. CSV chỉ biểu diễn một bảng; không xuất cả workbook thành một CSV duy nhất. Giữ workbook `.ods` làm bản làm việc, kiểm tra preview sau mỗi lần export.

**Ảnh giao diện:** chưa chụp giao diện thực tế trong môi trường này. Vị trí nên chèn ảnh sau các bước trên: ảnh Calc có sheet `relations`, hàng tiêu đề, bộ lọc và vài dòng placeholder tổng hợp; tuyệt đối không dùng đoạn trích có bản quyền nếu không được phép.

### 5.3. Quy trình gán nhãn theo từng chương

1. Đọc chương theo thứ tự, gồm phần trước và sau cảnh đang gán nếu được phép. Không chỉ đọc một câu đơn lẻ rồi suy đoán quan hệ.
2. Tạo ID cho chương/đoạn; giữ lại thứ tự xuất hiện.
3. Thêm nhân vật vào `characters` khi có căn cứ nhận diện. Ghi bí danh kèm bằng chứng; nếu chưa biết tên gọi thuộc ai, ghi trạng thái chưa rõ, không tạo nhân vật mới vội.
4. Khi ghi quan hệ, xác định `source_character_id` và `target_character_id`. Quan hệ có hướng; ghi cách **source** tự xưng và gọi **target**.
5. Ghi `evidence_chapter`, `evidence_chapter_id` và `evidence_paragraph_id` để mở lại đúng vị trí. Dùng span hoặc trích đoạn ngắn theo phạm vi quyền và quy định nhóm.
6. Ghi hai mốc khác nhau khi cần:
   - `evidence_chapter`: chương độc giả có bằng chứng.
   - `valid_from_chapter`: chương/điểm mà quy tắc được xem là có hiệu lực trong diễn tiến và tri thức nhân vật.
   
   Không dùng một giá trị thay cho cả hai. Nếu tiểu thuyết chỉ tiết lộ quan hệ ở chương 5 nhưng nhân vật biết từ chương 1, ghi chú rõ diễn giải và bằng chứng; không áp dụng tri thức người đọc biết về sau cho nhân vật trước khi họ biết.
7. Đặt `status` theo workflow: `proposed` là đề xuất chưa duyệt; `confirmed` đã người đọc xác nhận; `rejected` không chấp nhận; `uncertain` cần thêm ngữ cảnh. Chỉ `confirmed` mới được đưa vào tập nhãn chuẩn theo quy tắc dự án.
8. Đặt mức chắc chắn theo định nghĩa nhóm, không theo cảm giác nhất thời. Ví dụ: `high` = văn bản nói rõ; `medium` = có nhiều dấu hiệu nhất quán nhưng chưa nói thẳng; `low` = còn nhiều cách hiểu. Nhãn `low` không nên được dùng làm ground truth cứng.
9. Trước khi chuyển chương, dùng filter để tìm ID trống, trạng thái chưa xử lý và evidence bị thiếu.
10. Khi có bất đồng, không sửa âm thầm. Ghi hai nhãn, người gán, lý do; nhờ người adjudicator chốt và lưu quyết định.

### 5.4. Ví dụ minh họa (dữ liệu giả, không phải trích truyện)

Giả sử một câu thoại **do nhóm tự viết để minh họa**: *“Captain Mira, I will follow your order,” said Ren.*

| Trường | Ví dụ đúng | Vì sao |
|---|---|---|
| `source_character_id` | `ren` | Ren là người nói |
| `target_character_id` | `mira` | Câu hướng tới Mira |
| `source_calls_target` | `Captain` / quy tắc xưng hô đã định nghĩa | Ghi cách Ren gọi Mira, không phải Mira gọi Ren |
| `evidence_paragraph_id` | ID đoạn chứa câu này | Người khác truy lại được |
| `status` | `confirmed` chỉ sau khi người đọc rà soát | Không tự động tin dự đoán LLM |

| Ví dụ sai | Vấn đề |
|---|---|
| Đảo `source= MIRA`, `target= REN` chỉ vì Mira là người có chức vụ | Nhầm người nói với người được gọi |
| Ghi “họ là người yêu” chỉ dựa vào một câu lịch sự | Suy diễn vượt quá bằng chứng |
| Đánh dấu quan hệ có hiệu lực từ chương 1 chỉ vì độc giả biết tiết lộ ở chương 5 | Dùng thông tin tương lai, gây rò rỉ ngữ cảnh |
| Gán `high` cho mọi đề xuất AI | Confidence của mô hình không phải độ đúng của nhãn |
| Chép cả trang truyện vào `evidence_quote` | Không cần thiết, khó rà soát và có thể vi phạm quyền |

Ví dụ quan hệ phải được hiểu theo hướng. Nếu A gọi B là “chị” và tự xưng “em”, không suy ra B gọi A giống hệt như vậy. Ghi chiều ngược lại thành một bản ghi riêng nếu có bằng chứng/quy tắc cần dùng.

### 5.5. Gán nhãn lỗi xưng hô/bản dịch

Tạo danh sách lỗi ngắn, thống nhất trước khi đánh giá, ví dụ:

- `wrong_speaker_reference`: sai người nói/người được gọi.
- `wrong_relation_term`: dùng sai từ quan hệ (anh/chị/em/thầy/cô...).
- `inconsistent_with_confirmed_kb`: mâu thuẫn với KB đã xác nhận và đang có hiệu lực.
- `temporal_leakage`: dùng cách gọi/tri thức trước khi có hiệu lực.
- `unjustified_name_or_pronoun`: tự thêm tên/xưng hô mà nguồn không hỗ trợ.
- `other`: ghi rõ lý do.

Đây chỉ là bộ nhãn khởi đầu; nhóm có thể điều chỉnh sau pilot nhưng phải ghi phiên bản. Chấm theo ngữ cảnh và mốc truyện, không phạt một thay đổi xưng hô nếu chính diễn biến truyện giải thích thay đổi đó. Nên có hai người chấm ít nhất một phần pilot; tính phần trăm đồng thuận đơn giản, xem từng bất đồng và thống nhất quy tắc. Với bộ nhãn lớn hơn, có thể báo thêm Cohen’s kappa cho nhãn phân loại hai người, nhưng không nên dùng một hệ số như bằng chứng duy nhất về chất lượng.

### 5.6. Kiểm soát chất lượng annotation

- **Trước khi gán:** cùng gán 10–20 trường hợp giả lập/pilot, thảo luận cách hiểu.
- **Trong khi gán:** kiểm tra định kỳ các giá trị bất thường và trường thiếu.
- **Sau khi gán:** người thứ hai rà soát toàn bộ pilot, hoặc mẫu phân tầng đại diện nếu dữ liệu đã lớn.
- **Adjudication:** người thứ ba/nhóm chốt trường hợp khó; ghi rõ lý do thay đổi.
- **Theo dõi lỗi:** tính đồng thuận theo trường, không gộp entity, relation và pronoun thành một tỷ lệ.

**Kết quả mong đợi:** sheet nhãn có bằng chứng truy ngược, nhãn chưa chắc được giữ đúng trạng thái.  
**Kiểm tra:** filter `status`, `confidence`, cột evidence trống và ID nhân vật không tồn tại.  
**Lỗi thường gặp:** hai người dùng ID khác cho cùng nhân vật; đảo quan hệ; trích câu nhưng không ghi vị trí; sửa bất đồng mà không lưu lịch sử.  
**Checklist:** [ ] quy tắc nhãn; [ ] pilot; [ ] ID ổn định; [ ] evidence; [ ] thời điểm hiệu lực; [ ] rà chéo; [ ] trạng thái model proposal tách khỏi gold.

---

## 6. Tiền xử lý (Preprocessing)

### 6.1. Nguyên tắc

Giữ ba mức riêng:

1. **Raw:** nguyên văn đúng như lấy được, không ghi đè.
2. **Working/normalized:** chỉ chuẩn hóa kỹ thuật theo quy tắc được ghi lại.
3. **Model input:** phần thực sự gửi vào hệ thống/LLM, ghi phiên bản prompt và tiền xử lý.

Tiền xử lý không được tự viết lại văn phong, đổi dấu câu, “sửa” ngữ pháp tác giả hay xóa câu khó. Mọi thay đổi có thể tác động ngữ nghĩa cần được rà soát.

### 6.2. Kiểm tra file và mã hóa thủ công

1. Mở bản làm việc trong VS Code; kiểm tra mở đúng encoding, tiếng Việt không thành ký tự lỗi và dấu ngoặc thoại còn nguyên.
2. Xem đầu/cuối chương để phát hiện trang web, footer, quảng cáo hoặc phần bị cắt. Không xóa nội dung cho tới khi xác nhận đó là boilerplate.
3. Kiểm tra tiêu đề và thứ tự chương với nguồn.
4. Tìm các ký tự thay thế lỗi như `�`; nếu có, so với nguồn gốc và sửa từ bản nguồn được phép, không đoán ký tự.
5. Ghi mọi thao tác làm sạch vào `processing_log.csv`: `file_id`, `rule_id`, mô tả, số đoạn tác động, người xử lý, ngày.

**Kiến thức nền:** UTF-8 là encoding phổ biến; BOM/line ending có thể khác mà không làm nội dung văn bản thay đổi.  
**Kết quả:** bản làm việc đọc được và còn truy vết về raw.  
**Lỗi thường gặp:** mở CSV tiếng Việt bằng encoding mặc định sai; lưu đè file raw; thay dấu nháy cong bằng nháy thẳng một cách hàng loạt mà không kiểm tra.

### 6.3. Tách đoạn và chuẩn hóa văn bản

**Đề xuất cho tiểu thuyết:** dùng đoạn văn/cảnh làm đơn vị chính, không cắt mỗi câu thành một mẫu độc lập ngay từ đầu. Hội thoại thường cần câu dẫn và lượt thoại lân cận để xác định người nói.

Quy tắc xử lý:

- Chuẩn hóa xuống dòng (`CRLF`/`LF`) và khoảng trắng đầu/cuối đoạn; ghi quy tắc.
- Giữ nguyên dấu câu, chữ hoa/thường, dấu gạch thoại, ellipsis, ngoặc kép và dấu nhấn.
- Không gộp hai đoạn chỉ để rút ngắn file; giữ ID đoạn ổn định.
- Tiêu đề chương lưu riêng khỏi thân truyện.
- Bỏ header/footer/quảng cáo chỉ khi đã kiểm tra và lưu log; không xóa câu chỉ vì trông lạ.
- Tạo `paragraph_id` theo thứ tự, chẳng hạn `work_001_ch003_p0012`.
- Nếu cần chia thành segment vì giới hạn đầu vào mô hình, tạo `segment_id` mới và lưu liên kết về các paragraph gốc; không phá dữ liệu gốc.
- Nếu tách source/translation thành câu, ghi rõ phương pháp alignment và đánh dấu trường hợp một câu ↔ nhiều câu; không ép căn chỉnh 1:1 khi dịch giả đổi cấu trúc.

### 6.4. Xử lý thiếu, sai và bất thường

| Trường hợp | Cách làm |
|---|---|
| Không rõ người nói | Để `speaker_character_id=null` hoặc `unknown` theo quy ước; không suy đoán |
| Không có bản dịch tham chiếu | Để trạng thái `not_available`; không dùng bản dịch AI của chính lần chạy đang đánh giá làm reference |
| Chưa biết mốc hiệu lực | Để trống/null theo schema và ghi `adjudication_note`; không điền chương đầu tiên theo mặc định |
| Đoạn trống do lỗi trích xuất | So với nguồn; khôi phục nếu được phép hoặc cách ly chương |
| Nhiều câu thoại trong một đoạn | Giữ đoạn và tách lượt thoại có ID con nếu công cụ cần; lưu quan hệ tới đoạn cha |
| Tên nhân vật có nhiều cách viết | Ghi alias và evidence; không chuẩn hóa văn bản nguồn bằng cách thay tên |
| Dữ liệu trùng | Đánh dấu để review; không xóa trước khi xác định nguyên nhân |

Giá trị thiếu có nghĩa khác nhau. Không dùng `"N/A"` lúc thì “không áp dụng”, lúc thì “chưa biết”. Chọn quy ước (`null`, `unknown`, `not_applicable`) theo từng cột và ghi trong annotation guideline.

### 6.5. Chuẩn bị bản dịch đối chiếu

- Chỉ dùng bản dịch có quyền phù hợp.
- Giữ source và target liên kết bằng `paragraph_id`; không phụ thuộc dòng tương ứng trong editor.
- Nếu bản dịch do nhóm tự tạo, lưu người dịch, ngày, trạng thái rà soát và hướng dẫn nhất quán.
- Người chấm lỗi xưng hô nên nhận context đủ để hiểu cảnh; ghi rõ họ được xem chương nào/KB nào để tránh dùng thông tin tương lai.
- Nếu dùng nhiều bản dịch tham chiếu, lưu mỗi bản dịch với translator/source ID riêng; không tự chọn một bản là tuyệt đối đúng.

### 6.6. Chuyển bảng tính sang CSV/JSONL

Với pilot, workbook `.ods` có thể là bản làm việc. Khi xuất:

1. Lưu bản `.ods` trước.
2. Chọn một sheet.
3. **File → Save As...**, chọn **Text CSV (.csv)**.
4. Nếu hộp thoại hỏi, chọn UTF-8, dấu phẩy làm separator; xác nhận tùy chọn text delimiter để dấu phẩy/ngoặc kép trong nội dung được escape đúng.
5. Mở CSV vừa xuất trong VS Code (không double-click và ghi đè) để kiểm tra header, dấu tiếng Việt, quote và số cột.
6. Lặp lại riêng từng sheet; đặt tên file tương ứng.

JSONL (mỗi dòng là một JSON object hoàn chỉnh) phù hợp khi dữ liệu lồng nhau như danh sách alias/evidence. CSV dễ kiểm tra bằng Calc hơn. Chọn một định dạng trao đổi làm chuẩn cho mỗi bảng; không sửa cùng lúc hai bản CSV và ODS rồi không biết bản nào mới nhất.

**Kết quả mong đợi:** các bảng đã làm sạch, liên kết bằng ID, mỗi thay đổi có log.  
**Kiểm tra:** số chương/đoạn trước-sau nhất quán; không mất dấu tiếng Việt; raw không thay đổi.  
**Lỗi thường gặp:** xóa lặp câu hợp lệ; split dialogue tách mất ngữ cảnh; dữ liệu trống được lấp bằng phỏng đoán.  
**Checklist:** [ ] raw nguyên vẹn; [ ] quy tắc preprocess; [ ] ID; [ ] thiếu/null có nghĩa; [ ] alignment; [ ] log xử lý.

---

## 7. Chia tập và chống rò rỉ dữ liệu

### 7.1. Train, validation, test nghĩa là gì?

- **Train:** mẫu dùng để cập nhật tham số một mô hình.
- **Validation/dev:** mẫu dùng để chọn cấu hình, prompt, threshold hoặc quyết định phát triển.
- **Test:** mẫu giữ kín tới khi đánh giá cuối, dùng để ước lượng chất lượng trong điều kiện đã định.

Trong Novel-Trans hiện tại, nhóm đánh giá LLM có sẵn và KB/prompt, chưa có pipeline huấn luyện tham số mô hình. Vì vậy, không cần tạo ba tập train/validation/test theo thói quen. Hãy đặt tên theo vai trò thật:

- `development`: dùng xây quy tắc, sửa prompt và thử giao diện.
- `heldout_test`: không dùng để chỉnh prompt/threshold/nhãn.
- `pilot`: dùng hoàn thiện quy trình, không dùng làm test cuối sau khi đã xem và sửa nhiều lần.

### 7.2. Cách chia phù hợp với mục tiêu

**Nếu chỉ có một tác phẩm:**

1. Giữ các chương liền nhau thành các khối, không xáo trộn câu.
2. Dùng phần đầu để phát triển quy tắc; dành một dải chương liên tiếp làm `heldout_test` sau khi pilot đã xong.
3. Ghi trước mốc tách trong manifest (ví dụ chương 1–N development, N+1–M test); không chọn lại sau khi thấy kết quả.
4. Báo kết quả là đánh giá trên tác phẩm này, không tuyên bố tổng quát sang tác phẩm khác.
5. Khi test chương sau, tạo snapshot KB chỉ chứa thông tin mà hệ thống được phép dùng trong kịch bản đó. Nếu câu hỏi là “dịch hồi tố với tri thức cả cuốn”, ghi rõ đây là kịch bản khác và không so trực tiếp với kịch bản chỉ biết dữ liệu tới chương đó.

Không có tỷ lệ 80/10/10 bắt buộc cho tiểu thuyết nhỏ. Nếu tập test có quá ít quan hệ hoặc lỗi xưng hô, phần trăm không làm kết quả đáng tin hơn; hãy báo số mẫu, số tác phẩm, số quan hệ và giới hạn.

**Nếu có nhiều tác phẩm:**

- Tách theo **tác phẩm**, không chia ngẫu nhiên các đoạn cùng truyện vào train và test.
- Để kiểm tra tổng quát hóa, giữ trọn một hoặc nhiều tác phẩm không được dùng phát triển/điều chỉnh.
- Nếu dùng nhiều lượt split để ổn định hơn, ghi rõ tác phẩm nào nằm mỗi tập và tránh test sets chồng lặp không được báo cáo.

Đây là nguyên tắc chia nhóm (grouped split). Scikit-learn mô tả `GroupShuffleSplit` theo nhóm chứ không theo từng mẫu; tuy nhiên, dự án không cần cài scikit-learn nếu nhóm chia thủ công theo tác phẩm/chương và lưu manifest split.

### 7.3. Data leakage là gì trong dự án này?

Rò rỉ dữ liệu (data leakage) xảy ra khi thông tin từ tập đánh giá vô tình ảnh hưởng cách xây hệ thống trước khi báo cáo kết quả. Ví dụ:

- Dùng đoạn test để sửa prompt, sau đó vẫn gọi đó là test chưa từng thấy.
- Đưa toàn bộ nhãn chuẩn/quan hệ từ chương test vào KB trước khi đánh giá extraction theo từng chương.
- Chia câu ngẫu nhiên để câu liền kề trong cùng cảnh xuất hiện ở cả development lẫn test.
- Có cùng đoạn/văn bản gần trùng hoặc cùng bản dịch trong cả hai tập.
- Người gán nhãn dùng spoiler chương sau để chấm xưng hô ở chương trước mà không theo kịch bản đã định.
- Dùng đầu ra dịch của lần chạy để tạo bản dịch tham chiếu cho chính lần chạy đó.

**Cách phòng tránh:**

1. Khóa split và phiên bản test trước khi chỉnh prompt.
2. Lưu split theo `work_id`, `chapter_id` hoặc `scene_group`, không chỉ lưu danh sách số hàng.
3. Giữ test labels và reference translation trong khu vực có quyền truy cập hạn chế nếu cần.
4. Chạy riêng kịch bản “KB tri thức tới thời điểm chương” và “KB hoàn chỉnh của tác phẩm”; báo tên điều kiện rõ ràng.
5. Sau khi xem test và sửa hệ thống, coi tập đó là development; cần test mới hoặc tuyên bố test đã được dùng để phát triển.

### 7.4. Kiểm tra phân bố

Trước/sau khi chia, ghi số lượng:

- tác phẩm, chương, đoạn và từ;
- nhân vật, alias, cặp quan hệ có hướng;
- quan hệ confirmed/uncertain;
- loại quan hệ và cách xưng hô;
- số mẫu có/không có người nói;
- số lỗi dịch theo loại, nếu đã chấm.

Những con số này không cần bằng nhau giữa các tập nếu tách theo tác phẩm. Hãy nêu chênh lệch để người đọc hiểu test có thể khó/dễ hơn.

**Kết quả mong đợi:** file split manifest đã khóa và test không bị dùng để tune.  
**Kiểm tra:** không có cùng `paragraph_id`, scene hoặc tác phẩm ở nhiều tập khi mục tiêu yêu cầu giữ nhóm riêng.  
**Lỗi thường gặp:** chia ngẫu nhiên theo hàng; gọi validation là test sau nhiều lần chỉnh prompt; dùng full-book KB nhưng tuyên bố tri thức causal theo chương.  
**Checklist:** [ ] mục tiêu split; [ ] nhóm tách; [ ] test khóa; [ ] không trùng; [ ] snapshot KB; [ ] báo số mẫu thực.

---

## 8. Kiểm định dataset

### 8.1. Kiểm tra thủ công bằng Calc

1. **Số mẫu:** so sánh số chương/đoạn trong manifest với nguồn đã được phép; ghi số bị cách ly.
2. **Định dạng:** lọc ô rỗng ở ID, chapter, text, status và evidence.
3. **ID trùng:** sort theo ID; dùng Data → More Filters/Standard Filter hoặc cột phụ để nhận diện lặp.
4. **Tham chiếu hỏng:** lọc relation có `source_character_id`/`target_character_id` không có trong sheet `characters`.
5. **Nhãn ngoài danh sách:** lọc `relation_type`, `status`, `confidence`, `error_type` để tìm typo/biến thể.
6. **Evidence:** mở lại vị trí đoạn và xác nhận nhãn được hỗ trợ; không chỉ kiểm tra câu quote tồn tại.
7. **Phân bố nhãn:** dùng Data → Pivot Table nếu thuận tiện, hoặc đếm bằng AutoFilter. Không cân bằng nhãn bằng cách sửa/copy nội dung.
8. **Duplicate:** so sánh hash file và nội dung chuẩn hóa; rà thủ công các cặp nghi trùng.
9. **Split:** lọc `split_group` và xác nhận không vi phạm quy tắc nhóm.
10. **Quyền:** kiểm tra manifest, file ảnh chụp, trích dẫn, annotation và file staged cùng một lượt.

### 8.2. Script kiểm tra JSONL tùy chọn (Python Standard Library)

Script này chỉ **đọc và báo lỗi**, không sửa, di chuyển hay xóa file. Dùng nếu nhóm xuất ba bảng dưới dạng JSONL, mỗi dòng một object:

- `paragraphs.jsonl`: `work_id`, `chapter_id`, `paragraph_id`, `chapter_number`, `text`.
- `characters.jsonl`: `work_id`, `character_id`, `canonical_name`.
- `relations.jsonl`: `work_id`, `source_character_id`, `target_character_id`, `relation_type`, `evidence_chapter`, `evidence_chapter_id`, `evidence_paragraph_id`, `evidence_quote`, `status`.

**Cách dùng:**

1. Tạo file `scripts\validate_dataset.py` trong repository bằng VS Code.
2. Dán toàn bộ code sau và lưu UTF-8.
3. Chuẩn bị các file JSONL theo schema trên. Dùng placeholder tổng hợp trong khi thử script; không dán văn bản có quyền chưa rõ vào tài liệu.
4. Mở PowerShell ở thư mục gốc `novel-trans`.
5. Chạy lệnh. Ví dụ dưới đây dùng ID minh họa `work_001`; thay bằng ID bạn đã đặt:

```powershell
py -3.12 scripts\validate_dataset.py `
  --paragraphs data\annotations\work_001\paragraphs.jsonl `
  --characters data\annotations\work_001\characters.jsonl `
  --relations data\annotations\work_001\relations.jsonl
```

Code:

```python
import argparse
import json
import sys
from pathlib import Path


def load_jsonl(path: Path, required: set[str]) -> list[dict]:
    records = []
    with path.open("r", encoding="utf-8-sig") as file:
        for line_number, raw_line in enumerate(file, start=1):
            if not raw_line.strip():
                continue
            try:
                record = json.loads(raw_line)
            except json.JSONDecodeError as error:
                raise ValueError(f"{path}:{line_number}: invalid JSON: {error}") from error
            if not isinstance(record, dict):
                raise ValueError(f"{path}:{line_number}: each JSONL row must be an object")
            missing = required - record.keys()
            if missing:
                names = ", ".join(sorted(missing))
                raise ValueError(f"{path}:{line_number}: missing fields: {names}")
            records.append(record)
    return records


def unique_index(records: list[dict], key_fields: tuple[str, ...], label: str) -> dict:
    index = {}
    for row_number, record in enumerate(records, start=1):
        key = tuple(record[field] for field in key_fields)
        if key in index:
            raise ValueError(
                f"duplicate {label} ID {key} at rows {index[key]} and {row_number}"
            )
        index[key] = row_number
    return index


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Read-only structural checks for Novel-Trans JSONL annotations."
    )
    parser.add_argument("--paragraphs", type=Path, required=True)
    parser.add_argument("--characters", type=Path, required=True)
    parser.add_argument("--relations", type=Path, required=True)
    args = parser.parse_args()

    try:
        paragraphs = load_jsonl(
            args.paragraphs,
            {"work_id", "chapter_id", "paragraph_id", "chapter_number", "text"},
        )
        characters = load_jsonl(
            args.characters, {"work_id", "character_id", "canonical_name"}
        )
        relations = load_jsonl(
            args.relations,
            {
                "work_id",
                "source_character_id",
                "target_character_id",
                "relation_type",
                "evidence_chapter",
                "evidence_chapter_id",
                "evidence_paragraph_id",
                "evidence_quote",
                "status",
            },
        )

        paragraph_index = unique_index(
            paragraphs, ("work_id", "chapter_id", "paragraph_id"), "paragraph"
        )
        character_index = unique_index(
            characters, ("work_id", "character_id"), "character"
        )

        errors = []
        for row_number, record in enumerate(paragraphs, start=1):
            if not isinstance(record["text"], str) or not record["text"].strip():
                errors.append(f"paragraph row {row_number}: text is empty")
            if not isinstance(record["chapter_number"], int):
                errors.append(f"paragraph row {row_number}: chapter_number must be an integer")

        allowed_statuses = {"proposed", "confirmed", "rejected", "uncertain"}
        for row_number, record in enumerate(relations, start=1):
            work_id = record["work_id"]
            for field in ("source_character_id", "target_character_id"):
                key = (work_id, record[field])
                if key not in character_index:
                    errors.append(
                        f"relation row {row_number}: {field} {key} is not in characters"
                    )

            paragraph_key = (
                work_id,
                record["evidence_chapter_id"],
                record["evidence_paragraph_id"],
            )
            if paragraph_key not in paragraph_index:
                errors.append(
                    f"relation row {row_number}: evidence paragraph "
                    f"{paragraph_key} is not in paragraphs"
                )

            if record["status"] not in allowed_statuses:
                errors.append(
                    f"relation row {row_number}: unsupported status {record['status']!r}"
                )
            if record["source_character_id"] == record["target_character_id"]:
                errors.append(f"relation row {row_number}: source and target are identical")

        if errors:
            print("VALIDATION FAILED")
            for error in errors:
                print(f"- {error}")
            return 1

        print("VALIDATION PASSED")
        print(
            f"paragraphs={len(paragraphs)}, characters={len(characters)}, "
            f"relations={len(relations)}"
        )
        print(
            "Note: structural checks do not prove that labels, evidence, licenses, "
            "translations, or chronology are correct."
        )
        return 0
    except (OSError, ValueError) as error:
        print(f"VALIDATION FAILED: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
```

**Chú ý schema evidence:** `evidence_chapter_id` là trường bắt buộc cho script để xác định đúng chương; `evidence_chapter` là số chương dùng trong timeline. Dùng paragraph ID toàn cục như `work_001_ch003_p0012`, đồng thời lưu `chapter_id` để giữ cấu trúc dữ liệu rõ ràng.

Kết quả mong đợi:

```text
VALIDATION PASSED
paragraphs=120, characters=8, relations=14
Note: structural checks do not prove that labels, evidence, licenses, translations, or chronology are correct.
```

Các con số trên chỉ là **ví dụ đầu ra giả**, không phải số liệu trong dự án. `VALIDATION FAILED` cần được đọc từng dòng và sửa trong bản làm việc; script không tự sửa dữ liệu. Lỗi đường dẫn/JSON trả exit code 2; lỗi tham chiếu/nhãn trả exit code 1.

> **Lưu ý kỹ thuật:** trong workbook cần giữ `chapter_id` cho paragraphs và `evidence_chapter_id` cho relations để script đối chiếu evidence chính xác. Không dùng nội dung quote làm ID.

### 8.3. Tỷ lệ nhãn và chỉ số

Không có “mất cân bằng” cần sửa bằng cách nhân bản đoạn truyện. Hãy báo phân bố thật; với nhãn hiếm:

- xem lại định nghĩa nhãn có quá chi tiết hoặc mơ hồ không;
- ghi số dương tính và âm tính theo tác phẩm/tập;
- báo Precision/Recall/F1 theo nhãn khi đủ ví dụ;
- nếu số mẫu quá ít, nêu số tuyệt đối và không diễn giải điểm phần trăm như kết luận tổng quát.

**Trích xuất quan hệ:** `Precision = TP/(TP+FP)`, `Recall = TP/(TP+FN)`, `F1` là trung bình điều hòa precision và recall. Phải định nghĩa tiêu chí khớp (đúng cặp nhân vật? đúng hướng? đúng loại quan hệ? đúng cách xưng hô?) trước khi tính.

**Lỗi xưng hô:** dùng một định nghĩa đếm đã thống nhất, ví dụ số lỗi được người chấm xác nhận trên 1.000 đơn vị tách bằng khoảng trắng trong bản dịch tiếng Việt. Vì cách đếm từ tiếng Việt phụ thuộc tokenizer, ghi rõ “đơn vị cách trắng” hay cách khác và dùng y hệt cho các điều kiện.

**BLEU/chrF/COMET:** có thể báo thêm như chỉ số phụ nếu có reference và điều kiện thích hợp. Không dùng BLEU đơn độc để kết luận xưng hô tốt hơn; nghiên cứu về metric MT chỉ ra điểm tự động có thể không đồng thuận với đánh giá người và nhạy với dữ liệu đánh giá. SacreBLEU cung cấp chữ ký cấu hình để tái lập kết quả. COMET có model/điều kiện sử dụng riêng; kiểm tra license và tài nguyên trước khi dùng.

### 8.4. Checklist kiểm định

- [ ] Mọi file mở được bằng encoding đúng.
- [ ] Số chương/đoạn khớp với manifest.
- [ ] ID duy nhất và reference ID tồn tại.
- [ ] Không có text rỗng ngoài trường hợp đã giải thích.
- [ ] Giá trị status/type nằm trong danh sách cho phép.
- [ ] Quan hệ có hướng, evidence đúng và mốc thời gian hợp lý.
- [ ] Duplicate được báo cáo/rà soát, không bị xóa tự động.
- [ ] Phân bố nhãn được thống kê theo từng split.
- [ ] Bản dịch-reference pair có alignment và trạng thái review.
- [ ] Quyền sử dụng được kiểm tra riêng, không suy ra từ script pass.

---

## 9. Tài liệu hóa dataset

Mỗi phiên bản dataset nên đi cùng một `dataset_card.md` hoặc phần “Dataset Description” trong README. Khung sau dựa trên thực hành tài liệu hóa dataset (Datasheets for Datasets), điều chỉnh cho Novel-Trans:

```markdown
# Dataset Card: <dataset_version>

## Tóm tắt
- Dataset ID/version:
- Ngày phát hành:
- Người/nhóm phụ trách:
- Mục đích sử dụng dự kiến:
- Không dùng cho:

## Nguồn và quyền
- Tác phẩm / source ID:
- URL/ấn bản và ngày truy cập:
- License hoặc permission:
- Được phép lưu / xử lý / gửi qua API / chia sẻ những gì:
- Tệp nào không được phân phối:

## Thành phần và thống kê
- Số tác phẩm/chương/đoạn:
- Số nhân vật/quan hệ:
- Ngôn ngữ, thể loại và phạm vi:
- Split và nguyên tắc chia:

## Thu thập và tiền xử lý
- Cách lấy dữ liệu:
- Quy tắc chuẩn hóa:
- Các thao tác loại bỏ/cách ly:
- Script/phiên bản xử lý:

## Nhãn
- Schema và định nghĩa:
- Ai gán nhãn:
- Quy trình rà chéo/adjudication:
- Cách xử lý uncertainty/missing values:

## Giới hạn và rủi ro
- Tác phẩm/tác giả/thể loại còn thiếu:
- Giới hạn quyền và trích dẫn:
- Giới hạn bản dịch tham chiếu:
- Rủi ro spoiler/data leakage:
- Không nên khái quát hóa điều gì:

## Tái lập
- Dataset version/hash:
- Model/version, prompt version, parameters:
- Ngày chạy và evaluator:
- Cách liên hệ người phụ trách:
```

### Các file tài liệu cần có

1. **`README.md`**: mục tiêu, bắt đầu nhanh, cấu trúc, quyền, lệnh validator và liên kết tài liệu.
2. **Dataset Description/Card**: phạm vi, thành phần, nguồn, đối tượng sử dụng, giới hạn.
3. **Class/Label Description**: ý nghĩa từng relation type, status, confidence và error type; có ví dụ đúng/sai tổng hợp.
4. **Data Collection Methodology**: nơi lấy, thời gian, chọn/loại, quyền, duplicate handling.
5. **Annotation Guidelines**: hướng dẫn gán nhãn phiên bản hóa, cách xử lý mơ hồ, timeline và adjudication.
6. **Dataset Statistics**: đếm mẫu theo phiên bản/split; không đưa nội dung truyện bị hạn chế.
7. **Folder Structure**: sơ đồ cây và định dạng.
8. **Dataset Limitations**: chỉ một tác phẩm, genre bias, translator bias, thiếu nhãn, metric không đầy đủ, rights restrictions.
9. **Experiment log**: model, version, prompt, parameters, dataset version, split, ngày, reviewer.

Không cần tạo những file này trước khi có dữ liệu; có thể tạo skeleton sau khi manifest và quy ước đã thống nhất. Không ghi thông tin chưa xác minh như sự thật. Không đưa key hoặc toàn văn được bảo vệ vào tài liệu công khai.

---

## 10. Bàn giao dataset

### 10.1. Gói bàn giao tối thiểu

```text
dataset_documentation/
├── README.md
├── dataset_card.md
├── annotation_guidelines.md
├── label_schema.csv
├── manifest.csv
├── split_manifest.csv
├── statistics.md
├── processing_log.csv
├── experiment_log.csv
├── paragraphs.jsonl              # chỉ nếu được phép phân phối
├── characters.jsonl
└── relations.jsonl
```

Không bắt buộc giữ đúng tên/thư mục này nếu nhóm có quy ước khác. Bắt buộc là metadata đủ để hiểu dataset; **không** bắt buộc phát hành toàn văn nếu quyền không cho phép. Ghi rõ file nào chỉ nằm trong vùng nội bộ.

### 10.2. Tiêu chí nghiệm thu

Dataset **sẵn sàng cho đánh giá/benchmark** khi:

- [ ] Câu hỏi và protocol đánh giá đã viết.
- [ ] Nguồn, license/permission và mục đích xử lý được ghi rõ.
- [ ] Pilot đã hoàn tất, quy tắc đã cập nhật sau các bất đồng.
- [ ] Annotation được rà soát; các trường uncertain không bị biến thành gold tùy tiện.
- [ ] Test split/snapshot KB được khóa.
- [ ] Dữ liệu có thể được kiểm tra bằng schema, ID và log.
- [ ] Có dataset card, statistics, limitations và experiment log.
- [ ] Không có file nguồn/quote/API key vượt phạm vi quyền trong phần sẽ commit hoặc chia sẻ.

Dataset **chưa sẵn sàng để huấn luyện một mô hình mới** chỉ vì checklist trên đạt. Huấn luyện/fine-tune cần một kế hoạch riêng về mục tiêu học, số lượng/chất lượng dữ liệu, nguồn train hợp pháp, baseline, compute, model license, đánh giá và quyền dùng đầu ra. Đề xuất dự án hiện tại không đặt đó làm giả định mặc định.

### 10.3. Quy trình trước khi commit hoặc gửi cho người khác

1. Xem `git status --short`; rà từng file staged, không chỉ tên thư mục.
2. Xác nhận từng văn bản, đoạn quote, bản dịch, ảnh screenshot và nhãn có quyền lưu/chia sẻ.
3. Kiểm tra không có `.env`, token, thông tin cá nhân hoặc URL có chứa credential.
4. Chạy validator trên bản JSONL đã được phép lưu.
5. Mở file CSV/JSONL bằng VS Code để kiểm tra dấu tiếng Việt/quote; mở workbook và kiểm tra filter.
6. Ghi phiên bản dataset, ngày, người duyệt và hash cho gói bàn giao nếu cần nhận diện thay đổi.
7. Nếu quyền chỉ cho phép nội bộ, chuyển qua kênh lưu trữ nội bộ đã được chấp thuận, không commit public.

### 10.4. Việc người thực hiện cần làm thủ công

Tài liệu này không tự chọn hoặc tải tác phẩm. Người thực hiện/nhóm cần:

1. Chọn tác phẩm và xin xác nhận quyền sử dụng.
2. Tải và bảo quản nguồn theo điều khoản.
3. Đọc truyện, phân định nhân vật, evidence và mốc hiệu lực.
4. Gán nhãn và adjudicate trường hợp bất đồng.
5. Tạo/duyệt bản dịch tham chiếu nếu cần và được phép.
6. Khóa split, chạy thí nghiệm, đánh giá đầu ra và ghi log.
7. Quyết định dataset có thể lưu/chia sẻ ở đâu.

### 10.5. Những điều dự án chưa xác định trong tài liệu hiện có

- Tác phẩm nào sẽ được dùng và quyền cho phép chính xác những hoạt động nào.
- Có thể gửi văn bản tới nhà cung cấp LLM/API nào hay chỉ chạy local.
- Có bản dịch tiếng Việt được phép sử dụng không; ai sẽ dịch/rà soát nếu không có.
- Số người gán nhãn và thời gian dành cho pilot.
- Danh sách cuối cùng của loại quan hệ, nhãn lỗi và chính sách khi thông tin mâu thuẫn.
- Protocol chính thức: đánh giá theo thời điểm biết trong truyện hay dịch hồi tố với KB toàn tác phẩm (hoặc cả hai).
- Có mục tiêu huấn luyện/fine-tune hay không; hiện hướng dẫn giả định **không**.

Các câu hỏi này không ngăn việc tạo pilot rỗng hoặc thống nhất schema, nhưng phải giải quyết trước khi chọn/thu thập toàn văn hoặc báo cáo kết quả cuối.

---

## 11. Nguồn tham khảo

Các trang dưới đây được dùng để kiểm tra công cụ và nguyên tắc; công cụ tùy chọn không phải dependency bắt buộc của Novel-Trans.

### Tài liệu trong dự án

- [Bối cảnh dự án](docs/design/PROJECT_CONTEXT.md)
- [Đề xuất Novel-Trans](docs/report/Proposed_NovelTrans_7112026.docx)
- [Tài liệu hiện có trong `data/`](data/README.md)

### Công cụ

- [VS Code trên Windows — tài liệu chính thức](https://code.visualstudio.com/docs/setup/windows)
- [Python releases for Windows — trang chính thức](https://www.python.org/downloads/windows/)
- [LibreOffice downloads — trang chính thức](https://www.libreoffice.org/download/download-libreoffice/)
- [SQLite command-line shell](https://www.sqlite.org/cli.html)
- [Doccano — dự án gán nhãn văn bản, tùy chọn](https://github.com/doccano/doccano)

### Phương pháp và đánh giá

- Gebru et al., [Datasheets for Datasets](https://arxiv.org/abs/1803.09010), hướng dẫn tài liệu hóa mục đích, thành phần và cách thu thập dataset.
- [Scikit-learn `GroupShuffleSplit`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GroupShuffleSplit.html), tham khảo nguyên tắc chia theo group; không yêu cầu cài scikit-learn.
- Mathur, Baldwin & Cohn (2020), [Tangled up in BLEU](https://aclanthology.org/2020.acl-main.448/), lưu ý về việc diễn giải chỉ số MT tự động.
- [SacreBLEU](https://github.com/mjpost/sacrebleu), triển khai metric có version signature; chỉ số tự động là phần bổ sung, không thay đánh giá xưng hô của người đọc.
- [COMET](https://github.com/Unbabel/COMET), framework đánh giá dịch bằng model; kiểm tra model/license/tài nguyên trước khi cài hoặc dùng.

---

**Bắt đầu ngay:** không tải truyện vội. Trước hết xác nhận một nguồn có quyền sử dụng rõ, tạo manifest và workbook trống, rồi dùng ba chương liên tiếp làm pilot sau khi được duyệt.
