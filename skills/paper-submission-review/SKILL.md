---
name: paper-submission-review
description: >-
  Comprehensive pre-submission and manuscript review workflow for academic papers
  across 6 dimensions: terminology & math symbol consistency, citation verification
  & cross-references, numerical & plot consistency, submission portal alignment,
  formatting/double-blind anonymity, and LLM defensive-wording & AI-residue scrubbing.
  Use when the user asks to review, proofread, check, or audit a paper, LaTeX/BibTeX
  project, compiled PDF, supplementary zip, or submission metadata before submission
  or revision (e.g., "论文审查", "投稿前检查", "双盲检查", "参考文献核验", "清理AI痕迹").
---

# Academic Paper Pre-Submission Review (`paper-submission-review`)

A structured, evidence-backed review workflow covering **text/symbol consistency**, **citation integrity**, **data/plot consistency**, **submission portal alignment**, **formatting & double-blind anonymity**, and **LLM hygiene**.

> **Core Principle**: Never assume a check passed without inspecting the file, running the script, or verifying citations online. Mark unverified external items explicitly as `UNVERIFIED` or `NEEDS_USER_CONFIRMATION`.

---

## Workflow Overview

Execute the review in **4 sequential phases** (skip only phases whose inputs are absent, and explicitly state what was skipped):

1. **Phase 0 — Context & Venue Rules**: Confirm review mode, limits, deadlines, and policies.
2. **Phase 1 — Automated Technical & Hygiene Scan**: Run [`audit_paper.py`](./scripts/audit_paper.py) on source/PDF/images/archives.
3. **Phase 2 — Deep Semantic, Citation & Visual Audit**: Read prose, verify references online, recompute data deltas, and visually inspect rendered pages/figures.
4. **Phase 3 — Severity-Graded Report & Remediation**: Output actionable findings (`Blocker` / `Warning` / `Confirm`) with exact locations and fixes.

---

## Phase 0: Context & Venue Rules Confirmation

Check if the user or project already specifies these venue parameters; if missing, track them as `Confirm` items (ask upfront only when blocking formatting/anonymity decisions):

- **Review Mode**: Double-blind, single-blind, or camera-ready?
- **Page Limit & Counting Rules**: Main-body page limit? Do References and/or Appendix count toward the limit?
- **Deadlines**: Exact submission cutoff (including timezone, e.g., AoE) for Abstract, Full Paper, Appendix, and Supplementary Material.
- **Venue Policies**:
  - Is an **LLM usage disclosure** required (section or submission form)?
  - Are **code repository links** allowed during review (banned / anonymous-only like `anonymous.4open.science` / allowed)?
- **Submission Portal Metadata** (if provided): Portal Title, Abstract, Author order, Corresponding author, and Email addresses.

---

## Phase 1: Automated Technical & Hygiene Scan

Run the read-only auditor [`audit_paper.py`](./scripts/audit_paper.py) from the skill's `scripts/` folder against the target directory or file(s):

```powershell
python "<skill_dir>/scripts/audit_paper.py" "<target_path>" --render-dir "<scratch_dir>/rendered_pages"
```

Optional flags:
- `--anonymity-terms "Author Name,Lab Name,University,github_user"` — explicitly check custom author/affiliation leaks.
- `--format json` — machine-readable output when aggregating large projects.
- `--max-render-pages 20` — cap rendered PNG pages for visual inspection.

Inspect the script report across all automated checks:
- **LaTeX / Markdown Source**:
  - Unprotected review flags (`\iclrfinalcopy`, `\cvprfinalcopy`, `[final]` vs `[review]`), `\author`, `\thanks`, `\acks`.
  - AI/LLM residue & leftover review marks in both prose and `%` comments (`codex`, `chatgpt`, `openai`, `claude`, `gemini`, `antigravity`, `copilot`, `TODO`, `FIXME`, `\textcolor{red}`, `\hl`).
  - Defensive/evasive hedging & AI contrast patterns (`不能证明`, `不足以证明`, `不能据此`, `不意味着`, `不代表`, `不等于`, `更准确地说`, `不是……而是……`, `does not prove`, `does not necessarily mean`, etc.).
  - Caption placement (`table` `\caption` must precede `tabular`; `figure` `\caption` must follow `\includegraphics`/diagram).
  - Cross-reference integrity (`\label` vs `\ref`, unreferenced figures/tables, hardcoded `Figure 3` / `Table 2`, mixed `Figure`/`Fig.`).
  - Proper-noun / model / dataset spelling variants (case/hyphen drift) and math symbol style variants (`$X$` vs `$\mathbf{X}$` vs `$\mathcal{X}$`).
  - Table column decimal-precision consistency.
- **BibTeX (`.bib`)**:
  - Missing required fields (`author`, `title`, `booktitle`/`journal`, `year`, `volume`/`pages`), duplicate titles/keys/DOIs, unprotected uppercase acronyms in `{title}`, unused `.bib` keys, missing `\cite` targets, inconsistent `pages` dashes (`--` vs `-`), `and others` truncation.
