"""Single-property listing page: one static HTML file plus its photos."""
from __future__ import annotations

import re
from html import escape as e
from pathlib import Path
from urllib.parse import quote

from .model import Property

CSS = """
:root{color-scheme:light dark;--bg:light-dark(#ffffff,#0f1a1c);--ink:light-dark(#15232a,#e8efee);
--muted:light-dark(#53636a,#a9b8b9);--teal:#0f5257;--teal-ink:#eaf4f2;--sand:light-dark(#efe5d4,#24302f);
--rose:#d6336c;--line:light-dark(#d9e2e1,#2c3b3c)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 Figtree,system-ui,sans-serif;overflow-x:clip}
h1,h2{font-family:"Young Serif",Georgia,serif;font-weight:400;line-height:1.08;margin:0}
h1{font-size:clamp(32px,4.4vw,50px)}h2{font-size:clamp(24px,2.6vw,32px);margin-bottom:14px}
.hero{display:grid;grid-template-columns:minmax(0,1.45fr) minmax(0,1fr);min-height:min(78vh,720px);background:var(--teal);color:var(--teal-ink)}
.hero img{width:100%;height:100%;object-fit:cover;display:block}
.hero .txt{padding:clamp(24px,4vw,56px);display:flex;flex-direction:column;justify-content:flex-end;gap:18px}
.sub{color:#bfe0da;font-size:17px}
.price{font-weight:700;font-size:clamp(34px,4vw,46px);line-height:1;letter-spacing:-.01em}
.price small{font-size:17px;font-weight:600;color:#bfe0da;margin-left:6px}
.facts{display:flex;flex-wrap:wrap;gap:8px 22px;font-size:15px}.facts b{display:block;font-size:20px}
.cta{display:inline-flex;align-items:center;justify-content:center;min-height:48px;padding:0 22px;border-radius:999px;
background:var(--rose);color:#fff;font-weight:700;text-decoration:none;width:max-content}
.cta:focus-visible,a:focus-visible,button:focus-visible{outline:3px solid #f4b8cc;outline-offset:3px}
.gal{display:flex;gap:12px;overflow-x:auto;scroll-snap-type:x mandatory;padding:16px clamp(16px,4vw,48px);background:var(--sand)}
.gal figure{flex:0 0 min(78vw,520px);margin:0;scroll-snap-align:start}
.gal img{width:100%;aspect-ratio:3/2;object-fit:cover;border-radius:6px;display:block}
.gal figcaption{font-size:14px;color:var(--muted);padding-top:6px}
main{max-width:1180px;margin:0 auto;padding:48px clamp(16px,4vw,48px);display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);gap:48px}
main p{max-width:64ch;margin:0 0 12px}
table{width:100%;border-collapse:collapse;font-size:15px}td{padding:9px 0;border-bottom:1px solid var(--line);vertical-align:top}
td:first-child{color:var(--muted);width:42%}
ul{margin:0 0 28px;padding-left:20px}li{margin:4px 0}
.contact{background:var(--teal);color:var(--teal-ink);padding:40px clamp(16px,4vw,48px)}
.contact .in{max-width:1180px;margin:0 auto;display:flex;flex-wrap:wrap;gap:16px 40px;align-items:center;justify-content:space-between}
.contact p{margin:0;font-size:18px}
footer{max-width:1180px;margin:0 auto;padding:20px clamp(16px,4vw,48px) 40px;color:var(--muted);font-size:13px}
@media(max-width:820px){.hero,main{grid-template-columns:minmax(0,1fr)}.hero img{aspect-ratio:4/3;height:auto}}
"""


def _wa_link(p: Property, headline: str) -> str:
    digits = re.sub(r"\D", "", p.agent.whatsapp or p.agent.phone)
    msg = f"Hello {p.agent.name}, I'm interested in the {headline}" + (f" ({p.listing_url})" if p.listing_url else "") + "."
    return f"https://wa.me/{digits}?text={quote(msg)}"


def approval_stamp(p: Property, approved: dict) -> str:
    """The approval line printed on the listing page and brochure (plain text)."""
    who = p.agent.name + (f", {p.agent.agency}" if p.agent.agency else "")
    return f"Details supplied by {who}. Approved by {approved['approved_by']} on {approved['approved_at'][:10]}."


def render_listing(p: Property, pack: dict, img_prefix: str = "img/", draft_note: str = "",
                   approved: dict | None = None) -> str:
    head = pack["headline"]["text"]
    price = next((k["text"] for k in pack["key_facts"] if k["label"] == "Price"), "")
    price_main, _, price_note = price.partition(" (")
    photos = p.photos
    hero = f'<img src="{e(img_prefix + photos[0].file)}" alt="{e(photos[0].caption or head)}">' if photos else "<div></div>"
    top = [k for k in pack["key_facts"] if k["label"] in ("Bedrooms", "Carpet area", "Floor", "Possession")]
    facts = "".join(f"<div><b>{e(k['text'])}</b>{e(k['label'])}</div>" for k in top)
    gallery = "".join(f'<figure><img loading="lazy" src="{e(img_prefix + ph.file)}" alt="{e(ph.caption)}">'
                      f"<figcaption>{e(ph.caption)}</figcaption></figure>" for ph in photos[1:])
    desc = "".join(f"<p>{e(l['text'])}</p>" for l in pack["description"])
    rows = "".join(f"<tr><td>{e(k['label'])}</td><td>{e(k['text'])}</td></tr>" for k in pack["key_facts"])
    def lst(title, items):
        return f"<h2>{title}</h2><ul>" + "".join(f"<li>{e(i['text'])}</li>" for i in items) + "</ul>" if items else ""
    sub = f'<div class="sub">{e(pack["subhead"]["text"])}</div>' if pack.get("subhead") else ""
    wa = _wa_link(p, head)
    who = e(p.agent.name) + (f", {e(p.agent.agency)}" if p.agent.agency else "")
    stamp = e(approval_stamp(p, approved)) if approved else e(draft_note or "Draft: not approved for publishing yet.")
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(head)}</title>
<meta name="description" content="{e(pack['description'][0]['text'] if pack['description'] else head)}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Figtree:wght@400;600;700&family=Young+Serif&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body>
<section class="hero">{hero}<div class="txt"><h1>{e(head)}</h1>{sub}
<div class="price">{e(price_main)}{f'<small>{e(price_note.rstrip(")"))}</small>' if price_note else ''}</div>
<div class="facts">{facts}</div><a class="cta" href="{e(wa)}">WhatsApp {e(p.agent.name)}</a></div></section>
{f'<div class="gal" aria-label="More photos">{gallery}</div>' if gallery else ''}
<main><div><h2>About this home</h2>{desc}{lst('What the owner points out', pack['highlights'])}{lst('In the project', pack['amenities'])}{lst('Nearby', pack['nearby'])}</div>
<div><h2>Details</h2><table>{rows}</table></div></main>
<section class="contact"><div class="in"><p>Call or WhatsApp {who} on {e(p.agent.whatsapp or p.agent.phone)}</p>
<a class="cta" href="{e(wa)}">Ask about a site visit</a></div></section>
<footer>{stamp}</footer></body></html>"""


def build_listing(p: Property, pack: dict, out: Path, img_prefix: str = "img/", approved: dict | None = None) -> Path:
    out.write_text(render_listing(p, pack, img_prefix, approved=approved), encoding="utf-8")
    return out
