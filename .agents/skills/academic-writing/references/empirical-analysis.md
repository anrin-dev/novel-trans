# Empirical Analysis Gates (Qualitative, Quantitative, Finance & ML)

Operational synthesis informed by Collis & Hussey (2014, Ch. 7–12). Quantitative finance, event-study, and ML hygiene standards below are skill-specific extensions, not claims from the textbook. Load for data analysis, results chapters, or empirical audits.

## 1. Module A — Qualitative Analysis (Collis & Hussey, Ch. 7–9)
- **Collection Protocol**: Document method (*interviews, focus groups, critical incident, diary, observation*), recruitment/case-selection logic, informed consent, and data-recording rules.
- **Three-Step Analytical Workflow**:
  1. *Data Reduction*: Transparent coding scheme (inductive, deductive, or hybrid) and memo trail.
  2. *Data Display*: Structured theme matrices, networks, or category tables linked to raw evidence.
  3. *Drawing & Verifying Conclusions*: Pattern checking, explicit search for negative cases/counterexamples, and reflexivity on researcher influence.
- **Approach Fit**: Distinguish *content analysis* (systematic coding/frequency), *discourse analysis* (language and power), and *grounded theory* (iterative theory generation).
- **Four Trustworthiness Criteria**: Audit **credibility**, **transferability**, **dependability**, and **confirmability**. Never force statistical hypotheses, representative sampling, or regression onto interpretivist qualitative studies.

## 2. Module B — Quantitative Foundations (Collis & Hussey, Ch. 10–12)
Inspect variable types, distributions, outliers, and missingness before choosing inferential tests:

| Scale of Measurement | Valid Summaries | Parametric Tests (Normality Met) | Non-Parametric Alternatives |
|---|---|---|---|
| **Nominal** | Counts, mode, proportions | — | Chi-square, Fisher's exact |
| **Ordinal** | Median, IQR, percentiles | — | Mann–Whitney U, Wilcoxon, Kruskal–Wallis, Spearman $\rho$ |
| **Interval / Ratio** | Mean, SD (or median/IQR if skewed) | $t$-tests, ANOVA, Pearson $r$, OLS / GLM | Non-parametric equivalents or robust/bootstrap inference |

- **Diagnostic Checklist**: Document sampling frame, response/attrition rates, reliability (e.g., internal consistency) vs. validity (construct/internal/external), and model assumptions for correlation, factor analysis, linear regression, and time series.
- **Inference Discipline**: Report effect sizes, uncertainty (SEs/CIs), sample size $N$, and assumption tests; separate statistical significance from practical/economic importance and correlation from causation.

## 3. Module C — Quantitative Finance, Event Studies & ML Hygiene (Skill Extension)
### Bias & Integrity Checklist (`PASS / FLAG`)
- [ ] **Point-in-Time Availability**: Earnings/announcement timestamps and accounting inputs reflect true public availability (zero **look-ahead bias**).
- [ ] **Sample Integrity**: Account for delistings (**survivorship bias**), corporate actions, overlapping events, and missing entry/exit prices.
- [ ] **Event Study Specification**: Define universe, estimation window, event window, expected-return model, CAR/BHAR aggregation, and SUE construction before testing.
- [ ] **Investability & Costs**: Account for liquidity filters, bid-ask spreads, transaction costs, and matched benchmarks before discussing economic tradability.
- [ ] **ML Experimental Hygiene**: Enforce time-ordered splits, train-only preprocessing (zero **data leakage**), comparable samples/benchmarks, holdout evaluation, and documented seeds/data versions.
- [ ] **Execution Fidelity**: Never invent numbers, fill missing cells, or claim a model/test ran without logs or observed output; report null/negative results and missing arms candidly.

### Regression & Event-Study Table Reporting Standard
Every econometric or event-study table must report:
- Consistent significance markers defined in the table note (e.g., `* p < 0.10, ** p < 0.05, *** p < 0.01`).
- Standard-error estimation method explicitly stated (e.g., firm/time **clustered SEs** or **Newey–West** HAC for panel/time-series dependence).
- Economic magnitude interpreted in natural units (e.g., percentage points, basis points, or 1-SD shock), never $p$-values alone.
- Sample size $N$, adjusted $R^2$ (or fit metric), estimation/event windows, control-variable flags, and self-contained table notes.