- **PDF & Images & Supplementary ZIP**:
  - Total pages, estimated `References` / `Appendix` start pages.
  - PDF Info + XMP metadata + annotations for author/institution/AI-tool traces.
  - Double-blind leaks (emails, non-anonymous GitHub/Drive URLs, local machine paths, PNG/JPEG/SVG embedded EXIF/XMP/tEXt/author tags, `.git`/`.DS_Store`/paths inside `.zip`).
  - Citation-to-float page distance (`float_page - cite_page > 1` or out-of-order appearance).
  - Embedded raster image dimensions & effective DPI (flagging low-DPI figures or rasterized plots that should be vector PDF/SVG/EPS).

---

## Phase 2: Deep Semantic, Citation & Visual Audit

Load [`checklist-full.md`](./references/checklist-full.md) and [`llm-and-anonymity-patterns.md`](./references/llm-and-anonymity-patterns.md) as needed. Perform the semantic and visual checks that cannot be decided by regex alone:

### 1. Text & Symbol Consistency
- **Terminology**: Verify each core concept keeps a single canonical term from Abstract to Conclusion (no silent synonym switching).
- **Math Notation & Styling**: Build a quick symbol inventory; ensure variables are defined before first use, never overloaded without explicit redefinition, and keep uniform font/bold/italic/hat/subscript conventions across equations, prose, tables, and figure graphics.
- **Proper Nouns**: Standardize capitalization, hyphens, and spaces for all models, datasets, metrics, and baselines.

### 2. Citation Integrity & Verification
- **Anti-Hallucination Web Audit**: Use web search (`search_web`) to verify bibliography entries—prioritizing recently added, unfamiliar, or LLM-drafted citations—checking that **authors, title, venue, year, volume/pages** actually match a real paper AND that the cited work genuinely supports the sentence's claim.
- **Reference Style & Placement**: Verify uniform citation/bibliography formatting and confirm figures/tables appear promptly near their first discussion in the narrative.

### 3. Data, Metrics & Experimental Integrity
- **Delta & Direction Check**: Recompute every reported improvement/drop (`+Δ`, `-Δ`, relative `%` vs percentage points `pp`) against table/plot values; verify `↑`/`↓` metric direction and bold/underline best-result highlights.
- **Cross-Modal Value Match**: Confirm identical metric values across **Abstract**, **Main Text**, **Tables**, **Appendix**, and **Figure labels/curves** (catch stale numbers).
- **Experimental Settings & Outliers**: Check hyperparameter consistency (LR, batch size, epochs, seeds, splits, compute) and flag suspicious anomalies under identical experimental conditions.

### 4. Visual Inspection of Rendered Figures & Pages
Use `read_file` on the PNG pages rendered by `--render-dir` (or raw image assets) to check:
- **Caption layout**: Table captions above tables; figure captions below figures.
- **Plot completeness**: Axis labels, physical units (`ms`, `GB`, `%`, `dB`, etc.), unambiguous legends, error-bar definitions.
- **Typography & Aesthetics**: Vector sharpness, readable font sizes harmonized with body text, unified color palette and line styles across the whole paper.
- **Visual Anonymity**: No university logos, slide watermarks, UI usernames, browser bookmarks, or author links inside screenshots/diagrams.

### 5. Submission Portal & LLM Hygiene
- **Portal Alignment**: Diff portal Title and Abstract against the PDF/LaTeX version (including plain-text math rendering), and verify author order, affiliations, corresponding author, and emails.
- **Defensive Wording & AI Scrubbing**: Inspect flagged hedging phrases (`不能证明`, `不意味着`, `does not prove`, etc.)—replace evasive disclaimers with either evidence-backed claims or precise scientific scope conditions. Remove all AI/Codex traces and strip file metadata.
  - If PDF or PNG metadata needs cleaning, run [`clean_pdf_metadata.py`](./scripts/clean_pdf_metadata.py) (writes to a safe output copy by default) and re-run `audit_paper.py` to confirm clean output.

---

## Phase 3: Output Report Format

Present the audit results concisely using this structure:

1. **Audit Scope & Summary Table**: Files inspected, page counts, counts of `Blocker` / `Warning` / `Confirm` items.
2. **🔴 Blockers (Must Fix Before Submission)**: Exact `file:line` or `PDF p.X`, issue description, evidence snippet, and concrete fix.
3. **🟡 Warnings (Recommended Fixes)**: Grouped by the 6 checklist categories.
4. **🟢 Venue & Portal Confirmation Checklist**: Interactive sign-off items (deadlines, page-counting rule, LLM statement, code URL policy, portal Title/Abstract/Author check).
5. **Verification Status**: Explicitly state which checks ran automatically, which citations were verified online vs left `UNVERIFIED`, and which pages/figures were visually inspected.
