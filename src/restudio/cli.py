"""Command line: `python -m restudio generate|check ...`"""
from __future__ import annotations

import argparse
import sys

from .copywriting import CopyError, get_provider
from .facts import FactsError
from .pipeline import GenerationError, check_output_dir, generate
from .reel import ReelError


def _utf8_stdio() -> None:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):  # pragma: no cover
            pass


def main(argv: list[str] | None = None) -> int:
    _utf8_stdio()
    ap = argparse.ArgumentParser(prog="restudio", description="Fact-checked property marketing assets.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate", help="generate page, brochure, captions and reel")
    g.add_argument("facts", help="facts file (.yaml/.yml/.json)")
    g.add_argument("--out", required=True, help="output directory")
    g.add_argument("--copy", choices=["template", "anthropic"], default=None,
                   help="copy provider (default: template, or $RESTUDIO_COPY_PROVIDER)")
    g.add_argument("--reel", choices=["auto", "remotion", "ffmpeg", "none"], default="auto",
                   help="reel renderer: auto = Remotion, falling back to ffmpeg")
    g.add_argument("--no-pdf", action="store_true", help="skip the brochure PDF")
    c = sub.add_parser("check", help="re-check generated assets against a facts file")
    c.add_argument("facts")
    c.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    try:
        if a.cmd == "generate":
            provider = get_provider(a.copy)
            res = generate(a.facts, a.out, copy_provider=provider, reel_engine=a.reel, pdf=not a.no_pdf)
            print(res.report.summary())
            if res.reel:
                p = res.reel["probe"]
                print(f"Reel: {res.reel['engine']} -> {a.out}/reel.mp4 "
                      f"({p['width']}x{p['height']} {p['codec']}, {p['duration']:.1f}s)")
                if res.reel["note"]:
                    print(f"Note: {res.reel['note']}")
            print(f"Wrote {len(res.files)} files to {a.out}")
            return 0
        rep = check_output_dir(a.facts, a.out)
        print(rep.summary())
        return 0 if rep.ok else 1
    except GenerationError as e:
        print(e.report.summary())
        print("Generation stopped: fix the facts or the copy, then run again.", file=sys.stderr)
        return 1
    except (CopyError, FactsError, ReelError, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
