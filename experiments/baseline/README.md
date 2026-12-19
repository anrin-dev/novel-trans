# Baseline dịch tiểu thuyết

## Mục tiêu

Baseline dùng để kiểm tra liệu việc cung cấp KB đã xác nhận về nhân vật, quan
hệ và xưng hô có giúp bản dịch Anh–Việt nhất quán hơn so với dịch không KB hay
không. Đơn vị đánh giá chính là lỗi xưng hô theo ngữ cảnh; đây là thí nghiệm
pilot, không phải đánh giá đầy đủ hay bằng chứng kết luận hiệu quả tổng quát.

So sánh có ý nghĩa khi giữ nguyên model, phiên bản model, văn bản nguồn, prompt
cơ sở và tham số giữa hai điều kiện; chỉ khác phần KB. Mỗi lượt chạy dùng hội
thoại mới. Chương mẫu hiện có 23 đoạn và phù hợp để kiểm tra quy trình, nhưng
còn quá nhỏ để đại diện cho tiểu thuyết nói chung.

## Nội dung hiện có

| File | Mục đích |
|---|---|
| `sample_chapter.txt` | Chương tiếng Anh tự viết, 23 đoạn, ID từ `[P0001]` đến `[P0023]` |
| `sample_design_notes.md` | Nhân vật, quan hệ có hướng, mốc hiệu lực và các bẫy cần tự quan sát |
| `prompts/zero_shot_v0.txt` | Prompt dịch không KB |
| `prompts/with_kb_v0.txt` | Cùng prompt với khung KB để người dùng tự điền nếu cần |
| `prompts/zero_shot_run_gpt1`, `prompts/zero_shot_run_gemini1` | Hai đầu ra dịch đã lưu; tên file gợi ý model/điều kiện nhưng không kèm metadata xác minh |
| `error_log_template.csv` | Mẫu log trống; chỉ thêm lỗi do người đánh giá xác nhận |
| `paragraphs.py`, `dataset_validation.py`, `run_store.py`, `error_log.py` | Helper cục bộ; không gọi dịch vụ ngoài |
| `gemini_pilot.py` | Runner tùy chọn cho pilot Gemini; dùng thư viện chuẩn Python |
| `test_services.py` | Unit test dùng dữ liệu tổng hợp |

`paragraphs.py` tách theo dòng trống và sinh ID dạng
`sample_ch001_p0001`. Các ID trong `sample_design_notes.md` được đối chiếu với
helper. Nội dung mẫu có tiền tố `[P0001]`... để giữ ánh xạ khi dịch.

## Thiết kế điều kiện

- **Không KB (baseline):** dùng `prompts/zero_shot_v0.txt`, gửi toàn bộ chương
  trong một lượt và không thêm glossary hay thông tin ngoài nguồn.
- **Có KB (điều kiện đối chiếu):** dùng cùng prompt và chương, điền KB đã xác
  nhận vào `prompts/with_kb_v0.txt`. Ghi rõ nội dung/version KB; không dùng ghi
  chú thiết kế làm KB nếu chưa chuyển thành dữ liệu tri thức được duyệt.
- **Pilot:** trước mắt chạy một lượt mỗi điều kiện cho mỗi model để kiểm tra
  prompt, định dạng đầu ra, ánh xạ đoạn và rubric. Pilot này chỉ phát hiện vấn
  đề quy trình; không dùng một lượt để kết luận điều kiện nào tốt hơn.
- **Đánh giá:** người chấm đối chiếu bản dịch với nguồn và ghi lỗi đã xác nhận
  theo từng đoạn vào một bản sao của `error_log_template.csv`. Không coi khác
  biệt về từ ngữ tự thân là lỗi. Nếu có hai reviewer, nên chấm độc lập rồi ghi
  nhận và giải quyết bất đồng trước khi tổng hợp.
- **Báo cáo:** nêu số lỗi theo loại trên tổng 23 đoạn, kèm ví dụ đã ẩn danh và
  thông tin lượt chạy. Không dùng BLEU làm thước đo chính cho xưng hô; có thể
  báo cáo riêng các chỉ số dịch tổng quát nếu protocol quy định.

## Pilot đã kiểm tra

Hai file `zero_shot_run_gpt1` và `zero_shot_run_gemini1` hiện có trong
`prompts/` được kiểm tra cấu trúc: mỗi file có đủ 23 marker `[P0001]`–`[P0023]`,
không trùng và đúng thứ tự. Đây là kiểm tra định dạng trên đầu ra đã lưu, không
phải lần gọi model mới hay đánh giá chất lượng độc lập.

Chưa thể xác minh model và phiên bản thực tế, ngày chạy, tham số, prompt chính
xác đã dùng hoặc hash prompt vì các file không có metadata. Vì vậy, chỉ xem đây
là đầu ra pilot lưu từ trước; không gán lỗi hoặc so sánh chất lượng như kết quả
chính thức. Chưa có đầu ra điều kiện có KB, và prompt `with_kb_v0.txt` vẫn là
khung trống.

