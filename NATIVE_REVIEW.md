# Native-language review

Everything Gruha Studio writes today is English: the template writer (`realestate_studio/writer.py` and its
browser copy `realestate_studio/web/writer.js`), the listing page and brochure labels, the reel cards and the
demo page. There is no Telugu, Hindi or Tamil text in this repository (checked on 2026-12-29 by searching every
text file for Devanagari, Telugu and Tamil characters), so nothing needs native-speaker review yet.

Telugu copy is a planned next step (README, "What going live needs"). When regional-language text is added,
whether template lines, labels, prompts or sample facts, list each string here before it is published, and keep
the wording exactly as the native speaker approves it.

| File | String | Language | Status |
|------|--------|----------|--------|
| (none yet) | | | |

The facts guard (`realestate_studio/guard.py`) understands English number words, units and claim words only. Copy
in another language will need its own claim words and number words added to the guard, and to `web/writer.js`,
before the guard can vouch for it.
