// Browser check of the two stores of the Pyodide build (roadmap GG-9, Codex round 4): the dynasty and the life of the
// day never overwrite each other (an older page's snapshots: tests/fixtures/web_pre_r4_*.json), a detour and a host
// reload keep the day and a paused duel, the day has one player, the chapter recap and the matchmaker line reach the
// screen and stay with their player, an adopted heir is called adopted.
//   uv run python scripts/deploy_pages.py --dry-run && node scripts/web_store_check.js [build/site]
// Playwright comes from the project or NODE_PATH. Exit 1 when a check fails.
const { chromium } = require("playwright");
const { spawn } = require("child_process");
const path = require("path");
const fs = require("fs");
const fixture = name => JSON.parse(fs.readFileSync(path.join(__dirname, "..", "tests", "fixtures", `web_pre_r4_${name}.json`), "utf8")).save;

const SITE = path.resolve(process.argv[2] || path.join(__dirname, "..", "build", "site"));
const PORT = 8790 + Math.floor(Math.random() * 100);
const URL = `http://127.0.0.1:${PORT}/`;
const fails = [];
const check = (name, ok, extra = "") => { console.log(`${ok ? "ok  " : "FAIL"} ${name}${extra ? " — " + extra : ""}`); if (!ok) fails.push(name); };

async function open(browser, hot) {  // hot: what an Artifact host hands back after a reload (undefined: no host)
  const ctx = await browser.newContext({ viewport: { width: 375, height: 812 }, serviceWorkers: "block" });
  if (hot !== undefined) {
    await ctx.addInitScript(data => {
      window.claude = { hot: { data, snapshot: fn => { window.__snap = fn; } } };
    }, hot);
  }
  const page = await ctx.newPage();
  page.on("pageerror", e => console.log("pageerror:", e.message));
  await page.goto(URL);
  await ready(page);
  return { ctx, page };
}
async function ready(page) {  // Python is up; every toast is recorded in window.__toasts
  await page.waitForFunction(() => document.querySelector("#loader")?.hidden === true, null, { timeout: 120000 });
  await page.evaluate(() => { window.__toasts = []; const t0 = toast; toast = t => { if (t) window.__toasts.push(t); t0(t); }; });
}

const py = (page, code) => page.evaluate(c => py.runPythonAsync(c), code);
const state = page => page.evaluate(() => ({ daily: dailyDate, pet: S.pet && S.pet.name, players: S.players.map(x => x.owner),
                                             dayPet: !!(S.daily), as: document.querySelector("#as").disabled }));

