# Training & Evaluation Pipeline (Official)

## Active scripts & notebooks
- **Data generation & packaging:**
  - `datagen.py` — v1 dataset drafting, review & merge utilities (720 train / 70 val).
  - `phase3_tooling.py` — Phase 3 validation & review helpers.
  - `generate_phase4_v2_aug.py` — Phase 4 v2 augmentation generator & strict validator (+280 train / +24 val across `multi_paragraph`, `dialogue_pingpong`, `real_previous`, `literary_c1_distractor`).
  - `prepare_phase4_chat.py` — Renders JSONL rows into canonical chat format using the shared prompt builder from `backend/app/services/context.py`.
- **Colab Pro QLoRA notebooks:**
  - `phase4_qlora_colab.ipynb` — Qwen2.5-3B-Instruct LoRA v1/v2 ablation (legacy non-commercial license).
  - `phase4_sailor2_8b_colab.ipynb` — Sailor2-8B-Chat v1 (`r=8`, `lr=4e-5`, `MAX_SEQ_LEN=1024`, `Q4_K_M`, Apache 2.0).
  - **`phase4_sailor2_8b_v2_colab.ipynb`** — **Final official model** (`r=16, alpha=32`, `lr=3e-5`, `neftune=5.0`, `MAX_SEQ_LEN=2048`, `Q5_K_M`, Apache 2.0).
- **Evaluation:**
  - `evaluate_context_phase2.py` — Official contrast-pair benchmark (`test_pairs_untagged.jsonl`, `test_pairs_tagged.jsonl`).
  - `evaluate_chapters_compare.py` — Real multi-paragraph chapter benchmark (`test_chapters.jsonl`, v1 vs v2).
- **Ollama registration:**
  - `Modelfile` — Points to `Sailor2-8B-Chat-noveltrans-v2.Q5_K_M.gguf` (`num_ctx 8192`, `temperature 0`).

```powershell
# Register the final model stored in C:\NovelTrans\models\sailor2_8b_v2\
cd C:\NovelTrans\models\sailor2_8b_v2
ollama create noveltrans-sailor2-8b-v2:q5_k_m -f Modelfile
```

Legacy phase 0–3 notebooks/scripts are archived in `C:\NovelTrans\cleanup_backup\final_cleanup_2027-01-01\training_legacy\`.
Official frozen metrics live in `experiments/frozen_test/THESIS_FINAL_METRICS.md`.
