# Hosting Gruha Studio for free

Two free pieces, no card needed for either:

| Part | Where | What it does |
|---|---|---|
| Front end | GitHub Pages (`demo/`) | The studio page: form, live preview, facts check, approval, sample pack. Template mode on its own |
| Studio server | Hugging Face Space, Docker SDK, CPU basic (`Dockerfile`) | `POST /api/draft` (Claude copy with the visitor's own key), `POST /api/publish` (listing page, brochure PDF, reel), and the whole studio page at its own address |

Visitors bring their own Claude API key, so the server makes no AI calls on its owner's account.

## GitHub Pages

1. Make the repository public (Pages is free for public repositories).
2. Settings, Pages, Build and deployment, Source: **GitHub Actions**.
3. Push to `main` (or run "Deploy front end to GitHub Pages" from the Actions tab). The site is at
   `https://surathdurgaprasad.github.io/gruha-studio/`.

All asset paths are relative, so the page works under `/gruha-studio/`. The deploy job skips itself while the
repository is private.

## Hugging Face Space

1. Sign in at huggingface.co and create a **write** access token (Settings, Access Tokens).
2. In the GitHub repository: Settings, Secrets and variables, Actions. Add the secret `HF_TOKEN` (the token)
   and the variable `HF_SPACE` (for example `your-name/gruha-studio`).
3. Actions tab, "Deploy studio server to Hugging Face Spaces", Run workflow. It creates the Space if needed (Docker
   SDK) and uploads `Dockerfile`, `realestate_studio/`, `demo/` and `LICENSE`, with `hf-space/README.md` as the
   Space's README. With no token or variable it stops with a notice and pushes nothing.
4. The Space builds the image and starts on port 7860 as a non-root user. Open it to check, then try
   `https://your-name-gruha-studio.hf.space/health`.

Settings you can add on the Space (Settings, Variables and secrets), all optional: `RES_STUDIO_MODEL`,
`RATE_LIMIT`, `CORS_ORIGINS`. Leave `USE_SERVER_KEY` unset on a public Space: with it set to `1`, visitors without
a key would use the Space owner's `ANTHROPIC_API_KEY`.

Limits of the free Space: it sleeps after a while without visitors (the first request wakes it, which takes a
minute), and its disk is temporary, so published files are gone after a restart. Download the files after
publishing.

## Connect the two

Set `apiBase` in `demo/config.js` to the Space's address, for example:

```js
window.GRUHA_CONFIG = { apiBase: "https://your-name-gruha-studio.hf.space" };
```

and push to `main`. The Space allows browser calls (with the `X-Anthropic-Key` header) from
`https://surathdurgaprasad.github.io` and from `http://localhost` / `http://127.0.0.1` on any port. For a fork on
another address, add its origin to `CORS_ORIGINS`.

## Try the container on your computer

```bash
docker build -t gruha-studio .
docker run --rm -p 127.0.0.1:7860:7860 gruha-studio   # then open http://127.0.0.1:7860/
```
