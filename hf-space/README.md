---
title: Gruha Studio
emoji: 🏠
colorFrom: blue
colorTo: pink
sdk: docker
app_port: 7860
pinned: false
license: mit
short_description: Facts-checked property marketing packs, free
---

# Gruha Studio

The studio server for [Gruha Studio](https://github.com/SurathDurgaprasad/gruha-studio), an open-source
real estate marketing studio. Type one property's facts and photos, and get a listing page, an A4 brochure,
social posts, WhatsApp messages and a reel, with every line checked against the facts before a named person
approves it.

This Space runs the whole studio (open it above) and is also the API for the GitHub Pages front end:

- `POST /api/draft`: Claude-written copy with the visitor's own key in the `X-Anthropic-Key` header. The
  key is used for that request only and is never stored or logged. Without it, template copy.
- `POST /api/publish`: listing page, brochure PDF and reel for an approved pack.

No secrets are set on this Space, and it never uses a server-side Anthropic key unless its owner sets
`USE_SERVER_KEY=1`. Published files live on the Space's temporary disk and are gone after a restart.
