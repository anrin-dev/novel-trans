# Project state
- Phase 0–3 COMPLETE: shared prompt (`backend/app/services/context.py`), `novel-translation-v13` active in runtime `translation.py`, eval script, 200-sample official held-out test (`data/eval/test_pairs_{tagged,untagged}.jsonl`) + 2 chapters, and 720 train / 70 val dataset (`data/train/phase4/`, 0 leakage).
- Disk cleanup COMPLETE (non-destructive): obsolete files moved to `C:\Users\ACER\Downloads\_noveltrans_cleanup_2026-12-30\`; official v1 GGUF organized in `C:\Users\ACER\Downloads\noveltrans_official_model\`; `E:` freed from 1.32 GB → 3.22 GB.
- Phase 5 (LoRA v1) evaluated on 200-sample official test (apples-to-apples rescored):
  - Tagged: addr 53.3% → **95.4%**, addr-pair flip 5.0% → **83.3%** (`p=1.4e-14`), `tag_echo` 57.5% → **0.0%**, failures 2 → **0**; BUT term dropped 95.0% → **76.2%** (term-pair flip 90.0% → 65.0%) due to catastrophic forgetting on short narration (`lr=2e-4, r=16` on all 7 linear layers + 2-GPU DataParallel on Kaggle T4 x2).
  - Untagged: addr 56.7% → **94.2%**, addr-pair flip 16.7% → **78.3%** (`p=7.8e-10`); term 95.0% → **76.2%**.
- Phase 4 v2 notebook READY (`training/phase4_qlora_colab.ipynb`):
  - Pins single GPU (`CUDA_VISIBLE_DEVICES=0`), attention-only LoRA (`q,k,v,o`), `r=8, alpha=16, dropout=0.1, lr=5e-5, epochs=3`, evaluates every 0.25 epoch, auto `bf16` on L4/A100, RAM-safe `fp32/bf16` merge, canary check for narration + dialogue, outputs `Qwen2.5-3B-Instruct-v2.Q4_K_M.gguf` (keeps v1 intact for 3-way Chapter 5 comparison).
- Decisions: never use `pip install -e`; never tune train data on held-out test errors; preserve manual-edit CAS guard.
- Next: push & run LoRA v2 on Colab Pro / Kaggle, evaluate `noveltrans-ft-v2:q4_k_m` on 200-sample test + 2 chapters, verify backend pytest + switch `.env` for Web demo.
