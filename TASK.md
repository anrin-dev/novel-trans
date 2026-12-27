# TASK: Context-following EN→VI translation (fantasy_scifi)
Graduation project, non-commercial. Base: Qwen2.5-3B-Instruct; inference via Ollama Q4_K_M; QLoRA on Colab T4.

## Token rules (mandatory)
- Reply in Vietnamese, ≤15 lines. No code or file dumps in chat.
- Locate with `git ls-files` and grep; read only needed line ranges. Skip data, weights, lockfiles, notebook outputs.
- Edit by diff; no unrelated refactors. Run only targeted tests, tail the output.
- Never write dataset samples in chat (max 3 test fixtures).
- One phase per session. End by updating STATE.md (≤20 lines: done, decisions, next), then STOP.
- New session: read only TASK.md + STATE.md first.

## Out of scope
Web infra, microservices, adapter hot-swap. Ask before deleting or replacing existing modules.

## Prompt format (identical for training, eval, runtime)
Shared system prompt: `Translate <source> from English into Vietnamese, follow <context>, output only the translation, no speaker tags.`

<context>
register: classic_fantasy | modern_scifi
characters: Kael (nam, "hắn"); Lyra (nữ, "nàng")
address: Kael>Lyra = ta/ngươi
terms: Warden = Giám Ngục
previous: ...
</context>
<source>
[Kael>Lyra] "You shouldn't be here."
</source>
- Speaker tag [A>B] is optional.
- address is directed and overrides register.
- Runtime: include only terms/characters/pairs relevant to the chunk; previous = 1–3 human-approved sentences; chunk 100–350 words; num_ctx 8192.
- Memory changes only after human approval.

## Data (JSONL)
Fields: id, type, register, pair_id, tagged, book, split, context, source, target, must[], must_not[]
Train 720, split 50/50 by register:
address-contrast 240 (120 pairs), term-contrast 180 (90 pairs), mid-chunk address switch 60, noise or conflicting previous 60 (context card wins), unknown info → neutral 60, hand-edited style 120.
Val: ~70 extra.
Rules: a contrast pair changes exactly one context factor; ~50% of dialogue samples tagged; untagged ones keep a textual speaker cue; ~15% off-pattern address vs register; same source term gets varied targets across samples.
Test: ≥60 address pairs, ≥40 term pairs, 2 full chapters; books and names unseen in train/val. Human-written or human-checked.

## Eval
Configs: {base, LoRA} × {tagged, untagged}, same samples, on the Ollama GGUF.
Untagged: report "explicit cue" and "turn-taking only" separately.
Auto: term accuracy, address accuracy, pronoun omission rate, pair flip (both sides correct), noise insertion, CJK leakage, sentence-count mismatch.
Manual (export CSV): meaning errors, unrelated-span changes in pairs, blind A/B style, post-edit minutes per 1k words.
Stats: McNemar for LoRA vs base; 95% CI on rates.
Targets (not guarantees): term ≥97%, address ≥92%, flip ≥85%.

## Phases
0. Survey: list keep / change / add, ≤15 lines. Wait for approval.
1. Context builder, JSONL schema, validator (counts, pair integrity, name/book leakage), tests.
2. Eval script + post-check (term, address, CJK, missing sentence; retry once, then flag to human). Run base on 30 human-written chunks.
3. Data tooling: script for drafting, human review, merge. Check generator terms allow training use.
4. Colab QLoRA (completion-only loss, early stop on val), GGUF Q4_K_M export, Modelfile with matching chat template.
5. Run the 4 configs, produce Chapter 5 tables. Optional: 360-sample run for a data curve.

## Report note
Record the license risk: Qwen2.5-3B is under Qwen Research License (non-commercial).