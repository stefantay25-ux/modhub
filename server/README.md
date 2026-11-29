# Live packs server

Live packs let someone share a modpack that their friends follow: when the owner adds or removes mods,
everyone following gets an "Update pack" prompt in ModHub. The packs are kept by a tiny Cloudflare Worker,
which runs on Cloudflare's free plan.

What it stores: a pack's name and its list of Modrinth project IDs. Nothing else: no accounts, no names,
no IP addresses. Only the copy of ModHub that made a pack can change or delete it. Packs nobody changes
for a year are deleted automatically.

## Setting it up (about 5 minutes, all in the browser)

1. Make a free account at https://dash.cloudflare.com/sign-up and verify your email.
2. **Make the storage.** In the left menu open **Storage & databases → KV** (it may be under
   **Workers & Pages → KV**). Click **Create**, name it `modhub-packs`, and create it.
3. **Make the Worker.** Open **Workers & Pages → Create → Create Worker** (choose "Start with Hello World").
   Name it `modhub-packs` and click **Deploy**.
4. **Paste the code.** Click **Edit code**, delete everything in `worker.js`, paste in the whole of
   `server/live-packs-worker.js` from this repo, then click **Deploy**.
5. **Connect the storage.** Go back to the Worker, open **Settings → Bindings → Add → KV namespace**.
   Variable name: `PACKS` (capitals). KV namespace: `modhub-packs`. Save. It redeploys by itself.
6. **Check it works.** Open the Worker's address, something like
   `https://modhub-packs.YOUR-NAME.workers.dev`. You should see `{"ok":true,"service":"modhub-live-packs"}`.

## Switching it on in ModHub

Every copy of ModHub reads `endpoints.json` from the main branch of this repo every 30 minutes.
Create that file with the Worker's address:

```json
{"packs": "https://modhub-packs.YOUR-NAME.workers.dev"}
```

Within half an hour, the **Make it live** option appears in everyone's Share window and the
**Live packs** card appears on Home. To switch live packs off again, delete `endpoints.json`.

## Limits

The free plan allows 100,000 reads and 1,000 writes a day. Each follower checks their packs every
30 minutes (48 reads a day), and each change to a pack is one write, so this covers about 2,000 people
following packs. Each address can make 20 new packs an hour.
