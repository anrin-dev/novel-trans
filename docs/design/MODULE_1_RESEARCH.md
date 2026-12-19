# Nghiên cứu khả thi Module 1

**Phạm vi:** Module 1 - trích xuất tri thức nhân vật và quản lý đề xuất CRG  
**Ngày rà soát nguồn:** 2026-11-27  
**Ràng buộc:** không dùng API trả phí hoặc gọi Gemini, GPT, Claude; ưu tiên model tải về và chạy cục bộ.

## 1. Kết luận điều hành

Module 1 khả thi ở quy mô đồ án nếu được định nghĩa là **công cụ tạo đề xuất có bằng chứng để người dùng xác nhận**, không phải bộ suy luận tự động biết chính xác mọi quan hệ xuyên suốt tiểu thuyết.

Không tìm thấy một model nhỏ, miễn phí, có sẵn nào giải quyết trọn gói cả bốn việc đặc thù của dự án: nhận diện tên nhân vật, đồng nhất bí danh/xưng gọi xuyên nhiều chương, gán người nói cho thoại, và suy ra quan hệ xưng hô tiếng Việt có hướng cùng mốc hiệu lực. Các tài liệu hiện có cho thấy các việc này thường là những tác vụ NLP riêng; những kết quả tốt trên NER hoặc trích xuất quan hệ tổng quát không chứng minh được hệ thống hiểu quan hệ xã hội, điểm nhìn và biến chuyển theo thời gian trong truyện.

**Khuyến nghị:** xây một pipeline lai cục bộ:

1. Dùng **GLiNER small v2.1** để đề xuất span tên/người trên văn bản tiếng Anh; model card công bố 166M tham số, Apache-2.0 và artifact khoảng 611 MB [3, 4].
2. Dùng từ điển bí danh do người dùng xác nhận và quy tắc xác định để hợp nhất các lần nhắc đã rõ; mọi phép hợp nhất không chắc chắn giữ riêng để duyệt.
3. Tận dụng hoặc khảo sát **BookNLP small** như adapter thí nghiệm cho tác vụ văn bản sách: coreference/character clustering và quote-speaker attribution. Chỉ tích hợp sau khi kiểm tra riêng tương thích Python 3.12 và điều khoản của từng model artifact [1].
4. Trích quan hệ từ bằng chứng tường minh (danh xưng họ hàng, tự giới thiệu, lời gọi trực tiếp, lời kể xác nhận); đưa cạnh, cách xưng hô và mốc hiệu lực vào trạng thái `PROPOSED`. Người dùng xác nhận hoặc sửa trước khi ghi thành tri thức sử dụng được.
5. Không cho model tự quyết cặp đại từ tiếng Việt, tự tạo độ tin cậy “90%”, hoặc áp dụng quan hệ hồi tố. Không có bằng chứng hiệu chuẩn cho các quyết định này.

Đây là hướng không cần inference API, phù hợp với FastAPI + SQLite + giao diện HITL hiện có trong đề xuất, và có thể chia nhỏ để sinh viên triển khai, đo đạc và viết kiểm thử. Chi phí tiền API bằng không; vẫn cần tải model, dung lượng đĩa, RAM/CPU và công kiểm duyệt.

## 2. Module 1 trong phạm vi dự án

Theo tài liệu đề xuất, Module 1 đọc văn bản chương, phát hiện nhân vật/tương tác, tạo đề xuất quan hệ có cấu trúc và lưu trạng thái chờ duyệt vào SQLite. Đồ thị cần hỗ trợ quan hệ có hướng, quy tắc “A gọi B / A tự xưng”, và hiệu lực theo chương.

Hiện backend là khung ban đầu: có route tạo chapter và bảng `chapters`; các file `services/extraction.py` và `services/kb.py` đang rỗng. Vì vậy, báo cáo này đánh giá hướng triển khai dựa trên mục tiêu, không giả định Module 1 đã hiện thực.

