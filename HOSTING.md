# Hosting Gruha Studio for free

Two free pieces, no card needed for either:

| Part | Where | What it does |
|---|---|---|
| Front end | GitHub Pages (`demo/`) | The studio page: form, live preview, facts check, approval, sample pack. Template mode on its own |
| Studio server | Render free web service, Docker runtime (`render.yaml`, `Dockerfile`) | `POST /api/draft` (Claude copy with the visitor's own key), `POST /api/publish` (listing page, brochure PDF, reel), and the whole studio page at its own address |

Visitors bring their own Claude API key, so the server makes no AI calls on its owner's account.

## GitHub Pages

1. Make the repository public (Pages is free for public repositories).
2. Settings, Pages, Build and deployment, Source: **GitHub Actions**.
3. Push to `main` (or run "Deploy front end to GitHub Pages" from the Actions tab). The site is at
   `https://surathdurgaprasad.github.io/gruha-studio/`.

All asset paths are relative, so the page works under `/gruha-studio/`. The deploy job skips itself while the
repository is private.

## Render (studio server)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/SurathDurgaprasad/gruha-studio)

1. Sign up at render.com with GitHub. No card is needed.
2. Press the button above, or New > Blueprint in the dashboard, and pick this repository.
3. Render reads `render.yaml`: one web service, `runtime: docker`, `plan: free`, `Dockerfile`, health check
   `/health`, auto-deploy on every push to `main`, and `USE_SERVER_KEY="0"`. Press Apply.
4. The image builds and starts on Render's `PORT` (usually 10000) as a non-root user. Open
   `https://gruha-studio.onrender.com/health` (the service page shows the exact address).

Settings you can add on the service (Environment tab), all optional: `RES_STUDIO_MODEL`, `RATE_LIMIT`,
`CORS_ORIGINS`. Keep `USE_SERVER_KEY` at `0` on a public service: with `1`, visitors without a key would use the
owner's `ANTHROPIC_API_KEY`. Never add an Anthropic key to `render.yaml`.

Limits of the free service:

- 750 free instance hours a month per workspace, shared by all free services; a sleeping service uses none.
- It sleeps after 15 minutes without traffic, and the next request takes about a minute to wake it.
- No lasting disk: published files are gone after a restart, a redeploy or a spin-down. Download them after
  publishing.
- With no payment method on the account, Render suspends free services when the hours run out instead of
  charging. Don't add a payment method if you want it to stay free.

## Connect the two

Set `apiBase` in `demo/config.js` to the Render service's address, for example:

```js
window.GRUHA_CONFIG = { apiBase: "https://gruha-studio.onrender.com" };
```

and push to `main` (or re-run "Deploy front end to GitHub Pages"). The server allows browser calls (with the `X-Anthropic-Key` header) from
`https://surathdurgaprasad.github.io` and from `http://localhost` / `http://127.0.0.1` on any port. For a fork on
another address, add its origin to `CORS_ORIGINS` on the Render service.

## Try the container on your computer

```bash
docker build -t gruha-studio .
docker run --rm -p 127.0.0.1:7860:7860 gruha-studio   # then open http://127.0.0.1:7860/
```
