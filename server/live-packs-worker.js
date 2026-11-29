// ModHub live packs: a tiny Cloudflare Worker that keeps shared modpacks so friends can follow them.
//
// Each pack is a short list of Modrinth project IDs and a name, nothing else: no accounts, no personal data.
// Anyone with a pack's code can read it. Only the copy of ModHub that created it holds the secret key
// that can change or delete it. Packs nobody has changed for a year are removed automatically.
//
// Needs one KV namespace bound as PACKS. Setup steps are in server/README.md.

const MAX_ITEMS = 500;
const MAX_NAME = 40;
const KEEP_SECONDS = 365 * 24 * 60 * 60;
const CREATES_PER_HOUR = 20;
const ID_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    const path = url.pathname.replace(/\/+$/, "");
    try {
      if (path === "" || path === "/") return json({ ok: true, service: "modhub-live-packs" });
      if (path === "/p" && req.method === "POST") return await create(req, env);
      const m = path.match(/^\/p\/([A-Za-z0-9]{10})$/);
      if (!m) return json({ error: "Not found" }, 404);
      const id = m[1];
      if (req.method === "GET") return await read(id, env);
      if (req.method === "PUT") return await update(id, req, env);
      if (req.method === "DELETE") return await remove(id, req, env);
      return json({ error: "Method not allowed" }, 405);
    } catch (e) {
      if (e instanceof Bad) return json({ error: e.message }, e.status);
      return json({ error: "Server error" }, 500);
    }
  },
};

class Bad extends Error { constructor(msg, status = 400) { super(msg); this.status = status; } }

function json(body, status = 200, extra = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", "Cache-Control": "no-store", ...extra },
  });
}

async function body(req) {
  const text = await req.text();
  if (text.length > 20000) throw new Bad("Too big", 413);
  try { return JSON.parse(text); } catch { throw new Bad("Not JSON"); }
}

// the same compact shape as a ModHub share code: {"n": name, "m": ["m<project id>", "r<id>", "s<id>"]}
function clean(pack) {
  if (!pack || typeof pack !== "object") throw new Bad("No pack");
  const n = String(pack.n || "Shared modpack").slice(0, MAX_NAME);
  const items = Array.isArray(pack.m) ? pack.m : [];
  if (!items.length || items.length > MAX_ITEMS) throw new Bad("A pack needs 1 to 500 items");
  const m = [];
  for (const x of items) {
    if (typeof x !== "string" || !/^[mrs][A-Za-z0-9]{2,32}$/.test(x)) throw new Bad("Bad item");
    if (!m.includes(x)) m.push(x);
  }
  return { n, m };
}

async function sha256(text) {
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, "0")).join("");
}

function randomId(len) {
  const bytes = crypto.getRandomValues(new Uint8Array(len));
  return [...bytes].map(b => ID_CHARS[b % ID_CHARS.length]).join("");
}

async function rateLimit(req) {
  // a rough per-address limit on new packs, kept in this location's cache (free, no KV writes)
  const ip = req.headers.get("CF-Connecting-IP") || "unknown";
  const hour = Math.floor(Date.now() / 3600000);
  const key = new Request(`https://ratelimit.invalid/${encodeURIComponent(ip)}/${hour}`);
  const cache = caches.default;
  const hit = await cache.match(key);
  const n = hit ? parseInt(await hit.text(), 10) || 0 : 0;
  if (n >= CREATES_PER_HOUR) throw new Bad("Too many new packs from here. Try again in an hour.", 429);
  await cache.put(key, new Response(String(n + 1), { headers: { "Cache-Control": "max-age=3600" } }));
}

async function owned(id, req, env) {
  const rec = await env.PACKS.get(id, "json");
  if (!rec) throw new Bad("That pack doesn't exist any more", 404);
  const auth = req.headers.get("Authorization") || "";
  const key = auth.startsWith("Bearer ") ? auth.slice(7) : "";
  if (!/^[0-9a-f]{64}$/.test(key) || (await sha256(key)) !== rec.k) throw new Bad("Not your pack", 403);
  return rec;
}

async function create(req, env) {
  await rateLimit(req);
  const pack = clean((await body(req)).pack);
  let id;
  for (let i = 0; i < 5; i++) {
    id = randomId(10);
    if (!(await env.PACKS.get(id))) break;
  }
  const key = [...crypto.getRandomValues(new Uint8Array(32))].map(b => b.toString(16).padStart(2, "0")).join("");
  const rec = { p: pack, r: 1, u: new Date().toISOString(), k: await sha256(key) };
  await env.PACKS.put(id, JSON.stringify(rec), { expirationTtl: KEEP_SECONDS });
  return json({ id, key, rev: 1 }, 201);
}

async function read(id, env) {
  const rec = await env.PACKS.get(id, "json");
  if (!rec) return json({ error: "That pack doesn't exist any more" }, 404, { "Access-Control-Allow-Origin": "*" });
  // readable from the ModHub website, so a pack link can show what's in it
  return json({ pack: rec.p, rev: rec.r, updated: rec.u }, 200, { "Cache-Control": "public, max-age=60", "Access-Control-Allow-Origin": "*" });
}

async function update(id, req, env) {
  const rec = await owned(id, req, env);
  const pack = clean((await body(req)).pack);
  if (JSON.stringify(pack) === JSON.stringify(rec.p)) return json({ rev: rec.r });
  const next = { ...rec, p: pack, r: rec.r + 1, u: new Date().toISOString() };
  await env.PACKS.put(id, JSON.stringify(next), { expirationTtl: KEEP_SECONDS });
  return json({ rev: next.r });
}

async function remove(id, req, env) {
  await owned(id, req, env);
  await env.PACKS.delete(id);
  return json({ deleted: true });
}
