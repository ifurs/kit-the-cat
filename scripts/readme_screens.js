// Screenshots for README.md: plays a short life on a local sandbox and saves phone-sized frames to docs/screens/.
//   uv run kit-the-cat --port 8779 --save build/demo-play.json --seed 7      (a fresh save)
//   NODE_PATH=<dir with playwright>/node_modules node scripts/readme_screens.js [http://127.0.0.1:8779]
const { chromium } = require("playwright");
const URL = process.argv[2] || "http://127.0.0.1:8779";
const OUT = "docs/screens";

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, locale: "uk-UA",
                                         colorScheme: "dark" });
  await ctx.addInitScript(() => { try { localStorage.setItem("ks-intro", "1"); } catch {} });
  const page = await ctx.newPage();
  const api = (body) => page.evaluate(async (b) => (await fetch("/api/do", { method: "POST", body: JSON.stringify(b) })).json(), body);
  const state = () => page.evaluate(async () => (await fetch("/api/state")).json());
  const shot = async (name, tab, toTabs) => {
    await page.evaluate((t) => { if (t) localStorage.setItem("ks-tab", t); }, tab);
    await page.reload(); await page.waitForTimeout(4500);          // toasts fade
    if (toTabs) await page.evaluate(() => document.querySelector("#tabs").scrollIntoView({ block: "start" }));
    await page.waitForTimeout(300);
    await page.screenshot({ path: `${OUT}/${name}.png` });
    console.log("saved", name);
  };
  await page.goto(URL);
  let s = await state();
  if (!s.pet) await api({ action: "create", x: "cat", gender: "f" });
  await api({ action: "hatch" });
  await api({ action: "npcs", x: 4 });
  const live = async (n) => {
    for (let i = 0; i < n; i++) {
      s = await state();
      if (!s.pet || s.pet.state === "dead") return;
      if (!s.pet.pending) await api({ action: "adventure", kind: "" });
      await api({ action: "choose", x: null });
      if (i % 6 === 5) await api({ action: "advance", x: 12, auto: true, care: true });
    }
  };
  s = await state();
  const grown = s.pet && s.pet.years > 25;            // a save that has already lived: only take the pictures
  if (!grown) await live(34);                       // childhood and youth
  s = await state();
  if (s.pet && !s.pet.job) for (const j of ["cook", "atb", "taxi"]) { const r = await api({ action: "job", x: j }); if (!/не|Не/.test(r.message || "")) break; }
  if (!grown) await live(22);
  for (let i = 0; i < 8 && !(s = await state()).pet.pending; i++) await api({ action: "adventure", kind: "" });
  await shot("adventure", "adv", true);                  // a pending adventure with its choices
  await api({ action: "choose", x: null });
  await api({ action: "adventure", kind: "social" });
  await shot("neighbours", "nb", true);
  await shot("journal", "log", true);
  const card = await page.evaluate(async () => { const r = await fetch("/img/card/1.png"); return r.ok ? Array.from(new Uint8Array(await r.arrayBuffer())) : null; });
  if (card) { require("fs").writeFileSync(`${OUT}/life-card.png`, Buffer.from(card)); console.log("saved life-card"); }
  s = await state();
  console.log(JSON.stringify({ name: s.pet.name, years: s.pet.years, job: s.pet.job, stage: s.pet.stage }));
  await browser.close();
})();
