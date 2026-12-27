# realestate-studio

Turns a property facts file (YAML or JSON) into a set of marketing assets, and refuses to
ship any of them if the text says something the facts file doesn't back up.

From one facts file it produces:

1. **Listing web page**: a static `index.html` with a photo gallery, key facts table,
   amenities, a schematic map (no API key, no network) and a demo-only enquiry form. The
   form sends nothing; submitting it shows a "Demo only: nothing was sent" notice. There
   is no `mailto:`.
2. **Brochure PDF**: three A4 pages, printed from HTML with Playwright Chromium.
3. **Social captions**: Instagram, Facebook, WhatsApp and a portal-style listing
   description, two variants each (`captions.json` and `captions.md`).
4. **Reel video**: a 22.5 s vertical 1080x1920 H.264 MP4. Placeholder photos get Ken Burns
   motion and animated overlays for price, BHK, area, top amenities, location and a CTA
   with the disclosures. It is rendered with **Remotion**. An **ffmpeg** pipeline is the
   fallback.
5. **Facts check**: extracts every number, unit, amenity and claim from all generated text
   (every caption, the page, the brochure HTML, the brochure PDF text and the reel overlay
   props) and verifies it against the facts file. **Any error fails generation.**

All sample data is made up: the project (Aranya Heights), the builder, the locality, the
city, the agent, the phone number (`+91 90000 00012`), the `example.com` email and the
registration number `SAMPLE-RERA-0000`. The photos are placeholders drawn with Pillow.

## Setup (Windows 11, Python 3.14, Node 24, ffmpeg on PATH)

```powershell
cd realestate-studio
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pip install -e .
cd reel; npm install; cd ..        # Remotion (local node_modules only)
```

No `playwright install` is needed. `restudio.browser.find_chromium()` finds the
`chrome-headless-shell` / Chromium build that is already in `%LOCALAPPDATA%\ms-playwright`.
That build is passed to Playwright (`executable_path`) for the PDF and to Remotion
(`--browser-executable`) for the reel, so neither one downloads a browser. To use a
specific browser, set `RESTUDIO_CHROMIUM`.

## Usage

```powershell
# everything: page, brochure PDF, captions, reel (Remotion, falling back to ffmpeg)
.\.venv\Scripts\python -m restudio generate samples\aranya-heights-3bhk.yaml --out out\aranya

# choose the reel renderer, or skip slow parts
... generate FACTS --out DIR --reel remotion|ffmpeg|auto|none [--no-pdf]

# optional LLM copy (needs ANTHROPIC_API_KEY); its output is still fact-checked
... generate FACTS --out DIR --copy anthropic

# re-check existing assets against a (changed) facts file; exit 1 on any error
.\.venv\Scripts\python -m restudio check samples\wrong-facts-demo.yaml --out examples\aranya-heights-3bhk
```

Exit codes: `0` means OK, `1` means the facts check failed (generation stops, and only
`factcheck_report.json` and the photos are written), `2` means a usage or setup error
(for example a missing API key or a missing ffmpeg).

### Output folder

| File | What it is |
|------|------------|
| `index.html` + `photos/` | listing page (open it straight from disk) |
| `brochure.pdf`, `brochure.html` | 3-page A4 brochure and its source |
| `captions.json`, `captions.md` | 4 channels x 2 variants |
| `reel.mp4`, `reel_props.json` | reel and the props that drove it |
| `factcheck_report.json` | documents checked, claims by kind, errors |
| `manifest.json` | files, copy provider, reel engine and its ffprobe data |

A complete sample set is in `examples/aranya-heights-3bhk/` (about 4 MB in total). Its
`reel.mp4` was rendered with Remotion (about 1.6 MB). `reel_ffmpeg_fallback.mp4` is the
same props rendered by the ffmpeg path, for comparison. `examples/wrong-facts-demo-check.txt`
shows the checker failing those assets against `samples/wrong-facts-demo.yaml`.

## Facts file

See `samples/aranya-heights-3bhk.yaml`. Required fields are project, builder, locality,
city, property_type, bhk, bedrooms, bathrooms, carpet/built-up area (sq ft), floor,
total_floors, facing, price_inr, maintenance_inr_per_month, possession (`YYYY-MM`),
registration_number, amenities, landmarks (name and distance_km) and agent. Optional fields
are listing_id, balconies, furnishing, parking, highlights, photos (id, kind, caption) and
`approved_claims`. Validation rejects inconsistent facts, such as built-up < carpet or
floor > total_floors. It also rejects contact details that don't look fake: the email must
end in `@example.com/.org/.net` and the phone must match `+91 90000 000XX`.

## Facts check: what it verifies

The checker reads each document from left to right. Each extractor marks the characters it
has understood, and a final sweep flags any number that is still unexplained.

