# Gruha Studio

**Type a property's facts once and get its whole marketing pack, with every sentence checked against those facts.**

Gruha Studio is a free, open-source marketing studio for real estate agents and builders in India. You enter one
property's details and photos, and it makes:

- a **listing page** (one static HTML file plus photos, with a WhatsApp enquiry button)
- a three-page **A4 brochure PDF** (cover, details and amenities, photos and contact with WhatsApp and listing QR codes)
- **Instagram, Facebook and LinkedIn** captions, with hashtags
- a **WhatsApp message** and a friendlier **WhatsApp broadcast**
- a **reel script** (shots, on-screen text, voice-over) and a silent **1080x1920 reel video** made from the photos
- `manifest.json`: who approved it, when, and which lines were held back

Copy is written **only from the facts entered**. Every line records the facts it came from, a facts check drops any
line with a number, approval, amenity or place the agent didn't supply, and **nothing is published until a named
person approves this exact set of facts**.

<!-- Add a screenshot here: docs/screenshot.png (the studio form with the live pack preview). -->

**Live demo:** coming soon (link placeholder).

The flat, project, agent, phone number and photos in `sample/` are made up; the photos are drawings.

## Features

- **Live studio form**: change any fact and the pack rewrites itself; point at a sentence to see which facts it
  came from.
- **Facts check** in Python and in the browser (the same rules, tested to give the same answers).
- **Named approval** that resets when any fact changes.
- **Template writer** that needs no AI and no network, and an optional **Claude writer** for warmer copy.
- **Publishing** of the listing page, brochure, captions and reel, with a second facts check of the finished files.
- **CLI** for scripted use: `check`, `draft`, `review`, `approve`, `publish`, `verify`, `serve`.

## Bring your own Claude key

AI-written copy uses **your own** Anthropic API key. Nobody else's key is used for your requests, and the studio's
host never pays for them; your usage is billed to your own Anthropic account.

- In the studio, press **Your Claude key**, paste a key (get one at https://platform.claude.com/settings/keys) and
  press **Save key**. Unticked, "Remember on this device" keeps it in this tab's `sessionStorage` only; ticked, in
  this browser's `localStorage`. **Remove key** forgets it.
- **Write with Claude** sends the facts to the studio server with the key in the `X-Anthropic-Key` header. The
  server builds a Claude client for that one request, never stores or logs the key, and never sends it back.
  Claude's copy still goes through the facts check, and lines it can't support are listed under "Held back".
- **Publish** sends the Claude copy you approved, not the key, so Claude is not asked twice.
- Without a key the studio works in **template mode**, labelled in the page.
- A server-wide `ANTHROPIC_API_KEY` is used only by the CLI (`draft --writer claude`). The web endpoints ignore
  it unless the server's owner sets `USE_SERVER_KEY=1` (off by default), so a public demo never spends its
  owner's money.

The model is `claude-opus-5-6` by default (`RES_STUDIO_MODEL` to change). The writer uses structured outputs,
server-side refusal fallbacks and `effort: medium`; `realestate_studio/prompts.py` holds the system prompt and the
JSON schema. Claude Opus 5.6 needs 30-day data retention on the API account; on a zero-retention account set
`RES_STUDIO_MODEL=claude-opus-5-5`.

**Privacy:** in template mode nothing you type leaves your browser. Write with Claude sends the facts to the studio
server and from there to Anthropic. Publish sends the facts and photos to the studio server, which writes the
files to its work folder.

## Run it locally

Python 3.10 or later.

```bash
git clone https://github.com/SurathDurgaprasad/gruha-studio
cd gruha-studio
python3 -m pip install -r requirements.txt
python3 -m pip install anthropic          # only for Claude-written copy
python3 -m realestate_studio serve --work work --port 8780     # open http://127.0.0.1:8780/
```

On Windows, use `py` in place of `python3`. The reel needs `ffmpeg` on PATH (`sudo apt install ffmpeg`,
`brew install ffmpeg`, `winget install ffmpeg`) or `imageio-ffmpeg` from `requirements.txt`; without either,
`publish` skips the video and says so in `manifest.json`.

Or open `demo/index.html` straight from the folder (or any static server, for example
`python3 -m http.server -d demo 8000`) for the form in template mode.

The same pipeline from the command line:

```bash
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

`draft --writer claude` uses your own credentials (`ant auth login` or `ANTHROPIC_API_KEY`); with no SDK or
credentials it falls back to the template writer and says so in `pack.json`.

Server settings (environment variables, all optional):

| Variable | Default | What it does |
|---|---|---|
| `PORT` | set by Render (usually 10000); 7860 otherwise | port the studio server listens on in the Docker image |
| `RES_STUDIO_MODEL` | `claude-opus-5-6` | Claude model for the Claude writer |
| `USE_SERVER_KEY` | off | `1` lets the web endpoints use the server's own Anthropic credentials when a visitor sends no key |
| `RATE_LIMIT` | 30 | POST requests per client in 10 minutes (`0` turns the limit off) |
| `CORS_ORIGINS` | none | extra browser origins, comma-separated, allowed to call the API besides `https://surathdurgaprasad.github.io` and localhost |

## Run the tests

```bash
python3 -m pip install -r requirements.txt
python3 -m pytest -q -p no:cacheprovider        # 99 tests
```

The tests make no network calls and need no keys. What they cover, and what skips without `node` or `ffmpeg`, is
in `TESTING.md`.

## Deploy it for free

- **Front end on GitHub Pages.** `.github/workflows/pages.yml` publishes `demo/` on every push to `main` once the
  repository is public (Settings, Pages, Source: GitHub Actions). On its own the Pages copy runs in template mode.
- **Studio server on Render** (free web service, Docker). See "Deploy the backend free on Render" below.
- **Connect them:** set `apiBase` in `demo/config.js` to the Render address and push to `main`.

More in `HOSTING.md`.

## Deploy the backend free on Render

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/SurathDurgaprasad/gruha-studio)

