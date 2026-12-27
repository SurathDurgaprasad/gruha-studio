"""Marketing copy behind a provider interface.

* TemplateCopyProvider  - default, deterministic, offline.
* AnthropicCopyProvider - optional; needs ANTHROPIC_API_KEY (env only). Its output is
  still run through the FACTS CHECK, so hallucinated facts fail generation.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any, Mapping, Protocol

from .facts import Facts
from .formatting import format_inr_full, format_inr_short, indian_grouping, ordinal

CHANNELS = ("instagram", "facebook", "whatsapp", "portal")
DEFAULT_MODEL = "claude-opus-5-5"


class CopyError(RuntimeError):
    pass


CopyBundle = dict[str, list[str]]


class CopyProvider(Protocol):
    name: str

    def generate(self, facts: Facts) -> CopyBundle: ...


# ---- shared phrasing -------------------------------------------------------------------
def disclosure_line(f: Facts) -> str:
    return (f"Registration no. {f.registration_number}. Prices subject to change. "
            "Sample listing for demonstration only; all names, places and numbers are fictional.")


def _tag(s: str) -> str:
    return "#" + re.sub(r"[^A-Za-z0-9]", "", s.title())


def _landmarks(f: Facts, n: int = 3) -> str:
    return ", ".join(f"{lm.name} {lm.distance_km:g} km" for lm in f.landmarks[:n])


def key_numbers(f: Facts) -> dict[str, str]:
    return {
        "price": format_inr_short(f.price_inr),
        "price_full": format_inr_full(f.price_inr),
        "carpet": f"{indian_grouping(f.carpet_area_sqft)} sq ft",
        "built": f"{indian_grouping(f.built_up_area_sqft)} sq ft",
        "carpet_sqm": f"{f.carpet_area_sqm} sq m",
        "built_sqm": f"{f.built_up_area_sqm} sq m",
        "maintenance": f"₹{indian_grouping(f.maintenance_inr_per_month)}/month",
        "pps": f"₹{indian_grouping(f.price_per_sqft)} per sq ft",
        "floor": f"{ordinal(f.floor)} floor of {f.total_floors}",
    }


class TemplateCopyProvider:
    name = "template"

    def generate(self, f: Facts) -> CopyBundle:
        k = key_numbers(f)
        top = ", ".join(f.amenities[:4])
        amen_all = ", ".join(f.amenities)
        disc = disclosure_line(f)
        tags = f"#{f.bhk}BHK {_tag(f.locality)} {_tag(f.city)}Homes #ApartmentForSale #NewListing"
        a = f.agent
        instagram = [
            (f"New listing: {f.bhk} BHK {f.facing}-facing apartment at {f.project}, {f.locality}, {f.city}.\n\n"
             f"Price {k['price']} | Carpet {k['carpet']} | Built-up {k['built']}\n"
             f"{k['floor']} | Possession {f.possession_label}\n"
             f"Amenities: {top}\n\n"
             f"DM us or call {a.name} on {a.phone}.\n\n{tags}\n\n{disc}"),
            (f"Looking for a {f.bhk} BHK in {f.locality}?\n\n"
             f"{f.project} by {f.builder}: {f.bedrooms} bedrooms, {f.bathrooms} bathrooms, "
             f"carpet area {k['carpet']}, on the {k['floor']}.\n"
             f"{k['price']} with maintenance {k['maintenance']}.\n"
             f"Nearby: {_landmarks(f, 2)}.\n\n"
             f"Tap the link in bio to book a site visit.\n\n{tags} #SiteVisit\n\n{disc}"),
        ]
        facebook = [
            (f"{f.project}, {f.locality} - {f.bhk} BHK apartment for sale\n\n"
             f"This {f.facing}-facing home sits on the {k['floor']} and offers carpet area {k['carpet']} "
             f"(built-up {k['built']}) with {f.bedrooms} bedrooms, {f.bathrooms} bathrooms and "
             f"{f.balconies} balconies. {f.furnishing}; {f.parking}.\n\n"
             f"Price: {k['price']} ({k['price_full']}). Maintenance: {k['maintenance']}.\n"
             f"Possession: {f.possession_label}.\n"
             f"Amenities: {amen_all}.\n"
             f"Location: {_landmarks(f)}.\n\n"
             f"To arrange a visit, call {a.name} ({a.agency}) on {a.phone} or email {a.email}.\n\n{disc}"),
            (f"Thinking about moving to {f.locality}, {f.city}?\n\n"
             f"We have a {f.bhk} BHK at {f.project} by {f.builder}: carpet area {k['carpet']}, "
             f"{k['floor']}, {f.facing}-facing, possession {f.possession_label}.\n"
             f"Asking price {k['price']}, which works out to about {k['pps']} on carpet area.\n\n"
             f"What residents get: {top}.\n"
             f"Getting around: {_landmarks(f, 3)}.\n\n"
             f"Comment or message us and {a.name} will share the floor plan.\n\n{disc}"),
        ]
        whatsapp = [
            (f"*{f.project}* | {f.locality}, {f.city}\n"
             f"*{f.bhk} BHK* | {f.facing}-facing | {k['floor']}\n"
             f"*Price:* {k['price']}\n"
             f"*Carpet:* {k['carpet']} | *Built-up:* {k['built']}\n"
             f"*Possession:* {f.possession_label}\n"
             f"Call {a.name}: {a.phone}\n_{disc}_"),
            (f"Hi! Sharing a new {f.bhk} BHK listing at *{f.project}*, {f.locality}.\n"
             f"{k['price']} | carpet area {k['carpet']} | maintenance {k['maintenance']}.\n"
             f"Amenities: {top}.\n"
             f"Reply *VISIT* to book a site visit, or call {a.phone}.\n_{disc}_"),
        ]
        portal = [
            (f"{f.bhk} BHK {f.property_type.lower()} for sale in {f.project}, {f.locality}, {f.city}. "
             f"The unit is on the {k['floor']}, {f.facing}-facing, with carpet area {k['carpet']} "
             f"({k['carpet_sqm']}) and built-up area {k['built']} ({k['built_sqm']}). "
             f"It has {f.bedrooms} bedrooms, {f.bathrooms} bathrooms and {f.balconies} balconies; "
             f"{f.furnishing.lower()}, with {f.parking}. "
             f"Price {k['price']} ({k['price_full']}); maintenance {k['maintenance']}. "
             f"Possession {f.possession_label}. Project amenities: {amen_all}. "
             f"Distances: {_landmarks(f, len(f.landmarks))}. "
             f"Developer: {f.builder}. Contact {a.name}, {a.agency}, {a.phone}, {a.email}. {disc}"),
            (f"{f.project} by {f.builder} | {f.bhk} BHK | {k['carpet']} carpet area | {k['price']}. "
             f"{f.facing}-facing home on the {k['floor']} in {f.locality}, {f.city}. "
             f"Layout: {f.bedrooms} bedrooms, {f.bathrooms} bathrooms, {f.balconies} balconies. "
             f"Highlights: {'; '.join(f.highlights) or 'see floor plan'}. "
             f"Built-up area {k['built']}. Maintenance {k['maintenance']}. "
             f"Expected possession {f.possession_label}. Amenities include {top}. "
             f"Nearby: {_landmarks(f, 4)}. "
             f"For a site visit call {a.phone} or write to {a.email}. {disc}"),
        ]
        return {"instagram": instagram, "facebook": facebook, "whatsapp": whatsapp, "portal": portal}


# ---- optional LLM provider -----------------------------------------------------------------
SYSTEM_PROMPT = """You write Indian residential real-estate marketing copy.
Use ONLY facts given in the JSON. Do not invent amenities, distances, prices, dates, counts,
returns, rankings or awards. Do not use superlatives ("best", "finest", "No.1"), investment
promises ("guaranteed/assured returns", "appreciation"), "luxury", or vastu claims unless the
facts list them under approved_claims. Write prices in lakh/crore (e.g. ₹1.25 Cr) and areas in
sq ft exactly as given. Return ONLY a JSON object with keys instagram, facebook, whatsapp,
portal; each a list of exactly 2 distinct strings. Instagram: short with hashtags. Facebook:
2-3 short paragraphs. WhatsApp: under 600 characters with *bold* labels. Portal: a neutral
400-900 character listing description."""


def _strip_fence(text: str) -> str:
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    return m.group(1) if m else text


class AnthropicCopyProvider:
    name = "anthropic"

    def __init__(self, client: Any = None, model: str | None = None, api_key: str | None = None):
        if client is None:
            try:
                import anthropic  # optional dependency
            except ImportError as e:  # pragma: no cover
                raise CopyError("pip install anthropic to use the LLM copy provider") from e
            client = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()
        self.client = client
        self.model = model or DEFAULT_MODEL

    def generate(self, f: Facts) -> CopyBundle:
        facts_json = json.dumps(f.to_dict(), ensure_ascii=False, indent=1, default=str)
        resp = self.client.beta.messages.create(
            model=self.model,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "medium"},
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": f"Property facts:\n{facts_json}\n\nWrite the copy."}],
        )
        if getattr(resp, "stop_reason", None) == "refusal":
            raise CopyError("model refused the copy request")
        text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        try:
            data = json.loads(_strip_fence(text))
        except json.JSONDecodeError as e:
            raise CopyError(f"LLM did not return valid JSON: {e}") from e
        disc = disclosure_line(f)
        bundle: CopyBundle = {}
        for ch in CHANNELS:
            variants = data.get(ch)
            if not isinstance(variants, list) or len(variants) < 2:
                raise CopyError(f"LLM JSON missing two variants for '{ch}'")
            bundle[ch] = [v.strip() + ("" if disc in v else f"\n\n{disc}") for v in variants[:2]]
        return bundle


def get_provider(name: str | None, env: Mapping[str, str] | None = None, client: Any = None) -> CopyProvider:
    env = os.environ if env is None else env
    name = (name or env.get("RESTUDIO_COPY_PROVIDER") or "template").lower()
    if name == "template":
        return TemplateCopyProvider()
    if name == "anthropic":
        key = env.get("ANTHROPIC_API_KEY")
        if not key and client is None:
            raise CopyError("ANTHROPIC_API_KEY is not set; use --copy template or export the key")
        return AnthropicCopyProvider(client=client, model=env.get("RESTUDIO_LLM_MODEL"), api_key=key)
    raise CopyError(f"unknown copy provider '{name}'")
