# Gruha Studio: AI Real Estate Marketing Studio (MVP)

An agent or builder enters one property's facts and photos and gets a complete marketing pack:

- a **listing page** (one static HTML file plus photos, with a WhatsApp enquiry button)
- a three-page **A4 brochure PDF** (cover, details and amenities, photos and contact with WhatsApp and listing QR codes)
- **Instagram, Facebook and LinkedIn** captions, with hashtags
- a **WhatsApp message** and a friendlier **WhatsApp broadcast**
- a **reel script** (shots, on-screen text, voice-over) and a silent **1080x1920 reel video** made from the photos
- `manifest.json`: who approved it, when, and which lines were held back

Copy is written **only from the facts entered**. Every line records the facts it came from, a facts check drops any
line with a number, approval, amenity or place the agent didn't supply, and **nothing is published until a named
person approves this exact set of facts**.

The flat, project, agent, phone number and photos in `sample/` are made up; the photos are drawings.

## Quick start

```bash
python3 -m pip install -r requirements.txt
python3 sample/draw_photos.py sample/photos          # placeholder photos for the sample flat
python3 -m realestate_studio check   --property sample/neeladri-1204.json
python3 -m realestate_studio draft   --property sample/neeladri-1204.json --out work/neeladri
python3 -m realestate_studio review  --property sample/neeladri-1204.json --out work/neeladri
python3 -m realestate_studio approve --property sample/neeladri-1204.json --out work/neeladri --by "Your name"
python3 -m realestate_studio publish --property sample/neeladri-1204.json --out work/neeladri --photos sample/photos
# files are in work/neeladri/publish/
python3 -m realestate_studio verify  --property sample/neeladri-1204.json --out work/neeladri
# re-checks the published words against the facts file (exit 1 if a changed fact makes any line wrong)
```

On Windows, use `py` in place of `python3` (PowerShell or Command Prompt); the commands are otherwise the same.
The reel needs `ffmpeg` on PATH (`sudo apt install ffmpeg`, `brew install ffmpeg`, `winget install ffmpeg`) or
`python3 -m pip install imageio-ffmpeg`; without either, `publish` skips the video and says so in `manifest.json`.

Local studio (the property form, live preview, approve and publish), bound to 127.0.0.1:

```bash
python3 -m realestate_studio serve --work work --port 8780     # open http://127.0.0.1:8780/
```

Tests: `python3 -m pytest -q -p no:cacheprovider` (91 tests; `node tests/test_worker.mjs` runs the Worker's routing on
its own). What they cover, and what skips when a tool is missing, is in `TESTING.md`.

## Claude-written copy

`draft --writer claude` asks Claude for warmer copy in the same line-by-line shape (`realestate_studio/prompts.py`
holds the system prompt and the JSON schema). It uses structured outputs, server-side refusal fallbacks and
`effort: medium`, model `claude-opus-5-6` by default (`RES_STUDIO_MODEL` to change). Its output still goes through
the facts check. With no SDK or credentials it falls back to the template writer and says so in `pack.json`.

```bash
python3 -m pip install anthropic
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

Claude Opus 5.6 needs 30-day data retention on the API account; on a zero-retention account use `claude-opus-5-5`.

## Property facts file

JSON with these fields (all optional unless marked):

| Field | Notes |
|---|---|
| `listing_type`*, `property_type`* | `Sale` or `Rent`; `Apartment`, `Villa`, `Independent house`, `Plot`, `Commercial office` |
| `locality`*, `city`*, `price_inr`* | price in rupees (monthly rent for `Rent`) |
| `rera` | RERA registration number, or `Not applicable`. **Needed before approval.** |
| `project_name`, `price_note`, `bhk`, `bathrooms`, `balconies`, `carpet_sqft`, `super_builtup_sqft`, `plot_sqyd`, `floor`, `total_floors`, `facing`, `furnishing`, `parking`, `possession`, `age_years`, `maintenance_inr`, `listing_url` | |
| `highlights`, `amenities`, `nearby` | lists in the agent's own words; used as written |
| `photos` | `[{"file": "kitchen.jpg", "caption": "Modular kitchen"}]` |
| `agent`* | `name`*, `phone`*, `whatsapp`, `agency`, `email` |

Unknown fields are refused, so a typo can't silently drop a fact.

## How copy stays true

```
facts ──► check facts ──► writer ──► facts check ──► draft ──► approve (named person) ──► publish ──► facts check
          (missing,        (template   (each line:                (reset if any               of the finished
           RERA, errors)    or Claude)  values, claims)            fact changes)               page and captions)
