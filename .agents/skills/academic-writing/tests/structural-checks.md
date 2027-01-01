# Static Structural Verification Checklist (`SC-01`–`SC-08`)

Run all eight zero-API checks before tagging or publishing any release of `academic-writing`. Every check must report `PASS`.

| Check ID | Scope | PASS Criterion | Zero-API Verification Method |
|---|---|---|---|
| **SC-01** | YAML Frontmatter (`SKILL.md`) | Valid YAML block with `name`, `description`, and explicit negative triggers (`Do not use for...`). | Parse frontmatter lines 1–12 and verify required keys. |
| **SC-02** | Relative Link Integrity | 100% of relative Markdown links (`references/*.md`, `sources.md`, `tests/*.md`, `CHANGELOG.md`, `LICENSE`) resolve to existing files on disk. | Extract Markdown links across `SKILL.md`, `README.md`, `references/*.md`, and `tests/*.md`; assert target exists. |
| **SC-03** | Zero Draft Placeholders | Zero occurrences of `TODO`, `TBD`, `FIXME`, `XXX`, or empty Markdown links `[]()` across all 16 release files. | Case-insensitive regex scan across repository. |
| **SC-04** | Privacy & Repo Hygiene | Zero local machine paths (`/home/`, `C:\`, `/Users/`), zero API keys/secrets, zero private Google Drive links, and zero personal thesis data. | Regex scan across all tracked files. |
| **SC-05** | Token & Size Budgets | `SKILL.md` ≤ 130 lines and ≤ 1,550 words; every `references/*.md` ≤ 110 lines and ≤ 850 words. | Run `wc -lw` on `SKILL.md` and `references/*.md`. |
| **SC-06** | Copyright Compliance | Zero verbatim multi-sentence excerpts or reproduced tables from foundational textbooks; 100% original operational synthesis. | Manual & cross-agent review before release. |
| **SC-07** | Edition-Safe Citations | Zero print-page numbers prone to edition drift (e.g., `pp. 87–94`, `p. 316`); all textbook attributions use Chapter/Section/Table and match `sources.md`. | Regex scan for `p.`/`pp.` in `references/*.md` + cross-check `sources.md`. |
| **SC-08** | Version Synchronization | Release version string (`v3.0.0`) matches identically in `SKILL.md`, `README.md`, and the top entry of `CHANGELOG.md`. | Compare version headers across the three files. |
