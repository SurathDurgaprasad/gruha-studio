"""draft -> review -> approve -> publish."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from .approval import require_approval
from .guard import FactsCheckFailed, check_documents, guard_pack, html_visible_text
from .model import Property, check_facts
from .writer import get_writer


def plain(lines) -> str:
    if isinstance(lines, dict):
        return lines.get("text", "")
    return "\n".join(l["text"] for l in lines if l)


def draft(p: Property, out: Path, writer="template", api_key: str | None = None) -> dict:
    """writer: "template", "claude" or a writer object. api_key: a caller's own Anthropic key for the
    Claude writer, used for this call only."""
    out.mkdir(parents=True, exist_ok=True)
    issues = check_facts(p)
    if issues["required"] or issues["errors"]:
        return {"ok": False, "issues": issues}
    pack = get_writer(writer, api_key).write(p)
    rejected = guard_pack(pack, p)
    pack["meta"].update({"facts_fingerprint": p.fingerprint(), "rejected_lines": rejected, "issues": issues})
    (out / "pack.json").write_text(json.dumps(pack, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "property.json").write_text(json.dumps(p.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    # an approval for older facts no longer counts
    a = out / "approval.json"
    if a.exists() and json.loads(a.read_text()).get("facts_fingerprint") != p.fingerprint():
        a.unlink()
    return {"ok": True, "pack": pack, "issues": issues, "rejected": rejected}


def text_exports(pack: dict) -> dict[str, str]:
    s = pack["social"]
    return {
        "instagram.txt": plain(s["instagram"]["caption"]) + "\n\n" + s["instagram"]["hashtags"]["text"],
        "facebook.txt": plain(s["facebook"]["caption"]),
        "linkedin.txt": plain(s["linkedin"]["caption"]),
        "whatsapp-message.txt": plain(pack["whatsapp"]["short"]),
        "whatsapp-broadcast.txt": plain(pack["whatsapp"]["broadcast"]),
        "reel-script.txt": "\n".join(
            f"{sh['timing']}  [{sh['photo'] or 'end card'}]\n  On screen: {sh.get('on_screen', {}).get('text', '')}\n  Voice-over: {sh.get('voiceover', {}).get('text', '')}"
            for sh in pack["reel"]),
    }


def finished_texts(pub: Path) -> dict[str, str]:
    """The words a buyer reads in a published folder: listing page text and caption files."""
    docs = {}
    page = pub / "listing" / "index.html"
    if page.exists():
        docs["listing/index.html"] = html_visible_text(page.read_text(encoding="utf-8"))
    for f in sorted(pub.glob("*.txt")):
        if f.name != "reel-script.txt":
            docs[f.name] = f.read_text(encoding="utf-8")
    return docs


def verify(p: Property, out: Path) -> list[dict]:
    """Re-check an already published folder against (possibly changed) facts, like the laptop build's
    `check` command. Returns the unsupported lines; an empty list means every line still holds."""
    from .listing import approval_stamp
    pub = out / "publish"
    m = json.loads((pub / "manifest.json").read_text(encoding="utf-8"))
    return check_documents(finished_texts(pub), p, ignore=(approval_stamp(p, m),))


def publish(p: Property, photos_dir: Path, out: Path, with_video: bool = True) -> dict:
    from .brochure import build_brochure
    from .listing import approval_stamp, build_listing
    pack = json.loads((out / "pack.json").read_text(encoding="utf-8"))
    rec = require_approval(out, p)
    if pack["meta"].get("facts_fingerprint") != p.fingerprint():
        raise RuntimeError("pack.json was drafted from other facts; run draft again")
    pub = out / "publish"
    if pub.exists():
        shutil.rmtree(pub)
    (pub / "listing" / "img").mkdir(parents=True)
    for ph in p.photos:
        src = photos_dir / ph.file
        if src.exists():
            shutil.copy2(src, pub / "listing" / "img" / ph.file)
    build_listing(p, pack, pub / "listing" / "index.html", img_prefix="img/", approved=rec)
    for name, text in text_exports(pack).items():
        (pub / name).write_text(text + "\n", encoding="utf-8")
    # Second facts check, on the finished words: catches anything a page template adds around the
    # checked lines. The reel script is left out because its lines are the pack's, plus shot timings.
    docs = finished_texts(pub)
    found = check_documents(docs, p, ignore=(approval_stamp(p, rec),))
    if found:
        shutil.rmtree(pub)
        raise FactsCheckFailed("Not published: the finished files say things the facts don't support: "
                               + "; ".join(f"{x['where']}: {x['text']!r} ({', '.join(x['problems'])})" for x in found[:5]))
    build_brochure(p, pack, photos_dir, pub / "brochure.pdf", approved=rec)
    made = ["listing/index.html", "brochure.pdf", *text_exports(pack)]
    if with_video:
        from .reel import build_reel
        if build_reel(p, pack, photos_dir, pub / "reel-1080x1920.mp4"):
            made.append("reel-1080x1920.mp4")
    manifest = {"approved_by": rec["approved_by"], "approved_at": rec["approved_at"],
                "facts_fingerprint": p.fingerprint(), "files": made,
                "facts_check": {"documents_checked": sorted(docs), "problems": 0},
                "held_back_lines": pack["meta"].get("rejected_lines", []),
                "warnings": [m["label"] for m in pack["meta"]["issues"]["recommended"]]}
    (pub / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest
