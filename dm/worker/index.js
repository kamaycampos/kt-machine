// deploy: 25 Dec 2026
// THE INSTANT ANSWER, FOR REAL (21 Dec 2026). Kamay: "soooo many creators ... is in the exact second
// instant. do that yes or yes." A bot that has to LOOK is never instant. Here Meta PUSHES each comment
// and each button tap to this Cloudflare Worker (free plan) the moment it happens, and it answers at once:
//   keyword comment -> DM 1 with a button inside the message (+ the public "check your messages")
//   button tap      -> that gift as a card, then the next offer with its button
// The words, links, order and mode come from state/dm_flow_config.json in the repository (one source
// for this and dm/flow.py). The pulse bot stays on as the net: Meta takes ONE private reply per comment,
// so a comment answered here is refused there and marked handled.
// Settings (deploy-time, never in this file): APP_SECRET, PAGE_TOKEN, PAGE_ID, IG_USER_ID, KEYWORDS.
const G = "https://graph.facebook.com/v21.0";
const CONFIG_URL = "https://raw.githubusercontent.com/kamaycampos/kt-machine/main/state/dm_flow_config.json";
const PUBLIC_TEXT = "Just sent it to you - check your messages \u{1F4E9}";
let cache = { at: 0, cfg: null };

async function cfg() {
  if (cache.cfg && Date.now() - cache.at < 60000) return cache.cfg;
  try {
    const r = await fetch(CONFIG_URL, { cf: { cacheTtl: 60 } });
    if (r.ok) cache = { at: Date.now(), cfg: await r.json() };
  } catch (_) { /* keep the last good one */ }
  return cache.cfg || { mode: "off" };
}

export function matched(text, kws) {      // same rule as dm_reply.matched()
  const up = (text || "").toUpperCase();
  for (const k of kws) {
    const gap = k.length >= 4 ? "[\\W_]{0,2}" : "";
    const body = [...k].map((ch) => ch.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "+").join(gap);
    if (new RegExp("(?<![A-Z0-9])" + body + "(?:'?S|ES)?(?![A-Z0-9])").test(up)) return k;
  }
  return null;
}

async function signed(secret, body, header) {
  if (!secret || !header || !header.startsWith("sha256=")) return false;
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const mac = new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(body)));
  const hex = [...mac].map((b) => b.toString(16).padStart(2, "0")).join("");
  const want = header.slice(7);
  if (hex.length !== want.length) return false;
  let diff = 0;
  for (let i = 0; i < hex.length; i++) diff |= hex.charCodeAt(i) ^ want.charCodeAt(i);
  return diff === 0;
}

// THE DATE RULES dm/flow.py keeps (25 Dec 2026): on the New York date after a step's "until", its "late"
// settings replace it, and a card with an "until" stops being sent (the free call after Dec 31).
export function nyDate(now = new Date()) {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York" }).format(now);   // YYYY-MM-DD
}
export function effective(c, today) {
  if (!c || !c.steps) return c;
  const steps = {};
  for (const [k, s0] of Object.entries(c.steps)) {
    const s = { ...s0, ...(s0.until && today > s0.until ? (s0.late || {}) : {}) };
    if (s.cards) s.cards = s.cards.filter((k2) => !k2.until || today <= k2.until);
    steps[k] = s;
  }
  return { ...c, steps };
}

export function buttons(c, step) {
  const s = c.steps[step];
  return s.buttons || [{ title: s.button, goto: step }];
}
export function offer(c, step) {
  return { attachment: { type: "template", payload: { template_type: "button", text: c.steps[step].offer,
    buttons: buttons(c, step).map((b) => ({ type: "postback", title: b.title, payload: "KTFLOW_" + b.goto.toUpperCase() })) } } };
}
export function chip(c, step) {
  return { text: c.steps[step].offer, quick_replies: buttons(c, step).map((b) =>
    ({ content_type: "text", title: b.title, payload: "KTFLOW_" + b.goto.toUpperCase() })) };
}
export function cards(c, step) {
  return { attachment: { type: "template", payload: { template_type: "generic", elements: c.steps[step].cards.map((k) => {
    const e = { title: k.title.slice(0, 80), subtitle: (k.subtitle || "").slice(0, 80),
      buttons: [{ type: "web_url", url: k.url, title: k.button.slice(0, 20) }] };
    if (k.image) e.image_url = k.image;
    return e;
  }) } } };
}
export function plain(c, step) {
  return { text: c.steps[step].cards.map((k) => `${k.title}: ${k.url}`).join("\n\n") };
}
export function nextStep(c, step, today) {
  const order = c.order.filter((s) => s !== "training" || today <= (c.free_training_until || "0000"));
  const i = order.indexOf(step);
  return i >= 0 && i + 1 < order.length ? order[i + 1] : null;
}