| Check | Example it catches | Code |
|-------|--------------------|------|
| Price value (₹, Rs., INR; Cr/crore/L/lakh) | `₹1.15 Cr` when the price is ₹1.25 Cr; `₹12.5 L` vs ₹1.25 Cr | `price_mismatch` |
| Lakh/crore equivalence | `₹125 L` is accepted (= ₹1.25 Cr) | - |
| Price formatting | `₹12,500,000` (Western grouping), `₹12.5 million`, `₹0.0045 Cr` | `price_format` |
| Maintenance, price per sq ft | `₹3,500/month`, wrong `₹/sq ft` | `price_mismatch` |
| Area value and label | carpet/built-up swapped; wrong figure | `area_mismatch` |
| Units | a sq ft figure labelled sq m, or the reverse (sq m conversions are allowed) | `unit_mismatch` |
| BHK, bedrooms, bathrooms, balconies (digits or words) | `4 BHK`, `four bedrooms` | `count_mismatch` |
| Floor, total floors | `15th floor`, `floor of 30` | `floor_mismatch` |
| Facing | `North-facing` | `facing_mismatch` |
| Distances, matched to the nearest landmark named nearby | `Metro 18 km` (18 km is the airport); travel times | `distance_mismatch` |
| Possession (month-year, `YYYY-MM`, quarter, "possession 2028") | `March 2026` | `possession_mismatch` |
| Registration number, phone, email | `SAMPLE-RERA-1234`, wrong phone | `registration_mismatch`, `contact_mismatch` |
| Amenities (about 30-term vocabulary with synonyms) | "Home theatre", "Tennis court", "helipad" when they aren't in the facts | `unlisted_amenity` |
| Superlatives / risky claims (unless listed in `approved_claims`) | best, No.1, world-class, guaranteed/assured returns, 100% vastu, vastu, luxury, appreciation, risk-free | `risky_claim` |
| Mandatory disclosures, in every document | registration number, "Prices subject to change" | `missing_disclosure` |
| Any other number | "Only 5 units left", "12% appreciation" | `unverified_number` |

## Architecture

```
facts.yaml -> facts.py (load + validate) -----------------------------------------+
                 |                                                                |
          images.py (Pillow placeholders: landscape + portrait)                   |
          copywriting.py  CopyProvider -> Template (default) | Anthropic (opt.)   |
          page.py / brochure.py (Jinja2 templates in src/restudio/templates)      |
          reel.py build_reel_props() -> props JSON                                |
                 |                                                                v
          pipeline.generate(): factcheck.check_documents(all texts) -- error? -> stop (exit 1)
                 | ok
          write html/captions/props -> brochure PDF (Playwright) -> re-check PDF text
                 -> reel: Remotion (reel/, npx remotion render) or ffmpeg fallback
                 -> ffprobe -> manifest.json
```

* `src/restudio/factcheck.py` holds the checker. `html_visible_text()` turns HTML into the
  text a reader actually sees, including alt, title and placeholder text.
* `src/restudio/copywriting.py` holds the `CopyProvider` protocol. `AnthropicCopyProvider`
  uses the official `anthropic` SDK (`claude-opus-5-5`, server-side refusal fallback,
  JSON output) and adds the disclosure line itself. Tests inject a fake client, so they
  never touch the network.
* `reel/` is the Remotion project: `src/PropertyReel.tsx`, `src/Scene.tsx` and a zod
  schema in `src/schema.ts`. `calculateMetadata` sets the duration from the props.
* `src/restudio/reel.py` renders the reel with Remotion (`render_reel_remotion`) or with
  ffmpeg (`render_reel_ffmpeg`: Pillow overlay PNGs plus `zoompan` per scene, then concat).
  `probe_video` reads the result with ffprobe.

### Reel: the two render paths

* **Remotion (primary; this is what produced `examples/.../reel.mp4`).** The Python side
  runs `npx remotion render src/index.ts PropertyReel <out>/reel.mp4 --props=<json>
  --public-dir=<out> --browser-executable=<preinstalled headless shell>`. It works here
  without any browser download.
* **ffmpeg fallback.** Each scene is encoded separately: the portrait photo goes through
  `zoompan` (zoom plus drift), a Pillow-drawn transparent overlay PNG fades in on top, and
  the clips are concatenated with `-c copy`. `--reel auto` uses this path when Remotion
  fails (for example when `node_modules` is missing or the browser is blocked), and
  `manifest.json` records which path ran and why.

## Environment variables

See `.env.example`. Secrets are read only from the environment; nothing is hardcoded.

| Variable | Purpose |
|----------|---------|
| `ANTHROPIC_API_KEY` | only for `--copy anthropic` |
| `RESTUDIO_COPY_PROVIDER` | `template` (default) or `anthropic` |
| `RESTUDIO_LLM_MODEL` | model override for the LLM provider |
| `RESTUDIO_CHROMIUM` | explicit Chromium / headless-shell path |

## Tests

`.\.venv\Scripts\python -m pytest`. See [TESTING.md](TESTING.md) for coverage and the
latest results.
