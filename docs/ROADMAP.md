# Roadmap: a good game without the bot

Direction (from the playtest of the live site 0.25.1 at phone width, 10.12.2026: one life by hand to 27, one whole
life on «Хай вирішить пет», 249 adventures, 193 different): a Ukrainian text life-sim people play by themselves, from
a phone, with no bot and no server. Keep the strong sides: the texts, a pet that grows before your eyes, the end of a
life with its card, the dynasty. The weak side: the game gave no reason to live a second life and did not explain why
to choose carefully. Monetisation is deliberately out of scope.

Status: `todo` / `doing` / `done`. Every row keeps the bot's existing pets alive: engine and save changes are backward
compatible and `tests/test_old_saves.py` passes. The work log is [`CHECKPOINTS.md`](CHECKPOINTS.md).

## v1.0 «done» milestone

v1.0 of the standalone game = GG-0…GG-8 done, the full check in `CLAUDE.md` green, `playtest_lives.py` +
`playtest_checks.py --strict` clean, the new content reviewed by the `content-reviewer` agent. Releasing (version bump
PR, tag, Pages, the bot's pin) stays with the owner (`kit-release` skill).

| ID | Row | Status |
|---|---|---|
| GG-0 | Step one: a dream in every life, the dream step mark, the family album, sharing the card, couples get further | done |
| GG-1 | Weight of choices: the stake on the button, scars that come back, auto never ruins a life | done |
| GG-2 | Life of the day: the same start for everyone from the date, a summary with stars to compare | done |
| GG-3 | Album as a goal: species unlocked by dreams, a relic per dream, endings and causes of death, «чого ще не бачив» | done |
| GG-4 | Family for a single pet: adoption (any species), the matchmaker | done |
| GG-5 | Pacing: chapters of life with a card, «Прожити розділ», key decisions are the player's | done |
| GG-6 | Consequences line: the 2–3 biggest changes named at once | done |
| GG-7 | Arena and neighbours: a playtest pass | done |
| GG-8 | Measure second-life starts: the metric hook (the bot side is the bot's job) | done |
| GG-9 | Codex review fixes: 12 findings (autopilot stakes, loans, the two web stores, daily owner, metrics, recaps, scars, adopted heir) | done |
| FR-1 | The frog, the eighth species: sprite, genes, arena passive, 17 adventures, opens with the 5th dream | done |
| R4 | Codex round 4: 10 findings on the GG-9 fixes (old snapshots, the day after a reload, the day's owner, broken saves, scars, recaps, tests) | done |

## GG-0 · Step one (done in `feat/good-game`)

| What | Why | Measured |
|---|---|---|
| The first step of the dream comes for sure (from 22, `engine.DREAM_FROM`) | About half of the lives never saw the dream | Dreams come true in 46–57 % of lives (was 31–39 %), 3 seeds × 40 pets |
| «🌟 Крок до мрії · 2 з 3» in the adventure, a hint in the pet card | The player did not know adventures move the dream | Checked on a local build |
| Proposal, wedding and the talk about a child more often (weights 3, 6, 3) | No wedding and no child in the simulation | 1–3 children per neighbourhood of 40 pets |
| «📒 Альбом роду» in the diary | A reason to live one more life | `test_dead_pet_has_life_summary` |
| «📤 Поділитися карткою» | The life card is the best reason to show the game | A stub `navigator.share`; not on a real phone |

Dropped: the dream from 14. Teens failed the first steps and fewer dreams came true (5–23 %).

## Baseline before GG-1…GG-8

24 whole lives through the sandbox (8 per strategy, 4 NPC neighbours; `auto` = «Хай вирішить пет», `smart` = an
expected-value picker): ~130 decisions per life, ~15 with a dice check (12 %, success 72 %), ~33 follow-ups but ~1
«Пам'ятаєш, як…» per life, 85–91 years, dream auto 50 % / smart 38 % / random 50 %, 0.1–0.4 children per life.

## Rows

**GG-1 · Weight of choices — done.** Was: few dice checks, debt passes by itself, consequences rarely said out loud.
- `Pet.stake(c)`: what a choice can cost, from its worst outcome (death, a scar, jail, health, an item, money) as
  icons and a level 0–3; the UI shows «на кону ⛓💸» from level 2. Nothing stored.
- Scars (`scar=`, `content/scars.py`): six lasting marks. Each changes stats once, stays in the story and on the card
  and comes back as a «Пам'ятаєш, як…» follow-up that offers a slow way to heal it. One per phase, three per life;
  three name the life «Життя пішло шкереберть».
- `auto_choice` never takes a level-3 choice when another is open (41 of 3 750 choices are level 3).
- 8 risky events (`content/risks.py`, weight 3) whose bold choice pays better than the safe one.

**GG-2 · Life of the day — done.** Browser game, «Меню → 🌅 Життя дня»: its own save (`kit-daily-<date>`), the same egg
for everybody (species, genes, name, character, dream), no neighbours, a virtual clock from noon, every adventure
and every roll seeded by the date, the step and the choice. Ends with five stars (dream, 80 years, a child, no scars,
more wins than losses) and a share text. The seed includes a hash of the event ids: another build is another life.

**GG-3 · Album as a goal — done.** Browser game: cat, dog, pig to start; fox, horse, axolotl, bird, frog open with the
1st–5th fulfilled dream; species a player has lived stay open. A relic per fulfilled dream (no skill bonus) for every
new pet. The album shows endings (4), kinds of death (6), scars (6) with a hint for what is missing, and three
«Чого ще не бачив рід» hints. All from graves (`storage.life_summary` keeps `final`, `death`, `scars`, `kids`).

**GG-4 · Family for a single pet — done.** `adopt=` (an egg of any species becomes the heir and counts as a child) in
three events (лікар Остап, Гаврик, the shelter). In the sandbox баба Галя introduces a single pet of 24–45 with
nobody single of its age around to a new neighbour of about its age, once a life.

**GG-5 · Pacing — done.** Chapter cards at the end of each phase (years, tiers, skills, dice, highlights,
consequences waiting); «⏩ Прожити розділ» (`Sandbox.live_chapter`) until a key decision or the chapter's end. Key
decisions (dream and story steps, stakes ≥ 2, the closing scene) show «✋ Це рішення — тільки твоє» instead of the auto
button.

**GG-6 · Consequences line — done.** `Result.key` (`engine.key_changes`): worded life changes first, then the
heaviest numbers, named; shown bold above the compact notes.

**GG-7 · Arena and neighbours — done.** A scripted pass (6 neighbourhoods × 220 actions: 101 spars, 632 duel moves,
12 tournaments of 6–8, 25 bets, dates, quarrels, world events) and a 375×812 / 320 px headless audit. Found and fixed:
a bet on a third corner crashed after taking the money; «в лікарні» → «у лікарні»; «Ти вже поставив» was masculine.

**GG-8 · Measure — done.** `engine.ON_LIFE(kind, pet)` (born / heir / hatched / died), sandbox counters in the chat
state (`metrics`), the metric and the bot's part in `docs/INTEGRATION.md` § Metrics.

**GG-9 · Codex review fixes — done.** All 12 findings were real and are fixed, each with a test that failed
before (`tests/test_codex_review.py`, 15 tests; `scripts/web_store_check.js`, 17 browser checks, 5 of them fail on the
old build before it stops). `Pet.stake` reads level 3 from every outcome and the natural-1 hit
(`CRIT_FAIL_HEALTH`), and `credit=` is money: 56 level-3 choices (was 41). The browser bridge keeps the dynasty
sandbox and the day in memory; the snapshot and the save file are always the dynasty. Rerun: 100 lives, 12 487
decisions, `playtest_checks --strict` exit 0; autopilot lives that drank the appendicitis tincture 6 → 0.

## Codex round 4 (2026-12-15)

Codex reviewed `6981f75..HEAD` (the GG-9 fixes). Each finding was confirmed in the code or by a repro first. Fixture
snapshots of the page before this round (made by 6981f75's own bridge): `tests/fixtures/web_pre_r4_*.json`.

| ID | Finding | Result |
|---|---|---|
| R4.1 | An old host snapshot of the day before its egg (no pet, no `flags.daily`) replaced a dynasty with pets | done: saves carry `"mode"` (`dynasty` / `day`); an untagged empty save gives way to a dynasty with pets; a tagged one is trusted |
| R4.2 | No browser storage: day played, back to the dynasty, host reload → the day was gone (`dailySave` was "") | done: the snapshot keeps the day in memory (`day`, `daySave`) whichever game is open; the reload puts it back without opening it |
| R4.3 | A pre-fix day of player 2 or 3: no pet for player 1 and no egg either | done: the day is played by the owner of its pet (`bridge._owner`, also the life card); the switcher shows that owner, locked, and gives the dynasty its player back |
| R4.4 | `boot("null", …)` raised; a bad `pets` shape crashed `_is_day` | done: every snapshot, browser save and day save goes through `bridge._parse` (JSON object, shapes, every pet loads); a bad one is skipped |
| R4.5 | A healed scar could be evicted from a full life story | done: story eviction keeps scar entries (3 per life at most) |
| R4.6 | A death at the key decision after «Прожити розділ» hid the recap and the result | done: the dead branch of `renderAdv` shows both (both front-ends) |
| R4.7 | The chapter recap of player 1 showed over player 2's decision | done: the switcher clears `lastLived` (both front-ends) |
| R4.8 | баба Галя's introduction counted as a second adventure | done: it is part of its choice's line in `lived` |
| R4.9 | The import tests imported the dynasty already loaded | done: both import another dynasty (Мурчик) and check the game and the saved store; the pytest fails on a restore that ignores the file |
| R4.10 | The duel check stopped after one move | done: the restored duel is played through the page to a winner, checked against the pet's wins/losses |

## Verification (2026-12-14)

- `playtest_lives.py build/lives 100 8` → 100 lives, 12 717 decisions; `playtest_checks.py --strict` → exit 0 (the four
  exact checks: 0 hits). Leads read by hand: `meet-again` 2 (soc_meet_charger, soc_meet_marshrutka with a pet met
  before), `booze<18` 1 (an uncle with samohon in daily_train at 15, the pet does not drink), `school<3` 55 (садочок /
  «урок» at 2: fine), `work-nojob` 51 and `girl-zastryah` 6 (word matches, not about the pet's job or gender).
- Phone (headless Chromium, 375×812 touch, plus 320×640) on the sandbox server and the Pyodide build
  (`deploy_pages.py --dry-run` + a static server): hatch, 7 adventures + 7 choices, «Прожити розділ», every tab,
  spar, a neighbour, Меню → «Життя дня», reload keeps the pet. 0 console errors, no horizontal overflow, nothing
  off screen. One small tap target fixed (neighbour rows 23 px → 40 px). The remaining `overlaps` are content
  scrolled under the fixed bottom dock at the moment of the audit (the body has room to scroll it clear).

## Not verified

A real phone (only an emulated touch screen), sound, lives with several human players, the desktop look.

## Later (after v1.0)

- The child's own character chosen through the «our child grows» chain (`heir_soul`).
- A risk-premium lint: a check choice's success should beat the safe choice of the same event (now by review).
- Scars on more of the existing risky choices (now only the 8 new events can leave one).
- A streak of days in «Життя дня»; a daily leaderboard needs a server and is out of scope.
- Unlocks for backgrounds; series endings in the album.
- The bot side of GG-8 (koshenyat: the `pet_events` table and the weekly query).
- `meet-again`: two «never met» stranger events (soc_meet_charger, soc_meet_marshrutka) can pick a pet met before.

## Decisions

| Date | Call | Why |
|---|---|---|
| 2026-12-14 | Plan converted to this roadmap with IDs; `docs/plans/good-game.md` points here | One place for rows, statuses and calls |
| 2026-12-14 | Stakes are icons, not numbers; shown from level 2 | Same rule as «no time on buttons»; level 1 everywhere would be noise (Fable advisor) |
| 2026-12-14 | Scars are flags `scar_<id>` + counters, no new Pet field; capped 1 per phase / 3 per life | Old saves load unchanged; no cruel spike for live bot pets |
| 2026-12-14 | `auto_choice` skips level-3 stakes when another option exists — engine-wide, so the bot too | A pet left alone must not ruin itself; the owner's tap still can. Bot behaviour change (minor bump) |
| 2026-12-14 | No engine bias towards check events in `pick_event`; weight comes from new content | The bot's event stream stays as it is |
| 2026-12-14 | Life of the day: separate slot, no NPCs, virtual clock, per-step seeded dice; five stars, not a score | Determinism without a server; a hidden formula is not comparable at a glance (Fable advisor) |
| 2026-12-14 | Family: adoption + the matchmaker; no romance between a pet and a cast human | Tasteful; `partner` stays a pet id, so `fix_partners` / `mourn` are untouched (Fable advisor) |
| 2026-12-14 | GG-9: a sure outcome that can kill or scar is a level-3 stake; a failed check counts the natural 1 only when that extra hit makes it lethal; a sure loan stays a price | Autopilot must not drink the tincture; level 1–2 on every checked button would be noise |
| 2026-12-14 | GG-9: an import always replaces the dynasty and returns to it; a save of «Життя дня» is refused as a dynasty save; export is the dynasty | One meaning for «сейв»; the day has its own key and is never a file |
| 2026-12-14 | GG-9: the day is played by player 1 whoever is picked; the switcher is off | One life per device per day keeps the stars comparable |
| 2026-12-15 | R4: a day an older page gave to player 2 or 3 stays theirs (the owner of the day's pet plays it); a new day is still player 1's | Their life of the day is not lost; still one life per device per day |
| 2026-12-15 | R4: saves carry a mode tag; an untagged save without pets is ambiguous and gives way to a dynasty with pets; a tagged one is trusted even empty | Old snapshots cannot be told apart otherwise; a reset dynasty must stay reset |
| 2026-12-14 | Chapters, «Прожити розділ» and key decisions live in the sandbox only; `choose(None)` still works on a key decision | The bot has its own pacing; scripts and old clients keep working |
| 2026-12-14 | Species locks only in the browser game (`Sandbox(locks=True)`); the local sandbox, tests and scripts keep all 7 | The album is the browser game's goal; developer tools must reach every species |
| 2026-12-14 | Album unlocks are sideways (species, relics without skills), from graves only | Never stats; the bot allows every species and has no album |
| 2026-12-14 | Tournament bets stay as they are; no new betting anywhere | An existing feature the bot uses; the owner's rule for new content is «no betting» |
| 2026-12-14 | Metrics: a host callback + sandbox counters, no network | The standalone game has no server; the bot owns its database and privacy rules |
| 2026-12-14 | Added the golden save `tests/fixtures/pet_v0_25.json` (made by the v0.25.2 tag) | The live bot runs 0.25.x: its pets must load into every new feature |
| 2026-12-14 | `playtest_checks` leads (`meet-again` 2, `booze<18` 1) left as leads, not fixed in v1.0 | Not in the strict set, not from the GG rows' content; the two `meet-again` hits are old stranger events. Parked in Later |
| 2026-12-14 | Audit `overlaps` with the fixed bottom dock are not bugs | The dock is `position: fixed` and the body has padding below it; the audit measures at one scroll position |