### Đầu ra đề nghị

Tách **quan sát trong văn bản** khỏi **diễn giải quan hệ**:

- `character_candidate`: tên/span gốc, chapter, vị trí ký tự, loại nhận diện, model/rule tạo ra.
- `character_alias`: alias đã được reviewer hợp nhất vào nhân vật chuẩn, có nguồn bằng chứng.
- `quote_candidate`: văn bản thoại, span thoại, speaker candidate hoặc `unknown`, span lời dẫn và độ chắc chắn mang tính heuristic.
- `relationship_evidence`: hai nhân vật liên quan, câu/span nguyên văn, chapter, loại bằng chứng và nguồn trích xuất.
- `relationship_assertion`: quan hệ có hướng, dạng xưng hô đề xuất, `valid_from_chapter`, tùy chọn `valid_to_chapter`, trạng thái duyệt và reviewer.

Một lần nhắc, lời thoại hoặc hành động không tự động chứng minh quan hệ thân tộc/thân mật. Trạng thái bất định phải được biểu diễn tường minh thay vì gán speaker hay quan hệ để lấp chỗ trống.

## 3. Các hướng đã tồn tại và mức phù hợp

| Hướng | Dẫn chứng và điều công cụ thực sự làm | Phù hợp với Module 1 | Đánh giá |
|---|---|---|---|
| **BookNLP small** | Pipeline hướng tới sách/văn bản dài bằng tiếng Anh; tài liệu dự án liệt kê entity recognition, character-name clustering, coreference và quotation speaker identification. README báo cáo small xử lý ví dụ *The Secret Garden* 99K token trên MacBook Pro 2019 trong 3,6 phút; đây là số liệu do chính dự án công bố, không phải benchmark độc lập [1]. Dataset văn học của Bamman et al. có 100 tác phẩm, 210.532 token và 29.103 mention, cho thấy coreference văn học là bài toán đã được nghiên cứu riêng [2]. | Rất sát với phát hiện nhân vật và speaker trong văn xuôi dài; có thể cung cấp candidate/mention clusters và bằng chứng thoại. Không trích trực tiếp quan hệ “anh/em”, quan hệ hai chiều hoặc thời điểm quan hệ đổi. | **Ứng viên nghiên cứu tốt nhất cho adapter**, nhưng chưa phải dependency mặc định. Tài liệu cài đặt BookNLP hướng dẫn Python 3.7 và các dependency gồm PyTorch, TensorFlow, spaCy, Transformers [1]; khác runtime Python >=3.12 của backend [8]. Cần thử cài trong môi trường tách biệt. Repo mã MIT không đủ để kết luận mọi model weights/dữ liệu có cùng giấy phép; phải kiểm tra từng artifact trước khi phân phối. |
| **GLiNER small v2.1 chạy local** | GLiNER là NER dùng nhãn thực thể linh hoạt; model card ghi 166M tham số, English, Apache-2.0; file model khoảng 611 MB [3, 4]. Bài báo mô tả hướng NER gọn hơn việc gọi LLM lớn, nhưng các kết quả NER tổng quát không đồng nghĩa đã đánh giá trên tiểu thuyết dài [3]. | Bắt đầu phát hiện tên người và span theo nhãn tùy chỉnh mà không cần gọi API. Không tự giải quyết bí danh xuyên truyện, coreference, người nói, loại quan hệ, đại từ tiếng Việt hoặc thời gian hiệu lực. | **Model phụ trợ nên thử đầu tiên** vì giấy phép và kích thước được công bố rõ. Phải kiểm tra độ chính xác trên dữ liệu truyện của nhóm; không ghi nhãn “đã hỗ trợ long context” chỉ vì văn bản có thể chia đoạn chạy được. |
| **BookNLP/F-coref + luật bí danh/quote** | F-coref là thư viện coreference tiếng Anh có thể cài bằng pip; tác giả báo cáo 2,8K tài liệu OntoNotes trong 25 giây trên V100 [5]. Dự án BookNLP nêu rõ riêng việc gom tên nhân vật và quote speaker trong sách, đồng thời cảnh báo full coreference dễ gộp nhầm entity trong văn học [1]. spaCy khuyến nghị rule-based matching khi dạng mẫu hữu hạn/rõ ràng và có thể kết hợp luật với model [6]. | Coreference có thể nối “he/she” với mention trước; luật alias và quote attribution xử lý được dấu hiệu hình thức. Nhưng F-coref đánh giá trên OntoNotes không bảo đảm hiệu quả trên tiểu thuyết; model không tự tạo quan hệ xã hội hai chiều. | **Đưa vào thử nghiệm đối chứng**, không cần cài đồng thời ngay. BookNLP là tham chiếu chuyên ngành sát hơn; F-coref chỉ nên thêm nếu giúp cải thiện trên tập truyện có nhãn. |
| **Trích xuất quan hệ kiểu REBEL** | REBEL đóng khung relation extraction thành sinh triplet, dựa trên BART và hỗ trợ hơn 200 loại relation trong benchmark [7]. Model card `rebel-large` có safetensors khoảng 1,63 GB; tổng repo hiển thị khoảng 3,25 GB [7]. | Có thể xuất `(subject, relation, object)`, nhưng schema relation tổng quát không tương đương quan hệ thân tộc/thân mật trong truyện; không mô hình hóa thay đổi theo chương hay quy tắc xưng hô Anh–Việt. | **Không đề xuất làm lõi**: kích thước và hướng bài toán kém phù hợp tiêu chí model nhỏ/đơn giản; cần tự kiểm tra license model và đánh giá domain trước mọi sử dụng. |
| **Model instruction local 3B trở lên để sinh JSON** | Một số checkpoint tải được, ví dụ Qwen2.5-3B-Instruct, có khả năng sinh JSON theo model card [9]. Tuy nhiên giấy phép checkpoint được công bố là **Qwen Research License**, giới hạn mục đích phi thương mại; không nên hiểu mặc định là Apache/MIT hay quyền sử dụng không hạn chế [9]. | Linh hoạt khi yêu cầu tóm tắt quan hệ trong ngữ cảnh, nhưng có nguy cơ bịa/đảo speaker và vẫn cần kiểm tra JSON, schema, bằng chứng, hiệu lực; tương đối nặng so với NER chuyên nhiệm. | **Không chọn cho phiên bản đầu**: không đáp ứng tốt yêu cầu tối giản và giấy phép phải được nhóm chấp thuận. Tuyệt đối không gọi dịch vụ hosted của model này nếu yêu cầu là chạy miễn phí cục bộ. |

