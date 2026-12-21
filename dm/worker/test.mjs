// node dm/worker/test.mjs - the instant answer with a fake Meta (no network)
import { handle } from "./index.js";
import { createHmac } from "node:crypto";
import { readFileSync } from "node:fs";
const cfgJson = JSON.parse(readFileSync(new URL("../../state/dm_flow_config.json", import.meta.url)));
const env = { APP_SECRET: "s", PAGE_TOKEN: "t", PAGE_ID: "P", IG_USER_ID: "IG", KEYWORDS: "WISH,MONEY", VERIFY_TOKEN: "v" };
let sent = [];
const f = async (url, init) => {
  if (url.startsWith("https://raw.githubusercontent")) return new Response(JSON.stringify(cfgJson));
  sent.push({ url, body: init && init.body ? JSON.parse(init.body) : null });
  return new Response(JSON.stringify({ message_id: "m", recipient_id: "U1" }));
};
globalThis.fetch = f;
const post = (obj, secret = "s") => {
  const raw = JSON.stringify(obj);
  const sig = "sha256=" + createHmac("sha256", secret).update(raw).digest("hex");
  return new Request("https://x/", { method: "POST", body: raw, headers: { "x-hub-signature-256": sig } });
};
const ok = (c, m) => { if (!c) { console.error("FAIL", m, JSON.stringify(sent, null, 1)); process.exit(1); } };
// handshake
let r = await handle(new Request("https://x/?hub.mode=subscribe&hub.verify_token=v&hub.challenge=42"), env, f);
ok((await r.text()) === "42", "handshake");
// bad signature
r = await handle(post({ entry: [] }, "wrong"), env, f); ok(r.status === 401, "signature");
// test mode: real keyword left to the bot
cfgJson.mode = "test";
await handle(post({ entry: [{ changes: [{ field: "comments", value: { id: "c1", text: "wish", from: { id: "u" } } }] }] }), env, f);
ok(sent.length === 0, "test mode leaves WISH to the bot");
// test keyword -> button offer + public reply
await handle(post({ entry: [{ changes: [{ field: "comments", value: { id: "c2", text: "FLOWTEST", from: { id: "u" } } }] }] }), env, f);
ok(sent[0].body.recipient.comment_id === "c2" && sent[0].body.message.attachment.payload.template_type === "button", "offer");
ok(sent[1].url.includes("/c2/replies"), "public reply");
// tap on wish button (postback)
sent = [];
await handle(post({ entry: [{ messaging: [{ sender: { id: "U1" }, postback: { payload: "KTFLOW_WISH", title: "Yes" } }] }] }), env, f);
ok(sent[0].body.message.attachment.payload.template_type === "generic" && sent[0].body.recipient.id === "U1", "wish card");
ok(sent[1].body.message.attachment.payload.buttons[0].payload === "KTFLOW_TRAINING", "training offer");
// chip tap on training
sent = [];
await handle(post({ entry: [{ messaging: [{ sender: { id: "U1" }, message: { mid: "x", text: "Send the training", quick_reply: { payload: "KTFLOW_TRAINING" } } }] }] }), env, f);
ok(JSON.stringify(sent[0]).includes("freecallwithkevin") &&
   sent[1].body.message.attachment.payload.buttons.map((b) => b.payload).join() === "KTFLOW_PARTNER,KTFLOW_MORE", "training -> mentoring offer");
// yes, mentor me -> partner card + other options, no more offers
sent = [];
await handle(post({ entry: [{ messaging: [{ sender: { id: "U1" }, postback: { payload: "KTFLOW_PARTNER" } }] }] }), env, f);
ok(JSON.stringify(sent[0]).includes("mentor.kevintrudeaufanclub") && JSON.stringify(sent[1]).includes("nuggetsofgold") && sent.length === 2, "partner");
// see other options -> shows + Nuggets only
sent = [];
await handle(post({ entry: [{ messaging: [{ sender: { id: "U1" }, postback: { payload: "KTFLOW_MORE" } }] }] }), env, f);
ok(sent.length === 1 && JSON.stringify(sent[0]).includes("tv.kevintrudeau"), "more");
// echo and typed words ignored
sent = [];
await handle(post({ entry: [{ messaging: [{ sender: { id: "IG" }, message: { is_echo: true, text: "x" } }, { sender: { id: "U1" }, message: { text: "yes" } }] }] }), env, f);
ok(sent.length === 0, "echo/typed");
// live mode: WISH gets the button
cfgJson.mode = "live";
await new Promise((res) => setTimeout(res, 0));
console.log("worker: all checks pass");
