# Testing

## How to run

```powershell
cd realestate-studio
.\.venv\Scripts\python -m pytest              # full suite (116 tests, about 1 min on this machine)
.\.venv\Scripts\python -m pytest -m "not slow" # fast subset: no Chromium/ffmpeg/Remotion (111 tests)
```

The 5 tests marked `slow` open Chromium (the listing page in a browser, the brochure PDF),
run ffmpeg, or run a real Remotion render. Each one skips with a reason if its tool is
missing (ffmpeg not on PATH, `reel/node_modules` not installed). The tests make no network
calls: the LLM provider is always a fake client, the browser loads only `file://` URLs
(asserted), and Remotion is pointed at the preinstalled Chromium so it never downloads one.

## Latest run (2026-12-27)

Command: `.\.venv\Scripts\python -m pytest -v --durations=8`
(Windows 11, Python 3.14.4, pytest 9.2.0, Node 24.15.0, ffmpeg 9.1, Remotion 4.0.551)

```
collected 116 items
...
======================= 116 passed in 60.33s (0:01:00) ========================
```

**116 passed, 0 failed, 0 skipped, 0 errors.**

| File | Passed | What it covers |
|------|-------:|----------------|
| `test_factcheck.py` | 48 | known-good text passes; every injected error caught (see below) |
| `test_pipeline.py` | 14 | generation fails on fact errors and writes no assets; generated outputs re-checked against 8 kinds of injected wrong facts plus a removed amenity; CLI generate/check exit codes; missing API key; full run with PDF + ffmpeg reel (slow) |
| `test_copy.py` | 13 | template copy: 2 variants per channel, deterministic, every caption passes the facts check; Anthropic provider with a mocked client (parsing, code fences, disclosure added, refusal, bad JSON, LLM hallucination caught by the checker, key only from env) |
| `test_formatting.py` | 12 | ₹ Cr/L formatting, Indian digit grouping, sq ft to sq m |
| `test_page.py` | 9 | gallery, key-facts table, amenities, SVG map placeholder (no API key), demo-only form (no `mailto:`, no `action`), no external resources, page text passes the facts check, wrong facts caught; **browser test (slow)**: submit shows the demo notice, URL unchanged, gallery thumbnail switches the photo, only `file://` requests |
| `test_facts.py` | 7 | YAML and JSON loading, required fields, consistency checks, fake-contact enforcement |
| `test_reel.py` | 6 | props are 1080x1920 at 30 fps, 15-30 s, all scene kinds present, driven by facts; overlay text passes the facts check, wrong facts caught; **ffprobe-verified renders (slow)**: ffmpeg and Remotion both produce h264 / yuv420p / 1080x1920 / 15-30 s / < 10 MB |
| `test_brochure.py` | 4 | 3 pages, brochure text passes the facts check, wrong areas caught; **PDF (slow)**: 2-4 pages, extracted PDF text contains the disclosures and passes the facts check |
| `test_images.py` | 3 | landscape 1600x1066 + portrait 1080x1920 per photo, distinct, deterministic, defaults |

Slowest tests: the Remotion render takes 35.9 s, full generation with the ffmpeg reel 8.5 s,
the ffmpeg render 6.8 s and the PDF 1.5 s.

### Errors the facts check is shown to catch (each one is a test)

Wrong price (Cr), lakh/crore inconsistency (₹12.5 L vs ₹1.25 Cr), price with no unit,
Western digit grouping, "million", sub-crore amounts written in Cr, wrong maintenance,
wrong price per sq ft, wrong area, sq ft value labelled sq m and the reverse, carpet and
built-up swapped (label before or after the number), wrong BHK, bathrooms, or bedrooms
written as a word, wrong floor or total floors, wrong facing, wrong distance, a distance
attached to the wrong landmark, wrong possession date, wrong registration number, phone
or email, unlisted amenities (theatre, tennis, helipad), 9 risky phrases (best, guaranteed
returns, 100% vastu, Vastu-compliant, assured rental income, No.1, world-class, lowest
price, risk-free), missing registration number, missing "Prices subject to change",
unverified numbers ("Only 5 units left") and percentages. Accepted on purpose: ₹125 L as
an equivalent of ₹1.25 Cr, "Rs. 1.25 crore", amenity synonyms (gym / Gymnasium), claims
listed in `approved_claims`, and landmark names wrapped across lines in PDF text.

### Red-green notes

Every module's tests were written first and seen failing (import errors, then assertion
failures) before the implementation existed. These later fixes each began with a failing
test or check:

* area label after the number ("1,450 sq ft carpet")
* a landmark name wrapped across a line break in the PDF text. The PDF facts-check test
  failed on the first real PDF until this was fixed.
* the Remotion output pixel format: `yuvj420p` until `--pixel-format=yuv420p` was added,
  and the ffmpeg path likewise until `out_range=tv` was added

## Manual checks done (2026-12-27)

* Generated `examples/aranya-heights-3bhk/` with `--reel remotion`. Output:
  `FACTS CHECK PASSED: 391 claims verified across 12 documents.` The reel came out as
  1080x1920 h264 yuv420p, 22.5 s, 1.56 MB. The PDF has 3 pages.
* Rendered the same props with the ffmpeg fallback (`reel_ffmpeg_fallback.mp4`, 1.11 MB,
  same probe values). Compared contact sheets of frames 80, 190, 420 and 640 from both
  reels: the Ken Burns motion and the overlays (price, BHK, area, amenities, CTA,
  disclosure) are legible in each.
* Screenshot review of the page at 1366x900 and 390x844, and of the brochure. Fixed the
  issues this found: the gallery image was stretched (the `height` attribute overrode
  `aspect-ratio`), map labels were clipped at the SVG edge, and the brochure cover crop
  hid the "Placeholder image" label.
* `restudio check samples/wrong-facts-demo.yaml --out examples/aranya-heights-3bhk` exits
  1 with 64 errors (price, carpet area and possession) across captions, page, brochure,
  PDF and reel. The output is saved in `examples/wrong-facts-demo-check.txt`.
* No processes left running afterwards. Remotion Studio was never started.

## Known gaps

* The facts check is rule-based (regex plus vocabulary). It verifies numbers, units,
  amenities from about 30 known terms, a fixed list of risky phrases and the disclosures.
  It cannot judge free-form claims outside those patterns (for example "peaceful
  neighbourhood"). An amenity outside the vocabulary is not detected, although any
  number attached to it still is.
* Text inside images (the placeholder-photo labels) is not OCR-checked. Those labels come
  only from the facts' photo captions.
* The reel has no audio track.
* The `--copy anthropic` path is tested only with a mocked client. No real API call was
  made, because no key was used.
* The browser and Remotion tests depend on the preinstalled ms-playwright Chromium. On a
  machine without one, set `RESTUDIO_CHROMIUM` or the slow tests will fail; the reel
  falls back to ffmpeg with `--reel auto`.
* There is no regional-language copy yet (see NATIVE_REVIEW.md).