### Nhận định về “long context”

Đọc toàn bộ sách trong một lần không đồng nghĩa với việc model thực sự theo dõi đúng mọi thực thể và quan hệ. Nghiên cứu về coreference văn học ghi nhận long-distance coreference là một thách thức riêng [2]; chính BookNLP cảnh báo full coreference có thể nhập nhầm nhiều nhân vật [1]. Bởi vậy:

- Không chia chapter rồi giả định các entity ID giữa các chapter tự động đồng nhất.
- Giữ mention/span và nguồn bằng chứng ở cấp chapter; phép nối qua chapter dựa trên alias/coreference phải có trạng thái và khả năng sửa.
- Đánh giá bằng tác phẩm dài hoặc nhiều chương có bằng chứng cách xa nhau, không dùng một đoạn/chapter ngắn làm bằng chứng chính.
- Bài toán Module 1 là tạo **hồ sơ tri thức tích lũy có kiểm soát**; không nhất thiết phải nhét cả truyện vào một prompt hay một lần inference.

## 4. Kiến trúc đề xuất cho sinh viên

### Giai đoạn A — nền tảng không phụ thuộc model

1. Chuẩn hóa văn bản thành chapter/sentence/offset ổn định; giữ nguyên văn bản gốc.
2. Xây schema SQLite cho candidate, mention, evidence, alias, directed relationship event, status và mốc chương.
3. Tạo giao diện duyệt: xác nhận/ghép/tách nhân vật; chọn speaker hoặc `unknown`; xác nhận/sửa/từ chối quan hệ và xưng hô.
4. Bắt đầu bằng từ điển tên/alias và pattern tường minh: `X is Y's sister`, `my brother`, `Father`, lời tự giới thiệu, mẫu lời dẫn “X said/replied”. Pattern chỉ tạo candidate cùng span chứng cứ.

