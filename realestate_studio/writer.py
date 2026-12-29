"""Writers turn property facts into a marketing pack.

Every line in a pack is {"text": ..., "facts": [field keys it came from]}. The facts list powers
the "where did this sentence come from" highlighting in the editor, and the guard checks the text.

TemplateWriter (default) only rearranges the agent's own facts and words. ClaudeWriter asks Claude
for warmer copy in the same shape; its output still goes through the facts guard, and anything it
cannot support is dropped and reported. With no credentials, ClaudeWriter falls back to the template.
"""
from __future__ import annotations

import json
import os
import re

from .fmt import inr_grouped, inr_short
from .model import Property
from .prompts import PACK_SCHEMA, SYSTEM_PROMPT, user_prompt


def L(text: str, *facts: str) -> dict:
    return {"text": re.sub(r"\s+", " ", text).strip(), "facts": list(facts)}


def ordinal(n: int) -> str:
    if 10 <= n % 100 <= 20:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th') }"


def tag(s: str) -> str:
    return "#" + re.sub(r"[^A-Za-z0-9]", "", s.title())


class TemplateWriter:
    name = "template"

    def write(self, p: Property) -> dict:
        kind = p.property_type.lower()
        bhk = f"{p.bhk} BHK " if p.bhk else ""
        verb = "for sale" if p.listing_type == "Sale" else "for rent"
        where = ", ".join(x for x in (p.locality, p.city) if x)
        price = inr_short(p.price_inr) if p.price_inr else ""
        price_full = f"₹{inr_grouped(p.price_inr)}" if p.price_inr else ""
        per = " per month" if p.listing_type == "Rent" else ""
        note = f" ({p.price_note})" if p.price_note else ""
        wa = p.agent.whatsapp or p.agent.phone

        headline = L(f"{bhk}{kind} {verb} in {where}", "bhk", "property_type", "listing_type", "locality", "city")
        sub_bits, sub_facts = [], []
        if p.project_name:
            sub_bits.append(p.project_name); sub_facts.append("project_name")
        if p.floor is not None and p.total_floors:
            sub_bits.append(f"{ordinal(p.floor)} floor of {p.total_floors}"); sub_facts += ["floor", "total_floors"]
        if p.facing:
            sub_bits.append(f"{p.facing} facing"); sub_facts.append("facing")
        subhead = L(", ".join(sub_bits), *sub_facts) if sub_bits else None

        key_facts = []
        def kf(label, text, *facts):
            key_facts.append({"label": label, **L(text, *facts)})
        if price:
            kf("Price", f"{price}{per}{note}", "price_inr", "price_note")
        if p.carpet_sqft:
            kf("Carpet area", f"{inr_grouped(p.carpet_sqft)} sq ft", "carpet_sqft")
        if p.super_builtup_sqft:
            kf("Super built-up", f"{inr_grouped(p.super_builtup_sqft)} sq ft", "super_builtup_sqft")
        if p.plot_sqyd:
            kf("Plot area", f"{inr_grouped(p.plot_sqyd)} sq yd", "plot_sqyd")
        if p.bhk:
            kf("Bedrooms", f"{p.bhk} BHK", "bhk")
        if p.bathrooms:
            kf("Bathrooms", str(p.bathrooms), "bathrooms")
        if p.floor is not None and p.total_floors:
            kf("Floor", f"{ordinal(p.floor)} of {p.total_floors}", "floor", "total_floors")
        if p.facing:
            kf("Facing", p.facing, "facing")
        if p.parking:
            kf("Parking", p.parking, "parking")
        if p.possession:
            kf("Possession", p.possession, "possession")
        if p.furnishing:
            kf("Furnishing", p.furnishing, "furnishing")
        if p.maintenance_inr:
            kf("Maintenance", f"₹{inr_grouped(p.maintenance_inr)} a month", "maintenance_inr")
        if p.rera and p.rera.lower() != "not applicable":
            kf("RERA", p.rera, "rera")

        desc = []
        first = f"{bhk}{kind}"
        if p.project_name:
            first += f" in {p.project_name}"
        first += f", {where}, {verb}"
        if price:
            first += f" at {price}{per}{note}"
        desc.append(L(first + ".", "bhk", "property_type", "project_name", "locality", "city", "listing_type", "price_inr", "price_note"))
        if p.carpet_sqft or p.bathrooms or p.balconies:
            bits, facts = [], []
            if p.carpet_sqft:
                s = f"{inr_grouped(p.carpet_sqft)} sq ft of carpet area"
                if p.super_builtup_sqft:
                    s += f" ({inr_grouped(p.super_builtup_sqft)} sq ft super built-up)"; facts.append("super_builtup_sqft")
                bits.append(s); facts.append("carpet_sqft")
            if p.bathrooms:
                bits.append(f"{p.bathrooms} bathrooms"); facts.append("bathrooms")
            if p.balconies:
                bits.append(f"{p.balconies} balcon{'y' if p.balconies == 1 else 'ies'}"); facts.append("balconies")
            desc.append(L("It has " + _join(bits) + ".", *facts))
        if p.floor is not None and p.total_floors:
            s = f"The home is on the {ordinal(p.floor)} floor of {p.total_floors}"
            s += f" and is {p.facing} facing." if p.facing else "."
            desc.append(L(s, "floor", "total_floors", "facing"))
        tail, tf = [], []
        if p.furnishing:
            tail.append(f"{p.furnishing}"); tf.append("furnishing")
        if p.parking:
            tail.append(f"parking: {p.parking}"); tf.append("parking")
        if p.possession:
            tail.append(f"possession: {p.possession}"); tf.append("possession")
        if p.age_years is not None:
            tail.append(f"building age: {p.age_years} years"); tf.append("age_years")
        if tail:
            desc.append(L(_cap(_join(tail)) + ".", *tf))

        highlights = [L(h, "highlights") for h in p.highlights]
        amenities = [L(a, "amenities") for a in p.amenities]
        nearby = [L(n, "nearby") for n in p.nearby]

        contact = L(f"Call or WhatsApp {p.agent.name} on {wa}" + (f", {p.agent.agency}" if p.agent.agency else "") + ".",
                    "agent.name", "agent.phone", "agent.whatsapp", "agent.agency")
        visit = L(f"Message {p.agent.name} on WhatsApp at {wa} to fix a site visit.", "agent.name", "agent.whatsapp")

        tags = [tag(p.city), tag(p.locality), tag(f"{p.city} real estate")]
        if p.bhk:
            tags.append(f"#{p.bhk}BHK")
        tags.append(tag(f"{p.property_type} {verb}"))
        if p.project_name:
            tags.append(tag(p.project_name))
        hashtags = L(" ".join(dict.fromkeys(tags)), "city", "locality", "bhk", "property_type", "listing_type", "project_name")

        top3 = highlights[:3]
        price_line = L(f"{price}{per}{note}", "price_inr", "price_note") if price else None
        area_line = L(f"{inr_grouped(p.carpet_sqft)} sq ft carpet", "carpet_sqft") if p.carpet_sqft else None

        social = {
            "instagram": {
                "caption": [L(f"{headline['text']}.", *headline["facts"])]
                + ([price_line] if price_line else [])
                + top3 + [visit],
                "hashtags": hashtags,
            },
            "facebook": {
                "caption": desc[:3] + ([L("What stands out:", )] if top3 else []) + top3 + [contact],
            },
            "linkedin": {
                "caption": [L(f"Listing from {p.agent.agency or p.agent.name}: {headline['text']}.",
                              "agent.agency", "agent.name", *headline["facts"])]
                + desc[1:3] + [contact],
            },
        }

        wa_lines = [L(f"*{_cap(headline['text'])}*", *headline["facts"])]
        if subhead:
            wa_lines.append(subhead)
        for k in key_facts:
            if k["label"] in ("Price", "Carpet area", "Parking", "Possession") or (not subhead and k["label"] in ("Floor", "Facing")):
                wa_lines.append(L(f"{k['label']}: {k['text']}", *k["facts"]))
        wa_lines += top3
        wa_lines.append(contact)
        whatsapp = {
            "short": wa_lines,
            "broadcast": [L(f"Hello! Sharing a {bhk}{kind} {verb} in {where}" + (f" at {price}{per}" if price else "") + ".",
                            "bhk", "property_type", "listing_type", "locality", "city", "price_inr")]
            + ([area_line] if area_line else []) + top3[:2] + [visit],
        }

        reel = self._reel(p, headline, price_line, area_line, top3, visit)
        return {
            "headline": headline,
            **({"subhead": subhead} if subhead else {}),
            "key_facts": key_facts,
            "description": desc,
            "highlights": highlights,
            "amenities": amenities,
            "nearby": nearby,
            "social": social,
            "whatsapp": whatsapp,
            "reel": reel,
            "meta": {"writer": self.name},
        }

    def _reel(self, p, headline, price_line, area_line, top3, visit):
        """Shot list for a 15 to 20 second vertical reel. Each photo shot uses that photo's own caption."""
        shots, t = [], 0
        photos = list(p.photos)

        def shot(sec, picture, on_screen, vo):
            nonlocal t
            shots.append({"timing": f"{t}-{t + sec}s", "photo": picture, "on_screen": on_screen, "voiceover": vo})
            t += sec

        first = photos.pop(0).file if photos else ""
        shot(3, first, headline, L(f"Take a look at this {headline['text']}.", *headline["facts"]))
        if price_line:
            spoken = inr_short(p.price_inr) + (f", {p.price_note.lower()}" if p.price_note else "")
            shot(3, photos.pop(0).file if photos else first, price_line,
                 L(f"Listed at {spoken}.", "price_inr", "price_note"))
        plan = next((ph for ph in photos if "plan" in (ph.caption + ph.file).lower()), None)
        for ph in [x for x in photos if x is not plan][:4]:
            cap = ph.caption or ""
            if cap:
                shot(3, ph.file, L(cap, "photos"), L(cap + ".", "photos"))
        if area_line:
            shot(2, plan.file if plan else first, area_line, L(f"{area_line['text']} area.", "carpet_sqft"))
        shot(3, "", L(f"WhatsApp {p.agent.whatsapp or p.agent.phone}", "agent.whatsapp", "agent.phone"), visit)
        return shots


