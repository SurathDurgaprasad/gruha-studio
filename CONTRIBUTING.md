# Contributing to Gruha Studio

Thanks for helping. Issues and pull requests are welcome.

## Before you open a pull request

1. Run the tests: `python3 -m pytest -q -p no:cacheprovider` (see `TESTING.md` for what skips without
   `node` or `ffmpeg`).
2. If you change the writer or the facts check, change both copies: `realestate_studio/writer.py` /
   `guard.py` and the browser copy `realestate_studio/web/writer.js`, then copy it to `demo/writer.js`.
   `tests/test_js_parity.py` fails if they drift apart.
3. Keep the rule that every line of copy comes from the facts. A new claim word, amenity or pattern needs a
   test in `tests/test_guard.py` (or `tests/guard_cases.py`).
4. Never commit an API key, a real person's phone number or email, or real client data. The sample flat,
   agent and photos are made up on purpose.

## Good first contributions

- **Telugu (or other regional-language) copy.** Every regional-language string goes in `NATIVE_REVIEW.md`
  and needs a native speaker's review before it is published. The facts check will also need that
  language's number words and claim words.
- More amenity terms and claim words for the facts check.
- Brochure layouts and colours.
- A voice-over track for the reel.

## Code of conduct

Be kind and specific in reviews. Assume good intent.