Đây là phần chắc chắn cần cho sản phẩm dù model nào được chọn; nó cũng cho nhóm bộ dữ liệu gán nhãn riêng để benchmark.

### Giai đoạn B — model cục bộ nhỏ và adapter

- Tạo interface `CharacterMentionExtractor` và `DialogueAttributor`, để thay engine mà không đổi API/SQLite.
- Thử GLiNER-small trên bản text tiếng Anh, nhãn tối thiểu `person` và một số title/role nếu cần. So sánh với rule/name-list baseline.
- Thử BookNLP small trong môi trường riêng trên tác phẩm công khai/được cấp phép; chuyển output thành cùng schema candidate. Không đưa toàn pipeline cũ vào tiến trình FastAPI trước khi kiểm tra Python 3.12, dependency footprint, license weights và thời gian.
- Chỉ thêm F-coref nếu phép đo trên literary validation set cho thấy cải thiện có ý nghĩa so với BookNLP hoặc baseline luật. Tránh ghép nhiều model mà chưa chứng minh ích lợi.
- Tắt telemetry/network inference; chỉ tải artifact từ nguồn đã duyệt, pin revision/hash, ghi model name/version/license và cho phép chạy lại offline sau tải.

### Giai đoạn C — đề xuất quan hệ/đổi quan hệ

Sinh `relationship_evidence` trước, rồi mới cho reviewer gán nhãn quan hệ. Ưu tiên các quan hệ tường minh có câu chứng cứ. Tương tác, hành động cứu giúp, cách gọi tên hoặc đại từ tiếng Anh `I/you` một mình không đủ chứng minh cặp xưng hô tiếng Việt.

Lưu **sự kiện quan hệ theo thời gian** thay cho ghi đè một cạnh duy nhất:

- `valid_from_chapter`/`valid_to_chapter` hoặc event log theo chapter.
- `status`: `PROPOSED`, `CONFIRMED`, `REJECTED`.
- Nguồn gốc: span, phương pháp trích xuất, phiên bản model/rule, reviewer.
- Tách hướng A→B khỏi B→A; không tự suy ngược cách gọi.
- Không tự động xác nhận chỉ bằng score của model. Ngưỡng tự động chỉ được cân nhắc sau khi có tập validation và calibration riêng.

## 5. Kế hoạch kiểm chứng khả thi

### Bộ dữ liệu

Chọn 2–3 tác phẩm dài tiếng Anh thuộc public domain hoặc có quyền sử dụng; giữ nguyên thứ tự chương. Lập tập kiểm tra thủ công theo nhiều đoạn xa nhau, gồm:

- mention tên đầy đủ, họ, chức danh, bí danh và đại từ;
- thoại có tag lời dẫn và thoại không rõ speaker;
- quan hệ được nêu trực tiếp và suy luận không đủ chứng cứ;
- quan hệ/cách gọi thay đổi ở chương sau và không được áp dụng hồi tố.

Hai reviewer gán nhãn độc lập cho một phần tập mẫu; lưu span và lý do bất đồng. Dataset coreference văn học của Bamman et al. có thể làm tài liệu tham khảo cho thiết kế nhãn [2], nhưng không thay thế nhãn quan hệ và xưng hô riêng của dự án.

### Baseline cần so sánh

