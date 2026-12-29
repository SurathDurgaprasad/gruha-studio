"""Command line: check, draft, review, approve, publish, verify, serve."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .approval import NotApproved, approve
from .model import Property, check_facts
from .pipeline import draft, publish, text_exports, verify


def _print_issues(issues):
    for level, title in (("errors", "Fix these"), ("required", "Missing (needed to draft)"),
                         ("publish", "Missing (needed before publishing)"), ("recommended", "Worth adding")):
        if issues.get(level):
            print(f"{title}:")
            for m in issues[level]:
                print(f"  - {m['label']}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="realestate_studio")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("draft", "review", "approve", "publish"):
        s = sub.add_parser(name)
        s.add_argument("--property", required=True, help="property facts JSON")
        s.add_argument("--out", required=True, help="work folder for this listing")
        if name == "draft":
            s.add_argument("--writer", choices=["template", "claude"], default="template")
        if name == "approve":
            s.add_argument("--by", required=True, help="name of the person approving")
        if name == "publish":
            s.add_argument("--photos", required=True, help="folder with the photo files")
            s.add_argument("--no-video", action="store_true")
    s = sub.add_parser("check"); s.add_argument("--property", required=True)
    s = sub.add_parser("verify", help="re-check a published folder against the facts file; exit 1 if any line no longer holds")
    s.add_argument("--property", required=True); s.add_argument("--out", required=True)
    s = sub.add_parser("serve"); s.add_argument("--work", default="work"); s.add_argument("--port", type=int, default=8780)
    s.add_argument("--host", default="127.0.0.1", help="0.0.0.0 only inside the hosting container")
    a = ap.parse_args(argv)

    if a.cmd == "serve":
        from .webapp import serve
        serve(Path(a.work), a.port, a.host)
        return
    try:
        p = Property.load(a.property)
    except (ValueError, json.JSONDecodeError) as e:
        sys.exit(f"Can't read the property file: {e}")
    if a.cmd == "check":
        _print_issues(check_facts(p)); return
    if a.cmd == "verify":
        try:
            found = verify(p, Path(a.out))
        except FileNotFoundError:
            sys.exit(f"Nothing published in {a.out} yet.")
        for x in found:
            print(f"  - {x['where']}: {x['text']!r}: {'; '.join(x['problems'])}")
        if found:
            sys.exit(f"{len(found)} published line(s) are not supported by these facts. Draft, approve and publish again.")
        print("Every published line is supported by these facts."); return
    out = Path(a.out)
    if a.cmd == "draft":
        r = draft(p, out, a.writer)
        _print_issues(r["issues"])
        if not r["ok"]:
            sys.exit("No draft written.")
        if r["rejected"]:
            print(f"Held back {len(r['rejected'])} line(s) the facts don't support:")
            for x in r["rejected"]:
                print(f"  - {x['text']!r}: {'; '.join(x['problems'])}")
        print(f"Draft written to {out / 'pack.json'} (writer: {r['pack']['meta']['writer']})")
    elif a.cmd == "review":
        pack = json.loads((out / "pack.json").read_text(encoding="utf-8"))
        for name, text in text_exports(pack).items():
            print(f"\n=== {name}\n{text}")
        _print_issues(pack["meta"]["issues"])
    elif a.cmd == "approve":
        try:
            rec = approve(out, p, a.by)
        except (NotApproved, ValueError) as e:
            sys.exit(str(e))
        print(f"Approved by {rec['approved_by']} at {rec['approved_at']}")
    elif a.cmd == "publish":
        try:
            m = publish(p, Path(a.photos), out, with_video=not a.no_video)
        except (NotApproved, RuntimeError, ValueError, FileNotFoundError) as e:
            sys.exit(str(e))
        print("Published to", out / "publish")
        for f in m["files"]:
            print("  -", f)
        if m["warnings"]:
            print("Worth adding next time:", ", ".join(m["warnings"]))
