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
  const inUnits = (n, u) => {   // fmt.in_units: n / u to 2 decimals, half up, integer maths
    const r = (n * 100) % u, q = (n * 100 - r) / u + (2 * r >= u ? 1 : 0);
    return `${Math.floor(q / 100)}.${String(q % 100).padStart(2, "0")}`.replace(/0+$/, "").replace(/\.$/, "");
  };
  const short = n => n >= 1e7 ? `₹${inUnits(n, 1e7)} Cr` : n >= 1e5 ? `₹${inUnits(n, 1e5)} L` : `₹${grouped(n)}`;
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

  /* ---- facts guard: line-for-line copy of guard.py (check_line). Keep the two in step. ---- */
  const NUM = String.raw`\d[\d,]*(?:\.\d+)?`;
  const NUM_RE = new RegExp(NUM, "g");
  const SQFT_PER_SQM = 10.7639, SQFT_PER_SQYD = 9, CRORE = 1e7, LAKH = 1e5;
  const CLAIMS = ["rera", "hmda", "dtcp", "ghmc", "approved", "approval", "vastu", "gated", "oc", "occupancy certificate",
    "guaranteed", "assured", "returns", "appreciation", "investment", "rental yield", "rental income", "loan",
    "bank", "park", "metro", "school", "hospital", "airport", "mall", "it park", "hitec", "hi-tech", "lake",
    "view", "furnished", "modular", "wardrobe", "corner", "duplex", "penthouse", "terrace", "servant", "pooja",
    "east", "west", "north", "south", "new", "brand new", "ready to move", "under construction",
    "best", "finest", "greatest", "unbeatable", "unmatched", "unparalleled", "world-class", "world class",
    "luxury", "luxurious", "premium", "prime location", "dream home"];
  const BANNED = [
    String.raw`(?:guarantee[ds]?|assured|fixed|high|huge|double|great)\s+(?:rental\s+)?(?:returns?|income|appreciation)`,
    String.raw`\breturns?\s+on\s+investment`, String.raw`\bdouble\s+your\s+money`, String.raw`\brisk[- ]free`, String.raw`\bsure[- ]shot`,
    String.raw`\b100\s?%`, String.raw`\bno\.?\s?1\b`, String.raw`#\s?1\b`, String.raw`\bnumber\s+one\b`, String.raw`\b(?:best|lowest)\s+price`,
    String.raw`\bcheapest\b`, String.raw`\blimited\s+period\b`, String.raw`\bhurry\b`, String.raw`\blast\s+few\b`,
    String.raw`\bonly\s+(?:a\s+)?few\s+(?:left|units)\b`, String.raw`\bselling\s+fast\b`, String.raw`\bonce[- ]in[- ]a[- ]lifetime\b`];
  const BANNED_RE = new RegExp(BANNED.map(b => `(?:${b})`).join("|"), "gi");
  const AMENITIES = {
    "swimming pool": String.raw`swimming\s+pool|(?<!car\s)\bpool\b|infinity\s+pool|lap\s+pool`,
    "clubhouse": String.raw`\bclub\s?-?house`,
    "gym": String.raw`\bgym(?:nasium)?s?\b|fitness\s+(?:centre|center|studio)`,
    "play area": String.raw`\bplay\s?(?:area|ground)s?\b|\btot\s?lot`,
    "jogging track": String.raw`(?:jogging|running|walking)\s+track`,
    "security": String.raw`\bsecurity\b|\bguarded\b`,
    "cctv": String.raw`\bcctv\b|\bsurveillance\b`,
    "power backup": String.raw`power\s+back-?\s?up|\bdg\s+(?:back-?\s?up|set)|\bgenerator`,
    "rainwater harvesting": String.raw`rain\s?water\s+harvesting`,
    "theatre": String.raw`\btheat(?:re|er)s?\b|\bcinema\b`,
    "amphitheatre": String.raw`amphitheat(?:re|er)`,
    "tennis court": String.raw`\btennis\b`,
    "badminton court": String.raw`\bbadminton\b`,
    "squash court": String.raw`\bsquash\b`,
    "basketball court": String.raw`\bbasketball\b`,
    "cricket": String.raw`\bcricket\b`,
    "spa": String.raw`\bspa\b|\bsauna\b|steam\s+room`,
    "jacuzzi": String.raw`\bjacuzzi\b|hot\s+tub`,
    "golf": String.raw`\bgolf\b|putting\s+green`,
    "lift": String.raw`\blifts?\b|\belevators?\b`,
    "ev charging": String.raw`\bev\s+charging|electric\s+vehicle\s+charging`,
    "co-working": String.raw`\bco-?working\b`,
    "library": String.raw`\blibrary\b`,
    "yoga": String.raw`\byoga\b|meditation\s+(?:deck|zone|room|area)`,
    "party hall": String.raw`party\s+hall|\bbanquet|multi-?purpose\s+hall|community\s+hall`,
    "indoor games": String.raw`indoor\s+games|\bgames?\s+room`,
    "skating rink": String.raw`\bskating\b`,
    "concierge": String.raw`\bconcierge\b`,
    "helipad": String.raw`\bhelipad\b`,
    "garden": String.raw`\bgardens?\b|\blandscaped\b`,
    "intercom": String.raw`\bintercom\b`,
    "piped gas": String.raw`piped\s+gas`,
  };
  const AMENITY_RES = Object.fromEntries(Object.entries(AMENITIES).map(([k, v]) => [k, new RegExp(v, "gi")]));
  const WORD_NUMBERS = { one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10 };
  const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
  const TRIM = /^[\s,;:()\-–—]+|[\s,;:()\-–—]+$/g;
  const R = (s, f = "gi") => new RegExp(s, f);
  const EMAIL_RE = /[A-Za-z0-9_.+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+/g;
  const LINK_RE = /(?:https?:\/\/|\bwww\.|\bwa\.me\/)[^\s<>"')]*[^\s<>"').,;:!?]/gi;
  const PHONE_RE = /(?:\+|\b)(?:91[\s-]?)?\d{5}[\s-]?\d{5}\b/g;
  const ROUND_CLOCK_RE = /\b24\s?[x/×]\s?7\b/gi;
  const RERA_RE = /\brera\b[^a-z0-9]{0,3}(?:(?:reg(?:istration|d)?|no|number|id)\.?[^a-z0-9]{0,3})*((?=[a-z0-9/-]*\d)[a-z0-9][a-z0-9/-]{3,})/gi;
  const MONTH_YEAR_RE = /\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?\s+(20\d{2})\b/gi;
  const ISO_MONTH_RE = /\b(20\d{2})-(0[1-9]|1[0-2])(?:-\d{2})?\b/g;
  const QUARTER_RE = /\bq([1-4])\s*(?:fy\s*)?(20\d{2})\b/gi;
  const POSSESSION_YEAR_RE = /possession[^.\n]{0,25}?\b(20\d{2})\b/gi;
  const YEAR_RE = /\b20\d{2}\b/g;
  const PRICE_SYM_RE = R(String.raw`(?:₹|\bRs\.?|\bINR)\s?(${NUM})(?:\s?(crores?|cr|lakhs?|lacs?|lac|l|k|thousand|million|mn|m)\b\.?)?`);
  const PRICE_WORD_RE = R(String.raw`(${NUM})\s?(crores?|cr|lakhs?|lacs?|lac)\b\.?`);
  const INDIAN_GROUP_RE = /^\d{1,2}(?:,\d{2})*,\d{3}(?:\.\d+)?$/;
  const PERCENT_RE = R(String.raw`(${NUM})\s?(?:%|per\s?cent\b)`);
  const AREA_RE = R(String.raw`(${NUM})\s?(sq\.?\s?(?:ft|feet)\b\.?|sqft|sft|square\s+f(?:ee|oo)t|sq\.?\s?(?:yd|yards?)\b\.?|sqyds?` +
    String.raw`|square\s+yards?|gaj|sq\.?\s?m(?:tr|etres?|eters?)?\b\.?|sqm|m²|square\s+met(?:re|er)s?)`);
  const AREA_LABEL_AFTER_RE = /^[ \t]*(?:of\s+)?(carpet|built[- ]?up|super|saleable|plot)/i;
  const FLOOR_OF_RE = /\b(\d+)(?:st|nd|rd|th)?\s*floor\s*(?:of|out\s+of|\/)\s*(\d+)/gi;
  const FLOOR_RE = /\b(\d+)(?:st|nd|rd|th)\s+floor\b|\bfloor[:\s]+(\d+)\b/gi;
  const TOTAL_FLOORS_RE = /\b(\d+)[- ](?:stor(?:e)?y|floor)s?\s+(?:tower|building|block)\b|\b(\d+)\s+floors\b/gi;
  const COUNT_RE = /\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s?(?:-\s?)?(bhk|bed(?:room)?s?|bath(?:room)?s?|balcon(?:y|ies)|toilets?|washrooms?)\b/gi;
  const DIST_RE = R(String.raw`(${NUM})\s?(km|kms|kilomet(?:re|er)s?|met(?:re|er)s?|m|mins?|minutes?)\b`);
  const FACING_RE = /\b(north|south|east|west)(?:[- ]?(east|west))?[- ]facing\b|\bfacing[:\s]+(north|south|east|west)(?:[- ]?(east|west))?\b/gi;
  const MONTHLY_RE = /^\s*(?:\/-\s*)?(?:\/|per|a|an|every)?\s*(?:month\b|mo\b|monthly\b)/;
  const PER_AREA_RE = /^\s*(?:\/|per)\s*(?:sq|sft|square)/;
  const BOUNDARY_RE = /[;|\n•]|\.\s/;

  const num = s => parseFloat(s.replace(/,/g, ""));
  const norm = s => s.toLowerCase().replace(/(?<=\d),(?=\d)/g, "").replace(/\s+/g, "");
  const show = s => s.replace(/\s+/g, " ").trim().replace(/[.,]+$/, "");
  const esc = s => s.replace(/[.*+?^${}()|[\]\\/-]/g, "\\$&");
  const end = m => m.index + m[0].length;
  const unitMult = u => ["million", "mn", "m"].includes(u) ? 1e6 : ["k", "thousand"].includes(u) ? 1e3
    : u.startsWith("cr") ? CRORE : (u.startsWith("la") || u === "l") ? LAKH : 1;
  const digitsOf = s => (s || "").replace(/\D/g, "");

  function allowedNumbers(p) {
    const a = new Set();
    const walk = v => {
      if (typeof v === "number" && Number.isInteger(v)) forms(v).forEach(x => a.add(x));
      else if (typeof v === "string") (v.match(NUM_RE) || []).forEach(m => a.add(m.replace(/,/g, "")));
      else if (Array.isArray(v)) v.forEach(walk);
      else if (v && typeof v === "object") Object.values(v).forEach(walk);
    };
    walk(p);
    if (p.price_inr && p.carpet_sqft) forms(Math.round(p.price_inr / p.carpet_sqft)).forEach(x => a.add(x));
    return a;
  }
  function factParts(p) {
    const parts = [];
    const walk = v => { if (typeof v === "string") parts.push(v); else if (Array.isArray(v)) v.forEach(walk); else if (v && typeof v === "object") Object.values(v).forEach(walk); };
    const { photos, ...rest } = p; walk(rest);
    return parts.concat((photos || []).map(ph => ph.caption || ""));
  }
  const factText = p => factParts(p).join(" ").toLowerCase() + " ";
  function amounts(text) {
    const out = [];
    for (const rx of [PRICE_SYM_RE, PRICE_WORD_RE])
      for (const m of text.matchAll(rx)) out.push(num(m[1]) * unitMult((m[2] || "").toLowerCase().replace(/\.$/, "")));
    return out;
  }
  function distValue(m) {
    const unit = m[2].toLowerCase(), v = num(m[1]);
    return unit.startsWith("min") ? ["min", v] : unit.startsWith("k") ? ["km", v] : ["km", v / 1000];
  }
  function distances(entries) {
    const out = [];
    for (const entry of entries) {
      const ms = [...entry.matchAll(DIST_RE)];
      ms.forEach((m, i) => {
        let name = entry.slice(i ? end(ms[i - 1]) : 0, m.index).replace(TRIM, "");
        if (!name) {
          name = entry.slice(end(m), i + 1 < ms.length ? ms[i + 1].index : entry.length).replace(TRIM, "");
          name = name.replace(/^(?:away\s+from|from|to)\s+/i, "");
        }
        name = name.toLowerCase().replace(/[^a-z]/g, "").length >= 3 ? name.toLowerCase() : "";
        const [kind, value] = distValue(m);
        out.push({ name, kind, value });
      });
    }
    return out;
  }
  function factsContext(p) {
    const parts = factParts(p), ft = parts.join(" ").toLowerCase() + " ", dates = new Set();
    for (const m of ft.matchAll(MONTH_YEAR_RE)) dates.add(`${+m[2]}-${MONTHS.indexOf(m[1].toLowerCase().slice(0, 3)) + 1}`);
    for (const m of ft.matchAll(ISO_MONTH_RE)) dates.add(`${+m[1]}-${+m[2]}`);
    const areas = {};
    if (p.carpet_sqft) areas.carpet = p.carpet_sqft;
    if (p.super_builtup_sqft) areas.built_up = p.super_builtup_sqft;
    if (p.plot_sqyd) areas.plot = p.plot_sqyd * SQFT_PER_SQYD;
    const agent = p.agent || {}, rera = !["", "not applicable"].includes((p.rera || "").trim().toLowerCase());
    return {
      allowed: allowedNumbers(p), facts: ft + (rera ? "rera " : ""), said: "|" + parts.map(norm).join("|") + "|",
      amenities: new Set(Object.keys(AMENITY_RES).filter(k => R(AMENITIES[k], "i").test(ft))),
      dates, possessionYears: new Set(((p.possession || "").match(YEAR_RE) || []).map(Number)),
      amounts: amounts(ft),
      perArea: [p.carpet_sqft, p.super_builtup_sqft, p.plot_sqyd].filter(a => p.price_inr && a).map(a => p.price_inr / a),
      areas, distances: distances([...(p.nearby || []), ...(p.highlights || []), ...(p.amenities || [])]),
      phones: new Set([agent.phone, agent.whatsapp].map(digitsOf).filter(Boolean).map(d => d.slice(-10))),
    };
  }

  function checkLine(text, p, c = factsContext(p)) {
    const mask = new Array(text.length).fill(false), problems = [], low = text.toLowerCase();
    const free = m => !mask.slice(m.index, end(m)).some(Boolean);
    const take = rx => {
      const out = [];
      for (const m of text.matchAll(rx)) if (free(m)) { for (let i = m.index; i < end(m); i++) mask[i] = true; out.push(m); }
      return out;
    };
    const bad = msg => { if (!problems.includes(msg)) problems.push(msg); };
    const said = s => { const n = norm(s); return !!n && new RegExp(String.raw`(?<![\d.])` + esc(n) + String.raw`(?!\d)`).test(c.said); };
    const before = (pos, width = 50) => text.slice(Math.max(0, pos - width), pos).split(BOUNDARY_RE).pop().toLowerCase();
    const agent = p.agent || {};

    // contacts
    for (const m of take(EMAIL_RE)) if (!agent.email || m[0].toLowerCase() !== agent.email.toLowerCase()) bad(`email ${m[0]} is not the agent's email`);
    for (const m of take(LINK_RE)) {
      const url = m[0], wa = /^(?:https?:\/\/)?wa\.me\/(\d+)/i.exec(url);
      if (!(wa && c.phones.has(wa[1].slice(-10))) && !c.facts.includes(url.toLowerCase().replace(/\/+$/, ""))) bad(`link ${url} is not in the facts`);
    }
    for (const m of take(PHONE_RE)) if (!c.phones.has(digitsOf(m[0]).slice(-10))) bad(`phone number ${show(m[0])} is not the agent's number`);
    take(ROUND_CLOCK_RE);
    // RERA
    for (const m of take(RERA_RE))
      if (m[1].toUpperCase() !== (p.rera || "").trim().toUpperCase() && !said(m[1])) bad(`RERA number ${m[1]} is not in the facts`);
    // dates
    for (const m of take(MONTH_YEAR_RE))
      if (!c.dates.has(`${+m[2]}-${MONTHS.indexOf(m[1].toLowerCase().slice(0, 3)) + 1}`)) bad(`date ${show(m[0])} is not in the facts`);
    for (const m of take(ISO_MONTH_RE)) if (!c.dates.has(`${+m[1]}-${+m[2]}`)) bad(`date ${m[0]} is not in the facts`);
    for (const m of take(QUARTER_RE)) {
      const q = +m[1], yr = +m[2];
      const hit = [...c.dates].some(d => { const [y, mo] = d.split("-").map(Number); return y === yr && 3 * q - 2 <= mo && mo <= 3 * q; });
      if (!hit && !said(m[0])) bad(`date ${m[0]} is not in the facts`);
    }
    for (const m of text.matchAll(POSSESSION_YEAR_RE)) {
      const e = end(m), s = e - 4;
      if (mask.slice(s, e).some(Boolean)) continue;
      for (let i = s; i < e; i++) mask[i] = true;
      if (!c.possessionYears.has(+m[1])) bad(`possession in ${m[1]} is not in the facts`);
    }
    // rupee amounts
    for (const m of [...take(PRICE_SYM_RE), ...take(PRICE_WORD_RE)]) {
      const numTxt = m[1], u = (m[2] || "").toLowerCase().replace(/\.$/, ""), shown = show(m[0]);
      if (numTxt.includes(",") && !INDIAN_GROUP_RE.test(numTxt)) bad(`${shown}: write rupee amounts with Indian digit grouping, e.g. 1,25,00,000`);
      const mult = unitMult(u);
      if (mult === 1e6 || mult === 1e3) bad(`${shown}: write prices in lakh or crore, not million or thousand`);
      if (mult === CRORE && num(numTxt) < 1) bad(`${shown}: amounts under 1 crore are written in lakh or rupees`);
      const value = num(numTxt) * mult, after = text.slice(end(m), end(m) + 25).toLowerCase();
      let label, cands, ok;
      if (PER_AREA_RE.test(after)) {
        label = "price per sq ft"; cands = c.perArea; ok = cands.some(x => Math.abs(value - x) <= 1);
      } else {
        if (MONTHLY_RE.test(after) || before(m.index).includes("maintenance") || after.includes("maintenance")) {
          label = "monthly amount"; cands = [p.maintenance_inr, p.listing_type === "Rent" ? p.price_inr : null].filter(Boolean);
        } else { label = "price"; cands = p.price_inr ? [p.price_inr] : []; }
        cands = cands.concat(c.amounts);
        let house = numTxt.replace(/,/g, "");
        if (house.includes(".")) house = house.replace(/0+$/, "").replace(/\.$/, "");
        ok = cands.some(x => Math.abs(value - x) <= Math.max(0.5, x * 0.001))
          || ((mult === CRORE || mult === LAKH) && cands.some(x => x >= mult && inUnits(Math.floor(x + 0.5), mult) === house));
      }
      if (!ok) bad(`${label} ${shown} is not in the facts`);
    }
    for (const m of take(PERCENT_RE)) if (!said(m[0])) bad(`${show(m[0])} is not in the facts`);
    // areas
    const factor = { "sq ft": 1, "sq yd": 1 / SQFT_PER_SQYD, "sq m": 1 / SQFT_PER_SQM };
    const close = (a, b) => Math.abs(a - b) <= Math.max(0.6, b * 0.005);
    for (const m of take(AREA_RE)) {
      const word = m[2].toLowerCase().replace(/[\s.]/g, "");
      const unit = /ft|feet|foot/.test(word) ? "sq ft" : /yd|yard|gaj/.test(word) ? "sq yd" : "sq m";
      const value = num(m[1]), pre = before(m.index, 45);
      const pos = { carpet: pre.lastIndexOf("carpet"),
        built_up: Math.max(pre.lastIndexOf("built"), pre.lastIndexOf("super"), pre.lastIndexOf("saleable")),
        plot: Math.max(pre.lastIndexOf("plot"), pre.lastIndexOf("land")) };
      let label = null;
      for (const [k, v] of Object.entries(pos)) if (v >= 0 && (label === null || v > pos[label])) label = k;
      const post = AREA_LABEL_AFTER_RE.exec(text.slice(end(m), end(m) + 24));
      if (post) { const w = post[1].toLowerCase(); label = w === "carpet" ? "carpet" : w === "plot" ? "plot" : "built_up"; }
      const same = Object.fromEntries(Object.entries(c.areas).map(([k, v]) => [k, v * factor[unit]]));
      if (label in same && close(value, same[label])) continue;
      if (label === null && Object.values(same).some(v => close(value, v))) continue;
      if (said(m[0])) continue;
      const other = Object.keys(factor).find(u2 => u2 !== unit && Object.values(c.areas).some(v => close(value, v * factor[u2])));
      bad(other ? `${show(m[0])} looks like a ${other} figure written as ${unit}` : `area ${show(m[0])} is not in the facts`);
    }
    // floors
    for (const m of take(FLOOR_OF_RE)) if (!(+m[1] === p.floor && +m[2] === p.total_floors) && !said(m[0])) bad(`${show(m[0])} is not in the facts`);
    for (const m of take(FLOOR_RE)) if (+(m[1] || m[2]) !== p.floor && !said(m[0])) bad(`${show(m[0])} is not in the facts`);
    for (const m of take(TOTAL_FLOORS_RE)) if (+(m[1] || m[2]) !== p.total_floors && !said(m[0])) bad(`${show(m[0])} is not in the facts`);
    // room counts
    for (const m of take(COUNT_RE)) {
      const raw = m[1].toLowerCase(), what = m[2].toLowerCase(), n = /^\d+$/.test(raw) ? parseInt(raw, 10) : WORD_NUMBERS[raw];
      const want = (what === "bhk" || what.startsWith("bed")) ? p.bhk : /^(bath|toilet|washroom)/.test(what) ? p.bathrooms : p.balconies;
      if (n !== want && !said(m[0])) bad(`${show(m[0])} is not in the facts`);
    }
    // distances
    for (const m of take(DIST_RE)) {
      const [kind, value] = distValue(m), tol = kind === "km" ? 0.05 : 0.5;
      const lo = Math.max(0, m.index - 70), hi = Math.min(low.length, end(m) + 30);
      let best = null, bestGap = 1e9;
      for (const d of c.distances) {
        if (!d.name || d.kind !== kind) continue;
        for (const hit of low.slice(lo, hi).matchAll(new RegExp(d.name.split(/\s+/).filter(Boolean).map(esc).join(String.raw`\s+`), "g"))) {
          const s = lo + hit.index, e = s + hit[0].length;
          const gap = e <= m.index ? m.index - e : (s - end(m)) + 5;
          const seg = low.slice(Math.min(e, m.index), Math.max(s, end(m)));
          if (gap >= 0 && gap < bestGap && !BOUNDARY_RE.test(seg)) { best = d.name; bestGap = gap; }
        }
      }
      if (best !== null) {
        if (!c.distances.some(d => d.name === best && d.kind === kind && Math.abs(d.value - value) <= tol)) bad(`${show(m[0])} is not the distance to ${best} in the facts`);
      } else if (!c.distances.some(d => d.kind === kind && Math.abs(d.value - value) <= tol) && !said(m[0])) bad(`${show(m[0])} is not in the facts`);
    }
    // facing
    const wantFacing = (p.facing || "").toLowerCase().replace(/[^a-z]/g, "");
    for (const m of take(FACING_RE)) {
      const [a, b] = m[1] ? [m[1], m[2]] : [m[3], m[4]];
      if ((a + (b || "")).toLowerCase() !== wantFacing && !said(m[0])) bad(`${show(m[0])} is not in the facts`);
    }
    // amenities, banned phrases, claim words
    const seen = [];
    for (const [key, rx] of Object.entries(AMENITY_RES))
      for (const m of text.matchAll(rx)) {
        if (seen.some(([s, e]) => s <= m.index && m.index < e)) continue;
        seen.push([m.index, end(m)]);
        if (!c.amenities.has(key)) bad(`'${m[0].toLowerCase()}' is not in the facts`);
      }
    for (const m of text.matchAll(BANNED_RE)) bad(`'${m[0].toLowerCase()}' is not allowed in property ads`);
    const lowp = " " + low + " ";
    for (const w of CLAIMS) if (new RegExp(`(?<![a-z])${esc(w)}(?![a-z])`).test(lowp) && !c.facts.includes(w)) bad(`'${w}' is not in the facts`);
    // any number still unexplained
    for (const m of text.matchAll(NUM_RE)) {
      if (!free(m)) continue;
      const n = m[0].replace(/,/g, "");
      if (!c.allowed.has(n) && !(n.includes(".") && c.allowed.has(n.replace(/0+$/, "").replace(/\.$/, "")))) bad(`number ${m[0]} is not in the facts`);
    }
    return problems;
  }
  function guardPack(pack, p) {   // guard.py guard_pack: drop lines the facts don't support, list them
    const c = factsContext(p), rejected = [];
    const scrub = (node, path) => {
      if (node && typeof node === "object" && !Array.isArray(node) && typeof node.text === "string") {
        const problems = checkLine(node.text, p, c);
        if (problems.length) { rejected.push({ where: path, text: node.text, problems }); return null; }
        return node;
      }
      if (Array.isArray(node)) return node.map((x, i) => scrub(x, `${path}[${i}]`)).filter(x => x !== null);
      if (node && typeof node === "object") {
        const out = {};
        for (const [k, v] of Object.entries(node)) {
          if (k === "meta" || k === "timing") { out[k] = v; continue; }
          const r = scrub(v, path ? `${path}.${k}` : k);
          if (r !== null) out[k] = r;
        }
        return out;
      }
      return node;
    };
    return { pack: scrub(pack, ""), rejected };
  }
  root.RES = { FIELDS, checkFacts, write, checkLine, guardPack, factsContext, short, grouped };
  if (typeof module !== "undefined") module.exports = root.RES;
})(typeof window !== "undefined" ? window : globalThis);