1. Danh sách tên + luật alias/quote đơn giản.
2. GLiNER-small + cùng luật hậu xử lý.
3. BookNLP small trong môi trường thử nghiệm.
4. Tùy chọn F-coref nếu có lý do và license/runtime chấp nhận được.

Không gọi model hosted và không dùng Gemini/GPT/Claude trong benchmark này.

### Chỉ số

- Character mention: precision/recall/F1 trên span hoặc character candidates.
- Alias/coreference: B³ hoặc CEAF nếu nhóm có điều kiện cài evaluator; nếu không, báo cáo precision/recall cluster pair với quy tắc đánh giá viết rõ.
- Dialogue attribution: tỷ lệ quote có đúng speaker; tách riêng trường hợp đúng `unknown`.
- Relationship candidate: precision/recall/F1 trên cạnh có hướng và loại quan hệ; tính riêng false positive do suy diễn không có bằng chứng.
- Temporal: độ chính xác `valid_from_chapter`/`valid_to_chapter` và số lỗi áp dụng hồi tố.
- Human-in-the-loop: tỷ lệ chấp nhận/sửa/từ chối, số phút duyệt mỗi 100 đề xuất, số lần reviewer phải sửa alias cluster.
- Kỹ thuật: thời gian xử lý mỗi 10K token, peak RAM/VRAM, dung lượng model, lỗi timeout/crash. Chạy cùng máy, cùng input, ghi phiên bản model/rule và hash dữ liệu.

Không đặt một ngưỡng “đạt” tùy ý trước khi có baseline. Đầu tiên chạy pilot đo lỗi và thời gian, sau đó nhóm xác định tiêu chuẩn nghiệm thu. Không bật tự động áp dụng nếu false positive quan hệ hoặc temporal leakage chưa được đo và chấp nhận.

## 6. Mức khả thi và rủi ro

| Hạng mục | Mức khả thi | Lý do / điều kiện |
|---|---|---|
| Schema, evidence spans, review queue, trạng thái xác nhận bằng FastAPI/SQLite | **Cao** | Thuộc nghiệp vụ ứng dụng, không cần model lớn; phù hợp stack đã chọn. |
| Candidate tên người bằng GLiNER-small local | **Cao-vừa** | Model nhỏ hơn LLM tổng quát, Apache-2.0, nhưng artifact khoảng 611 MB và vẫn cần đo trên thể loại truyện thực tế [3, 4]. |
| Nhận diện alias/coreference xuyên nhiều chương | **Vừa** | Có công cụ chuyên nhiệm và dataset văn học, nhưng benchmark văn học cho thấy đây là bài toán khó; phải giữ review/split/merge [1, 2, 5]. |
| Quote speaker | **Vừa** | BookNLP có chức năng chuyên cho literary quotation; tích hợp phụ thuộc tương thích runtime/model license [1]. |
| Relation extraction và Vietnamese address pair tự động | **Thấp nếu không có nhãn; vừa nếu chỉ là đề xuất có bằng chứng** | Relation extraction tổng quát tồn tại nhưng không giải quyết schema và ngữ dụng riêng của hệ thống [7]. Không có tài liệu xác nhận model NER/coref suy ra đúng “chị/em” hay thời điểm đổi cách gọi. |
| Chạy hoàn toàn miễn phí | **Khả thi với giới hạn** | Không trả phí API, có thể chạy local sau khi tải artifact. Không đồng nghĩa không tốn thời gian, phần cứng, dung lượng hoặc công reviewer. Cần kiểm tra license của từng checkpoint/dataset. |

## 7. Khuyến nghị quyết định

**Làm Module 1 theo hướng “evidence-first, user-confirmed”, không xây một LLM extractor tổng quát.**

