"""Single-property listing page: one static HTML file plus its photos."""
from __future__ import annotations

import re
from html import escape as e
from pathlib import Path
from urllib.parse import quote

from .model import Property

CSS = """
:root{color-scheme:light dark;--bg:light-dark(#F7F5F1,#0F1E28);--sheet:light-dark(#EDE8E0,#132634);
--ink:light-dark(#1C2930,#E4ECF0);--muted:light-dark(#4A565D,#A6B6C0);--head:light-dark(#0F5257,#BFE0DA);
--teal:#0F5257;--teal-ink:#EAF4F2;--mint:#BFE0DA;--wa:#1A7A49;--focus:light-dark(#275B80,#93C3E4);
--line:light-dark(#CFC7BB,#2C4556);--grid:light-dark(rgba(39,91,128,.08),rgba(147,195,228,.06))}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.6 Figtree,system-ui,sans-serif;overflow-x:clip}
img{max-width:100%}
h1,h2{font-family:"Young Serif",Georgia,serif;font-weight:400;line-height:1.1;margin:0}
h1{font-size:clamp(32px,4.4vw,50px);max-width:18ch}h2{font-size:clamp(23px,2.4vw,29px);margin:0 0 12px;color:var(--head)}
.hero{display:grid;grid-template-columns:minmax(0,1.45fr) minmax(0,1fr);min-height:min(78vh,720px);background:var(--teal);color:var(--teal-ink)}
.hero img{width:100%;height:100%;object-fit:cover;display:block}
.hero .txt{padding:clamp(24px,4vw,56px);display:flex;flex-direction:column;justify-content:flex-end;gap:20px}
.sub{color:var(--mint);font-size:17px}
.price{font-family:"Young Serif",Georgia,serif;font-size:clamp(36px,4.2vw,50px);line-height:1}
.price small{font:600 17px Figtree,system-ui,sans-serif;color:var(--mint);margin-left:8px}
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:14px 18px;font-size:15px;color:var(--mint);
 padding-top:18px;border-top:1px solid rgba(255,255,255,.22)}
.facts b{display:block;font-size:19px;color:#fff;font-weight:600}
.cta{display:inline-flex;align-items:center;justify-content:center;gap:10px;min-height:50px;padding:0 24px;border-radius:6px;
background:var(--wa);color:#fff;font-weight:600;text-decoration:none;width:max-content;max-width:100%}
.cta:hover{background:#156A3F}
.cta svg{width:20px;height:20px;flex:none}
a:focus-visible,button:focus-visible{outline:3px solid var(--focus);outline-offset:3px}
.hero a:focus-visible,.contact a:focus-visible{outline-color:#fff}
.gal{display:flex;gap:14px;overflow-x:auto;scroll-snap-type:x mandatory;padding:18px clamp(16px,4vw,48px);
background:var(--sheet) linear-gradient(var(--grid) 1px,transparent 1px) 0 0/20px 20px,linear-gradient(90deg,var(--grid) 1px,transparent 1px) 0 0/20px 20px;
border-bottom:1px solid var(--line)}
.gal figure{flex:0 0 min(78vw,520px);margin:0;scroll-snap-align:start}
.gal img{width:100%;aspect-ratio:3/2;object-fit:cover;border-radius:4px;display:block;box-shadow:0 18px 36px -22px rgba(10,24,32,.5)}
.gal figcaption{font-size:15px;color:var(--muted);padding-top:8px}
main{max-width:1180px;margin:0 auto;padding:clamp(36px,6vw,64px) clamp(16px,4vw,48px);display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);gap:clamp(28px,5vw,56px);align-items:start}
main p{max-width:64ch;margin:0 0 12px}
.card{background:var(--sheet);border:1px solid var(--line);border-radius:8px;padding:clamp(18px,2.4vw,26px)}
table{width:100%;border-collapse:collapse;font-size:15px}td{padding:10px 0;border-bottom:1px solid var(--line);vertical-align:top}
tr:last-child td{border-bottom:0}td:first-child{color:var(--muted);width:42%;padding-right:12px}
ul{margin:0 0 30px;padding-left:20px}li{margin:5px 0}li::marker{color:var(--head)}
.contact{background:var(--teal);color:var(--teal-ink);padding:clamp(32px,5vw,48px) clamp(16px,4vw,48px)}
.contact .in{max-width:1180px;margin:0 auto;display:flex;flex-wrap:wrap;gap:18px 40px;align-items:center;justify-content:space-between}
.contact p{margin:0;font-size:18px;max-width:46ch}
footer{max-width:1180px;margin:0 auto;padding:22px clamp(16px,4vw,48px) 44px;color:var(--muted);font-size:14px}
@media(max-width:820px){.hero,main{grid-template-columns:minmax(0,1fr)}.hero img{aspect-ratio:4/3;height:auto}.hero{min-height:0}}
@media(prefers-reduced-motion:reduce){*{transition:none!important;scroll-behavior:auto!important}}
"""


WA_ICON = ('<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round">'
           '<path d="M4 20l1.3-3.9A8 8 0 1 1 8 19z"/></svg>')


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
<div class="facts">{facts}</div><a class="cta" href="{e(wa)}">{WA_ICON}WhatsApp {e(p.agent.name)}</a></div></section>
{f'<div class="gal" aria-label="More photos">{gallery}</div>' if gallery else ''}
<main><div><h2>About this home</h2>{desc}{lst('What the owner points out', pack['highlights'])}{lst('In the project', pack['amenities'])}{lst('Nearby', pack['nearby'])}</div>
<div class="card"><h2>Details</h2><table>{rows}</table></div></main>
<section class="contact"><div class="in"><p>Call or WhatsApp {who} on {e(p.agent.whatsapp or p.agent.phone)}</p>
<a class="cta" href="{e(wa)}">{WA_ICON}Ask about a site visit</a></div></section>
<footer>{stamp}</footer></body></html>"""


def build_listing(p: Property, pack: dict, out: Path, img_prefix: str = "img/", approved: dict | None = None) -> Path:
    out.write_text(render_listing(p, pack, img_prefix, approved=approved), encoding="utf-8")
    return out
