#!/usr/bin/env python3
"""Read-only academic paper pre-submission auditor for LaTeX, BibTeX, PDF, images, and ZIP archives."""

from __future__ import annotations

import argparse
import collections
import dataclasses
import json
import os
import re
import struct
import sys
import zipfile
import zlib
from pathlib import Path
from typing import Iterable

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

try:
    import pypdf
except ImportError:
    pypdf = None


SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "build",
    "dist",
}

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".svg", ".eps", ".pdf"}
RASTER_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif", ".webp"}
VECTOR_EXTS = {".pdf", ".eps", ".svg"}

AI_STRICT_PATTERNS = [
    r"\bcodex\b",
    r"\bantigravity\b",
    r"\bwindsurf\b",
    r"\bcursor\b",
    r"\bcopilot\b",
    r"\bas an ai\b",
    r"\bas a language model\b",
    r"\bllm[- ]generated\b",
    r"\bai[- ]generated\b",
    r"\bhere is (?:a|the) revised\b",
    r"\bsure,\s*i can\b",
    r"\bcertainly!\b",
]

AI_MODEL_NAMES = [
    r"\bopenai\b",
    r"\bchatgpt\b",
    r"\bgpt-[345]o?\b",
    r"\bclaude\b",
    r"\banthropic\b",
    r"\bgemini\b",
    r"\bdeepseek\b",
    r"\bqwen\b",
    r"\bkimi\b",
]

PLACEHOLDER_PATTERNS = [
    r"\bTODO\b",
    r"\bFIXME\b",
    r"\bXXX\b",
    r"\bCHECKME\b",
    r"\bTBD\b",
    r"\?\?\?",
    r"\\textcolor\{(?:red|blue|magenta|orange)\}",
    r"\\color\{(?:red|blue|magenta|orange)\}",
    r"\\(?:hl|sout|todo)\{",
]

HEDGING_PATTERNS = [
    # ZH: 弱化证明与说明效力
    ("ZH", r"并不能(?:直接)?证明|不足以证明|不能完全证明|不完全证明|无法证明|只能证明|不能证明|不证明"),
    ("ZH", r"并不能说明|不足以说明|不能完全说明|无法说明|只能说明|不能说明"),
    # ZH: 逃避判断与定论
    ("ZH", r"不能确定|不能确认|不能断定|不能断言|不能认定|尚不能|不一定|不完全"),
    # ZH: 切断推论与等价关系
    ("ZH", r"并不意味着|不意味着|并不代表|不代表|不等同于|不等于|不构成|不必然"),
    ("ZH", r"不能推出|不能据此|不能视为|不能当作|不能把|不能简单"),
    # ZH: 单一证据苛责与免责承诺
    ("ZH", r"不能仅凭|不能只凭|不能仅靠|不能仅看|不能只看|不能做"),
    ("ZH", r"不能保证|不保证|不能承诺|不是说|尚不完全清楚"),
    ("ZH", r"可能在一定程度上|或许可以"),
    # ZH: LLM 标志性纠偏转折句式
    ("ZH", r"更准确地说|(?:不是|并非)[^。；！？\n]{1,28}而是"),
    # EN: Defensive & weak-conclusion hedges
    ("EN", r"\b(?:does not|cannot|can't)\s+prove\b|\binsufficient to prove\b"),
    ("EN", r"\bdoes not necessarily (?:mean|imply)\b|\bdoes not equate to\b"),
    ("EN", r"\b(?:cannot|does not) guarantee\b|\bcannot be taken as\b"),
    ("EN", r"\bmight potentially\b|\bmerely suggests\b|\bonly shows that\b"),
    ("EN", r"\bto some extent\b|\bcannot (?:be )?(?:completely )?rule(?:d)? out\b"),
    ("EN", r"\bbeyond the scope of this work\b"),
]

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
URL_RE = re.compile(r"https?://[^\s\}\)\]>\"']+")
LOCAL_PATH_RE = re.compile(
    r"(?:[A-Za-z]:\\Users\\[^\s\"'<>|]+|/Users/[A-Za-z0-9._-]+(?:/[^\s\"'<>]*)?|/home/[A-Za-z0-9._-]+(?:/[^\s\"'<>]*)?)"
)
NON_ANON_HOST_RE = re.compile(
    r"(?:github\.com|gitlab\.com|gitee\.com|huggingface\.co|drive\.google\.com|dropbox\.com|bitbucket\.org)",
    re.IGNORECASE,
)

PROPER_NOUN_COMMON_SKIP = {
    "Table",
    "Figure",
    "Section",
    "Equation",
    "Appendix",
    "Algorithm",
    "Theorem",
    "Lemma",
    "Proposition",
    "Corollary",
    "Definition",
    "Proof",
    "Abstract",
    "Introduction",
    "Conclusion",
    "Conclusions",
    "References",
    "Method",
    "Methods",
    "Experiments",
    "Results",
    "Discussion",
    "Acknowledgments",
    "Acknowledgements",
    "Related",
    "However",
    "Therefore",
    "Moreover",
    "Furthermore",
    "Additionally",
    "Specifically",
    "Meanwhile",
    "Notably",
    "Finally",
    "First",
    "Second",
    "Third",
    "Overall",
    "Although",
    "Because",
    "Since",
    "While",
    "Where",
    "When",
    "Using",
    "Given",
    "Here",
    "Note",
    "Both",
    "Each",
    "Many",
    "Some",
    "Such",
    "These",
    "Those",
    "This",
    "That",
    "With",
    "From",
    "Into",
    "Over",
    "Under",
    "After",
    "Before",
    "During",
    "Across",
    "Between",
    "Among",
    "Through",
    "Without",
    "Within",
    "True",
    "False",
    "None",
}

COMMON_ACRONYMS_IN_TITLES = {
    "AI",
    "ML",
    "DL",
    "NLP",
    "CV",
    "LLM",
    "LLMs",
    "VLM",
    "VLMs",
    "CNN",
    "CNNs",
    "RNN",
    "RNNs",
    "GNN",
    "GNNs",
    "GAN",
    "GANs",
    "VAE",
    "ViT",
    "BERT",
    "GPT",
    "CLIP",
    "SAM",
    "NeRF",
    "RGB",
    "RGBD",
    "MRI",
    "CT",
    "PET",
    "EEG",
    "ECG",
    "3D",
    "2D",
    "4D",
    "6D",
    "SLAM",
    "OCR",
    "VQA",
    "RL",
    "DRL",
    "MDP",
    "SGD",
    "GPU",
    "CPU",
    "IoT",
    "DNA",
    "RNA",
    "COVID",
    "LSTM",
    "GRU",
    "MLP",
    "SVM",
    "PCA",
    "KAN",
    "ODE",
    "PDE",
    "SDE",
    "IEEE",
    "ACM",
    "CVPR",
    "ICCV",
    "ECCV",
    "NeurIPS",
    "ICML",
    "ICLR",
    "AAAI",
    "IJCAI",
    "ACL",
    "EMNLP",
    "MICCAI",
}


