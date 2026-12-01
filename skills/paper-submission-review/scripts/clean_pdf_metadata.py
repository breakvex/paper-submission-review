#!/usr/bin/env python3
"""Safe metadata scrubber for submission PDFs (writes to a separate clean file by default)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

try:
    import pypdf
except ImportError:
    pypdf = None


def inspect_pdf_metadata(path: Path) -> dict[str, object]:
    """Return Info dictionary and XMP metadata presence for a PDF."""
    if fitz is not None:
        doc = fitz.open(str(path))
        try:
            xmp = ""
            try:
                xmp = doc.get_xml_metadata() or ""
            except Exception:
                pass
            return {"info": dict(doc.metadata or {}), "xmp_bytes": len(xmp.encode("utf-8"))}
        finally:
            doc.close()
    if pypdf is not None:
        reader = pypdf.PdfReader(str(path))
        info = {str(k).lstrip("/"): str(v) for k, v in (reader.metadata or {}).items()}
        return {"info": info, "xmp_bytes": 0}
    raise RuntimeError("Neither PyMuPDF (fitz) nor pypdf is installed.")


def scrub_pdf_metadata(src: Path, dst: Path) -> None:
    """Clear Info dictionary, XMP XML metadata, and page annotations from src into dst."""
    if fitz is not None:
        doc = fitz.open(str(src))
        try:
            doc.set_metadata(
                {
                    "title": "",
                    "author": "",
                    "subject": "",
                    "keywords": "",
                    "creator": "",
                    "producer": "",
                }
            )
            try:
                doc.del_xml_metadata()
            except Exception:
                pass
            for page in doc:
                for annot in list(page.annots() or []):
                    page.delete_annot(annot)
            dst.parent.mkdir(parents=True, exist_ok=True)
            doc.save(str(dst), garbage=4, deflate=True, clean=True)
        finally:
            doc.close()
        return

    if pypdf is not None:
        reader = pypdf.PdfReader(str(src))
        writer = pypdf.PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        writer.add_metadata({"/Title": "", "/Author": "", "/Subject": "", "/Keywords": "", "/Creator": "", "/Producer": ""})
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("wb") as fh:
            writer.write(fh)
        return

    raise RuntimeError("Neither PyMuPDF (fitz) nor pypdf is installed.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect and scrub PDF Info/XMP/annotation metadata.")
    parser.add_argument("input_pdf", help="Path to source PDF")
    parser.add_argument("--output", "-o", default="", help="Output path for scrubbed PDF (default: <stem>_clean.pdf)")
    parser.add_argument("--in-place", action="store_true", help="Overwrite input_pdf in place (requires temp write)")
    parser.add_argument("--dry-run", action="store_true", help="Only print current metadata without writing")
    args = parser.parse_args()

    src = Path(args.input_pdf).resolve()
    if not src.is_file():
        print(f"Error: file not found: {src}", file=sys.stderr)
        return 2

    before = inspect_pdf_metadata(src)
    print(f"[Before] Info={before['info']} | XMP_bytes={before['xmp_bytes']}")
    if args.dry_run:
        return 0

    if args.in_place:
        tmp_dst = src.with_suffix(".clean.tmp.pdf")
        scrub_pdf_metadata(src, tmp_dst)
        tmp_dst.replace(src)
        final_path = src
    else:
        dst = Path(args.output).resolve() if args.output else src.with_name(f"{src.stem}_clean.pdf")
        scrub_pdf_metadata(src, dst)
        final_path = dst

    after = inspect_pdf_metadata(final_path)
    print(f"[After ] Saved: {final_path}")
    print(f"[After ] Info={after['info']} | XMP_bytes={after['xmp_bytes']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