```

- `guard.py` reads each line left to right. Rupee amounts, areas (sq ft, sq m, sq yd), BHK and room counts (digits
  or words), floors, facing, distances, dates, RERA numbers, phone numbers, emails and links are each checked
  against the fact they describe: the price must be the price (or the monthly rent or maintenance where the line
  says "a month"), a carpet area must be the carpet area, a sq m figure must be a true conversion, and a distance
  next to "Metro station" must be the metro's distance. Anything the agent wrote word for word in their own text
  (highlights, nearby, captions) counts as a fact. A final sweep refuses any other number.
- Amenities are checked against about 30 known terms with synonyms (gym / gymnasium), so a helipad, theatre or
  tennis court the facts don't mention is held back. Claim words (RERA, HMDA, gated, metro, lake, vastu, luxury,
  best, east facing and about 50 more) need the agent's own words behind them. Phrases such as "guaranteed
  returns", "risk-free", "No.1" or "hurry" are never allowed. Prices must use lakh/crore and Indian digit grouping.
- `approval.py` stores the approver's name and a fingerprint of the facts; publishing refuses a pack whose facts
  changed after approval.
- Publishing checks the finished listing page and caption files once more and stops, writing nothing, if any line
  there is unsupported (for example a template change that adds a claim).
- The demo form's preview and its "Test the facts check" box run the same guard in the browser (`web/writer.js`),
  listing any held-back lines; `tests/test_js_parity.py` checks it gives exactly the same answers as `guard.py`.

The guard is rule-based: it can't judge a free-form claim outside its patterns ("peaceful neighbourhood"), and an
amenity outside its vocabulary is only caught if a number comes with it. That is why a named person still approves
every pack.

## Layout

```
realestate_studio/   model.py (facts, checks)  writer.py + prompts.py  guard.py  approval.py  pipeline.py
                     listing.py  brochure.py  reel.py  cli.py  webapp.py  web/writer.js  fonts/ (OFL)
demo/                the demo page (landing, live studio form, sample pack, pricing)
sample/              fictional sample flat + drawn photos
sample-output/       the sample pack, drafted, approved and published by the CLI
tests/               test_guard.py (facts check), test_studio.py (draft, approval, publish), test_js_parity.py,
                     test_webapp.py, test_reel.py, test_worker.mjs (Cloudflare Worker routing)
TESTING.md           how to run the tests, latest results, what skips and why
NATIVE_REVIEW.md     regional-language strings that need a native speaker (none yet)
```

`web/writer.js` is the browser copy of the writer and facts check used by the form; `tests/test_js_parity.py`
checks it writes exactly what the Python writer writes. `demo/writer.js` is a copy of it.

## What going live needs

The hosting plan, costs and deploy files are in `HOSTING.md` (Cloudflare Worker + Containers + R2).

1. **Hosting** for the studio (a small Python service, or the form on Cloudflare Pages with the pipeline in a
   container) and for listing pages (static files on Pages or R2), with a domain.
2. **Accounts and storage** per agent (for example Supabase): sign-in, saved properties, photos, approvals.
3. **Claude API credentials**, billed separately from a Claude subscription, if you want Claude-written copy.
4. **Payments** (for example Razorpay) for the plans on the demo page, which are proposed prices.
5. **A check with a Telangana RERA consultant** of the advertising rules the facts check enforces, plus terms and a
   privacy policy.
6. Nice next steps: Telugu copy, a voice-over for the reel, brochure colours and logo per agency, and price-change
   republishing for the Agent plan.

Fonts: Young Serif and Figtree, SIL Open Font License (`realestate_studio/fonts/OFL-*.txt`).