@dataclasses.dataclass
class Finding:
    """Single audit observation tied to a checklist check ID."""

    severity: str  # blocker | warning | info
    category: str  # TXT | CIT | DAT | FMT | LLM
    check_id: str
    location: str
    message: str
    evidence: str = ""


def read_text_safe(path: Path) -> str:
    """Read text file trying UTF-8, UTF-8-SIG, GB18030, and Latin-1."""
    data = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def truncate(text: str, limit: int = 120) -> str:
    """Collapse whitespace and truncate snippet for concise reports."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 3] + "..."


def split_tex_line(line: str) -> tuple[str, str]:
    """Split a LaTeX line into (code, comment) respecting escaped \\%."""
    i = 0
    while i < len(line):
        idx = line.find("%", i)
        if idx == -1:
            return line, ""
        bs = 0
        j = idx - 1
        while j >= 0 and line[j] == "\\":
            bs += 1
            j -= 1
        if bs % 2 == 0:
            return line[:idx], line[idx + 1 :]
        i = idx + 1
    return line, ""


def strip_tex_comments(text: str) -> str:
    """Return LaTeX source with comments stripped while preserving line count."""
    return "\n".join(split_tex_line(line)[0] for line in text.splitlines())


def discover_targets(inputs: list[Path]) -> dict[str, list[Path]]:
    """Collect .tex, .bib, .pdf, .md, image, and .zip files from target paths."""
    buckets: dict[str, list[Path]] = {
        "tex": [],
        "bib": [],
        "pdf": [],
        "md": [],
        "images": [],
        "zip": [],
    }
    seen: set[Path] = set()

    def register(p: Path) -> None:
        resolved = p.resolve()
        if resolved in seen or not resolved.is_file():
            return
        seen.add(resolved)
        ext = resolved.suffix.lower()
        if ext == ".tex":
            buckets["tex"].append(resolved)
        elif ext == ".bib":
            buckets["bib"].append(resolved)
        elif ext == ".pdf":
            buckets["pdf"].append(resolved)
        elif ext == ".md":
            buckets["md"].append(resolved)
        elif ext == ".zip":
            buckets["zip"].append(resolved)
        elif ext in RASTER_EXTS or ext in {".svg", ".eps"}:
            buckets["images"].append(resolved)

    for item in inputs:
        if item.is_file():
            register(item)
        elif item.is_dir():
            for root, dirs, files in os.walk(item):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
                for fname in sorted(files):
                    register(Path(root) / fname)

    return buckets


def scan_common_text_patterns(
    text: str,
    source_label: str,
    anonymity_terms: list[str],
    findings: list[Finding],
    is_comment_or_meta: bool = False,
) -> None:
    """Scan text lines for emails, URLs, local paths, AI traces, placeholders, and hedging."""
    lines = text.splitlines()
    for idx, line in enumerate(lines, start=1):
        loc = f"{source_label}:{idx}"

        for match in EMAIL_RE.finditer(line):
            findings.append(
                Finding(
                    "warning",
                    "FMT",
                    "FMT-04",
                    loc,
                    "Email address found (verify double-blind removal).",
                    match.group(0),
                )
            )

        for match in LOCAL_PATH_RE.finditer(line):
            findings.append(
                Finding(
                    "blocker",
                    "FMT",
                    "FMT-04",
                    loc,
                    "Local filesystem username/path leaked.",
                    truncate(match.group(0)),
                )
            )

        for match in URL_RE.finditer(line):
            url = match.group(0)
            if "anonymous.4open.science" in url.lower():
                findings.append(
                    Finding(
                        "info",
                        "FMT",
                        "FMT-07",
                        loc,
                        "Anonymous code link present (confirm venue allows anonymous repo links).",
                        truncate(url),
                    )
                )
            elif NON_ANON_HOST_RE.search(url):
                findings.append(
                    Finding(
                        "warning",
                        "FMT",
                        "FMT-04",
                        loc,
                        "Non-anonymous repository/cloud URL found (check double-blind & code-link policy).",
                        truncate(url),
                    )
                )

        for term in anonymity_terms:
            if term and re.search(re.escape(term), line, re.IGNORECASE):
                findings.append(
                    Finding(
                        "blocker",
                        "FMT",
                        "FMT-04",
                        loc,
                        f"Matched anonymity term '{term}'.",
                        truncate(line),
                    )
                )

        for pat in AI_STRICT_PATTERNS:
            if re.search(pat, line, re.IGNORECASE):
                sev = "blocker" if is_comment_or_meta else "warning"
                findings.append(
                    Finding(
                        sev,
                        "LLM",
                        "LLM-02",
                        loc,
                        "Potential AI/Codex/assistant marker detected.",
                        truncate(line),
                    )
                )
                break

        if is_comment_or_meta:
            for pat in AI_MODEL_NAMES:
                if re.search(pat, line, re.IGNORECASE):
                    findings.append(
                        Finding(
                            "blocker",
                            "LLM",
                            "LLM-02",
                            loc,
                            "AI model/tool name left in comment or metadata.",
                            truncate(line),
                        )
                    )
                    break

        for pat in PLACEHOLDER_PATTERNS:
            if re.search(pat, line):
                findings.append(
                    Finding(
                        "blocker",
                        "LLM",
                        "LLM-02",
                        loc,
                        "Unresolved placeholder or review/highlight macro left in source.",
                        truncate(line),
                    )
                )
                break

        if not is_comment_or_meta:
            matched_hedges: list[str] = []
            matched_langs: set[str] = set()
            for lang, pat in HEDGING_PATTERNS:
                for m in re.finditer(pat, line, re.IGNORECASE):
                    phrase = truncate(m.group(0), 40)
                    if phrase not in matched_hedges:
                        matched_hedges.append(phrase)
                        matched_langs.add(lang)
            if matched_hedges:
                lang_tag = "/".join(sorted(matched_langs))
                findings.append(
                    Finding(
                        "warning",
                        "LLM",
                        "LLM-01",
                        loc,
                        f"Defensive/weak hedging phrase ({lang_tag}) found: {', '.join(repr(p) for p in matched_hedges)}. Verify rigor.",
                        truncate(line),
                    )
                )


def find_closing_brace(text: str, open_idx: int) -> int:
    """Return index of matching '}' for '{' at open_idx, or -1 if unmatched."""
    depth = 0
    i = open_idx
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def audit_tex_environments_and_refs(
    tex_files: list[Path],
    base_dir: Path,
    findings: list[Finding],
) -> tuple[set[str], dict[str, list[str]]]:
    """Check LaTeX float captions, labels/refs, graphics formats, math symbols, proper nouns, and tables."""
    labels: dict[str, tuple[str, str]] = {}  # key -> (env_type, location)
    refs: list[tuple[str, str]] = []  # (key, location)
    cite_keys: set[str] = set()
    proper_variants: dict[str, dict[str, list[str]]] = collections.defaultdict(
        lambda: collections.defaultdict(list)
    )
    math_styles: dict[str, dict[str, int]] = collections.defaultdict(collections.Counter)
    fig_word_styles: dict[str, int] = collections.Counter()
    tab_word_styles: dict[str, int] = collections.Counter()

    float_block_re = re.compile(
        r"\\begin\{(figure\*?|table\*?)\}(.*?)\\end\{\1\}",
        re.DOTALL,
    )
    tabular_block_re = re.compile(
        r"\\begin\{(tabular\*?|tabularx|longtable|tabulary)\}(?:\[[^\]]*\])?(?:\{[^}]*\})?(.*?)\\end\{\1\}",
        re.DOTALL,
    )
    label_re = re.compile(r"\\label\{([^}]+)\}")
    ref_re = re.compile(r"\\(?:auto|c|C|eq|page)?ref\*?\{([^}]+)\}")
    cite_re = re.compile(r"\\(?:[a-zA-Z]*cite[a-zA-Z]*)\*?(?:\[[^\]]*\])*\{([^}]+)\}")
    incl_re = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}")
    hardcoded_ref_re = re.compile(
        r"(?:\b(Figure|Fig\.|Table|Tab\.|Equation|Eq\.)\s+(\d+)\b|(图|表|式)\s*(\d+))(?!\s*(?:~|\\ref|\\eqref|\\autoref|\\cref))"
    )
    author_flag_re = re.compile(
        r"\\(?:iclrfinalcopy|cvprfinalcopy|eccvfinalcopy|author|affiliation|email|acks)\b|\\usepackage\[[^\]]*\bfinal\b[^\]]*\]"
    )

    for tex_path in tex_files:
        raw = read_text_safe(tex_path)
        rel = str(tex_path.relative_to(base_dir)) if tex_path.is_relative_to(base_dir) else tex_path.name
        code = strip_tex_comments(raw)
        lines = code.splitlines()

        # Check author / final flags
        for idx, line in enumerate(lines, start=1):
            if author_flag_re.search(line):
                findings.append(
                    Finding(
                        "info",
                        "FMT",
                        "FMT-04",
                        f"{rel}:{idx}",
                        "Author/final-mode macro found (verify disabled for double-blind submission).",
                        truncate(line),
                    )
                )

            for m in hardcoded_ref_re.finditer(line):
                findings.append(
                    Finding(
                        "warning",
                        "CIT",
                        "CIT-03",
                        f"{rel}:{idx}",
                        f"Hardcoded reference '{m.group(0)}' without \\ref/\\cref.",
                        truncate(line),
                    )
                )

            for m in re.finditer(r"\b(Figure|Fig\.)\b", line):
                fig_word_styles[m.group(1)] += 1
            for m in re.finditer(r"\b(Table|Tab\.)\b", line):
                tab_word_styles[m.group(1)] += 1

        # Float blocks & caption placement
        for m in float_block_re.finditer(code):
            env = m.group(1).rstrip("*")
            body = m.group(2)
            start_line = code[: m.start()].count("\n") + 1

            cap_m = re.search(r"\\caption(?:\[[^\]]*\])?\{", body)
            if not cap_m:
                findings.append(
                    Finding(
                        "warning",
                        "FMT",
                        "FMT-05",
                        f"{rel}:{start_line}",
                        f"{env} environment has no \\caption.",
                    )
                )
            else:
                if env == "table":
                    tab_m = re.search(r"\\begin\{(?:tabular\*?|tabularx|longtable|tabulary)\}", body)
                    if tab_m and cap_m.start() > tab_m.start():
                        cap_line = start_line + body[: cap_m.start()].count("\n")
                        findings.append(
                            Finding(
                                "warning",
                                "FMT",
                                "FMT-05",
                                f"{rel}:{cap_line}",
                                "Table caption appears BELOW table body (standard requires caption ABOVE table).",
                            )
                        )
                elif env == "figure":
                    gfx_m = re.search(
                        r"\\includegraphics|\\begin\{(?:tikzpicture|subfigure|minipage)\}", body
                    )
                    if gfx_m and cap_m.start() < gfx_m.start():
                        cap_line = start_line + body[: cap_m.start()].count("\n")
                        findings.append(
                            Finding(
                                "warning",
                                "FMT",
                                "FMT-05",
                                f"{rel}:{cap_line}",
                                "Figure caption appears ABOVE figure content (standard requires caption BELOW figure).",
                            )
                        )

            for lm in label_re.finditer(body):
                key = lm.group(1).strip()
                lbl_line = start_line + body[: lm.start()].count("\n")
                labels[key] = (env, f"{rel}:{lbl_line}")

        # Collect all labels (including equations/sections)
        for lm in label_re.finditer(code):
            key = lm.group(1).strip()
            if key not in labels:
                lbl_line = code[: lm.start()].count("\n") + 1
                labels[key] = ("other", f"{rel}:{lbl_line}")

        # Collect refs and cites
        for rm in ref_re.finditer(code):
            ref_line = code[: rm.start()].count("\n") + 1
            for k in rm.group(1).split(","):
                k = k.strip()
                if k:
                    refs.append((k, f"{rel}:{ref_line}"))

        for cm in cite_re.finditer(code):
            for k in cm.group(1).split(","):
                k = k.strip()
                if k:
                    cite_keys.add(k)

        # Graphics format audit
        for gm in incl_re.finditer(code):
            gfx_line = code[: gm.start()].count("\n") + 1
            raw_path = gm.group(1).strip()
            ext = Path(raw_path).suffix.lower()
            if not ext:
                for candidate_ext in (".pdf", ".eps", ".svg", ".png", ".jpg", ".jpeg"):
                    if (tex_path.parent / (raw_path + candidate_ext)).exists() or (
                        base_dir / (raw_path + candidate_ext)
                    ).exists():
                        ext = candidate_ext
                        break
            if ext in RASTER_EXTS:
                chart_hint = bool(
                    re.search(
                        r"(?:plot|curve|chart|ablation|arch|pipeline|overview|framework|diagram|bar|line|loss|acc)",
                        raw_path,
                        re.IGNORECASE,
                    )
                )
                msg = (
                    f"Raster image '{raw_path}' used where filename suggests chart/diagram; prefer vector PDF/SVG/EPS."
                    if chart_hint
                    else f"Raster image '{raw_path}' included (confirm high DPI and whether vector format is preferable)."
                )
                findings.append(
                    Finding("warning" if chart_hint else "info", "FMT", "FMT-06", f"{rel}:{gfx_line}", msg)
                )

        # Table decimal precision audit
        for tm in tabular_block_re.finditer(code):
            t_start = code[: tm.start()].count("\n") + 1
            tbody = tm.group(2)
            col_decimals: dict[int, list[tuple[int, str]]] = collections.defaultdict(list)
            for row_raw in tbody.split(r"\\"):
                row = re.sub(r"\\(?:toprule|midrule|bottomrule|hline|cline\{[^}]*\}|cmidrule(?:\([^)]*\))?\{[^}]*\})", "", row_raw).strip()
                if not row or r"\multicolumn" in row:
                    continue
                cells = row.split("&")
                for col_idx, cell in enumerate(cells):
                    cleaned = re.sub(r"\$?\\pm\s*[0-9.]+\$?", "", cell)
                    cleaned = re.sub(r"\\(?:textbf|underline|textit|emph|text)\{([^}]*)\}", r"\1", cleaned)
                    cleaned = re.sub(r"[\$%*,]", "", cleaned).strip()
                    num_m = re.fullmatch(r"[+-]?(\d+)\.(\d+)", cleaned)
                    if num_m:
                        col_decimals[col_idx].append((len(num_m.group(2)), cleaned))
            for col_idx, entries in col_decimals.items():
                if len(entries) < 3:
                    continue
                lengths = collections.Counter(d for d, _ in entries)
                if len(lengths) > 1:
                    examples = ", ".join(val for _, val in entries[:5])
                    findings.append(
                        Finding(
                            "warning",
                            "DAT",
                            "DAT-02",
                            f"{rel}:{t_start}",
                            f"Table column {col_idx + 1} mixes decimal precisions {dict(lengths)} (e.g. {examples}).",
                        )
                    )

        # Math symbol style audit
        math_segments = re.findall(r"\$\$(.+?)\$\$|\$(.+?)\$|\\\[(.+?)\\\]", code, re.DOTALL)
        for seg_tuple in math_segments:
            seg = next(s for s in seg_tuple if s)
            seg_clean = re.sub(r"\\(?:text|operatorname|mbox)\{[^}]*\}", " ", seg)
            styled_spans: list[tuple[int, int]] = []
            for sm in re.finditer(
                r"\\(mathbf|boldsymbol|bm|mathcal|mathbb|mathrm|mathsf|mathit|vec|hat|tilde|bar)\s*\{([A-Za-z])\}",
                seg_clean,
            ):
                style, letter = sm.group(1), sm.group(2)
                math_styles[letter][f"\\{style}{{{letter}}}"] += 1
                styled_spans.append(sm.span())
            for bm in re.finditer(r"(?<![\\{A-Za-z])([A-Za-z])(?![A-Za-z])", seg_clean):
                pos = bm.start()
                if any(s <= pos < e for s, e in styled_spans):
                    continue
                letter = bm.group(1)
                math_styles[letter][f"bare:{letter}"] += 1

        # Proper noun variant clustering (prose lines outside commands/math)
        for idx, line in enumerate(lines, start=1):
            prose = re.sub(r"\$[^$]*\$", " ", line)
            prose = re.sub(r"\\(?:cite[a-z]*|ref|eqref|autoref|cref|Cref|label|includegraphics|begin|end|usepackage|input|include)\b(?:\[[^\]]*\])?\{[^}]*\}", " ", prose)
            prose = re.sub(r"\\[A-Za-z]+\*?", " ", prose)
            for tok in re.findall(r"\b[A-Za-z][A-Za-z0-9]*(?:[-_/][A-Za-z0-9]+)*\b", prose):
                if len(tok) < 3 or tok in PROPER_NOUN_COMMON_SKIP:
                    continue
                has_digit_or_hyphen = bool(re.search(r"[-_\d]", tok))
                has_internal_upper = bool(re.search(r"[a-z][A-Z]|[A-Z]{2,}", tok))
                if not (has_digit_or_hyphen or has_internal_upper):
                    continue
                norm = re.sub(r"[-_/]", "", tok).lower()
                if len(norm) >= 3:
                    proper_variants[norm][tok].append(f"{rel}:{idx}")

    # Evaluate refs vs labels
    referenced_keys = {k for k, _ in refs}
    for key, loc in refs:
        if key not in labels:
            findings.append(
                Finding("blocker", "CIT", "CIT-03", loc, f"Undefined cross-reference '\\ref{{{key}}}'.")
            )
    for key, (env, loc) in labels.items():
        if env in {"figure", "table"} and key not in referenced_keys:
            findings.append(
                Finding(
                    "warning",
                    "CIT",
                    "CIT-03",
                    loc,
                    f"Defined {env} label '{key}' is never referenced in LaTeX text.",
                )
            )

    # Evaluate Figure/Fig. and Table/Tab. mixing
    if len(fig_word_styles) > 1:
        findings.append(
            Finding(
                "warning",
                "CIT",
                "CIT-03",
                "LaTeX prose",
                f"Inconsistent figure reference naming: {dict(fig_word_styles)}.",
            )
        )
    if len(tab_word_styles) > 1:
        findings.append(
            Finding(
                "warning",
                "CIT",
                "CIT-03",
                "LaTeX prose",
                f"Inconsistent table reference naming: {dict(tab_word_styles)}.",
            )
        )

    # Evaluate proper noun spelling variants
    variant_clusters: dict[str, list[str]] = {}
    for norm, counts_map in proper_variants.items():
        forms = sorted(counts_map.keys())
        if len(forms) > 1:
            summary = [f"{form} ({len(locs)}x)" for form, locs in sorted(counts_map.items(), key=lambda x: -len(x[1]))]
            variant_clusters[norm] = summary
            sample_loc = counts_map[forms[0]][0]
            findings.append(
                Finding(
                    "warning",
                    "TXT",
                    "TXT-03",
                    sample_loc,
                    f"Inconsistent proper-noun/model/dataset spelling variants: {', '.join(summary)}.",
                )
            )

    # Evaluate math font style conflicts (only when at least one styled macro exists and >=2 forms appear)
    for letter, counter in sorted(math_styles.items()):
        styled_keys = [k for k in counter if not k.startswith("bare:")]
        if not styled_keys:
            continue
        bare_cnt = counter.get(f"bare:{letter}", 0)
        significant_styles = len(styled_keys) > 1 or (bare_cnt >= 2 and sum(counter[k] for k in styled_keys) >= 2)
        if significant_styles:
            styles_str = ", ".join(f"{k} ({v}x)" for k, v in counter.most_common())
            findings.append(
                Finding(
                    "warning",
                    "TXT",
                    "TXT-02",
                    "Math formulas",
                    f"Symbol '{letter}' appears in multiple math styles: {styles_str}. Verify distinct roles or unify.",
                )
            )

    return cite_keys, variant_clusters


def parse_bib_entries(bib_text: str) -> list[dict[str, object]]:
    """Parse BibTeX entries using brace-depth scanning."""
    entries: list[dict[str, object]] = []
    entry_start_re = re.compile(r"@([A-Za-z]+)\s*\{\s*([^,\s]+)\s*,", re.MULTILINE)
    pos = 0
    while pos < len(bib_text):
        m = entry_start_re.search(bib_text, pos)
        if not m:
            break
        etype = m.group(1).lower()
        key = m.group(2).strip()
        if etype in {"comment", "preamble", "string"}:
            pos = m.end()
            continue
        brace_open = bib_text.find("{", m.start())
        brace_close = find_closing_brace(bib_text, brace_open)
        if brace_close == -1:
            break
        line_no = bib_text[: m.start()].count("\n") + 1
        body = bib_text[m.end() : brace_close]
        fields = parse_bib_fields(body)
        entries.append({"type": etype, "key": key, "line": line_no, "fields": fields})
        pos = brace_close + 1
    return entries


def parse_bib_fields(body: str) -> dict[str, str]:
    """Extract field=value pairs from a BibTeX entry body."""
    fields: dict[str, str] = {}
    i = 0
    n = len(body)
    while i < n:
        while i < n and body[i] in " \t\r\n,":
            i += 1
        if i >= n:
            break
        eq = body.find("=", i)
        if eq == -1:
            break
        fname = body[i:eq].strip().lower()
        i = eq + 1
        while i < n and body[i] in " \t\r\n":
            i += 1
        if i >= n:
            break
        if body[i] == "{":
            end = find_closing_brace(body, i)
            if end == -1:
                break
            val = body[i + 1 : end]
            i = end + 1
        elif body[i] == '"':
            j = i + 1
            while j < n:
                if body[j] == '"' and body[j - 1] != "\\":
                    break
                j += 1
            val = body[i + 1 : j]
            i = j + 1
        else:
            comma = body.find(",", i)
            end = comma if comma != -1 else n
            val = body[i:end].strip()
            i = end + 1
        if fname:
            fields[fname] = re.sub(r"\s+", " ", val).strip()
    return fields


def audit_bib_files(
    bib_files: list[Path],
    base_dir: Path,
    cited_keys: set[str],
    anonymity_terms: list[str],
    findings: list[Finding],
) -> None:
    """Validate BibTeX completeness, duplicates, formatting consistency, and citation coverage."""
    if not bib_files:
        if cited_keys:
            findings.append(
                Finding(
                    "warning",
                    "CIT",
                    "CIT-02",
                    "Project",
                    f"{len(cited_keys)} \\cite keys found in LaTeX, but no .bib file was found in target.",
                )
            )
        return

    all_keys: dict[str, str] = {}
    seen_titles: dict[str, str] = {}
    seen_dois: dict[str, str] = {}
    pages_dash_styles: dict[str, int] = collections.Counter()

    for bib_path in bib_files:
        raw = read_text_safe(bib_path)
        rel = str(bib_path.relative_to(base_dir)) if bib_path.is_relative_to(base_dir) else bib_path.name
        scan_common_text_patterns(raw, rel, anonymity_terms, findings, is_comment_or_meta=True)

        entries = parse_bib_entries(raw)
        for entry in entries:
            etype = str(entry["type"])
            key = str(entry["key"])
            loc = f"{rel}:{entry['line']}"
            fields: dict[str, str] = entry["fields"]  # type: ignore[assignment]

            if key in all_keys:
                findings.append(
                    Finding("blocker", "CIT", "CIT-02", loc, f"Duplicate BibTeX key '{key}' (already at {all_keys[key]}).")
                )
            else:
                all_keys[key] = loc

            required = ["author", "title", "year"]
            if etype == "article":
                required.append("journal")
            elif etype in {"inproceedings", "conference"}:
                required.append("booktitle")
            missing = [f for f in required if not fields.get(f)]
            if missing:
                findings.append(
                    Finding(
                        "warning",
                        "CIT",
                        "CIT-02",
                        loc,
                        f"@{etype}{{{key}}} missing required field(s): {', '.join(missing)}.",
                    )
                )

            if etype == "article" and not (fields.get("pages") or fields.get("doi") or fields.get("elocation-id")):
                findings.append(
                    Finding("warning", "CIT", "CIT-02", loc, f"@article{{{key}}} missing pages/DOI/article-ID.")
                )
            if etype == "article" and not fields.get("volume"):
                findings.append(
                    Finding("info", "CIT", "CIT-02", loc, f"@article{{{key}}} missing volume number.")
                )

            if "arxiv" in (fields.get("journal", "") + fields.get("eprint", "") + fields.get("archiveprefix", "")).lower():
                findings.append(
                    Finding(
                        "info",
                        "CIT",
                        "CIT-01",
                        loc,
                        f"Entry '{key}' cites arXiv/preprint; verify if peer-reviewed venue version exists.",
                    )
                )

            author_val = fields.get("author", "")
            if re.search(r"\band others\b|\bet al\.", author_val, re.IGNORECASE):
                findings.append(
                    Finding("warning", "CIT", "CIT-02", loc, f"Truncated author list in '{key}'.", author_val)
                )

            title_val = fields.get("title", "")
            if title_val:
                norm_title = re.sub(r"[^a-z0-9]+", "", title_val.lower())
                if norm_title in seen_titles:
                    findings.append(
                        Finding(
                            "warning",
                            "CIT",
                            "CIT-02",
                            loc,
                            f"Duplicate title in '{key}' (matches {seen_titles[norm_title]}).",
                            truncate(title_val),
                        )
                    )
                else:
                    seen_titles[norm_title] = f"{key} ({loc})"

                unprotected = find_unprotected_acronyms(title_val)
                if unprotected:
                    findings.append(
                        Finding(
                            "info",
                            "CIT",
                            "CIT-04",
                            loc,
                            f"Title in '{key}' has unprotected acronym(s) {', '.join(unprotected[:5])} (may lowercase in BibTeX).",
                        )
                    )

            doi_val = fields.get("doi", "").lower()
            if doi_val:
                if doi_val in seen_dois:
                    findings.append(
                        Finding("warning", "CIT", "CIT-02", loc, f"Duplicate DOI '{doi_val}' in '{key}'.")
                    )
                else:
                    seen_dois[doi_val] = key

            pages_val = fields.get("pages", "")
            if pages_val:
                if "--" in pages_val:
                    pages_dash_styles["double_dash(--)"] += 1
                elif "-" in pages_val:
                    pages_dash_styles["single_dash(-)"] += 1

    if len(pages_dash_styles) > 1:
        findings.append(
            Finding(
                "warning",
                "CIT",
                "CIT-04",
                "BibTeX pages",
                f"Inconsistent page range dash styles across .bib: {dict(pages_dash_styles)}.",
            )
        )

    if cited_keys:
        missing_cites = sorted(k for k in cited_keys if k not in all_keys)
        for k in missing_cites:
            findings.append(
                Finding("blocker", "CIT", "CIT-02", "LaTeX \\cite", f"Citation key '{k}' not defined in .bib.")
            )
        unused_cites = sorted(k for k in all_keys if k not in cited_keys)
        if unused_cites:
            findings.append(
                Finding(
                    "info",
                    "CIT",
                    "CIT-02",
                    "BibTeX",
                    f"{len(unused_cites)} uncited .bib entries (e.g., {', '.join(unused_cites[:8])}).",
                )
            )


def find_unprotected_acronyms(title: str) -> list[str]:
    """Identify common acronyms at brace depth 0 inside a BibTeX title."""
    depth = 0
    buf: list[str] = []
    for ch in title:
        if ch == "{":
            depth += 1
            buf.append(" ")
        elif ch == "}":
            depth = max(0, depth - 1)
            buf.append(" ")
        elif depth == 0:
            buf.append(ch)
        else:
            buf.append(" ")
    top_level = "".join(buf)
    hits = [tok for tok in re.findall(r"\b[A-Za-z0-9]+\b", top_level) if tok in COMMON_ACRONYMS_IN_TITLES]
    return list(dict.fromkeys(hits))


def check_image_bytes_metadata(raw_bytes: bytes, label: str, anonymity_terms: list[str], findings: list[Finding]) -> None:
    """Inspect PNG tEXt/iTXt/zTXt/eXIf or JPEG EXIF/XMP/COM segments for author/AI leaks."""
    if raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        pos = 8
        while pos + 12 <= len(raw_bytes):
            length, ctype = struct.unpack(">I4s", raw_bytes[pos : pos + 8])
            data_start = pos + 8
            data_end = data_start + length
            if data_end + 4 > len(raw_bytes):
                break
            cdata = raw_bytes[data_start:data_end]
            pos = data_end + 4
            if ctype in {b"tEXt", b"iTXt", b"zTXt"}:
                decoded = ""
                if ctype == b"tEXt" and b"\x00" in cdata:
                    k, v = cdata.split(b"\x00", 1)
                    decoded = f"{k.decode('latin-1', 'replace')}={v.decode('latin-1', 'replace')}"
                elif ctype == b"zTXt" and b"\x00" in cdata:
                    k, rest = cdata.split(b"\x00", 1)
                    try:
                        val = zlib.decompress(rest[1:]).decode("utf-8", "replace") if len(rest) > 1 else ""
                    except Exception:
                        val = ""
                    decoded = f"{k.decode('latin-1', 'replace')}={val}"
                elif ctype == b"iTXt" and b"\x00" in cdata:
                    decoded = cdata.replace(b"\x00", b" ").decode("utf-8", "replace")
                if decoded.strip():
                    inspect_metadata_string(decoded, f"{label} (PNG {ctype.decode()})", anonymity_terms, findings)
            elif ctype == b"eXIf":
                text_dump = extract_printable_ascii(cdata)
                inspect_metadata_string(text_dump, f"{label} (PNG eXIf)", anonymity_terms, findings)
    elif raw_bytes.startswith(b"\xff\xd8"):
        pos = 2
        while pos + 4 <= len(raw_bytes):
            if raw_bytes[pos] != 0xFF:
                break
            marker = raw_bytes[pos + 1]
            if marker in {0xD9, 0xDA}:
                break
            if marker == 0x00 or (0xD0 <= marker <= 0xD7):
                pos += 2
                continue
            seg_len = struct.unpack(">H", raw_bytes[pos + 2 : pos + 4])[0]
            seg_data = raw_bytes[pos + 4 : pos + 2 + seg_len]
            pos += 2 + seg_len
            if marker in {0xE1, 0xFE}:
                text_dump = extract_printable_ascii(seg_data)
                inspect_metadata_string(text_dump, f"{label} (JPEG seg 0x{marker:02X})", anonymity_terms, findings)


def extract_printable_ascii(data: bytes) -> str:
    """Extract contiguous printable strings from binary metadata blocks."""
    runs = re.findall(rb"[\x20-\x7e]{4,}", data)
    return "\n".join(r.decode("ascii", errors="replace") for r in runs)


def inspect_metadata_string(text: str, loc: str, anonymity_terms: list[str], findings: list[Finding]) -> None:
    """Flag author, path, software, or AI metadata strings inside images/PDF."""
    suspicious_keys = re.compile(
        r"\b(author|creator|artist|copyright|owner|title|software|parameters|prompt|negative prompt)\b",
        re.IGNORECASE,
    )
    for pat in AI_STRICT_PATTERNS + AI_MODEL_NAMES:
        if re.search(pat, text, re.IGNORECASE):
            findings.append(
                Finding("blocker", "LLM", "LLM-02", loc, "AI/tool keyword found in embedded metadata.", truncate(text))
            )
            return
    for term in anonymity_terms:
        if term and re.search(re.escape(term), text, re.IGNORECASE):
            findings.append(
                Finding("blocker", "FMT", "FMT-04", loc, f"Anonymity term '{term}' found in metadata.", truncate(text))
            )
            return
    if LOCAL_PATH_RE.search(text) or EMAIL_RE.search(text):
        findings.append(
            Finding("blocker", "FMT", "FMT-04", loc, "Email or local path found in embedded metadata.", truncate(text))
        )
        return
    if suspicious_keys.search(text):
        findings.append(
            Finding("warning", "FMT", "FMT-04", loc, "Embedded metadata field present (inspect/strip for double-blind).", truncate(text))
        )


def audit_pdf_file(
    pdf_path: Path,
    base_dir: Path,
    anonymity_terms: list[str],
    render_dir: Path | None,
    max_render_pages: int,
    findings: list[Finding],
) -> dict[str, object]:
    """Inspect PDF page counts, metadata, XMP, annotations, float-cite distance, DPI, and text."""
    rel = str(pdf_path.relative_to(base_dir)) if pdf_path.is_relative_to(base_dir) else pdf_path.name
    summary: dict[str, object] = {"file": rel}

    if fitz is None and pypdf is None:
        findings.append(
            Finding("warning", "FMT", "FMT-01", rel, "Neither PyMuPDF (fitz) nor pypdf installed; skipped deep PDF check.")
        )
        return summary

    pages_text: list[str] = []
    meta_dict: dict[str, str] = {}
    xmp_xml = ""
    annot_texts: list[tuple[int, str]] = []
    rendered_paths: list[str] = []
    float_pages: set[int] = set()

    if fitz is not None:
        doc = fitz.open(str(pdf_path))
        try:
            summary["total_pages"] = doc.page_count
            meta_dict = {str(k): str(v) for k, v in (doc.metadata or {}).items() if v}
            try:
                xmp_xml = doc.get_xml_metadata() or ""
            except Exception:
                xmp_xml = ""

            checked_xrefs: set[int] = set()
            for p_idx in range(doc.page_count):
                page = doc[p_idx]
                p_num = p_idx + 1
                txt = page.get_text("text")
                pages_text.append(txt)

                for annot in page.annots() or []:
                    info = annot.info or {}
                    combined = " ".join(str(v) for v in info.values() if v).strip()
                    if combined:
                        annot_texts.append((p_num, combined))

                for img in page.get_images(full=True):
                    xref = img[0]
                    w_px, h_px = img[2], img[3]
                    for rect in page.get_image_rects(xref):
                        if rect.width > 10 and rect.height > 10:
                            dpi_x = w_px / (rect.width / 72.0)
                            dpi_y = h_px / (rect.height / 72.0)
                            min_dpi = min(dpi_x, dpi_y)
                            if min_dpi < 180 and w_px > 40 and h_px > 40:
                                findings.append(
                                    Finding(
                                        "warning",
                                        "FMT",
                                        "FMT-06",
                                        f"{rel} (p.{p_num})",
                                        f"Low-DPI embedded raster image ({w_px}x{h_px}px, ~{min_dpi:.0f} DPI).",
                                    )
                                )
                    if xref not in checked_xrefs:
                        checked_xrefs.add(xref)
                        try:
                            extracted = doc.extract_image(xref)
                            img_bytes = extracted.get("image", b"")
                            if img_bytes:
                                check_image_bytes_metadata(
                                    img_bytes, f"{rel} p.{p_num} img#{xref}", anonymity_terms, findings
                                )
                        except Exception:
                            pass
        finally:
            if render_dir is not None:
                render_dir.mkdir(parents=True, exist_ok=True)
                pages_to_render = _select_render_pages(pages_text, doc.page_count, max_render_pages)
                for p_num in pages_to_render:
                    pix = doc[p_num - 1].get_pixmap(dpi=150)
                    out_png = render_dir / f"{pdf_path.stem}_p{p_num:02d}.png"
                    pix.save(str(out_png))
                    rendered_paths.append(str(out_png))
            doc.close()
    elif pypdf is not None:
        reader = pypdf.PdfReader(str(pdf_path))
        summary["total_pages"] = len(reader.pages)
        meta_dict = {str(k).lstrip("/"): str(v) for k, v in (reader.metadata or {}).items() if v}
        for page in reader.pages:
            pages_text.append(page.extract_text() or "")

    ref_page = None
    app_page = None
    for idx, txt in enumerate(pages_text, start=1):
        if ref_page is None and re.search(r"^\s*(?:\d+\.?\s*)?(?:References|Bibliography|参考文献)\s*$", txt, re.MULTILINE | re.IGNORECASE):
            ref_page = idx
        if app_page is None and re.search(r"^\s*(?:[A-Z]\.?\s*)?(?:Appendix|Supplementary Material|附录)\b", txt, re.MULTILINE | re.IGNORECASE):
            app_page = idx
    summary["references_start_page"] = ref_page
    summary["appendix_start_page"] = app_page

    for k, v in meta_dict.items():
        if k.lower() in {"author", "creator", "producer", "subject", "keywords", "title"}:
            if k.lower() == "author" and v.strip():
                findings.append(
                    Finding("warning", "FMT", "FMT-04", f"{rel} [PDF Info/{k}]", "Non-empty PDF Author metadata.", truncate(v))
                )
            scan_common_text_patterns(v, f"{rel} [PDF Info/{k}]", anonymity_terms, findings, is_comment_or_meta=True)

    if xmp_xml.strip():
        scan_common_text_patterns(xmp_xml, f"{rel} [PDF XMP]", anonymity_terms, findings, is_comment_or_meta=True)

    for p_num, atext in annot_texts:
        findings.append(
            Finding("warning", "FMT", "FMT-04", f"{rel} (p.{p_num} Annot)", "PDF annotation present (strip before submission).", truncate(atext))
        )
        scan_common_text_patterns(atext, f"{rel} (p.{p_num} Annot)", anonymity_terms, findings, is_comment_or_meta=True)

    body_limit = ref_page if ref_page is not None else len(pages_text) + 1
    first_mention: dict[tuple[str, str], int] = {}
    caption_page: dict[tuple[str, str], int] = {}

    for p_num, txt in enumerate(pages_text, start=1):
        scan_common_text_patterns(txt, f"{rel} p.{p_num}", anonymity_terms, findings, is_comment_or_meta=False)

        if p_num <= body_limit:
            cap_pat = r"(?:^|\n)\s*(?:(Figure|Fig\.|Table|Tab\.)\s+(\d+)\s*[:.]|(图|表)\s*(\d+)(?:\s|[:：.]))"
            for cap_m in re.finditer(cap_pat, txt):
                if cap_m.group(1):
                    kind = "Figure" if cap_m.group(1).startswith("Fig") else "Table"
                    num = cap_m.group(2)
                else:
                    kind = "Figure" if cap_m.group(3) == "图" else "Table"
                    num = cap_m.group(4)
                caption_page.setdefault((kind, num), p_num)
                float_pages.add(p_num)

            body_no_caps = re.sub(r"(?:^|\n)\s*(?:(?:Figure|Fig\.|Table|Tab\.)\s+\d+\s*[:.]|(?:图|表)\s*\d+(?:\s|[:：.])).*", "", txt)
            men_pat = r"(?:\b(Figure|Fig\.|Table|Tab\.)\s+(\d+)\b|(图|表)\s*(\d+))"
            for men_m in re.finditer(men_pat, body_no_caps):
                if men_m.group(1):
                    kind = "Figure" if men_m.group(1).startswith("Fig") else "Table"
                    num = men_m.group(2)
                else:
                    kind = "Figure" if men_m.group(3) == "图" else "Table"
                    num = men_m.group(4)
                first_mention.setdefault((kind, num), p_num)

    for (kind, num), m_page in sorted(first_mention.items(), key=lambda x: (x[0][0], int(x[0][1]))):
        c_page = caption_page.get((kind, num))
        if c_page is None:
            findings.append(
                Finding(
                    "warning",
                    "CIT",
                    "CIT-03",
                    f"{rel} (p.{m_page})",
                    f"{kind} {num} is cited in body text (p.{m_page}) but matching caption was not detected in main body.",
                )
            )
        else:
            dist = c_page - m_page
            if dist > 1 or dist < 0:
                findings.append(
                    Finding(
                        "warning",
                        "CIT",
                        "CIT-05",
                        f"{rel} (p.{m_page} -> p.{c_page})",
                        f"{kind} {num} first mentioned on p.{m_page} but appears on p.{c_page} (distance={dist}).",
                    )
                )

    if rendered_paths:
        summary["rendered_pages"] = rendered_paths

    return summary


def _select_render_pages(pages_text: list[str], total_pages: int, max_render: int) -> list[int]:
    """Select pages containing figures/tables first, filling up to max_render."""
    selected: list[int] = []
    for idx, txt in enumerate(pages_text, start=1):
        if re.search(r"(?:^|\n)\s*(?:Figure|Fig\.|Table|Tab\.)\s+\d+\s*[:.]", txt):
            selected.append(idx)
    if not selected:
        selected = list(range(1, min(total_pages, max_render) + 1))
    return selected[:max_render]


def audit_standalone_images_and_zips(
    images: list[Path],
    zips: list[Path],
    base_dir: Path,
    anonymity_terms: list[str],
    findings: list[Finding],
) -> None:
    """Scan standalone image files (PNG/JPEG/SVG) and supplementary ZIP archives."""
    for img_path in images:
        rel = str(img_path.relative_to(base_dir)) if img_path.is_relative_to(base_dir) else img_path.name
        ext = img_path.suffix.lower()
        if ext in {".png", ".jpg", ".jpeg"}:
            check_image_bytes_metadata(img_path.read_bytes(), rel, anonymity_terms, findings)
        elif ext == ".svg":
            svg_txt = read_text_safe(img_path)
            scan_common_text_patterns(svg_txt, rel, anonymity_terms, findings, is_comment_or_meta=True)
            if re.search(r"inkscape:|sodipodi:|<metadata\b", svg_txt, re.IGNORECASE):
                findings.append(
                    Finding(
                        "info",
                        "FMT",
                        "FMT-04",
                        rel,
                        "SVG contains editor/metadata tags (verify no local paths or author info).",
                    )
                )

    for zip_path in zips:
        rel = str(zip_path.relative_to(base_dir)) if zip_path.is_relative_to(base_dir) else zip_path.name
        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                for info in zf.infolist():
                    name = info.filename
                    if re.search(r"(?:^|/)(?:\.git|\.DS_Store|__MACOSX|__pycache__|\.vscode|\.idea)(?:/|$)", name):
                        findings.append(
                            Finding(
                                "blocker",
                                "FMT",
                                "FMT-04",
                                f"{rel}::{name}",
                                "Hidden VCS/IDE/OS artifact included in supplementary ZIP.",
                            )
                        )
                    for term in anonymity_terms:
                        if term and term.lower() in name.lower():
                            findings.append(
                                Finding(
                                    "blocker",
                                    "FMT",
                                    "FMT-04",
                                    f"{rel}::{name}",
                                    f"Archive filename contains anonymity term '{term}'.",
                                )
                            )
                    if not info.is_dir() and info.file_size <= 2_000_000 and Path(name).suffix.lower() in {
                        ".py",
                        ".md",
                        ".txt",
                        ".tex",
                        ".bib",
                        ".json",
                        ".yaml",
                        ".yml",
                        ".toml",
                        ".cfg",
                        ".ipynb",
                        ".sh",
                    }:
                        content = zf.read(name).decode("utf-8", errors="replace")
                        scan_common_text_patterns(
                            content, f"{rel}::{name}", anonymity_terms, findings, is_comment_or_meta=True
                        )
        except zipfile.BadZipFile:
            findings.append(Finding("warning", "FMT", "FMT-04", rel, "Could not open ZIP archive (corrupt or unsupported)."))


def deduplicate_findings(findings: Iterable[Finding]) -> list[Finding]:
    """Remove exact duplicate findings while preserving order."""
    seen: set[tuple[str, str, str, str]] = set()
    unique: list[Finding] = []
    for f in findings:
        sig = (f.severity, f.check_id, f.location, f.message)
        if sig not in seen:
            seen.add(sig)
            unique.append(f)
    return unique


def render_markdown_report(
    buckets: dict[str, list[Path]],
    pdf_summaries: list[dict[str, object]],
    findings: list[Finding],
) -> str:
    """Format audit summary and findings as readable Markdown."""
    counts = collections.Counter(f.severity for f in findings)
    lines = [
        "# Paper Pre-Submission Automated Audit Report",
        "",
        "## Scope",
        f"- `.tex`: {len(buckets['tex'])} | `.bib`: {len(buckets['bib'])} | `.pdf`: {len(buckets['pdf'])} | `.md`: {len(buckets['md'])} | images: {len(buckets['images'])} | `.zip`: {len(buckets['zip'])}",
        f"- Findings: **{counts['blocker']} Blockers**, **{counts['warning']} Warnings**, **{counts['info']} Info**",
        "",
    ]

    if pdf_summaries:
        lines.append("## PDF Summary")
        for ps in pdf_summaries:
            lines.append(
                f"- `{ps['file']}`: total pages = **{ps.get('total_pages', '?')}**, "
                f"References start = p.{ps.get('references_start_page') or '?'}, "
                f"Appendix start = p.{ps.get('appendix_start_page') or 'N/A'}"
            )
            if ps.get("rendered_pages"):
                lines.append(f"  - Rendered preview pages ({len(ps['rendered_pages'])}): {', '.join(ps['rendered_pages'])}")
        lines.append("")

    for sev, title in [("blocker", "Blockers"), ("warning", "Warnings"), ("info", "Info / Manual Verify")]:
        items = [f for f in findings if f.severity == sev]
        if not items:
            continue
        lines.append(f"## {title} ({len(items)})")
        for f in items:
            ev = f" — `{f.evidence}`" if f.evidence else ""
            lines.append(f"- **[{f.check_id}]** `{f.location}`: {f.message}{ev}")
        lines.append("")

    if not findings:
        lines.append("No automated issues detected. Proceed to semantic, web citation, and visual figure review.")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Automated pre-submission audit for papers.")
    parser.add_argument("targets", nargs="+", help="Files or directories to audit (.tex, .bib, .pdf, .md, images, .zip)")
    parser.add_argument("--anonymity-terms", default="", help="Comma-separated author/lab/institution strings to flag")
    parser.add_argument("--render-dir", default="", help="Optional directory to save rendered PDF figure/table pages as PNG")
    parser.add_argument("--max-render-pages", type=int, default=20, help="Max PDF pages to render when --render-dir is set")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown", help="Output format")
    args = parser.parse_args()

    target_paths = [Path(p) for p in args.targets]
    for tp in target_paths:
        if not tp.exists():
            print(f"Error: target path not found: {tp}", file=sys.stderr)
            return 2

    base_dir = target_paths[0].resolve() if target_paths[0].is_dir() else target_paths[0].resolve().parent
    anonymity_terms = [t.strip() for t in args.anonymity_terms.split(",") if t.strip()]
    render_dir = Path(args.render_dir) if args.render_dir else None

    buckets = discover_targets(target_paths)
    findings: list[Finding] = []

    for tex_path in buckets["tex"]:
        rel = str(tex_path.relative_to(base_dir)) if tex_path.is_relative_to(base_dir) else tex_path.name
        raw = read_text_safe(tex_path)
        code_lines: list[str] = []
        comment_lines: list[str] = []
        for line in raw.splitlines():
            c, rem = split_tex_line(line)
            code_lines.append(c)
            comment_lines.append(rem)
        scan_common_text_patterns("\n".join(code_lines), rel, anonymity_terms, findings, is_comment_or_meta=False)
        scan_common_text_patterns("\n".join(comment_lines), f"{rel} (comment)", anonymity_terms, findings, is_comment_or_meta=True)

    for md_path in buckets["md"]:
        rel = str(md_path.relative_to(base_dir)) if md_path.is_relative_to(base_dir) else md_path.name
        scan_common_text_patterns(read_text_safe(md_path), rel, anonymity_terms, findings, is_comment_or_meta=False)

    cited_keys: set[str] = set()
    if buckets["tex"]:
        cited_keys, _ = audit_tex_environments_and_refs(buckets["tex"], base_dir, findings)

    audit_bib_files(buckets["bib"], base_dir, cited_keys, anonymity_terms, findings)

    pdf_summaries: list[dict[str, object]] = []
    for pdf_path in buckets["pdf"]:
        pdf_summaries.append(
            audit_pdf_file(pdf_path, base_dir, anonymity_terms, render_dir, args.max_render_pages, findings)
        )

    audit_standalone_images_and_zips(buckets["images"], buckets["zip"], base_dir, anonymity_terms, findings)

    findings = deduplicate_findings(findings)
    if args.format == "json":
        payload = {
            "scope": {k: [str(p) for p in v] for k, v in buckets.items()},
            "pdf_summaries": pdf_summaries,
            "findings": [dataclasses.asdict(f) for f in findings],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(render_markdown_report(buckets, pdf_summaries, findings))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
