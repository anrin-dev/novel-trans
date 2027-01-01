# TransWeave — Bộ số liệu chuẩn cuối cùng cho báo cáo khóa luận

> Tài liệu **single source of truth** được sinh tự động trực tiếp từ các file JSON đã đóng băng trong `experiments/frozen_test/` (không gõ tay số liệu). Tên thương hiệu chính thức hiện tại là **TransWeave** (alias triển khai Ollama: `transweave-sailor2-8b-v2:q5_k_m`); các tên file/ID benchmark lịch sử giữ nguyên hậu tố `noveltrans-*` để bảo toàn tính tái lập.

## 1. Kiểm kê dữ liệu chính thức & chứng nhận chống rò rỉ

| Tập dữ liệu | Số mẫu | Phân bố thể loại (`fantasy / scifi`) | Vai trò | `validate_jsonl` |
|---|---:|---|---|---|
| `data/train/train.jsonl` | 720 | 360 / 360 | v1 đối chứng | `0 lỗi` |
| `data/train/val.jsonl` | 70 | 44 / 26 | v1 đối chứng | `0 lỗi` |
| `data/train/train_v2.jsonl` | 1000 | 500 / 500 | **v2 chính thức** | `0 lỗi` |
| `data/train/val_v2.jsonl` | 94 | 56 / 38 | **v2 chính thức** | `0 lỗi` |
| `data/eval/test_pairs_untagged.jsonl` | 200 | 100 / 100 | Benchmark chính (Untagged — chế độ web thực tế) | `0 lỗi` |
| `data/eval/test_pairs_tagged.jsonl` | 200 | 100 / 100 | Benchmark đối chứng (Tagged `[A>B]`) | `0 lỗi` |
| `data/eval/test_chapters.jsonl` | 20 | 9 / 11 | Benchmark chương dài thật (2 chương, 20 chunk) | `0 lỗi` |
| `data/eval/baseline30.jsonl` | 30 | 15 / 15 | Smoke baseline Phase 2 (30 chunk) | `0 lỗi` |

- **Chống rò rỉ dữ liệu:** Trùng tên nhân vật = `0`, trùng sách = `0`, trùng tiền tố nguồn `train_v2` vs `eval` = `0`, `train_v2` vs `val_v2` = `0`.

## 2. Kết quả Benchmark 5 mô hình (400 mẫu đóng băng)

### 2.1. Chế độ Untagged (200 mẫu / 100 cặp — đúng chế độ web thực tế)

| Mô hình | Term Acc | Addr Acc | Pair Flip (95% CI Wilson) | Addr / Term Flip | Tag / CJK / EN / Noise | Fail | Flagged | McNemar (`v2` vs) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Qwen2.5-3B Base | 93.8% | 53.3% | 46.0% (36.6–55.7%) | 10/60 · 36/40 | 0.0 / 4.5 / 1.5 / 9.0% | 4 | 90/200 | +52/-0 (`p=4.44e-16`) |
| LoRA 3B v1 | 76.2% | 93.3% | 74.0% (64.6–81.6%) | 47/60 · 27/40 | 0.0 / 1.0 / 0.0 / 3.5% | 0 | 40/200 | +26/-2 (`p=3.03e-06`) |
| LoRA 3B v2 | 96.2% | 94.6% | 86.0% (77.9–91.5%) | 49/60 · 37/40 | 0.0 / 0.0 / 0.0 / 2.5% | 0 | 23/200 | +13/-1 (`p=0.00183`) |
| Sailor2-8B v1 (`Q4_K_M`) | 100.0% | 98.8% | 98.0% (93.0–99.4%) | 58/60 · 40/40 | 0.0 / 0.0 / 0.0 / 0.0% | 0 | 18/200 | +0/-0 (`p=1`) |
| **Sailor2-8B v2 (`Q5_K_M`)** | 100.0% | 98.8% | 98.0% (93.0–99.4%) | 58/60 · 40/40 | 0.0 / 0.0 / 0.0 / 0.0% | 0 | 17/200 | *(chuẩn cuối)* |

### 2.2. Chế độ Tagged (200 mẫu / 100 cặp — có nhãn `[A>B]`)

| Mô hình | Term Acc | Addr Acc | Pair Flip (95% CI Wilson) | Addr / Term Flip | Tag / CJK / EN / Noise | Fail | Flagged | McNemar (`v2` vs) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Qwen2.5-3B Base | 93.8% | 52.9% | 40.0% (30.9–49.8%) | 4/60 · 36/40 | 57.5 / 3.0 / 0.5 / 12.5% | 2 | 99/200 | +58/-0 (`p=6.94e-18`) |
| LoRA 3B v1 | 76.2% | 95.4% | 78.0% (68.9–85.0%) | 52/60 · 26/40 | 0.0 / 0.5 / 0.5 / 2.5% | 0 | 38/200 | +21/-1 (`p=1.1e-05`) |
| LoRA 3B v2 | 96.2% | 99.2% | 96.0% (90.2–98.4%) | 59/60 · 37/40 | 0.0 / 0.0 / 0.0 / 1.0% | 0 | 9/200 | +4/-2 (`p=0.688`) |
| Sailor2-8B v1 (`Q4_K_M`) | 100.0% | 97.9% | 97.0% (91.5–99.0%) | 57/60 · 40/40 | 0.0 / 0.0 / 0.0 / 0.0% | 0 | 17/200 | +1/-0 (`p=1`) |
| **Sailor2-8B v2 (`Q5_K_M`)** | 100.0% | 98.8% | 98.0% (93.0–99.4%) | 58/60 · 40/40 | 0.0 / 0.0 / 0.0 / 0.0% | 0 | 18/200 | *(chuẩn cuối)* |

