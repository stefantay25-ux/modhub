/* ---------- 5.0: give feedback ---------- */
$("#fbBtn").onclick = () => window.open(S && S.feedback || "https://forms.gle/4iDueBZcvVvPXwWz5", "_blank", "noopener");

/* ---------- 5.0: language and accessibility ---------- */
const LANG_NAMES = [["", "English"], ["es", "Español"], ["de", "Deutsch"], ["fr", "Français"], ["pt", "Português"], ["zh", "中文"], ["ms", "Bahasa Melayu"]];
$("#langSel").innerHTML = LANG_NAMES.map(([k, n]) => `<option value="${k}">${n}</option>`).join("");
$("#langSel").onchange = async e => {
  try { await api("/api/language", {language: e.target.value}); location.reload(); } catch (err) { toast(err.message); }
};
function renderA11y() {
  const t = S.theme || {};
  $("#langSel").value = S.language === "en" ? "" : S.language || "";
  $("#langNote").classList.toggle("hidden", !$("#langSel").value);
  $("#a11yContrast").checked = t.contrast === "high";
  $("#a11yVision").checked = t.vision === "safe";
  $("#a11yMotion").checked = t.motion === "less" || t.motion === "off";
  $("#a11ySound").checked = +$("#sfxVol").value <= 25;
}
$("#a11yContrast").onchange = e => setTheme({contrast: e.target.checked ? "high" : "normal"});
$("#a11yVision").onchange = e => setTheme({vision: e.target.checked ? "safe" : "normal"});
$("#a11yMotion").onchange = e => setTheme({motion: e.target.checked ? "less" : "fluid"});
$("#a11ySound").onchange = e => { const v = $("#sfxVol"); v.value = e.target.checked ? 25 : 70; ["input", "change"].forEach(n => v.dispatchEvent(new Event(n, {bubbles: true}))); };

/* ---------- 5.0: what's new this week ---------- */
let weekData = null, weekFor = "";
async function renderHomeWeek() {
  const box = $("#homeWeek"); if (!box) return;
  const v = (S.last || {}).version || ((S.versions || []).find(x => x.type === "release") || {}).v || "", ld = (S.last || {}).loader || S.loader || "fabric";
  const head = `<div class="hc-h"><div class="grow"><h3>New and updated mods</h3><small>${v ? `For Minecraft ${esc(v)} with ${LOADER_NAMES[ld] || esc(ld)}` : ""}</small></div><button class="btn quiet sm" data-go="discover">Find more mods</button></div>`;
  const key = v + "|" + ld;
  const paint = () => {
    const col = (t, l, k) => l.length ? `<div><h4>${t}</h4><div class="hpicks">${l.slice(0, 4).map((m, i) => `<button class="hpick" data-wk="${k}${i}">${ico(m)}<div class="body"><div class="t">${esc(m.name)}</div><div class="s" data-no-tr>${isFav(m) ? "Yours. " : ""}${k === "n" ? `${fmt(m.downloads)} downloads` : `Updated ${esc(timeAgo(m.date_modified))}`}</div></div></button>`).join("")}</div></div>` : "";
    const h = col("New this month", weekData.new, "n") + col("Just updated", weekData.updated, "u");
    box.innerHTML = head + (h ? `<div class="week-cols">${h}</div>` : `<p class="h-empty">It's been a quiet week for this version. Check back soon.</p>`);
    $$("#homeWeek [data-wk]").forEach(b => b.onclick = () => openModPage((b.dataset.wk[0] === "n" ? weekData.new : weekData.updated)[+b.dataset.wk.slice(1)]));
  };
  if (weekData && weekFor === key) return paint();
  box.innerHTML = head + `<div class="hpicks">${Array.from({length: 4}, () => `<div class="dskel" style="height:60px"></div>`).join("")}</div>`;
  try { weekData = await api("/api/week", {version: v, loader: ld}); weekFor = key; weekData.updated = (weekData.updated || []).filter(m => !(weekData.new || []).slice(0, 4).some(x => x.id === m.id)); paint(); }
  catch (e) { weekData = null; box.innerHTML = head + `<p class="h-empty">Couldn't reach Modrinth. This fills in when you're back online.</p>`; }
}