`render.yaml` at the repository root is a Render Blueprint: one free Docker web service built from `Dockerfile`,
health check `/health`, redeployed on every push to `main`, with `USE_SERVER_KEY` set to `"0"` so visitors always
use their own Claude key. No secret is stored in it.

1. Sign up at render.com with your GitHub account. No card is needed.
2. Press the button above, or in the Render dashboard choose **New > Blueprint**.
3. Pick this repository (`SurathDurgaprasad/gruha-studio`), check the service it shows, and press **Apply**.
4. When the first build finishes, open `https://gruha-studio.onrender.com/health` (Render shows the exact
   address on the service page; it can have a suffix if the name is taken).

Free-tier limits, in plain words:

- 750 free instance hours a month per workspace, shared by all your free services. A sleeping service uses none.
- The service sleeps after 15 minutes without visitors; the next visit wakes it, which takes about a minute.
- There is no lasting disk: published files are lost on a restart, a redeploy or when it sleeps. Download what you
  need right after publishing.
- With no payment method on the account, Render suspends free services when the hours run out instead of charging.
  **Don't add a payment method if you want it to stay free.**
- 512 MB of memory and 0.1 CPU, so drafting and publishing (especially the reel) are slower than on a computer.

Point the GitHub Pages front end at it: set `apiBase` in `demo/config.js` to the Render address, for example

```js
window.GRUHA_CONFIG = { apiBase: "https://gruha-studio.onrender.com" };
```

and push to `main` (or re-run "Deploy front end to GitHub Pages" from the Actions tab). The server allows calls
from `https://surathdurgaprasad.github.io` and localhost; for another origin set `CORS_ORIGINS` on the Render
service (Environment tab).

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

## Project structure

```
realestate_studio/   model.py (facts, checks)  writer.py + prompts.py  guard.py  approval.py  pipeline.py
                     listing.py  brochure.py  reel.py  cli.py  webapp.py (web studio + API)  web/writer.js  fonts/ (OFL)
demo/                the studio page (landing, live studio form, sample pack, open source), config.js, writer.js
sample/              fictional sample flat + drawn photos
sample-output/       the sample pack, drafted, approved and published by the CLI
tests/               test_guard.py (facts check), test_studio.py (draft, approval, publish), test_js_parity.py,
                     test_webapp.py, test_byok.py (your own key), test_demo_page.mjs (page script), test_reel.py
.github/workflows/   tests, GitHub Pages
render.yaml          Render Blueprint for the free studio server
TESTING.md           how to run the tests, latest results, what skips and why
NATIVE_REVIEW.md     regional-language strings that need a native speaker (none yet)
```

`web/writer.js` is the browser copy of the writer and facts check used by the form; `tests/test_js_parity.py`
checks it writes exactly what the Python writer writes. `demo/writer.js` is a copy of it.

## Contributing

Pull requests are welcome; see `CONTRIBUTING.md`. Telugu copy is the most wanted next step: every
regional-language string is listed in `NATIVE_REVIEW.md` for a native speaker to review before it is published.
Other ideas: a voice-over for the reel, brochure colours and logo per agency, and more facts-check rules. The
advertising rules the facts check enforces have not been reviewed by a RERA consultant; treat it as a helper, and
have a person approve every pack.

## Licence

MIT, see `LICENSE`. Fonts: Young Serif and Figtree, SIL Open Font License (`realestate_studio/fonts/OFL-*.txt`).
