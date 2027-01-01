# academic-writing v3.0.0 — Full Operational Edition

A unified, lightweight, Markdown-only agent skill for academic writing, editing, and critical review—covering essays, research proposals, literature reviews, master's theses, quantitative finance empirical research, rewrites, rubric reviews, and bilingual English/Vietnamese manuscripts.

**Zero runtime dependencies. Zero paid APIs. Zero external uploads.**

## Highlights

- **True Progressive Disclosure**: A compact `SKILL.md` core router (~1,500 words) conditionally loads only 1–3 task-relevant modules from `references/` per session.
- **Full Five-Book Operationalization**: Converts five foundational texts (Collis & Hussey 2014; Booth et al. 2016; Sword 2012; Graff & Birkenstein 2024; Schimel 2012) into scannable tables, checklists, and workflows—not high-level slogans.
- **Standardized Planning & Audit Templates**: Includes 5 Markdown working matrices (`Claim–Evidence–Warrant Map`, `Literature Synthesis Matrix`, `Research Alignment Record`, `Rubric Audit Report`, `Revision Change Log`) kept strictly outside submission-ready prose.
- **Quantitative Finance & Empirical Rigor**: Covers qualitative trustworthiness, quantitative scale-to-test mapping, PEAD/SUE/CAR event studies, bias hygiene (`point-in-time`, `look-ahead`, `survivorship`, `data leakage`), and econometric table standards.
- **Vietnamese Academic Style**: Dedicated bilingual guide preventing *translationese* and enforcing a 3-tier terminology policy.
- **Transparent AI Collaboration & Integrity**: Zero fabricated citations/DOIs/numbers (`UNVERIFIED` flagged outside prose), anti-detector-gaming stance, and *Reveal, Don't Conceal* bot-draft auditing.

## Repository Structure (16 Files)

```text
academic-writing/
├── SKILL.md                                   # Core router, workflow & guardrails
├── README.md
├── CHANGELOG.md
├── LICENSE                                    # MIT
├── sources.md                                 # 5 textbooks + v1 historical attribution
├── references/
│   ├── research-design.md                     # 4-axis classification, paradigms, 7-point proposal gate
│   ├── literature-review.md                   # Search checklist, access tags, thematic synthesis
│   ├── empirical-analysis.md                  # Qualitative, quantitative, quant finance & ML hygiene
│   ├── thesis-examiner.md                     # Degree levels, rubrics, visuals, troubleshooting, chunking
│   ├── argument-and-conversation.md           # Condition+Cost, 5-part argument, They Say/I Say, AI Ch. 19
│   ├── scientific-narrative-and-style.md      # OCAR/ABDCE/LDR/LD, Topic/Stress, 4-pass editing, limitations
│   ├── templates.md                           # 5 standardized planning & audit matrices
│   └── vietnamese-academic-style.md           # Anti-translationese & 3-tier bilingual terminology
└── tests/
    ├── acceptance.md                          # 18 behavioral test cases (TC-01 to TC-18)
    ├── structural-checks.md                   # 8 zero-API static checks (SC-01 to SC-08)
    └── host-compatibility.md                  # Cross-host verification log (5 hosts)
```

## Installation and Safe Updates

Clone into the skill directory recognized by your host (common roots: `~/.agents/skills`, `~/.claude/skills`, `~/.hermes/skills`; Orca uses the underlying agent's discovery):

```bash
git clone https://github.com/Tiger6222/academic-writing-skill.git ~/.agents/skills/academic-writing
git -C ~/.agents/skills/academic-writing pull --ff-only
```

Preserve local edits and never force-reset. For rollback, inspect `git log` and check out a prior tag (e.g., `v2.1.0` or commit `8e9a932e39`).

## Verification

1. Run all 8 zero-API static checks in [tests/structural-checks.md](tests/structural-checks.md).
2. Run the 18 behavioral cases in [tests/acceptance.md](tests/acceptance.md) on your host and record results in [tests/host-compatibility.md](tests/host-compatibility.md).

## Usage Example

> Use `academic-writing` to review my quantitative finance thesis proposal against the attached rubric, audit citations and identification limits, and improve clarity without changing my numbers.

## Attribution & License

See [sources.md](sources.md) for full textbook and historical repository attribution. Licensed under the MIT License — see [LICENSE](LICENSE).