/* ---------- 5.0: a modpack you imported has a new version ---------- */
const packWaits = r => (r.waiting || []).length ? `${r.loadout} has the new mods. ${r.waiting[0].why}` : "";
function packCards() {
  const names = l => l.slice(0, 3).map(x => esc(x.name)).join(", ") + (l.length > 3 ? ` and ${l.length - 3} more` : "");
  return (S.packs || []).filter(p => p.update && !(packCards.later || {})[p.loadout + p.update.version]).map(p => {
    const u = p.update, bits = [u.added.length && `Adds ${names(u.added)}.`, u.removed.length && `Removes ${names(u.removed)}.`, u.yours.length && `Keeps the ${plural(u.yours.length, "mod", "mods")} you added.`].filter(Boolean);
    return `<div class="catch rise" data-pk="${esc(p.loadout)}"><div class="ico">&#8593;</div><div class="grow"><b data-no-tr>${esc(p.name)} ${esc(u.number)} is out</b><p>${bits.join(" ") || "The same mods, with small changes."}</p></div>
      <button class="btn go sm" data-pkgo>Update pack</button><button class="btn quiet sm" data-pklater>Not now</button></div>`;
  }).join("");
}
function wirePackCards() {
  $$("[data-pk]").forEach(c => {
    const p = (S.packs || []).find(x => x.loadout === c.dataset.pk);
    c.querySelector("[data-pklater]").onclick = () => { (packCards.later = packCards.later || {})[p.loadout + p.update.version] = 1; c.remove(); };
    const b = c.querySelector("[data-pkgo]");
    b.onclick = async () => {
      b.disabled = true; b.innerHTML = `<span class="spin"></span> Updating`;
      try {
        const r = await follow((await api("/api/packs/apply", {loadout: p.loadout})).job);
        S = await api("/api/state"); renderAll(); toast(packWaits(r) || `${r.loadout} is up to date` + (r.instances.length ? `, and so ${r.instances.length === 1 ? "is" : "are"} ${r.instances.join(", ")}` : ""));
      } catch (e) { toast(e.message); b.disabled = false; b.textContent = "Try again"; }
    };
  });
}

/* ---------- 5.0: what's missing, before anything is installed ---------- */
const canPort = i => !(["forge", "neoforge"].includes(loader) && parseInt(getVersion()) < 26) && i.kind === "mod" && i.source === "modrinth" && feat("modport");
function askMissing(items, gv) {
  return new Promise(done => {
    const miss = items.filter(i => i.status === "not_ready" || i.status === "needs_file"), ready = items.filter(i => i.status === "ready").length;
    if (!miss.length) return done({skip: []});
    const skip = new Set(), alts = {};
    let result = null;
    const box = $("#availBody");
    const row = i => {
      const k = esc(i.key), dep = i.dep_of.length ? `Needed by ${i.dep_of.map(esc).join(", ")}` : i.follows ? `Not out for ${esc(gv)} on GitHub yet. ModHub tells you when it is` : i.status === "needs_file" ? `Needs a file for ${esc(gv)}` : `Not updated to ${esc(gv)} yet`;
      return `<div class="av" data-av="${k}"><div class="av-h">${ico(i)}<div class="body"><div class="t">${esc(i.name)}</div><div class="s">${dep}</div></div>${skip.has(i.key) ? `<span class="state skip">Skipped</span>` : ""}</div>
        <div class="av-act">${i.status === "needs_file" ? `<button class="btn sm" data-a="file">Add file</button>` : ""}
          ${i.favorite && i.source === "modrinth" ? `<div class="seg" role="radiogroup" aria-label="${esc(i.name)}"><button role="radio" class="${skip.has(i.key) ? "" : "on"}" aria-checked="${!skip.has(i.key)}" data-a="wait" title="Install without it, and tell me when it comes out">Wait for it</button><button role="radio" class="${skip.has(i.key) ? "on" : ""}" aria-checked="${skip.has(i.key)}" data-a="skip" title="Install without it, and don't watch for it">Skip it</button></div>` : ""}
          ${i.kind === "mod" && i.source === "modrinth" && i.favorite ? `<button class="btn sm quiet" data-a="alt">Find something similar</button>` : ""}
          ${canPort(i) && i.status === "not_ready" ? `<button class="btn sm quiet" data-a="port">Port it</button>` : ""}</div>
        ${alts[i.key] === "wait" ? `<p class="help"><span class="spin"></span> Looking on Modrinth...</p>` : alts[i.key] ? `<div class="av-alts">${alts[i.key].length ? alts[i.key].map((m, n) => `<div class="av-alt">${ico(m)}<div class="body"><div class="t pick-name">${link(m, esc(m.name))}</div><div class="s">${esc(m.desc || "")}</div></div><button class="btn sm" data-a="use" data-n="${n}">Use this instead</button></div>`).join("") : `<p class="help" style="margin:0">Nothing similar is out for ${esc(gv)} yet.</p>`}</div>` : ""}</div>`;
    };
    const paint = () => {
      $("#availTitle").textContent = `${ready} of ${items.length} mods ready`;
      $("#availFill").style.width = ready / items.length * 100 + "%";
      box.innerHTML = miss.map(row).join("");
      const go = $("#availGo"); go.disabled = !ready; go.textContent = ready ? `Install the ${ready} that are ready` : "Nothing is ready yet";
    };
    const end = r => { result = r; $("#availModal").classList.add("hidden"); watch.disconnect(); done(r); };
    box.onclick = async e => {
      const b = e.target.closest("[data-a]"); if (!b) return;
      const i = miss.find(x => x.key === b.closest("[data-av]").dataset.av), a = b.dataset.a;
      if (a === "wait") { skip.delete(i.key); paint(); }
      if (a === "skip") { skip.add(i.key); paint(); }
      if (a === "file") { end(null); openFiles({id: i.id, name: i.name, url: i.url, version: gv}); }
      if (a === "port") { end(null); openPort(i, gv, loader); }
      if (a === "alt") {
        alts[i.key] = "wait"; paint();
        try { alts[i.key] = (await api("/api/alternatives", {id: i.id, version: gv, loader})).mods; } catch (err) { delete alts[i.key]; toast(err.message); }
        if (!result) paint();
      }
      if (a === "use") {
        const m = alts[i.key][+b.dataset.n]; b.disabled = true;
        try {
          await api("/api/favorites/add", {mod: m}); S.favorites = (await api("/api/favorites/remove", {source: i.source, id: i.id})).favorites;
          renderInventory(); toast(`Added ${m.name} instead of ${i.name}`); end("again");
        } catch (err) { b.disabled = false; toast(err.message); }
      }
    };
    $("#availGo").onclick = () => end({skip: [...skip]});
    paint(); openModal("#availModal");
    // closed any other way (Escape, a click outside): nothing is installed
    const watch = new MutationObserver(() => { if (!result && $("#availModal").classList.contains("hidden")) end(null); });
    watch.observe($("#availModal"), {attributes: true, attributeFilter: ["class"]});
  });
}
async function checkFirst(gv, body) {
  for (;;) {
    liveReset(`Checking Minecraft ${gv}`);
    const res = await follow((await api("/api/check", {version: gv, loader: body.loader})).job, v => { $("#barFill").style.width = v.progress * 100 + "%"; liveProgress(v.progress); if (v.lines.length) $("#now").textContent = v.lines[v.lines.length - 1].trim(); });
    const r = await askMissing(res.items, gv);
    if (r !== "again") return r;
  }
}

