// ModHub's optional Claude server (Cloudflare Worker).
// Lets people port mods without their own Claude API key, using yours. Your key stays here as a secret,
// never in the app. Only requests shaped like ModHub ports are passed on, each install gets a daily limit,
// and everything stops at a daily budget.
//
// Setup (see server/README-claude.md):
//   secret ANTHROPIC_API_KEY   your key from platform.claude.com/settings/keys
//   KV binding  USAGE           for counting
//   vars DAILY_BUDGET_USD (default 5), DEVICE_DAILY_REQUESTS (default 250)

const MODELS = { "claude-sonnet-5-5": [2, 10, 0.1, 2.5] };  // $ per million: input, output, cache read, cache write
const TOOLS = ["list_files", "read_file", "search", "write_file", "edit_file", "run_build", "use_java", "fetch_url",
               "list_branches", "use_branch", "finish", "give_up"];

const json = (status, error) => new Response(JSON.stringify({ type: "error", error: { message: error } }),
  { status, headers: { "content-type": "application/json" } });

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (req.method !== "POST" || url.pathname !== "/v1/messages") return json(404, "Not found.");
    const device = req.headers.get("x-modhub-device") || "";
    if (!/^[a-f0-9]{24}$/.test(device)) return json(403, "Not a ModHub request.");
    let body;
    try { body = await req.json(); } catch { return json(400, "Bad request."); }
    // only ModHub ports: the right model, ModHub's tools and its instructions
    const names = (body.tools || []).map(t => t.name);
    const sys = (body.system || []).map(b => b.text || "").join("");
    if (!MODELS[body.model]) body.model = "claude-sonnet-5-5";
    if (names.length !== TOOLS.length || !TOOLS.every(n => names.includes(n)) || !sys.includes("You're running inside ModHub"))
      return json(403, "This server only helps ModHub port mods.");
    body.max_tokens = Math.min(body.max_tokens || 8000, 8000);
    for (const k of Object.keys(body)) if (!["model", "max_tokens", "system", "tools", "messages"].includes(k)) delete body[k];

    const day = new Date().toISOString().slice(0, 10);
    const budget = parseFloat(env.DAILY_BUDGET_USD || "5"), perDevice = parseInt(env.DEVICE_DAILY_REQUESTS || "250", 10);
    const spent = parseFloat((await env.USAGE.get(`spend:${day}`)) || "0");
    if (spent >= budget) return json(429, "ModHub's free Claude allowance for today is used up. Try again tomorrow, or add your own key in Settings.");
    const used = parseInt((await env.USAGE.get(`dev:${day}:${device}`)) || "0", 10);
    if (used >= perDevice) return json(429, "You've used today's free porting allowance. Try again tomorrow, or add your own key in Settings.");
    await env.USAGE.put(`dev:${day}:${device}`, String(used + 1), { expirationTtl: 172800 });

    const r = await fetch("https://api.anthropic.com/v1/messages", {
      method: "POST",
      headers: { "x-api-key": env.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01", "content-type": "application/json" },
      body: JSON.stringify(body),
    });
    const text = await r.text();
    if (r.ok) {
      try {
        const u = JSON.parse(text).usage || {}, [i, o, cr, cw] = MODELS[body.model];
        const cost = ((u.input_tokens || 0) * i + (u.output_tokens || 0) * o + (u.cache_read_input_tokens || 0) * cr
                      + (u.cache_creation_input_tokens || 0) * cw) / 1e6;
        await env.USAGE.put(`spend:${day}`, String(spent + cost), { expirationTtl: 172800 });
      } catch {}
    }
    return new Response(text, { status: r.status, headers: { "content-type": "application/json" } });
  },
};