def _join(bits):
    return bits[0] if len(bits) == 1 else ", ".join(bits[:-1]) + " and " + bits[-1]


def _cap(s):
    return s[:1].upper() + s[1:]


def _lines(x, limit: int = 40) -> list[dict]:
    """Keep only well-formed copy lines: {"text": str, "facts": [str]}. Anything else is dropped."""
    out = []
    for item in x if isinstance(x, list) else []:
        if isinstance(item, dict) and isinstance(item.get("text"), str) and item["text"].strip():
            facts = [f for f in item.get("facts", []) if isinstance(f, str)][:20]
            out.append({"text": re.sub(r"\s+", " ", item["text"]).strip()[:600], "facts": facts})
        if len(out) >= limit:
            break
    return out


def merge_prose(base: dict, ai: dict) -> dict:
    """Put AI-written prose into a template pack. Only the prose fields change (description, social
    captions, WhatsApp texts, reel voice-over); headline, key facts and lists stay the agent's own.
    `ai` has the PACK_SCHEMA shape; reel_voiceover entries may be None to keep the template line."""
    ai = ai if isinstance(ai, dict) else {}
    if d := _lines(ai.get("description")):
        base["description"] = d
    social = ai.get("social") if isinstance(ai.get("social"), dict) else {}
    for net in ("instagram", "facebook", "linkedin"):
        if c := _lines(social.get(net)):
            base["social"][net]["caption"] = c
    wa = ai.get("whatsapp") if isinstance(ai.get("whatsapp"), dict) else {}
    for k in ("short", "broadcast"):
        if c := _lines(wa.get(k)):
            base["whatsapp"][k] = c
    vo = ai.get("reel_voiceover") if isinstance(ai.get("reel_voiceover"), list) else []
    for shot, line in zip(base["reel"], vo):
        if line is not None and (ok := _lines([line])):
            shot["voiceover"] = ok[0]
    return base