- **MVP:** schema và review queue; extraction candidate bằng GLiNER-small cục bộ + alias/quote rule đơn giản; mọi output chưa xác nhận giữ `PROPOSED` và có span nguồn.
- **Thử nghiệm song song:** BookNLP small trên literary test set vì đây là công cụ được thiết kế cho văn bản sách, nhưng giữ như adapter/benchmark cho đến khi vượt qua kiểm tra Python 3.12, license artifact và chi phí runtime.
- **Không đưa REBEL-large hay Qwen2.5-3B vào MVP.** Một model có kích thước/độ phức tạp không cần thiết; model kia có research license phi thương mại cần xem xét và cả hai không tự giải quyết temporal Vietnamese address.
- **Không tuyên bố tự động trích xuất quan hệ chính xác** trước khi có benchmark dài nhiều chương do nhóm gán nhãn. Đóng góp thực tế có thể là pipeline evidence + trạng thái quan hệ theo thời gian + duyệt HITL trên tài nguyên local/free.

Việc này khớp với khác biệt cốt lõi trong đề xuất: sản phẩm không chỉ phát hiện “nhân vật A xuất hiện”, mà phải duy trì tri thức có hướng, có chứng cứ, có hiệu lực theo chương và có người chịu trách nhiệm xác nhận.

## Tài liệu tham khảo và nguồn kiểm chứng

1. **Bamman, D. et al. / BookNLP project.** BookNLP README, capability list, small-vs-big metrics, timing, installation and output format. [GitHub repository](https://github.com/booknlp/booknlp). Repository identifies source license as MIT; model artifact terms were not independently established in this review.
2. **Bamman, D., Lewke, O., & Mansoor, A. (2020).** *An Annotated Dataset of Coreference in English Literature*. LREC 2020. [arXiv:1912.01140](https://arxiv.org/abs/1912.01140).
3. **Zaratiana, U., Tomeh, N., Holat, P., & Charnois, T. (2023).** *GLiNER: Generalist Model for Named Entity Recognition using Bidirectional Transformer*. [arXiv:2311.08526](https://arxiv.org/abs/2311.08526).
4. **GLiNER small v2.1 model card.** Parameter count, language, Apache-2.0 license, local Transformers usage and model files. [Hugging Face model card](https://huggingface.co/urchade/gliner_small-v2.1).
5. **Otmazgin, S., Cattan, A., & Goldberg, Y. (2022).** *F-coref: Fast, Accurate and Easy to Use Coreference Resolution*. [arXiv:2209.04280](https://arxiv.org/abs/2209.04280), [official implementation](https://github.com/shon-otmazgin/fastcoref).
6. **spaCy.** Rule-based matching guide: when rules suit finite/structured patterns and how they combine with statistical models. [Official documentation](https://spacy.io/usage/rule-based-matching).
7. **Huguet Cabot, P.-L., & Navigli, R. (2021).** *REBEL: Relation Extraction By End-to-end Language generation*. Findings of EMNLP 2021, pp. 2370–2381. [ACL Anthology](https://aclanthology.org/2021.findings-emnlp.204), [model card and artifact details](https://huggingface.co/Babelscape/rebel-large).
8. **Project-local evidence.** `backend/pyproject.toml` requires Python >=3.12; `backend/app/services/extraction.py` and `backend/app/services/kb.py` are currently empty; `backend/app/db/database.py` initializes only `chapters`.
9. **Qwen model-card and license.** Qwen2.5-3B-Instruct model card reports 3.09B parameters and structured-output capabilities; the checkpoint's LICENSE is a Qwen Research License limited to non-commercial purposes. [Model card](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct), [LICENSE](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/main/LICENSE).
10. **Kassis, T., Agarwal, V., He, Y., Patel, D., & Brueckner, A. M. (2026).** *Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents*. [arXiv:2609.00065](https://doi.org/10.48550/arXiv.2609.00065).

**Verification limitation:** this is a source-based feasibility review, not an execution benchmark. The models were not downloaded, installed, or run; compatibility, memory, latency and project-domain scores remain to be tested on the team's target machine and licensed evaluation texts.
