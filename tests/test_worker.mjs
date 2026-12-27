// node tests/test_worker.mjs  — checks deploy/router.js with stand-in Cloudflare bindings.
import assert from "node:assert/strict";
import { handle } from "../deploy/router.js";

const store = new Map();
const LISTINGS = {
  async put(k, v, o) { store.set(k, { body: v, httpMetadata: o.httpMetadata }); },
  async get(k) { return store.get(k) || null; },
};
const id = "0123456789abcdef";
let sent;
const STUDIO = { getByName: () => ({ async fetch(req) {
  sent = { url: req.url, body: await req.text() };
  return new Response(JSON.stringify({ id, files: ["brochure.pdf"], held_back: [],
    content: { "brochure.pdf": btoa("%PDF-1.4"), "listing/index.html": btoa("<h1>ok</h1>"), "../evil": btoa("x") } }));
} }) };
const ASSETS = { fetch: async () => new Response('<html><script src="writer.js"></script></html>') };
const env = { LISTINGS, STUDIO, ASSETS, STUDIO_ACCESS_CODE: "s3cret", CONTAINER_POOL: "2" };
const post = (code, body = '{"facts":{}}') => new Request("https://x.dev/api/publish", { method: "POST",
  headers: { "x-studio-code": code, "content-type": "application/json", "content-length": String(body.length) }, body });

assert.equal((await handle(post("wrong"), env)).status, 401);
assert.equal((await handle(post("s3cret"), { ...env, STUDIO_ACCESS_CODE: "" })).status, 503);
const r = await handle(post("s3cret"), env);
assert.equal(r.status, 200);
assert.deepEqual((await r.json()).base, `/l/${id}/`);
assert.ok(sent.url.endsWith("/api/publish?inline=1"));
assert.ok(store.has(`listings/${id}/brochure.pdf`) && !Array.from(store.keys()).some(k => k.includes("..")));
const pdf = await handle(new Request(`https://x.dev/l/${id}/brochure.pdf`), env);
assert.equal(pdf.headers.get("content-type"), "application/pdf");
assert.equal(new TextDecoder().decode(await pdf.arrayBuffer()), "%PDF-1.4");
assert.equal(await (await handle(new Request(`https://x.dev/l/${id}/`), env)).text(), "<h1>ok</h1>");
assert.equal((await handle(new Request("https://x.dev/l/nothex/listing/index.html"), env)).status, 404);
assert.equal((await handle(new Request(`https://x.dev/l/${id}/..%2f..%2fx`), env)).status, 404);
const home = await (await handle(new Request("https://x.dev/"), env)).text();
assert.ok(home.includes("window.RES_NEED_CODE=true"));
console.log("worker router: all checks passed");
