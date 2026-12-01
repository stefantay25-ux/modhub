# ModHub's optional Claude server

Only needed if you want people to port mods **without their own Claude API key**, on your account.
People who add their own key in ModHub's Settings never use this.

You pay for every port that goes through it. The worker limits each install to `DEVICE_DAILY_REQUESTS` Claude
requests a day (a port takes roughly 20 to 100) and stops everyone once `DAILY_BUDGET_USD` is spent that day.
Set a monthly spend limit in the Claude Console as well.

## Set it up (free Cloudflare account)
1. Make a key at https://platform.claude.com/settings/keys (name it "ModHub server").
2. In Cloudflare, go to Workers & Pages, create a Worker, and paste in `claude-proxy-worker.js`.
3. Storage & Databases, KV: create a namespace called `modhub-usage`. In the worker's Settings, Bindings,
   add a KV binding named `USAGE` pointing to it.
4. In the worker's Settings, Variables and Secrets: add a **secret** `ANTHROPIC_API_KEY` with your key, and
   optionally `DAILY_BUDGET_USD` and `DEVICE_DAILY_REQUESTS`.
5. Deploy, copy the worker's URL, and add it to `endpoints.json` in the main branch: `{"claude": "https://..."}`.
   ModHub picks it up within a few minutes. Remove it to switch the server off.