async function send(env, f, recipient, message) {
  const r = await f(`${G}/${env.PAGE_ID}/messages?access_token=${encodeURIComponent(env.PAGE_TOKEN)}`, {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ recipient, message }) });
  const j = await r.json().catch(() => ({}));
  if (j && j.error) throw new Error(String(j.error.message || "send failed").slice(0, 200));
  return j;
}
async function sendOffer(env, f, c, recipient, step) {
  try { return await send(env, f, recipient, offer(c, step)); }
  catch (_) { return await send(env, f, recipient, chip(c, step)); }
}

export async function onComment(env, f, c, v) {
  const cid = String(v.id || "");
  if (!cid || v.parent_id) return "skip";                              // a reply under a comment is never an ask
  if (String((v.from || {}).id || "") === String(env.IG_USER_ID)) return "skip";   // our own comment
  const kws = (env.KEYWORDS || "").split(",").map((k) => k.trim().toUpperCase()).filter(Boolean);
  const test = c.mode === "test" ? String(c.test_keyword || "").toUpperCase() : "";
  const kw = matched(v.text, kws) || (test && matched(v.text, [test]));
  if (!kw) return "skip";
  if (c.mode !== "live" && kw !== test) return "left to the bot";        // test mode: real comments keep DM_TEXT
  await sendOffer(env, f, c, { comment_id: cid }, c.order[0]);
  await f(`${G}/${cid}/replies?access_token=${encodeURIComponent(env.PAGE_TOKEN)}&message=${encodeURIComponent(PUBLIC_TEXT)}`,
    { method: "POST" }).catch(() => null);
  return "sent";
}

export async function onTap(env, f, c, ev, today) {
  if (!ev.sender || (ev.message && ev.message.is_echo)) return "skip";
  const payload = (ev.postback && ev.postback.payload) || (ev.message && ev.message.quick_reply && ev.message.quick_reply.payload) || "";
  if (!payload.startsWith("KTFLOW_")) return "skip";                   // typed words: dm/flow.py answers those
  const step = payload.slice(7).toLowerCase();
  if (!c.steps[step]) return "skip";
  const to = { id: ev.sender.id };
  for (const st of [step].concat(c.steps[step].also ? [c.steps[step].also] : [])) {
    try { await send(env, f, to, cards(c, st)); } catch (_) { await send(env, f, to, plain(c, st)); }
  }
  if (c.steps[step].after) await send(env, f, to, { text: c.steps[step].after });
  const nxt = nextStep(c, step, today);
  if (nxt) await sendOffer(env, f, c, to, nxt);
  return "gift " + step;
}

export async function handle(req, env, f = fetch) {
  const url = new URL(req.url);
  if (req.method === "GET") {
    if (url.searchParams.get("hub.mode") === "subscribe" && env.VERIFY_TOKEN &&
        url.searchParams.get("hub.verify_token") === env.VERIFY_TOKEN) {
      return new Response(url.searchParams.get("hub.challenge") || "", { status: 200 });
    }
    return new Response("ok", { status: 200 });
  }
  if (req.method !== "POST") return new Response("no", { status: 405 });
  const raw = await req.text();
  if (!(await signed(env.APP_SECRET, raw, req.headers.get("x-hub-signature-256")))) {
    return new Response("bad signature", { status: 401 });             // not from Meta: ignored
  }
  let data;
  try { data = JSON.parse(raw); } catch (_) { return new Response("ok"); }
  const today = nyDate();
  const c = effective(await cfg(), today);
  if (c.mode !== "test" && c.mode !== "live") return new Response("ok");
  const jobs = [];
  for (const entry of data.entry || []) {
    for (const ch of entry.changes || []) if (ch.field === "comments") jobs.push(onComment(env, f, c, ch.value || {}).catch(() => "failed"));
    for (const ev of entry.messaging || []) jobs.push(onTap(env, f, c, ev, today).catch(() => "failed"));
  }
  await Promise.all(jobs);
  return new Response("ok");
}

export default { fetch: (req, env) => handle(req, env) };