def prose_of(pack: dict) -> dict:
    """The prose fields of a finished pack, in the PACK_SCHEMA shape merge_prose takes."""
    pack = pack if isinstance(pack, dict) else {}
    social = pack.get("social") if isinstance(pack.get("social"), dict) else {}
    wa = pack.get("whatsapp") if isinstance(pack.get("whatsapp"), dict) else {}
    reel = pack.get("reel") if isinstance(pack.get("reel"), list) else []
    return {
        "description": pack.get("description"),
        "social": {n: (social.get(n) or {}).get("caption") if isinstance(social.get(n), dict) else None
                   for n in ("instagram", "facebook", "linkedin")},
        "whatsapp": {k: wa.get(k) for k in ("short", "broadcast")},
        "reel_voiceover": [s.get("voiceover") if isinstance(s, dict) else None for s in reel],
    }


class ClaudeWriter:
    """Claude-written copy in the same pack shape. Needs `pip install anthropic`.

    api_key: the visitor's own key (the web studio passes the X-Anthropic-Key header here). It is used
    for this one request and never stored or logged. Without it the SDK's own credentials are used
    (`ant auth login` or ANTHROPIC_API_KEY), which only the CLI and opted-in self-hosting do.
    Model: RES_STUDIO_MODEL, default claude-opus-5-6."""

    name = "claude"

    def __init__(self, model: str | None = None, effort: str = "medium", api_key: str | None = None):
        self.model = model or os.environ.get("RES_STUDIO_MODEL", "claude-opus-5-6")
        self.effort = effort
        self._api_key = api_key

    def __repr__(self):  # never show the key
        return f"ClaudeWriter(model={self.model!r})"

    def write(self, p: Property) -> dict:
        base = TemplateWriter().write(p)   # facts-only skeleton; Claude only rewrites prose fields
        try:
            import anthropic
        except ImportError:
            base["meta"]["writer_note"] = "anthropic package not installed; used template copy"
            return base
        try:
            client = anthropic.Anthropic(api_key=self._api_key) if self._api_key else anthropic.Anthropic()
            resp = client.beta.messages.create(
                model=self.model,
                max_tokens=16000,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": PACK_SCHEMA}},
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_prompt(p)}],
            )
        except Exception as e:  # no credentials, bad key, network, rate limit: never block the agent
            # Only the error's class name is kept: an SDK message could echo request details.
            base["meta"]["writer_note"] = f"Claude unavailable ({type(e).__name__}); used template copy"
            return base
        if resp.stop_reason != "end_turn":
            base["meta"]["writer_note"] = f"Claude stopped with {resp.stop_reason}; used template copy"
            return base
        text = next((b.text for b in reversed(resp.content) if b.type == "text"), "{}")
        try:
            ai = json.loads(text)
        except json.JSONDecodeError:
            base["meta"]["writer_note"] = "Claude returned invalid JSON; used template copy"
            return base
        merge_prose(base, ai)
        base["meta"] = {"writer": self.name, "model": str(getattr(resp, "model", self.model))}
        return base


class PreviewedWriter:
    """Publishes the Claude-written prose the agent previewed and approved in the web studio, instead
    of asking Claude again (which would write different words). Only the prose fields are taken from
    the browser, and every line still goes through the facts check before and after publishing."""

    name = "claude"

    def __init__(self, pack: dict):
        self._prose = prose_of(pack)

    def write(self, p: Property) -> dict:
        base = merge_prose(TemplateWriter().write(p), self._prose)
        base["meta"] = {"writer": self.name, "source": "approved preview"}
        return base


def get_writer(name, api_key: str | None = None):
    if not isinstance(name, str):
        return name                     # already a writer object
    return ClaudeWriter(api_key=api_key) if name == "claude" else TemplateWriter()