/* ---------- 5.0: mod settings with switches and sliders ---------- */
const CFGS = {files: null, open: null, q: "", running: false};
async function loadCfg() {
  toolsLoading("Looking for settings..."); CFGS.open = null; CFGS.q = "";
  try { const r = await api("/api/config/files", {id: TOOLS.id}); CFGS.files = r.files; CFGS.running = r.running; drawCfg(); } catch (e) { toolsErr(e); }
}
function drawCfg() {
  const note = CFGS.running ? `<div class="tools-note warn">Minecraft is open. Close it before changing settings.</div>` : "";
  $("#toolsFoot").textContent = CFGS.open ? "Changes save right away. Reset brings back how it was before ModHub." : "";
  if (!CFGS.open) {
    $("#toolsBody").innerHTML = note + (CFGS.files.length ? `<div class="cfg-list">${CFGS.files.map((f, i) => `<button class="cfg-file" data-cf="${i}"><span class="grow"><b class="nm">${esc(f.mod)}</b><small data-no-tr>${esc(f.file)}</small></span>${f.changed ? `<span class="tag lib">Changed</span>` : ""}<span class="help">${plural(f.count, "setting", "settings")}</span></button>`).join("")}</div>`
      : `<div class="tools-empty"><b>No settings here yet</b><p>Mods save their settings the first time you play. Start this installed pack once, then come back.</p></div>`);
    $$("[data-cf]").forEach(b => b.onclick = () => openCfg(CFGS.files[+b.dataset.cf]));
    return;
  }
  const f = CFGS.open, q = CFGS.q.toLowerCase(), list = f.settings.map((s, i) => ({...s, i})).filter(s => !q || (s.name + " " + s.group + " " + s.help).toLowerCase().includes(q));
  let h = "", g = null;
  for (const s of list.slice(0, 400)) {
    if (s.group !== g) { g = s.group; if (g) h += `<div class="cfg-g">${esc(g)}</div>`; }
    const id = "cfg" + s.i, v = esc(s.value);
    const span = s.min != null ? s.max - s.min : 0, stepBy = s.type === "number" ? 1 : span <= 2 ? .01 : .1;
    const ctl = s.type === "switch" ? `<input type="checkbox" class="sw-t" role="switch" id="${id}" data-ci="${s.i}" ${s.value ? "checked" : ""}>`
      : s.type === "choice" ? `<select id="${id}" data-ci="${s.i}">${s.choices.map(c => `<option ${c === s.value ? "selected" : ""}>${esc(c)}</option>`).join("")}</select>`
      : s.type === "text" ? `<input type="text" id="${id}" data-ci="${s.i}" value="${v}" spellcheck="false">`
      : (s.min != null && span <= 100000 ? `<input type="range" min="${s.min}" max="${s.max}" step="${stepBy}" value="${v}" data-cr="${s.i}" aria-hidden="true" tabindex="-1">` : "") + `<input type="number" id="${id}" data-ci="${s.i}" value="${v}" step="${s.type === "number" ? 1 : "any"}" ${s.min != null ? `min="${s.min}" max="${s.max}"` : ""}>`;
    h += `<div class="cfg-row"><label for="${id}"><b data-no-tr>${esc(s.name)}</b>${s.help ? `<p class="help" data-no-tr>${esc(s.help)}</p>` : ""}</label><div class="cfg-ctl">${ctl}</div></div>`;
  }
  $("#toolsBody").innerHTML = note + `<div class="cfg-head"><button class="btn sm quiet" id="cfgBack">Back</button><b class="nm">${esc(f.mod)}</b><input id="cfgQ" placeholder="Search ${f.settings.length} settings" value="${esc(CFGS.q)}" aria-label="Search settings">${f.changed ? `<button class="btn sm" id="cfgReset">Reset</button>` : ""}</div>` + (h || `<p class="help">Nothing matches.</p>`) + (list.length > 400 ? `<p class="help">Showing the first 400. Search to find the rest.</p>` : "");
  $("#cfgBack").onclick = loadCfg;
  const qi = $("#cfgQ"); qi.oninput = () => { CFGS.q = qi.value; const p = qi.selectionStart; drawCfg(); const x = $("#cfgQ"); x.focus(); x.setSelectionRange(p, p); };
  const rb = $("#cfgReset"); if (rb) rb.onclick = async () => { if (!confirmInline(rb, "Sure? Click again")) return; try { Object.assign(f, await api("/api/config/reset", {id: TOOLS.id, file: f.file})); drawCfg(); toast("Back to how it was"); } catch (e) { toast(e.message); } };
  $$("[data-cr]").forEach(r => { const n = $("#cfg" + r.dataset.cr); r.oninput = () => { n.value = r.value; }; r.onchange = () => saveCfg(+r.dataset.cr, +r.value, n); n.addEventListener("input", () => { r.value = n.value; }); });
  $$("[data-ci]").forEach(c => c.onchange = () => saveCfg(+c.dataset.ci, c.type === "checkbox" ? c.checked : c.type === "number" ? (c.value === "" ? null : +c.value) : c.value, c));
}
async function openCfg(f) {
  toolsLoading("Opening its settings...");
  try { CFGS.open = {...f, ...(await api("/api/config/open", {id: TOOLS.id, file: f.file}))}; drawCfg(); } catch (e) { toast(e.message); CFGS.open = null; drawCfg(); }
}
async function saveCfg(i, value, el) {
  const f = CFGS.open, s = f.settings[i];
  try {
    const was = f.changed; Object.assign(f, await api("/api/config/set", {id: TOOLS.id, file: f.file, path: s.path, value}));
    if (!was) drawCfg();
    toast(`Saved ${s.name}`);
  } catch (e) { toast(e.message); if (el.type === "checkbox") el.checked = s.value; else { el.value = s.value; const r = $(`[data-cr="${i}"]`); if (r) r.value = s.value; } }
}

