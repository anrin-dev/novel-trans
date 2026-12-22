# Fine-tuned Qwen model

## GGUF export and Ollama

The Colab export is named `Qwen2.5-3B-Instruct.Q4_K_M.gguf` in
`noveltrans_gguf_gguf/`. Download that file and place it beside `Modelfile` in
this `training/` directory. The `FROM` path in `Modelfile` is relative to that
directory.

To keep a Drive backup, mount Drive in Colab first, then run:

```bash
cp /content/novel-trans/training/noveltrans_gguf_gguf/Qwen2.5-3B-Instruct.Q4_K_M.gguf /content/drive/MyDrive/
```

In a terminal opened in `training/`, create and run the Ollama model:

```bash
ollama create noveltrans-ft:q4_k_m -f Modelfile
ollama run noveltrans-ft:q4_k_m
```

## Baseline evaluation

Open [`eval_baseline_colab.ipynb`](eval_baseline_colab.ipynb) in Google Colab.
It reads or generates 200 OPUS-100 test records and defaults to baseline-only
when the default Colab GGUF or a configured fine-tuned file is not found. Set `FINETUNED_MODE` and
`FINETUNED_PATH` to compare a LoRA adapter, merged Transformers model, or GGUF
file via `llama-cpp-python`; enable `MOUNT_DRIVE` for Drive paths. The notebook
uses the translation `SYSTEM_PROMPT` and tagged prompt structure from
`translation.py`, then writes measured BLEU, chrF++, and mean per-sample latency
to `eval_results.md`. It does not contain pre-filled evaluation scores.
