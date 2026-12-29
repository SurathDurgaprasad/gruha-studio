# Gruha Studio hosting plan (Dec 27, 2026)

Prices read on Cloudflare's pricing pages on Dec 27, 2026. USD to INR taken as about ₹85–90; check the day's rate.

## Recommended: everything on one Cloudflare account

| Part | Service | What it does |
|---|---|---|
| Studio form and site | Cloudflare Worker with static assets (`demo/`) | The form, sample pack and pricing page; served free |
| Publishing pipeline | Cloudflare Containers (`Dockerfile`, instance `standard-1`: 1/2 vCPU, 4 GiB) | Runs the Python studio: draft, facts check, approval, listing page, brochure PDF, reel video |
| Published listings | Cloudflare R2 bucket `gruha-listings` | Listing pages, brochures, reels and texts at `/l/<id>/...` |
| Access | Secret `STUDIO_ACCESS_CODE` | Only people with the code can publish, until agent sign-in is built |

The same Cloudflare and GitHub accounts can host PelliVerse too.

Files: `wrangler.jsonc`, `deploy/worker.js` (Worker + container), `deploy/router.js` (routes, tested by
`tests/test_worker.mjs`), `Dockerfile`. To try the container on a computer with Docker (Linux, macOS or Windows):

```bash
docker build -t gruha-studio .
docker run --rm -p 127.0.0.1:8080:8080 gruha-studio   # then open http://127.0.0.1:8080/ (no access code here)
```
 The image was built and run here: a full sample publish took about 20 seconds
on this machine and used about 50 MB of memory. Expect longer on the hosted half-vCPU.

## Monthly cost

| Item | Cost |
|---|---|
| Workers Paid plan (needed for Containers) | $5 a month, about ₹450 |
| Container use | Included in the $5 for roughly the first 150 publishes a month (about 2 minutes of a 4 GiB container each, including one minute idle before it sleeps); after that well under ₹1 per publish |
| R2 storage | Free up to 10 GB a month (about 6,000 sample-sized packs) |
| Domain (optional) | about ₹600–1,000 a year for a .in; the site works on a free workers.dev address first |
| Total at launch | about ₹450 a month |

## Accounts to open (all opened by Surath)

1. **Cloudflare** account, then subscribe to the Workers Paid plan ($5 a month) and turn on R2. Create an R2 bucket named `gruha-listings`.
2. **GitHub**: done. The code is in the private repository `gruha-studio`.
3. Optional: a domain, after a trademark search for the name.

Keys and the access code are typed by Surath in the Cloudflare dashboard, never sent in chat.

## Deploy steps once the accounts exist

1. Pick the branch to deploy. `unify/main` holds the merged build (this studio plus the laptop build's stricter facts
   checks); merge it into `main` first if `main` should be the one that deploys.
2. Surath, in Cloudflare: Workers & Pages, Create, Import a repository, pick the repo and branch, deploy command
   `npx wrangler deploy`.
   Workers Builds builds the Dockerfile in Cloudflare, so no Docker is needed on a laptop.
3. Surath, in the Worker's Settings, Variables and secrets: add the secret `STUDIO_ACCESS_CODE`.
4. Wait a few minutes after the first deploy while Cloudflare prepares the container.
5. Smoke test: open the workers.dev address, approve the sample flat, type the access code, publish, open the
   listing page, brochure and reel links.
6. Later: connect the domain, then build agent sign-in and payments (Supabase and Razorpay, as in PelliVerse).

## Not in this first deploy

- Claude-written copy: the container has no internet access, so it uses the template writer. Turning on
  `enableInternet` and adding an Anthropic API key as a secret enables `--writer claude` (billed separately).
- Agent accounts, saved properties and payments.
