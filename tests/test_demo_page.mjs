// node tests/test_demo_page.mjs demo [apiBase]: runs demo/index.html's script against a stand-in DOM.
// Checks the Claude key panel (session vs. remembered storage, remove), that the key goes only in the
// X-Anthropic-Key header of /api/draft, that Publish sends the approved Claude copy and no key, and
// that a fact change goes back to template mode. No browser or packages needed.
import fs from "node:fs"; import vm from "node:vm"; import assert from "node:assert/strict";
const dir = process.argv[2], apiBase = process.argv[3] || "";
const html = fs.readFileSync(dir + "/index.html", "utf8");
const inline = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].pop()[1];
const els = {}; const handlers = {};
function el(id) {
  if (els[id]) return els[id];
  const attrs = {};
  let val = "";
  const e = { id, get value() { return val; }, set value(v) { val = v == null ? "" : String(v); }, textContent: "", innerHTML: "", hidden: false, checked: false, disabled: false, dataset: {}, style: {},
    classList: { s: new Set(), toggle(c, on) { on ? this.s.add(c) : this.s.delete(c); }, add(c) { this.s.add(c); }, remove(c) { this.s.delete(c); }, contains(c) { return this.s.has(c); } },
    setAttribute(k, v) { attrs[k] = String(v); }, getAttribute(k) { return attrs[k] ?? null; }, removeAttribute(k) { delete attrs[k]; },
    addEventListener(t, f) { (handlers[id + ":" + t] ||= []).push(f); }, focus() { doc.activeElement = e; }, scrollIntoView() {},
    querySelector() { return el("_q" + Math.random()); }, querySelectorAll() { return []; }, closest() { return null; },
    showModal() { e.open = true; }, close() { e.open = false; (handlers[id + ":close"] || []).forEach(f => f()); }, offsetWidth: 1 };
  return (els[id] = e);
}
const doc = { getElementById: el, querySelectorAll: () => [], querySelector: () => el("_qs"), activeElement: null };
const store = () => { const m = new Map(); return { getItem: k => m.has(k) ? m.get(k) : null, setItem: (k, v) => m.set(k, String(v)), removeItem: k => m.delete(k), m }; };
const calls = [];
const ctx = { document: doc, localStorage: store(), sessionStorage: store(), console, setTimeout, URL, JSON,
  FileReader: class { readAsDataURL() { this.result = "data:image/jpeg;base64,AA=="; this.onload(); } },
  fetch: async (url, opt) => { if (!String(url).includes("/api/")) return { blob: async () => ({}) }; calls.push({ url, opt }); return { ok: true, status: 200, json: async () => JSON.parse(globalThis.REPLY) }; } };
ctx.window = ctx; ctx.self = ctx; ctx.globalThis = ctx;
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(dir + "/config.js", "utf8"), ctx);
if (apiBase) ctx.GRUHA_CONFIG.apiBase = apiBase;
vm.runInContext(fs.readFileSync(dir + "/writer.js", "utf8"), ctx);
vm.runInContext(inline, ctx);
const fire = async (id, t, ev = {}) => { for (const f of handlers[id + ":" + t] || []) await f({ preventDefault() {}, target: el(id), ...ev }); };
console.log("mode:", el("mode_chip").textContent, "|", el("mode_why").textContent, "| write hidden:", el("write_ai").hidden);
assert.equal(el("mode_chip").textContent, "Template mode");
// save a key (session only)
await fire("keybtn", "click"); assert.ok(el("keydlg").open); assert.equal(el("key_in").value, "");
el("key_in").value = "bad key"; await fire("keyform", "submit"); assert.equal(el("key_in").getAttribute("aria-invalid"), "true");
const K = "sk-ant-api03-SMOKE" + "z".repeat(30);
el("key_in").value = K; await fire("keyform", "submit");
assert.equal(ctx.sessionStorage.getItem("gruha-claude-key"), K); assert.equal(ctx.localStorage.getItem("gruha-claude-key"), null);
assert.equal(el("key_in").value, ""); assert.ok(!el("keydlg").open);
console.log("after save:", el("keybtn_t").textContent, "|", el("mode_why").textContent);
if (apiBase) {
  const pack = JSON.parse(JSON.stringify(ctx.RES.write(JSON.parse(ctx.localStorage.getItem("gruha-demo")).facts)));
  pack.description = [{ text: "Claude line about Kondapur.", facts: ["locality"] }]; pack.meta = { writer: "claude", model: "claude-opus-5-6" };
  globalThis.REPLY = JSON.stringify({ mode: "claude", writer: "claude", pack, rejected: [] });
  await fire("write_ai", "click");
  const c = calls[0];
  assert.equal(c.url, apiBase + "/api/draft"); assert.equal(c.opt.headers["X-Anthropic-Key"], K);
  assert.ok(!c.url.includes(K) && !c.opt.body.includes(K));
  console.log("after write:", el("mode_chip").textContent, "|", el("mode_why").textContent);
  assert.equal(el("mode_chip").textContent, "Using your key");
  // approve then publish: pack goes, key does not
  el("approver").value = "Ravi"; await fire("approve", "click");
  globalThis.REPLY = JSON.stringify({ files: ["brochure.pdf"], base: "/out/abc/publish/", held_back: [] });
  await fire("publish", "click");
  const p = calls[1];
  assert.equal(p.url, apiBase + "/api/publish"); assert.ok(!JSON.stringify(p.opt).includes(K));
  assert.equal(JSON.parse(p.opt.body).pack.description[0].text, "Claude line about Kondapur.");
  assert.ok(el("status").innerHTML.includes(apiBase + "/out/abc/publish/brochure.pdf"));
  // a fact change drops the Claude copy
  el("locality").value = "Gachibowli"; await fire("f", "input", { target: el("locality") });
  assert.equal(el("mode_chip").textContent, "Template mode"); console.log("after change:", el("mode_why").textContent);
} else {
  assert.equal(el("write_ai").hidden, true); assert.equal(calls.length, 0);
}
await fire("keybtn", "click"); el("key_remember").checked = true; el("key_in").value = K; await fire("keyform", "submit");
assert.equal(ctx.localStorage.getItem("gruha-claude-key"), K); assert.equal(ctx.sessionStorage.getItem("gruha-claude-key"), null);
await fire("keybtn", "click"); await fire("key_remove", "click");
assert.equal(ctx.localStorage.getItem("gruha-claude-key"), null); console.log("removed:", el("key_state").textContent);
console.log("smoke ok", apiBase ? "(with apiBase)" : "(static)");
