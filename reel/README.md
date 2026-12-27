# reel/ - Remotion composition for the property reel

`PropertyReel` (1080x1920, 30 fps) renders the scenes in the props JSON that the Python
generator writes (`<out>/reel_props.json`). Each scene is a placeholder photo with a Ken
Burns zoom/drift and an animated text overlay (price, BHK, area, amenities, location, CTA +
disclosure). Duration is computed from the props (`calculateMetadata`).

The Python side calls, from this folder:

    npx remotion render src/index.ts PropertyReel <out>/reel.mp4 \
      --props=<props.json> --public-dir=<out> --codec=h264 --crf=26 \
      --pixel-format=yuv420p --browser-executable=<preinstalled chrome-headless-shell>

`--browser-executable` points at the Playwright headless shell already on the machine, so
Remotion never downloads a browser. `src/sample-props.json` is only the Studio preview
default; refresh it by copying `examples/aranya-heights-3bhk/reel_props.json`.

Preview (optional, starts a dev server you must stop yourself):
`npx remotion studio --public-dir=../examples/aranya-heights-3bhk`.