## 3. Đánh giá chương dài thực tế (`test_chapters.jsonl`, 20 chunk)

| Chỉ số | `Sailor2-8B v1` (`Q4_K_M`) | **`Sailor2-8B v2` (`Q5_K_M`)** |
|---|---:|---:|
| Khớp số dòng tuyệt đối | 13/20 (65%) | **19/20 (95%)** |
| Sai lệch dòng TB (`|src - out|`) | 0.40 | **0.05** |
| Tỷ lệ độ dài thấp nhất (`min_len_ratio`) | 0.706 | **0.828** |
| Tỷ lệ độ dài TB (`avg_len_ratio`) | 0.936 | **1.006** |
| Thuật ngữ trong chunk | 25/25 (100.0%) | **25/25 (100.0%)** |
| Xưng hô (`address_accuracy`) | **54/54 (100.0%)** | 53/54 (98.15%) |
| CJK / Tag echo / Đánh số / `Dịch:` | 0 / 0 / 0 / 0 | **0 / 0 / 0 / 0** |
| Rớt tiếng Anh (thô → kiểm tra tay) | 2/20 → **0/20** | 3/20 → **0/20** |
| Thời gian TB / chunk | **39.37s** | 49.47s |

> **Ghi chú kiểm toán thủ công:** Tất cả các cờ `untranslated_english` ở cả v1 (2) và v2 (3) đều là dương tính giả từ từ tiếng Việt `"do"` / `"to"`. Tương tự, các cờ `enclosing_narration_quotes` (`v1: 5`, `v2: 7`) phát sinh do sách gốc *The Princess and the Goblin* dùng dấu nháy đơn `'...'` cho hội thoại và model chuyển đúng sang ngoặc kép `"..."` chuẩn tiếng Việt. Ở `princess-of-mars-ch11-09`, v1 rớt 1 đoạn (`3→2`, `ratio=0.706`), trong khi v2 giữ trọn (`3→3`, `ratio=0.985`).

## 4. Kiểm thử thực chiến `Silver Palace` Ch.1 (pipeline web `novel-translation-v13`)

- **File toàn văn:** `experiments/frozen_test/silver_palace_ch1_v2.txt`
- **Kết quả cấu trúc:** **`77 → 77` đoạn khớp 1-1**, `len_ratio = 1.000`, `174.88s` (~2m55s), `0` lỗi CJK / tag echo / đánh số `1. 2.` / nhãn `Dịch:` / rớt từ tiếng Anh.
- **4 hạn chế nhỏ ghi nhận trung thực (dùng cho mục Thảo luận / Hướng phát triển):**
  1. Khoảng ~7/77 câu thoại ngắn không gắn `"said"` bị rơi ngoặc kép `"..."`.
  2. 2 chỗ lệch đại từ người nghe khi không có tag (`"Cô có thấy thứ này trước đây chưa?" cô hỏi.` và tờ giấy `"CÔ KHÔNG NÊN ĐẾN ĐÂY."`).
  3. 1 chỗ thêm từ lễ phép `"ạ"` hơi lệch giọng lạnh của Cynthia (`"Cũng xin chào anh ạ."`).
  4. 1 câu dùng `"cá nhân anh ấy"` thay vì `"cá nhân anh"`.

## 5. Bản đồ lưu trữ & giấy phép

| Hạng mục | Đường dẫn | Giấy phép / Ghi chú |
|---|---|---|
| Model cuối (`Sailor2-8B v2`, `Q5_K_M`, 6.1 GB) | `C:\NovelTrans\models\sailor2_8b_v2\` | `sail/Sailor2-8B-Chat` (**Apache 2.0**) |
| Model đối chứng (`Sailor2-8B v1`, `Q4_K_M`, 5.2 GB) | `C:\NovelTrans\models\sailor2_8b_v1\` | `sail/Sailor2-8B-Chat` (**Apache 2.0**) |
| Model đối chứng (`Qwen2.5-3B` v1/v2, 1.9 GB) | `C:\NovelTrans\models\qwen2.5_3b_v1\`, `_v2\` | Qwen Research License *(chỉ phi thương mại — rủi ro đã giải quyết bằng Sailor2)* |
| File zip gốc | `C:\NovelTrans\archives\` | Bản sao lưu artifacts Colab Pro |
| File rác/trung gian đã cách ly | `C:\NovelTrans\cleanup_backup\final_cleanup_2027-01-01\` | Kèm `MANIFEST.txt` để khôi phục 100% nếu cần |
