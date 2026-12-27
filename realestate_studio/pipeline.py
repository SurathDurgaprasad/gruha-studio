"""draft -> review -> approve -> publish."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from .approval import require_approval
from .guard import guard_pack
from .model import Property, check_facts
from .writer import get_writer


def plain(lines) -> str:
    if isinstance(lines, dict):
        return lines.get("text", "")
    return "\n".join(l["text"] for l in lines if l)


def draft(p: Property, out: Path, writer: str = "template") -> dict:
    out.mkdir(parents=True, exist_ok=True)
    issues = check_facts(p)
    if issues["required"] or issues["errors"]:
        return {"ok": False, "issues": issues}
    pack = get_writer(writer).write(p)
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
            f"{sh['timing']}  [{sh['photo'] or 'end card'}]\n  On screen: {sh['on_screen']['text']}\n  Voice-over: {sh['voiceover']['text']}"
            for sh in pack["reel"]),
    }


def publish(p: Property, photos_dir: Path, out: Path, with_video: bool = True) -> dict:
    from .brochure import build_brochure
    from .listing import build_listing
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
    build_brochure(p, pack, photos_dir, pub / "brochure.pdf", approved=rec)
    for name, text in text_exports(pack).items():
        (pub / name).write_text(text + "\n", encoding="utf-8")
    made = ["listing/index.html", "brochure.pdf", *text_exports(pack)]
    if with_video:
        from .reel import build_reel
        if build_reel(p, pack, photos_dir, pub / "reel-1080x1920.mp4"):
            made.append("reel-1080x1920.mp4")
    manifest = {"approved_by": rec["approved_by"], "approved_at": rec["approved_at"],
                "facts_fingerprint": p.fingerprint(), "files": made,
                "held_back_lines": pack["meta"].get("rejected_lines", []),
                "warnings": [m["label"] for m in pack["meta"]["issues"]["recommended"]]}
    (pub / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest
