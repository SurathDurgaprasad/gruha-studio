"""End-to-end generation. Every generated text goes through the FACTS CHECK; any error
fails generation before page / brochure / reel files are written."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .brochure import build_brochure_pdf, pdf_text, render_brochure_html
from .copywriting import CHANNELS, CopyBundle, CopyProvider, TemplateCopyProvider
from .factcheck import FactCheckReport, check_documents, html_visible_text
from .facts import Facts, load_facts
from .images import generate_photos
from .page import render_listing_page
from .reel import build_reel_props, probe_video, reel_text, render_reel


class GenerationError(RuntimeError):
    def __init__(self, report: FactCheckReport):
        super().__init__(report.summary())
        self.report = report


@dataclass
class GenerationResult:
    out_dir: Path
    report: FactCheckReport
    files: list[str] = field(default_factory=list)
    reel: dict | None = None


def caption_docs(copy: CopyBundle) -> dict[str, str]:
    return {f"{ch}_{i + 1}": t for ch in CHANNELS for i, t in enumerate(copy[ch])}


def captions_markdown(f: Facts, copy: CopyBundle) -> str:
    titles = {"instagram": "Instagram", "facebook": "Facebook", "whatsapp": "WhatsApp", "portal": "Portal listing description"}
    out = [f"# Social captions: {f.project} ({f.bhk} BHK)\n",
           "Sample data only. Every caption below passed the facts check.\n"]
    for ch in CHANNELS:
        out.append(f"## {titles[ch]}\n")
        for i, t in enumerate(copy[ch], 1):
            out.append(f"### Variant {i}\n\n```text\n{t}\n```\n")
    return "\n".join(out)


def _write(out: Path, name: str, text: str, files: list[str]) -> None:
    (out / name).write_text(text, encoding="utf-8")
    files.append(name)


def generate(facts_path: str | Path, out_dir: str | Path, copy_provider: CopyProvider | None = None,
             reel_engine: str = "auto", pdf: bool = True) -> GenerationResult:
    f = load_facts(facts_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    provider = copy_provider or TemplateCopyProvider()

    photos = generate_photos(f, out)
    copy = provider.generate(f)
    page_html = render_listing_page(f, photos, copy)
    brochure_html = render_brochure_html(f, photos, copy)
    props = build_reel_props(f, photos)

    docs = caption_docs(copy)
    docs["page"] = html_visible_text(page_html)
    docs["brochure"] = html_visible_text(brochure_html)
    docs["reel"] = reel_text(props)
    report = check_documents(f, docs)
    (out / "factcheck_report.json").write_text(json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    if not report.ok:
        raise GenerationError(report)

    files: list[str] = ["factcheck_report.json"] + [p["landscape"] for p in photos] + [p["portrait"] for p in photos]
    _write(out, "captions.json", json.dumps(copy, indent=2, ensure_ascii=False), files)
    _write(out, "captions.md", captions_markdown(f, copy), files)
    _write(out, "index.html", page_html, files)
    _write(out, "brochure.html", brochure_html, files)
    _write(out, "reel_props.json", json.dumps(props, indent=2, ensure_ascii=False), files)

    if pdf:
        pdf_path = build_brochure_pdf(out / "brochure.html", out / "brochure.pdf")
        pdf_report = check_documents(f, {"brochure.pdf": pdf_text(pdf_path)})
        report.extend(pdf_report)
        if not pdf_report.ok:
            pdf_path.unlink(missing_ok=True)
            _save_report(out, report)
            raise GenerationError(report)
        files.append("brochure.pdf")

    reel_info = None
    if reel_engine != "none":
        mp4, engine, note = render_reel(props, out, out / "reel.mp4", engine=reel_engine)
        reel_info = {"file": "reel.mp4", "engine": engine, "note": note, "probe": probe_video(mp4)}
        files.append("reel.mp4")

    _save_report(out, report)
    manifest = {
        "generated_on": date.today().isoformat(),
        "facts_file": Path(facts_path).name,
        "copy_provider": provider.name,
        "files": files,
        "factcheck": {"ok": report.ok, "documents": report.documents, "claims": len(report.claims)},
        "reel": reel_info,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return GenerationResult(out, report, files, reel_info)


def _save_report(out: Path, report: FactCheckReport) -> None:
    (out / "factcheck_report.json").write_text(json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")


def output_documents(out_dir: str | Path) -> dict[str, str]:
    out = Path(out_dir)
    docs: dict[str, str] = {}
    if (out / "captions.json").exists():
        docs.update(caption_docs(json.loads((out / "captions.json").read_text(encoding="utf-8"))))
    if (out / "index.html").exists():
        docs["page"] = html_visible_text((out / "index.html").read_text(encoding="utf-8"))
    if (out / "brochure.html").exists():
        docs["brochure"] = html_visible_text((out / "brochure.html").read_text(encoding="utf-8"))
    if (out / "reel_props.json").exists():
        docs["reel"] = reel_text(json.loads((out / "reel_props.json").read_text(encoding="utf-8")))
    if (out / "brochure.pdf").exists():
        docs["brochure.pdf"] = pdf_text(out / "brochure.pdf")
    return docs


def check_output_dir(facts_path: str | Path, out_dir: str | Path) -> FactCheckReport:
    """Re-verify already generated assets against a (possibly changed) facts file."""
    docs = output_documents(out_dir)
    if not docs:
        raise FileNotFoundError(f"no generated assets found in {out_dir}")
    return check_documents(load_facts(facts_path), docs)
