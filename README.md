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
```

Local studio (the property form, live preview, approve and publish), bound to 127.0.0.1:

```bash
python3 -m realestate_studio serve --work work --port 8780     # open http://127.0.0.1:8780/
```

Tests: `python3 -m pytest -q tests` (21 tests, including the Cloudflare Worker's routing in Node: facts check and its claim list, missing and wrong facts, approval
gate and reset on changed facts, publish outputs, Claude fallback and Claude output still going through the facts
check, the browser writer matching the Python writer exactly, and the local server's upload checks).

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
facts ──► check facts ──► writer ──► facts check ──► draft ──► approve (named person) ──► publish
          (missing,        (template   (numbers, claims,          (reset if any
           RERA, errors)    or Claude)  banned phrases)            fact changes)
```

- `guard.py` allows a number only if it is a fact (or the derived price per sq ft), and a claim word (RERA, HMDA,
  gated, metro, pool, lake, vastu, returns, east facing and about 60 more) only if the facts mention it. Phrases such
  as "guaranteed returns" or "hurry" are never allowed.
- `approval.py` stores the approver's name and a fingerprint of the facts; publishing refuses a pack whose facts
  changed after approval.

## Layout

```
realestate_studio/   model.py (facts, checks)  writer.py + prompts.py  guard.py  approval.py  pipeline.py
                     listing.py  brochure.py  reel.py  cli.py  webapp.py  web/writer.js  fonts/ (OFL)
demo/                the demo page (landing, live studio form, sample pack, pricing)
sample/              fictional sample flat + drawn photos
sample-output/       the sample pack, drafted, approved and published by the CLI
tests/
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
