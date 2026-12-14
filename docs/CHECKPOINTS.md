# Checkpoints

Newest first. Each entry: date · title · roadmap rows ([ROADMAP.md](ROADMAP.md)); what changed, numbers, what is open,
the check result.

## 2026-12-14 · Codex review fixes · GG-9

- 12 findings checked in the code; all real, all fixed with a regression test that failed first
  (`tests/test_codex_review.py`; browser: `scripts/web_store_check.js` on the Pyodide build, 17/17 ok, fails on the old build).
- Engine: `Pet.stake` level 3 from every outcome + the natural-1 hit (`CRIT_FAIL_HEALTH`), `credit=` counts as money
  (level-3 choices 41 → 56, level 2 96 → 86); a scar is a `scar` journal kind (importance 2, goes into the story);
  `flags["heir_adopted"]` + `engine.heir_label` («прийомний» heir). New public names: `CRIT_FAIL_HEALTH`, `heir_label`.
- Sandbox: `_save_state` keeps the metrics `metric()` wrote; the day refuses a second player's egg; the matchmaker
  line goes into the chapter recap; `use_clock()`; the view sends `heir_from`.
- Web: `bridge` keeps `DYN` and the day (`DAYS`) for the visit, `dump_dynasty`, `boot(saved, fallback)` skips a save
  of the day, `restore` refuses one and returns to the dynasty; the page snapshots both, restores a paused duel after
  the day, disables the switcher in the day, warns once when the browser cannot save. Both front-ends: the recap stays
  over a key decision, the match line is shown, the adopted heir label.
- Existing pets: survive every change (flags only; old heirs read as from a couple; stake is computed, not stored).
  Bot behaviour change: autopilot now skips 15 more lethal choices.
- Playtest: 100 lives, 12 487 decisions, `--strict` exit 0; leads as before (booze<18 5: train samohon / vape offer).
- Content review: two toasts reworded (agent's fix + nit), the rest ok.

## 2026-12-14 · Two follow-up fixes after the verification · GG-5 GG-7

- «⏩ Прожити розділ» sat in the same row as «▶ Нова пригода», so the phone rule that hides that duplicate of the
  dock button (`.empty:has(> #go:only-child)`) stopped working; the chapter button has its own row (both HTML files).
- `test_dead_pet_has_life_summary` assumed the pig stays a pig; a twist may change the species, so it checks the
  species the life ended in (it failed once on the real-time clock of the local server).
- Re-run: phone audit 375×812 / 320 px (0 overflow, 0 off screen, 0 small targets; overlaps only under the fixed
  dock), 48 lives by strategy (dream auto 50 % / smart 44 % / random 31 %; children per life auto 0.62, 0.31 of them
  adopted, was 0.12; 4 chapter cards per life), the full gate.

## 2026-12-14 · Playtests and phone check · GG-7 GG-8 (v1.0 verification)

- `playtest_lives.py` 100 lives (12 717 decisions, all ended in a natural death 75–97 y.) + `playtest_checks.py
  --strict` → exit 0; leads read by hand (ROADMAP § Verification), `meet-again` parked in Later.
- Phone pass, headless Chromium with touch at 375×812 and 320×640, on the sandbox server and the Pyodide build:
  0 console errors, no overflow, persistence on reload; neighbour rows made finger-sized (both HTML files).
- Gate: the full CLAUDE.md check → `GATE OK` (772 passed).
- Open: a real phone; the bot side of GG-8. Release held for the owner.

## 2026-12-14 · The good game, v1.0 rows · GG-1…GG-8

**What changed**
- GG-1: `Pet.stake(c)` + «на кону» under the button; six scars (`scar=`, `content/scars.py`) with «Пам'ятаєш, як…»
  follow-ups that can heal them; `auto_choice` never takes a level-3 choice when another is open; 8 risky events.
- GG-6: `Result.key` — the 2–3 biggest changes named, above the compact notes.
- GG-5: chapter cards at the end of each phase, «⏩ Прожити розділ», key decisions without the auto button.
- GG-4: `adopt=` and three adoption events; баба Галя the matchmaker in the sandbox.
- GG-2: «🌅 Життя дня» in the browser game (own save, same egg and dice for everybody, five stars, share text).
- GG-3: species locked behind fulfilled dreams in the browser game, a relic per dream, endings / deaths / scars in
  the album with hints, «Чого ще не бачив рід».
- GG-8: `engine.ON_LIFE` + sandbox `metrics`; the bot's part in INTEGRATION.md § Metrics.
- GG-7: scripted arena and neighbours pass and a phone layout audit; a bet on a nonexistent corner took the money and
  crashed (fixed), two wording fixes.
- Golden save `tests/fixtures/pet_v0_25.json` from the v0.25.2 tag; `tests/test_good_game.py` (23 tests).
- Content reviewed by the content-reviewer agent: 8 fixes and 10 nits applied (gender pairs, the back-scar recall,
  the risk premium of the phone event, «Наслідків попереду»).

**Numbers** (24 lives through the sandbox before → after, 8 per strategy; then `balance.py` seed 1, 24 pets × 40 days)
- chapter cards per life: 0 → 4; the consequences line on ~80 % of decisions (110 of 138 for the autopilot).
- dream came true: auto 50 → 38 %, smart 38 → 38 %, random 50 → 38 % (8 lives each: within noise; see the 48-life
  line below).
- balance: check success 62 → 69 %, debt share 0 → 5 % (target ≤ 10 %: the two `credit=` events), money median
  2408 → 1887 ₴, life 76.3 years both, event coverage 61 % both. All targets OK.
- 41 of 3 750 choices are level 3 (the autopilot now avoids them), 96 level 2.

**Existing pets (the bot)** survive every change: scars, adoption, death kinds and the chapter snapshot live in the
open `flags` / `counters` dicts; `Result.key` and `Pet.stake` are additive; old saves 0.20, 0.22, 0.23 and the new 0.25
load, live, take a scar and an adoption and round-trip (`test_old_saves.py`, `test_good_game.py`). The one behaviour
change for the bot: a pet that decides by itself skips the 41 level-3 choices. Public API: only additions (minor bump).

**Open**: a real phone; the bot side of GG-8; «Later» in the roadmap. Releasing is held for the owner.

**Check**: the full CLAUDE.md check → `GATE OK` (see the status line for the last run).
