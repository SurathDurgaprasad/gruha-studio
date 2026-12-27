// Request routing for the Gruha Studio Worker. Kept apart from worker.js (which needs the
// Cloudflare runtime) so tests/test_worker.mjs can run it in Node with stand-in bindings.
//
//   GET  /                 the studio form (demo/index.html, with publishing switched on)
//   POST /api/publish      needs the X-Studio-Code header; runs the pipeline in the container,
//                          stores the files in R2, answers with their addresses
//   GET  /l/<id>/<path>    a published file from R2 (listing page, brochure, reel, texts)
//   anything else          static files from demo/

const MAX_BODY = 40 * 1024 * 1024;
const ID = /^[0-9a-f]{16}$/;
const TYPES = { html: "text/html; charset=utf-8", pdf: "application/pdf", mp4: "video/mp4", jpg: "image/jpeg",
  json: "application/json", txt: "text/plain; charset=utf-8" };

const json = (data, status = 200) => new Response(JSON.stringify(data), {
  status, headers: { "content-type": "application/json", "x-content-type-options": "nosniff" } });

function sameCode(a, b) {            // constant-time compare of the access code
  const x = new TextEncoder().encode(a || ""), y = new TextEncoder().encode(b || "");
  let diff = x.length ^ y.length;
  for (let i = 0; i < Math.max(x.length, y.length); i++) diff |= (x[i] || 0) ^ (y[i] || 0);
  return diff === 0;
}

const b64bytes = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));

export async function handle(request, env) {
  const url = new URL(request.url);

  if (url.pathname === "/api/publish") {
    if (request.method !== "POST") return json({ error: "Use POST" }, 405);
    if (!env.STUDIO_ACCESS_CODE) return json({ error: "Publishing is not set up on this site yet." }, 503);
    if (!sameCode(request.headers.get("x-studio-code"), env.STUDIO_ACCESS_CODE))
      return json({ error: "That access code isn't right." }, 401);
    const size = Number(request.headers.get("content-length") || 0);
    if (!size || size > MAX_BODY) return json({ error: "Upload is empty or larger than 40 MB." }, 413);
    const body = await request.arrayBuffer();
    const pool = Math.floor(Math.random() * Number(env.CONTAINER_POOL || 2));
    const res = await env.STUDIO.getByName(`pool-${pool}`).fetch(new Request("http://container/api/publish?inline=1", {
      method: "POST", headers: { "content-type": "application/json" }, body }));
    const out = await res.json();
    if (!res.ok) return json({ error: out.error || "Publishing failed" }, res.status);
    if (!ID.test(out.id)) return json({ error: "Unexpected answer from the studio" }, 502);
    for (const [path, b64] of Object.entries(out.content || {})) {
      if (path.includes("..") || path.startsWith("/")) continue;
      const ext = path.split(".").pop();
      await env.LISTINGS.put(`listings/${out.id}/${path}`, b64bytes(b64),
        { httpMetadata: { contentType: TYPES[ext] || "application/octet-stream" } });
    }
    return json({ id: out.id, files: out.files, base: `/l/${out.id}/`, held_back: out.held_back });
  }

  if (url.pathname.startsWith("/l/")) {
    const [id, ...rest] = url.pathname.slice(3).split("/");
    let path = rest.join("/") || "listing/index.html";
    if (path.endsWith("/")) path += "index.html";
    if (!ID.test(id) || path.includes("..")) return new Response("Not found", { status: 404 });
    const obj = await env.LISTINGS.get(`listings/${id}/${path}`);
    if (!obj) return new Response("Not found", { status: 404 });
    return new Response(obj.body, { headers: {
      "content-type": obj.httpMetadata?.contentType || "application/octet-stream",
      "cache-control": "public, max-age=300", "x-content-type-options": "nosniff" } });
  }

  const asset = await env.ASSETS.fetch(request);
  if ((url.pathname === "/" || url.pathname === "/index.html") && asset.ok) {
    const html = (await asset.text()).replace('<script src="writer.js"></script>',
      '<script>window.RES_API=true;window.RES_NEED_CODE=true</script><script src="writer.js"></script>');
    return new Response(html, { headers: { "content-type": "text/html; charset=utf-8" } });
  }
  return asset;
}
