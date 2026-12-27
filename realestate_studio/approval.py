"""Approval gate: nothing is published until a named person approves this exact set of facts."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .model import Property, check_facts


class NotApproved(Exception):
    pass


def approval_path(out: Path) -> Path:
    return out / "approval.json"


def approve(out: Path, p: Property, by: str) -> dict:
    if not by.strip():
        raise ValueError("Give the name of the person approving the pack")
    issues = check_facts(p)
    if issues["required"] or issues["errors"]:
        raise NotApproved("Fix the missing or wrong facts before approving: "
                          + ", ".join(m["label"] for m in issues["required"] + issues["errors"]))
    if issues["publish"]:
        raise NotApproved("Add these before approving: " + ", ".join(m["label"] for m in issues["publish"]))
    rec = {"approved_by": by.strip(), "approved_at": datetime.now().astimezone().isoformat(timespec="seconds"),
           "facts_fingerprint": p.fingerprint()}
    approval_path(out).write_text(json.dumps(rec, indent=2), encoding="utf-8")
    return rec


def require_approval(out: Path, p: Property) -> dict:
    f = approval_path(out)
    if not f.exists():
        raise NotApproved("This pack has not been approved yet. Review it, then run approve.")
    rec = json.loads(f.read_text(encoding="utf-8"))
    if rec.get("facts_fingerprint") != p.fingerprint():
        raise NotApproved("The property facts changed after approval. Review the new draft and approve again.")
    return rec