## Quy trình chạy và ghi nhận lượt dịch

1. **Chọn điều kiện.** Đối với baseline zero-shot, dùng
   `prompts/zero_shot_v0.txt`. `prompts/with_kb_v0.txt` hiện chỉ là khung trống,
   chưa phải một điều kiện có KB để đem so sánh. Chỉ dùng nó khi người thực hiện
   tự điền tri thức đã được xác nhận.
2. **Mở một cuộc trò chuyện mới cho mỗi điều kiện.** Không tiếp tục hội thoại
   trước hoặc để kết quả điều kiện này làm ngữ cảnh cho điều kiện khác.
3. **Ghi thông tin lượt chạy trước khi dịch:** ngày giờ kèm múi giờ, nhà cung
   cấp, tên và phiên bản model, điều kiện, prompt/version và tham số hiển thị.
   Không ghi API key, token hay thông tin đăng nhập.
4. **Dán prompt rồi dán toàn bộ `sample_chapter.txt`** vào cuộc trò chuyện.
   Với chương mẫu ngắn, gửi toàn chương để model nhìn được ngữ cảnh giữa các
   đoạn. Không thêm glossary/KB vào điều kiện zero-shot.
5. **Lưu nguyên văn đầu ra** vào một file riêng, ví dụ
   `manual_runs/zero_shot_<YYYYMMDD>_<model>.txt`. Giữ các marker `[P0001]`...
   nguyên vẹn, đúng thứ tự; không tự sửa bản đã lưu.
6. Nếu so sánh điều kiện, giữ cùng model và tham số, chỉ thay đổi KB; dùng một
   cuộc trò chuyện mới cho từng lượt chạy. Ghi rõ mọi khác biệt.
7. **Tự đối chiếu và chấm lỗi.** Mở bản dịch cùng chương nguồn và
   `sample_design_notes.md`. Người thực hiện, không phải AI/helper, quyết định
   lỗi nào cần ghi.
8. Với mỗi lỗi đã xác nhận, thêm một dòng vào `error_log_template.csv` (lưu bản
   làm việc khác để giữ mẫu trống). Ghi `run_id`, `paragraph_id`, `error_type`,
   `severity`, ghi chú ngắn và `reviewer_id`. Không cần tạo dòng nếu không tìm
   thấy lỗi; không gán lỗi chỉ vì khác lựa chọn dịch mà vẫn hợp ngữ cảnh.

## `error_type` được phép

- `wrong_speaker_reference`
- `wrong_relation_term`
- `inconsistent_with_confirmed_kb`
- `temporal_leakage`
- `unjustified_name_or_pronoun`
- `other`

`severity` hiện do nhóm/reviewer tự quy ước; helper chỉ kiểm tra trường không
trống và không tự đánh giá bản dịch. Trong baseline không KB, hai loại
`inconsistent_with_confirmed_kb` và `temporal_leakage` chỉ dùng nếu người đánh
giá có protocol/tri thức đối chiếu phù hợp; không tự suy diễn.

## Helper và kiểm thử

Từ thư mục gốc `novel-trans`, có thể chạy unit test offline:

```powershell
py -3.12 -m unittest experiments.baseline.test_services -v
```

### Chạy pilot Gemini

Runner mặc định dùng `gemini-3.8-flash`, nhiệt độ `0`, timeout 300 giây, và cần biến
`GEMINI_API_KEY` trong môi trường tiến trình hoặc trong file `.env` ở thư mục
gốc project. Không đưa key vào dòng lệnh. Ví dụ chạy từ thư mục gốc `novel-trans`:

```powershell
py -3.12 -m experiments.baseline.gemini_pilot --condition zero_shot_no_kb
```

Có thể tăng thời gian chờ nếu mạng/model phản hồi chậm, ví dụ
`--timeout-seconds 600`. Runner không tự gửi lại khi timeout vì request có thể
đã được Gemini nhận và xử lý; hãy kiểm tra usage trước khi chạy lại.

Khi đã chuẩn bị KB đã được duyệt thành file UTF-8, chạy điều kiện đối chiếu bằng
cùng model:

```powershell
py -3.12 -m experiments.baseline.gemini_pilot --condition zero_shot_with_kb --kb-file experiments\baseline\kb_pilot.txt
```

Runner gửi chương nguồn (và KB ở điều kiện tương ứng) tới Gemini. Việc gọi API
có thể tiêu tốn quota hoặc phát sinh phí. Đầu ra chỉ được lưu nếu đủ 23 marker
đúng thứ tự; nếu không, runner báo lỗi thay vì ghi một kết quả không đầy đủ.
Các tệp JSONL và metadata được ghi vào `data/outputs/baseline/` (đã bị
`.gitignore` loại trừ); metadata lưu hash của prompt hiệu lực và, nếu có, hash
KB nhưng không lưu API key hay nội dung bí mật.

Test chỉ dùng dữ liệu tổng hợp, không gọi API. Chạy bằng:

```powershell
py -3.12 -m unittest experiments.baseline.test_services -v
```