/* ---------- 5.0: settings in quick search ---------- */
function palSettings(add) {
  const to = (sel, open) => () => { go("settings"); after(() => { if (open) { const d = $(open); if (d) d.open = true; } const e = $(sel); if (e) { e.scrollIntoView({block: "center"}); const f = e.matches("input,select,button") ? e : e.querySelector("input,select,button"); if (f) f.focus(); } }); };
  [["Language", "#langSel"], ["Text size", "#a11yCard [data-opt=size]"], ["High contrast", "#a11yContrast"], ["Colour-blind friendly", "#a11yVision"], ["Less motion", "#a11yMotion"], ["Quieter sounds", "#a11ySound"],
   ["Sound effects volume", "#sfxVol"], ["Themes", "#themeGrid"], ["Corners", "[data-opt=radius]", "#apMore"], ["Background", "[data-opt=bg]", "#apMore"], ["Animations", "[data-opt=motion]", "#apMore"], ["Storage", "#storageCard"], ["Launcher folders", "details.adv", "details.adv"], ["Remove ModHub", "#uninstCard"]]
    .forEach(([n, sel, open]) => add("Settings", n, to(sel, open), {ico: navIcon("settings"), s: "Setting"}));
  (S.installs || []).filter(r => !r.export).forEach(r => add("Installed", `Mod settings in ${r.name}`, () => { go("installed packs"); after(() => openTools(r.id, "cfg")); }, {ico: navIcon("settings"), s: `Minecraft ${r.version}`}));
  add("Actions", "Give feedback", () => $("#fbBtn").click(), {ico: ICON.file});
}

/* ---------- 5.0: an install that was cut off, or a damaged library ---------- */
function careCards(X) {
  const cut = (S.unfinished || []).map(u => {
    const busy = u.working || !u.error;
    return `<div class="catch rise" data-uf="${esc(u.id)}"><div class="ico">${busy ? `<span class="spin"></span>` : "!"}</div>
      <div class="grow"><b>${busy ? "Finishing" : "Couldn't finish"} ${esc(u.name)}</b><p>${busy ? "ModHub was closed partway through, so it's putting the rest in place. Close Minecraft if it's open." : esc(u.error)}</p></div>
      ${busy ? "" : `<button class="btn go sm" data-ufgo>Try again</button><button class="x" data-ufx title="Dismiss" aria-label="Dismiss">${X}</button>`}</div>`;
  }).join("");
  const n = S.library_note;
  return cut + (n ? `<div class="catch rise" data-ln><div class="ico">!</div><div class="grow"><b>${n.found ? "ModHub got your modpacks back" : "Your saved modpacks couldn't be read"}</b>
    <p>${n.found ? `The file they're saved in was damaged, so ModHub went back to the copy from ${esc(n.from.replace(/-(\d\d)$/, ":$1"))}. Check that nothing's missing.` : "The file was damaged. ModHub kept it, and what you've installed still works. If you have a backup, restore it in Settings."}</p></div>
    <button class="x" data-lnx title="Dismiss" aria-label="Dismiss">${X}</button></div>` : "");
}
let ufTimer = null;
function wireCareCards() {
  const again = async f => { try { await f(); } catch (e) { toast(e.message); } S = await api("/api/state"); renderCatchUp(); renderHome(); };
  $$("[data-uf]").forEach(c => {
    const go = c.querySelector("[data-ufgo]"), x = c.querySelector("[data-ufx]"), id = c.dataset.uf;
    if (go) go.onclick = () => { go.disabled = true; go.innerHTML = `<span class="spin"></span>`; again(async () => follow((await api("/api/unfinished/finish", {id})).job)); };
    if (x) x.onclick = () => again(() => api("/api/unfinished/dismiss", {id}));
  });
  const ln = $("[data-lnx]"); if (ln) ln.onclick = () => again(() => api("/api/library_note/dismiss"));
  clearTimeout(ufTimer);
  if ((S.unfinished || []).some(u => u.working || !u.error)) ufTimer = setTimeout(() => again(async () => {}), 2000);
}