(async () => {
  const server = spawn("python3", ["-m", "http.server", String(PORT), "--bind", "127.0.0.1", "--directory", SITE], { stdio: "ignore" });
  const browser = await chromium.launch();
  try {
    await new Promise(r => setTimeout(r, 600));
    // 1 · the host snapshot while the day is open keeps the dynasty (and the day)
    let { ctx, page } = await open(browser, {});
    await page.evaluate(async () => { await act("create", "cat"); });
    const dynName = (await state(page)).pet;
    await page.evaluate(async () => { await toggleDaily(); await act("create", "cat"); await act("hatch"); });
    const dayName = (await state(page)).pet;
    const snap = await page.evaluate(() => window.__snap());
    const dynPets = Object.values(JSON.parse(snap.save).pets);
    check("snapshot during the day holds the dynasty", dynPets.length && !dynPets.some(d => d.flags.daily));
    check("snapshot remembers the open day", !!snap.daily && snap.day === snap.daily && !!snap.daySave);
    // 6 · the day has one player
    const st = await state(page);
    check("switcher is off in the life of the day", st.as === true);
    await page.evaluate(async () => { document.querySelector("#as").value = "2"; await act("create", "cat"); });
    check("a second player gets no egg of the day", JSON.stringify((await state(page)).players) === "[1]");
    // 9 · the recap of a chapter stays over a key decision and after it
    await page.evaluate(async () => { if (!S.pet.pending) await act("adventure"); lastLived = ["«Перевірка» → 😊 +1"]; renderAdv(); });
    check("chapter recap is shown with a pending decision", await page.locator("#view details.lived").count() === 1);
    await page.evaluate(async () => { const b = document.querySelector("#view [data-ch]"); await act("choose", b.dataset.ch === "auto" ? null : +b.dataset.ch); });
    check("chapter recap stays after the decision", await page.locator("#view details.lived").count() === 1);
    // 10 · the matchmaker line is rendered
    const html = await page.evaluate(() => resultHtml({ label: "x", text: "y", ok: null, notes: [], match: "👵 Баба Галя познайомила" }));
    check("matchmaker line is in the result", html.includes("Баба Галя"));
    await ctx.close();

    // 1 · a snapshot of the day never becomes the dynasty
    const old = { save: snap.daySave };
    ({ ctx, page } = await open(browser, old));
    await page.evaluate(s => { localStorage.setItem("koshenyat-sandbox-v1", s); }, snap.save);
    await page.reload();
    await ready(page);
    const back = await state(page);
    check("boot ignores a snapshot of the day", back.pet === dynName && !back.daily, JSON.stringify(back));
    await ctx.close();
    // R4.1 · …nor an older page's snapshot of the day before its egg (no pet, no tag)
    ({ ctx, page } = await open(browser, { save: fixture("day_no_egg") }));
    await page.evaluate(s => { localStorage.setItem("koshenyat-sandbox-v1", s); }, fixture("dynasty"));
    await page.reload();
    await ready(page);
    const legacy = await state(page);
    check("R4.1 an empty old snapshot gives way to the saved dynasty", legacy.pet === "Мурчик" && !legacy.daily, JSON.stringify(legacy));
    await ctx.close();
    // …and the new snapshot reopens the day
    ({ ctx, page } = await open(browser, snap));
    const again = await state(page);
    check("reload during the day comes back into it", again.daily && again.pet === dayName, JSON.stringify(again));

    // 2 · an import during the day replaces the dynasty and the page is back in it (R4.9: another dynasty, Мурчик)
    await page.evaluate(async () => { await act("feed", L.foods[0].id); });
    const daySaved = await page.evaluate(() => localStorage.getItem("kit-daily-" + dailyDate));
    check("the day is saved under its own key", !!daySaved);
    await page.locator("#importFile").setInputFiles({ name: "save.json", mimeType: "application/json", buffer: Buffer.from(fixture("dynasty")) });
    await page.locator("#askImport button[value=yes]").click();
    await page.waitForFunction(() => document.querySelector("#toast").textContent.includes("Сейв"));
    const imp = await state(page);
    const keys = await page.evaluate(d => ({ day: localStorage.getItem("kit-daily-" + d), dyn: localStorage.getItem("koshenyat-sandbox-v1") }), again.daily);
    const savedNames = Object.values(JSON.parse(keys.dyn).pets).map(d => d.name);
    check("import goes to the dynasty", dynName !== "Мурчик" && !imp.daily && imp.pet === "Мурчик", JSON.stringify(imp));
    check("the imported dynasty is what the page saves", JSON.stringify(savedNames) === '["Мурчик"]', JSON.stringify(savedNames));
    check("import leaves the day's save alone", keys.day === daySaved);
    await ctx.close();

    // 3 · no storage: a detour keeps the day, and the player hears about it once
    ({ ctx, page } = await open(browser, {}));
    await page.evaluate(() => { Storage.prototype.setItem = () => { throw new Error("QuotaExceededError"); }; });
    await page.evaluate(async () => { await toggleDaily(); await act("create", "cat"); await act("hatch"); });
    const d1 = (await state(page)).pet;
    await page.evaluate(async () => { await toggleDaily(); await toggleDaily(); });
    check("the day survives a detour without storage", (await state(page)).pet === d1);
    await page.waitForTimeout(3500);
    const told = await page.evaluate(() => window.__toasts.filter(t => t.includes("не зберігає")).length);
    check("the player is told once that the game is not saved", told === 1, String(told));
    // R4.2 · …and a host reload after going back to the dynasty keeps it too
    await page.evaluate(async () => { await toggleDaily(); });
    const snap2 = await page.evaluate(() => window.__snap());
    check("R4.2 the snapshot keeps the closed day", snap2.daily === "" && !!snap2.day && !!snap2.daySave, JSON.stringify({ daily: snap2.daily, day: snap2.day }));
    await ctx.close();
    ({ ctx, page } = await open(browser, snap2));
    await page.evaluate(() => { Storage.prototype.setItem = () => { throw new Error("QuotaExceededError"); }; });
    const re = await state(page);
    await page.evaluate(async () => { await toggleDaily(); });
    const re2 = await state(page);
    check("R4.2 the reload stays in the dynasty and the day is still there", !re.daily && re2.daily && re2.pet === d1, JSON.stringify([re, re2]));
    await ctx.close();

    // R4.3 · a day an older page gave to player 2 is played by player 2, and the switcher shows it
    ({ ctx, page } = await open(browser, {}));
    await page.evaluate(s => { localStorage.setItem("kit-daily-" + kyivDate(), s); }, fixture("day_player2"));
    await page.evaluate(async () => { await toggleDaily(); });
    const p2 = await page.evaluate(() => ({ pet: S.pet && S.pet.name, owner: S.owner, as: document.querySelector("#as").value, off: document.querySelector("#as").disabled }));
    check("R4.3 the old day of player 2 opens with its pet", p2.pet === "Водичка" && p2.owner === 2 && p2.as === "2" && p2.off, JSON.stringify(p2));
    const played = await page.evaluate(async () => { await act("adventure"); return !!(S.pet.pending || lastResult); });
    check("R4.3 the old day can be played", played);
    await page.evaluate(async () => { await toggleDaily(); });
    check("R4.3 the dynasty gets its player back", await page.evaluate(() => document.querySelector("#as").value === "1" && !document.querySelector("#as").disabled));

    // R4.7 · the recap of a chapter stays with its player
    await page.evaluate(async () => {
      tab = "adv";
      const as = n => new Promise(ok => { document.querySelector("#as").value = String(n); document.querySelector("#as").onchange(); const w = () => S.owner === n ? ok() : setTimeout(w, 50); w(); });
      await as(2); await act("create", "cat"); await act("hatch");
      for (let i = 0; i < 6 && !S.pet.pending; i++) await act("adventure");
      await as(1); lastLived = ["«Перевірка» → 😊 +1"]; renderAdv();
      await as(2); await queue;
    });
    const leak = await page.evaluate(() => ({ pending: !!S.pet.pending, recap: document.querySelectorAll("#view details.lived").length }));
    check("R4.7 another player's decision shows no recap of the first", leak.pending && leak.recap === 0, JSON.stringify(leak));
    // R4.6 · a death at the key decision keeps the recap and the result
    await page.evaluate(() => {
      lastLived = ["«Перевірка» → 😊 +1"];
      lastResult = { label: "Стрибнути", text: "Стрибок не вдався.", ok: false, notes: [], died: true, name: S.pet.name, cause: "впав" };
      S.pet = { ...S.pet, state: "dead", pending: null }; renderAdv();
    });
    const dead = await page.evaluate(() => ({ recap: document.querySelectorAll("#view details.lived").length, result: document.querySelector("#view").textContent.includes("Стрибок не вдався") }));
    check("R4.6 a lethal decision shows the recap and its result", dead.recap === 1 && dead.result, JSON.stringify(dead));
    await ctx.close();

    // 7 · a paused duel waits through a detour
    ({ ctx, page } = await open(browser));
    await page.evaluate(async () => { await act("create", "cat"); await act("hatch"); await act("npcs", 2); });
    await py(page, `
import bridge
pets = await bridge.SB.pets(tick=False)
for p in pets:
    p.years, p.stage = 20.0, 3
await bridge.SB.save(*pets)`);
    const foe = await page.evaluate(async () => { await refresh(); return S.players.find(x => x.npc).owner; });
    await page.evaluate(async f => { tab = "arena"; await act("spar", null, { with: f }); }, foe);
    const fight = await page.evaluate(() => battle && battle.fight);
    await page.evaluate(async () => { await toggleDaily(); await toggleDaily(); });
    const after = await page.evaluate(() => ({ fight: battle && battle.fight, tab }));
    check("the paused duel is back after the day", !!fight && after.fight === fight && after.tab === "arena", JSON.stringify(after));
    const move = await page.evaluate(async () => {
      const b = (await api("/api/do", { action: "spar_move", x: battle.moves[0].key, fight: battle.fight })).battle;
      return b.error || "";
    });
    check("the duel takes a move", move === "", move);
    // R4.10 · …and the restored duel plays through the page to a winner, who is in the record
    const end = await page.evaluate(async () => {
      for (let i = 0; i < 80 && !(battle && battle.winner); i++) {
        if (battle) battle.skip = true;
        const b = document.querySelector("#bAsk .moves button:not([disabled])");
        if (b) b.click();
        await new Promise(r => setTimeout(r, 120));
      }
      return { winner: battle && battle.winner, rec: battle && battle.rec, end: (document.querySelector("#bEnd") || {}).textContent || "" };
    });
    const wl = JSON.parse(await py(page, `
import bridge, json
p = await bridge.SB.pet(1, tick=False)
json.dumps([int(p.flags.get("wins", 0)), int(p.flags.get("losses", 0))])`));
    check("R4.10 the duel can be finished", !!end.winner && end.end.includes("🏆") && wl[0] + wl[1] === 1 && (end.winner === 1) === (wl[0] === 1),
          JSON.stringify({ winner: end.winner, wl }));
    // 12 · an adopted heir is called adopted
    await py(page, `
import bridge, random
p = await bridge.SB.pet(1, tick=False)
p.years, p.stage = 30.0, 3
p.adopt("fox", random.Random(1))
p.state, p.cause = "dead", "x"
await bridge.SB.save(p)`);
    await page.evaluate(async () => { await refresh(); });
    const heir = await page.locator("#heir").textContent();
    check("adopted heir button", heir.includes("прийомний") && !heir.includes("від пари"), heir);
    await ctx.close();
  } finally {
    await browser.close();
    server.kill();
  }
  console.log(fails.length ? `${fails.length} FAILED` : "WEB STORES OK");
  process.exit(fails.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
