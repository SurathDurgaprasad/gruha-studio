# Testing

## How to run

From the repository folder (Linux, macOS, or Windows with `py` in place of `python3`):

```bash
python3 -m pip install -r requirements.txt     # reportlab, Pillow, imageio-ffmpeg, pytest
python3 -m pytest -q -p no:cacheprovider        # 99 tests, about 50 s
node tests/test_demo_page.mjs demo https://gruha-studio.onrender.com   # the demo page's script on its own (Node 18 or later)
```

`-p no:cacheprovider` only stops pytest writing a `.pytest_cache` folder; plain `python3 -m pytest` works too.
The tests make no network calls and need no accounts or API keys: the Claude writer is always a stand-in client,
the web studio is started on 127.0.0.1 on a free port, and the demo page's script runs against a stand-in DOM in
Node.

### What skips, and when

| Test | Needs | Without it |
|------|-------|------------|
| `test_js_parity.py::test_js_matches_python` (5), `test_demo_page.py` (2) | `node` on PATH | skipped with "node not installed" |
| `test_reel.py` | `ffmpeg` on PATH, or `pip install imageio-ffmpeg` | skipped; with ffmpeg but no `ffprobe`, the video is made but its format is not checked |
| `test_guard.py::test_brochure_pdf_text_passes_the_guard` | `pypdf` (only for this test) | skipped |

Nothing needs a browser, Playwright, Docker or the `qrcode` package: the brochure's QR codes are drawn by
ReportLab itself.

## Latest run (2026-12-29, open-source branch)

Command: `python3 -m pytest -q -rs -p no:cacheprovider`
(Linux, Python 3.13, Node 22.24.0, ffmpeg on PATH, ReportLab, Pillow and pypdf installed; no `anthropic` SDK or `imageio-ffmpeg`)

```
99 passed in 44.80s
```

| File | Tests | What it covers |
|------|------:|----------------|
| `test_guard.py` | 66 | the facts guard: a known-good text passes; 26 injected wrong facts are each caught with the right reason; equivalent forms accepted; 18 risky or unsupported phrases caught; the agent's own words count; rent, plot and rounding cases; template copy passes for four property variants; the page-text reader; the second check of finished files stops a publish; `verify` re-checks a published folder after a fact changes; the brochure PDF's text passes |
| `test_studio.py` | 16 | facts checks (missing, wrong, unknown fields), the RERA gate on approval, approval reset when any fact changes, publish outputs, the Claude writer falling back without the SDK and its output still going through the guard |
| `test_byok.py` | 7 | bring your own key: the `X-Anthropic-Key` header is the key Claude is called with; no header means template mode even with a server `ANTHROPIC_API_KEY`; the server key only with `USE_SERVER_KEY=1`; the key never appears in responses, headers, stdout, logs or files in the work folder, even when the SDK's error message contains it; CORS for the Pages origin and localhost; publish uses the previewed Claude copy after the facts check without calling Claude again; the rate limit |
| `test_js_parity.py` | 6 | the browser writer writes exactly what the Python writer writes, its guard reports exactly the same problems for 61 lines on five property variants, and it drops the same lines from a pack; `demo/writer.js` is the same file as `web/writer.js` |
| `test_demo_page.py` | 2 | runs `tests/test_demo_page.mjs` with no server and with an `apiBase`: key panel saves to session or local storage and removes it, never prefills, the key goes only in the header of `/api/draft`, publish sends the approved Claude copy and no key, a fact change goes back to template mode |
| `test_webapp.py` | 1 | the web studio: form page, publish, inline publish, health check, path tricks and fake images refused, missing RERA refused |
| `test_reel.py` | 1 | the reel is H.264, yuv420p, 1080x1920, 15 to 30 s long and under 10 MB (checked with ffprobe) |

### Wrong facts the guard is shown to catch (each one is a test)

Wrong price in crore, lakh/crore mix-up (₹14.2 L for ₹1.42 Cr), a price with no unit, Western digit grouping,
"million", a sub-crore amount written in Cr, wrong maintenance, wrong price per sq ft, wrong area, a sq ft figure
labelled sq m and the reverse, carpet and super built-up swapped, wrong BHK, bathrooms, bedrooms written as a word,
wrong floor or total floors, wrong facing, wrong distance, a real distance next to the wrong place, wrong
possession date, wrong RERA number, phone or email, amenities the facts don't list (home theatre, tennis court,
helipad), "best", "guaranteed returns", "100% vastu", "Vastu-compliant", "assured rental income", "No.1",
"world-class", "lowest price", "risk-free", "hurry", "limited period", unverified numbers ("Only 5 units left",
"100 units sold"), percentages, a possession year or quarter that isn't in the facts, a travel time the agent
didn't give, and links that aren't the listing's.

Accepted on purpose: ₹142 L for ₹1.42 Cr, "Rs. 1.42 crore", the studio's own rounding (₹1.13 Cr for
₹1,12,50,000), gym for Gymnasium, an area label after the number ("1,340 sq ft carpet"), a quarter that contains
the possession month, a monthly rent for a rental, plot areas in sq yd, sq ft and sq m, the agent's own figures
from their highlights (a 200 sq ft terrace), and WhatsApp links to the agent's number.

## Manual checks done (2026-12-29)

* Ran the README quick start into a scratch folder: `check`, `draft`, `review`, `approve`, `publish` all worked;
  publish (with the reel) took about 16 s and its `manifest.json` records the six documents checked a second time.
* Rendered page 3 of the brochure to an image and looked at the WhatsApp and listing QR codes drawn by ReportLab.
  No QR decoder was available here, so the codes were not scanned; scan one with a phone before printing.

## Known gaps

* The guard is rule-based (patterns plus vocabulary). It can't judge free-form claims outside them ("peaceful
  neighbourhood"), and an amenity outside its vocabulary is caught only if a number comes with it.
* A value the agent typed in their own words (a highlight or caption) is accepted even if it contradicts a
  structured field, for example a caption saying "14th floor" for a flat on the 12th.
* The second check covers the listing page and caption files at publish time. The brochure PDF and the reel's
  on-screen cards are built from the same checked lines; the brochure's text is checked in the tests (with pypdf),
  not at publish time, and the reel's frames are not read back.
* The demo form's preview, key panel and Write with Claude were checked with a stand-in page in Node, not in a
  real browser.
* The Claude writer is tested only with a stand-in client. No real API call was made.
* The rate limit trusts the first `X-Forwarded-For` address, which a client can set; it slows casual abuse only.
* The reel has no audio track.
