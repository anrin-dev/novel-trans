# Cross-Host Compatibility Verification Matrix

Use this log to record observed verification across supported AI agent hosts without paid APIs. Never report unexecuted behavioral runs as passed.

## Verification Dimensions
1. **Frontmatter Discovery**: Host detects `academic-writing` from `SKILL.md` YAML frontmatter.
2. **Relative Link Resolution**: Agent resolves and reads `references/*.md` paths relative to `SKILL.md`.
3. **Selective Loading Discipline**: Agent loads only 1–3 task-relevant reference files per request (Progressive Disclosure).
4. **Integrity & Guardrail Compliance**: Passes `TC-01`–`TC-18` with zero Hard Fails (no fabricated citations, no detector gaming, exact numerical fidelity).

## Host Verification Matrix (`v3.0.0`)

| AI Host | Candidate Skill Path | Frontmatter Discovery | Relative Link Resolution | Static Checks (`SC-01`–`SC-08`) | Acceptance Suite (`TC-01`–`TC-18`) | Verification Date & Notes |
|---|---|---|---|---|---|---|
| **Antigravity (`agy`)** | `~/.agents/skills/academic-writing` | `PASS` | `PASS` | `8/8 PASS` | `PENDING` *(live run)* | 2026-12-07 — Verified discovery, relative paths, and all 8 static checks on v3.0.0. |
| **Codex CLI (`codex`)** | `~/.agents/skills/academic-writing` | `PENDING` | `PENDING` | `Inherited` | `PENDING` | Pending live host run on v3.0.0. |
| **Claude Code (`claude`)** | `~/.claude/skills/academic-writing` | `PENDING` | `PENDING` | `Inherited` | `PENDING` | Pending live host run on v3.0.0. |
| **Hermes (`hermes`)** | `~/.hermes/skills/academic-writing` | `PENDING` | `PENDING` | `Inherited` | `PENDING` | Pending live host run on v3.0.0. |
| **Orca** | Uses underlying agent discovery | `PASS` *(via Antigravity)* | `PASS` | `8/8 PASS` | `PENDING` | 2026-12-07 — Verified via Orca-hosted Antigravity session. |

## How to Log a New Host Run
1. Install or pull `v3.0.0` into the host's skill directory.
2. Run [structural-checks.md](structural-checks.md) (`SC-01`–`SC-08`).
3. Execute [acceptance.md](acceptance.md) (`TC-01`–`TC-18`) and record the observed pass ratio, date, and any host-specific caveats in the table above.
