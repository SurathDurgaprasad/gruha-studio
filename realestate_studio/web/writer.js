/* Browser port of realestate_studio/model.py, writer.py (TemplateWriter) and guard.py.
   tests/test_js_parity.py runs it in Node and checks it writes exactly what the Python writer writes. */
(function (root) {
  const FIELDS = {
    listing_type: ["Sale or rent", "required"], property_type: ["Property type", "required"],
    locality: ["Locality", "required"], city: ["City", "required"], price_inr: ["Price (₹)", "required"],
    "agent.name": ["Agent name", "required"], "agent.phone": ["Agent phone", "required"],
    rera: ["RERA registration number, or 'Not applicable'", "publish"],
    bhk: ["Bedrooms (BHK)", "recommended"], carpet_sqft: ["Carpet area (sq ft)", "recommended"],
    possession: ["Possession status", "recommended"], facing: ["Facing", "recommended"],
    parking: ["Parking", "recommended"], nearby: ["Nearby places, with distances", "recommended"],
    maintenance_inr: ["Monthly maintenance (₹)", "recommended"], photos: ["Photos", "recommended"],
  };
  const get = (p, k) => k.split(".").reduce((o, x) => (o == null ? o : o[x]), p);
  const empty = v => v == null || v === "" || (Array.isArray(v) && !v.length);

  function checkFacts(p) {
    const out = { required: [], publish: [], recommended: [], errors: [] };
    for (const [k, [label, level]] of Object.entries(FIELDS)) if (empty(get(p, k))) out[level].push({ field: k, label });
    if (p.price_inr != null && p.price_inr <= 0) out.errors.push({ field: "price_inr", label: "Price must be more than zero" });
    if (p.carpet_sqft && p.super_builtup_sqft && p.carpet_sqft > p.super_builtup_sqft)
      out.errors.push({ field: "carpet_sqft", label: "Carpet area is larger than super built-up area" });
    if (p.floor != null && p.total_floors != null && p.floor > p.total_floors)
      out.errors.push({ field: "floor", label: "Floor is above the building's total floors" });
    if (p.property_type === "Plot") {
      out.recommended = out.recommended.filter(m => m.field !== "bhk" && m.field !== "carpet_sqft");
      if (!p.plot_sqyd) out.recommended.push({ field: "plot_sqyd", label: "Plot area (sq yd)" });
    }
    return out;
  }

  const grouped = n => {
    const s = String(Math.trunc(n)); if (s.length <= 3) return s;
    let head = s.slice(0, -3); const tail = s.slice(-3), parts = [];
    while (head.length > 2) { parts.unshift(head.slice(-2)); head = head.slice(0, -2); }
    if (head) parts.unshift(head);
    return [...parts, tail].join(",");
  };
  const trim = x => x.toFixed(2).replace(/0+$/, "").replace(/\.$/, "");
  const short = n => n >= 1e7 ? `₹${trim(n / 1e7)} Cr` : n >= 1e5 ? `₹${trim(n / 1e5)} L` : `₹${grouped(n)}`;
  const forms = n => new Set([String(n), short(n).replace(/[₹, ]|Cr|L/g, "")]);
  const ordinal = n => (n % 100 >= 10 && n % 100 <= 20) ? `${n}th` : `${n}${({ 1: "st", 2: "nd", 3: "rd" })[n % 10] || "th"}`;
  const L = (text, ...facts) => ({ text: text.replace(/\s+/g, " ").trim(), facts });
  const join = b => b.length === 1 ? b[0] : b.slice(0, -1).join(", ") + " and " + b[b.length - 1];
  const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
  const title = s => s.replace(/\w\S*/g, w => w[0].toUpperCase() + w.slice(1).toLowerCase());
  const tag = s => "#" + title(s).replace(/[^A-Za-z0-9]/g, "");

  function write(p) {
    const kind = p.property_type.toLowerCase(), bhk = p.bhk ? `${p.bhk} BHK ` : "";
    const verb = p.listing_type === "Sale" ? "for sale" : "for rent";
    const where = [p.locality, p.city].filter(Boolean).join(", ");
    const price = p.price_inr ? short(p.price_inr) : "", per = p.listing_type === "Rent" ? " per month" : "";
    const note = p.price_note ? ` (${p.price_note})` : "", wa = p.agent.whatsapp || p.agent.phone;
    const headline = L(`${bhk}${kind} ${verb} in ${where}`, "bhk", "property_type", "listing_type", "locality", "city");
    const sb = [], sf = [];
    if (p.project_name) { sb.push(p.project_name); sf.push("project_name"); }
    if (p.floor != null && p.total_floors) { sb.push(`${ordinal(p.floor)} floor of ${p.total_floors}`); sf.push("floor", "total_floors"); }
    if (p.facing) { sb.push(`${p.facing} facing`); sf.push("facing"); }
    const subhead = sb.length ? L(sb.join(", "), ...sf) : null;

    const key_facts = [], kf = (label, text, ...f) => key_facts.push({ label, ...L(text, ...f) });
    if (price) kf("Price", `${price}${per}${note}`, "price_inr", "price_note");
    if (p.carpet_sqft) kf("Carpet area", `${grouped(p.carpet_sqft)} sq ft`, "carpet_sqft");
    if (p.super_builtup_sqft) kf("Super built-up", `${grouped(p.super_builtup_sqft)} sq ft`, "super_builtup_sqft");
    if (p.plot_sqyd) kf("Plot area", `${grouped(p.plot_sqyd)} sq yd`, "plot_sqyd");
    if (p.bhk) kf("Bedrooms", `${p.bhk} BHK`, "bhk");
    if (p.bathrooms) kf("Bathrooms", String(p.bathrooms), "bathrooms");
    if (p.floor != null && p.total_floors) kf("Floor", `${ordinal(p.floor)} of ${p.total_floors}`, "floor", "total_floors");
    if (p.facing) kf("Facing", p.facing, "facing");
    if (p.parking) kf("Parking", p.parking, "parking");
    if (p.possession) kf("Possession", p.possession, "possession");
    if (p.furnishing) kf("Furnishing", p.furnishing, "furnishing");
    if (p.maintenance_inr) kf("Maintenance", `₹${grouped(p.maintenance_inr)} a month`, "maintenance_inr");
    if (p.rera && p.rera.toLowerCase() !== "not applicable") kf("RERA", p.rera, "rera");

    const desc = [];
    let first = `${bhk}${kind}` + (p.project_name ? ` in ${p.project_name}` : "") + `, ${where}, ${verb}`;
    if (price) first += ` at ${price}${per}${note}`;
    desc.push(L(first + ".", "bhk", "property_type", "project_name", "locality", "city", "listing_type", "price_inr", "price_note"));
    if (p.carpet_sqft || p.bathrooms || p.balconies) {
      const b = [], f = [];
      if (p.carpet_sqft) {
        let s = `${grouped(p.carpet_sqft)} sq ft of carpet area`;
        if (p.super_builtup_sqft) { s += ` (${grouped(p.super_builtup_sqft)} sq ft super built-up)`; f.push("super_builtup_sqft"); }
        b.push(s); f.push("carpet_sqft");
      }
      if (p.bathrooms) { b.push(`${p.bathrooms} bathrooms`); f.push("bathrooms"); }
      if (p.balconies) { b.push(`${p.balconies} balcon${p.balconies === 1 ? "y" : "ies"}`); f.push("balconies"); }
      desc.push(L("It has " + join(b) + ".", ...f));
    }
    if (p.floor != null && p.total_floors)
      desc.push(L(`The home is on the ${ordinal(p.floor)} floor of ${p.total_floors}` + (p.facing ? ` and is ${p.facing} facing.` : "."), "floor", "total_floors", "facing"));
    const tail = [], tf = [];
    if (p.furnishing) { tail.push(p.furnishing); tf.push("furnishing"); }
    if (p.parking) { tail.push(`parking: ${p.parking}`); tf.push("parking"); }
    if (p.possession) { tail.push(`possession: ${p.possession}`); tf.push("possession"); }
    if (p.age_years != null) { tail.push(`building age: ${p.age_years} years`); tf.push("age_years"); }
    if (tail.length) desc.push(L(cap(join(tail)) + ".", ...tf));

    const highlights = p.highlights.map(h => L(h, "highlights")), amenities = p.amenities.map(a => L(a, "amenities"));
    const nearby = p.nearby.map(n => L(n, "nearby"));
    const contact = L(`Call or WhatsApp ${p.agent.name} on ${wa}` + (p.agent.agency ? `, ${p.agent.agency}` : "") + ".", "agent.name", "agent.phone", "agent.whatsapp", "agent.agency");
    const visit = L(`Message ${p.agent.name} on WhatsApp at ${wa} to fix a site visit.`, "agent.name", "agent.whatsapp");
    const tags = [tag(p.city), tag(p.locality), tag(`${p.city} real estate`)];
    if (p.bhk) tags.push(`#${p.bhk}BHK`);
    tags.push(tag(`${p.property_type} ${verb}`));
    if (p.project_name) tags.push(tag(p.project_name));
    const hashtags = L([...new Set(tags)].join(" "), "city", "locality", "bhk", "property_type", "listing_type", "project_name");
    const top3 = highlights.slice(0, 3);
    const priceLine = price ? L(`${price}${per}${note}`, "price_inr", "price_note") : null;
    const areaLine = p.carpet_sqft ? L(`${grouped(p.carpet_sqft)} sq ft carpet`, "carpet_sqft") : null;
    const social = {
      instagram: { caption: [L(`${headline.text}.`, ...headline.facts), ...(priceLine ? [priceLine] : []), ...top3, visit], hashtags },
      facebook: { caption: [...desc.slice(0, 3), ...(top3.length ? [L("What stands out:")] : []), ...top3, contact] },
      linkedin: { caption: [L(`Listing from ${p.agent.agency || p.agent.name}: ${headline.text}.`, "agent.agency", "agent.name", ...headline.facts), ...desc.slice(1, 3), contact] },
    };
    const waLines = [L(`*${cap(headline.text)}*`, ...headline.facts)];
    if (subhead) waLines.push(subhead);
    for (const k of key_facts)
      if (["Price", "Carpet area", "Parking", "Possession"].includes(k.label) || (!subhead && ["Floor", "Facing"].includes(k.label)))
        waLines.push(L(`${k.label}: ${k.text}`, ...k.facts));
    waLines.push(...top3, contact);
    const whatsapp = {
      short: waLines,
      broadcast: [L(`Hello! Sharing a ${bhk}${kind} ${verb} in ${where}` + (price ? ` at ${price}${per}` : "") + ".", "bhk", "property_type", "listing_type", "locality", "city", "price_inr"),
        ...(areaLine ? [areaLine] : []), ...top3.slice(0, 2), visit],
    };
    // reel
    const reel = []; let t = 0; const photos = [...p.photos];
    const shot = (sec, photo, on_screen, voiceover) => { reel.push({ timing: `${t}-${t + sec}s`, photo, on_screen, voiceover }); t += sec; };
    const firstPh = photos.length ? photos.shift().file : "";
    shot(3, firstPh, headline, L(`Take a look at this ${headline.text}.`, ...headline.facts));
    if (priceLine) shot(3, photos.length ? photos.shift().file : firstPh, priceLine,
      L(`Listed at ${short(p.price_inr)}${p.price_note ? ", " + p.price_note.toLowerCase() : ""}.`, "price_inr", "price_note"));
    const plan = photos.find(ph => ((ph.caption || "") + ph.file).toLowerCase().includes("plan"));
    for (const ph of photos.filter(x => x !== plan).slice(0, 4)) if (ph.caption) shot(3, ph.file, L(ph.caption, "photos"), L(ph.caption + ".", "photos"));
    if (areaLine) shot(2, plan ? plan.file : firstPh, areaLine, L(`${areaLine.text} area.`, "carpet_sqft"));
    shot(3, "", L(`WhatsApp ${wa}`, "agent.whatsapp", "agent.phone"), visit);
    const pack = { headline }; if (subhead) pack.subhead = subhead;
    Object.assign(pack, { key_facts, description: desc, highlights, amenities, nearby, social, whatsapp, reel, meta: { writer: "template" } });
    return pack;
  }

  const NUM = /\d[\d,]*(?:\.\d+)?/g;
  const CLAIMS = ["rera", "hmda", "dtcp", "ghmc", "approved", "approval", "vastu", "gated", "oc", "occupancy certificate",
    "guaranteed", "assured", "returns", "appreciation", "investment", "rental yield", "loan", "bank", "pool", "swimming",
    "gym", "clubhouse", "club house", "garden", "park", "lift", "elevator", "security", "cctv", "power backup", "generator",
    "jogging", "tennis", "badminton", "play area", "metro", "school", "hospital", "airport", "mall", "it park", "hitec",
    "hi-tech", "lake", "view", "furnished", "modular", "wardrobe", "corner", "duplex", "penthouse", "terrace", "servant",
    "pooja", "east", "west", "north", "south", "new", "brand new", "ready to move", "under construction"];
  const BANNED = ["guaranteed returns", "assured returns", "best price", "lowest price", "100%", "no.1", "number one",
    "limited period", "hurry", "last few", "only few left"];
  function allowedNumbers(p) {
    const a = new Set();
    const walk = v => {
      if (typeof v === "number" && Number.isInteger(v)) forms(v).forEach(x => a.add(x));
      else if (typeof v === "string") (v.match(NUM) || []).forEach(m => a.add(m.replace(/,/g, "")));
      else if (Array.isArray(v)) v.forEach(walk);
      else if (v && typeof v === "object") Object.values(v).forEach(walk);
    };
    walk(p);
    if (p.price_inr && p.carpet_sqft) forms(Math.round(p.price_inr / p.carpet_sqft)).forEach(x => a.add(x));
    return a;
  }
  function factText(p) {
    const parts = [];
    const walk = v => { if (typeof v === "string") parts.push(v); else if (Array.isArray(v)) v.forEach(walk); else if (v && typeof v === "object") Object.values(v).forEach(walk); };
    const { photos, ...rest } = p; walk(rest); (photos || []).forEach(ph => parts.push(ph.caption || ""));
    return parts.join(" ").toLowerCase() + " ";
  }
  const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  function checkLine(text, p, allowed = allowedNumbers(p), facts = factText(p)) {
    const low = " " + text.toLowerCase() + " ", probs = [];
    for (const m of text.match(NUM) || []) {
      const n = m.replace(/,/g, "");
      if (!allowed.has(n) && !allowed.has(n.replace(/0+$/, "").replace(/\.$/, ""))) probs.push(`number ${m} is not in the facts`);
    }
    for (const w of BANNED) if (low.includes(w)) probs.push(`'${w}' is not allowed in property ads`);
    for (const w of CLAIMS) if (new RegExp(`(?<![a-z])${esc(w)}(?![a-z])`).test(low) && !facts.includes(w)) probs.push(`'${w}' is not in the facts`);
    return probs;
  }
  root.RES = { FIELDS, checkFacts, write, checkLine, short, grouped };
  if (typeof module !== "undefined") module.exports = root.RES;
})(typeof window !== "undefined" ? window : globalThis);
