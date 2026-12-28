# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/), versions: [SemVer](https://semver.org/) — see
[CONTRIBUTING.md](CONTRIBUTING.md#versioning). Hosts pin a tag; read this before bumping.

## [Unreleased]

### Added
- 10 пригод: арки про зимову ковзанку, декларацію з сімейним лікарем і новорічний список бажань (3 корені, 7 наслідків).

## [0.27.1] — 2026-12-23

### Fixed
- Browser game: a shared life of the day and a shared life card carry the address of the game (the card in the local sandbox too).
- An effect is named once in a result: the headline names the main ones, the line under it only the others, in words
  (they were icons with a hover text, which a phone does not have).
- «▶ Вирішити» on a phone answers when the choices are already on the screen: they light up.
- The first load shows the megabytes as they arrive.

## [0.27.0] — 2026-12-23

### Added
- **A new species: the frog** (`frog`, 🐸 «Жабка»), the eighth. Its eyes sit on top of the head (`ears`: `frog_eyes`,
  `frog_goggle`, `frog_horned`), the mouth goes from ear to ear (`face`: `frog_smile`, `frog_sac` — a throat that fills
  with air, `frog_cheeks`), it has folded thighs and webbed feet, and a baby has a tadpole tail that drops off when it
  grows up. Glasses, hats, marks, role overlays and patterns follow the eyes. The parts are inherited like any other:
  a cat can get a frog's eyes. New gene values stand last, so DNA codes of living pets do not change; 840 stored looks of
  the seven older species render pixel for pixel as in 0.26.0.
- 17 frog adventures with 5 consequences and a story about a pond (`content/species_frog.py`): «кум-кум», «жаба тисне»,
  the jar of cream, the arrow, the toad tunnel. 27 names. The DNA test on TV can turn a pet into a frog.
- Arena: the frog's passive «Липкий язик» — +8 % dodge, and a hit that lands can stick (−20 % of the foe's attack).
- Browser game: the frog opens with the 5th fulfilled dream; the album counts 8 species.
- `tests/fixtures/pet_v0_26.json`: a golden save of 0.26.0.
- **Drawn pets instead of emoji** (looks plan V1), in the browser game and the local sandbox: the start screen shows a
  pet of every species, a locked one as its dark shadow (`Sandbox.species_canvas`); «Сусіди» has a portrait of every
  neighbour, with the name on its own line. The names and the list are there before the pictures.
- 8 пригод: арки про поличку «Візьми книжку — залиш книжку» в під'їзді та толоку у дворі з садінням дерев
- 10 пригод: три арки про Чорну п'ятницю (кошик, чайник і зайві ножі), орендовану квартиру пані Лариси з фікусом
  Феліксом та новорічний абонемент у спортзал (`arcs_week_20261109.py`).
- 10 пригод: три арки про переїзд на нову квартиру (газель, спина, посилка з відділення №1), похід у Карпати (гід,
  коліна, вогнище) і лазню з кумом (віник, застуда, «вигідна справа») (`arcs_week_20261116.py`).
- 10 пригод: арки про новорічний ранок у садочку, першу гірку за гаражами та ювілей фірми з гімном, який написав начальник
- 10 пригод: прогалини «зварювальник» і «вчитель» (по 5 подій): вхід у професію, ворота для сусіда з трьома наслідками
  (дружня послуга, кіт-вартовий, зварка без маски) і диктант у 7-Б з трьома наслідками (`arcs_week_20261130.py`).
- 10 пригод про дитинство й дорогу: засідка, записка й тарілка для Миколая повертаються через роки, профогляд у дитячій
  поліклініці та електричка на дачу з торговцями.
- 10 пригод для старих петів: арки про смартфон від онуків, лавку біля під'їзду й скандинавську ходьбу (7 наслідків, що повертаються через
  роки); смартфон дарують або онуки, або сусіди.
- 10 пригод: арки про першу стрижку, стоматологічний автобус і сортування сміття в дворі (малюкам і дорослим), 7 наслідків.

### Fixed
- **A date the owner arranges stays within an age bracket.** When no other romance fitted a teen and a grown-up, the
  built-in dates (`_date`, `_date2`, `_date3`) came anyway, with «Освідчитися в коханні» and a crush between them:
  the fallback skipped `Pet.eligible()`. Now `pick_event(…, "date")` finds nothing for such a pair, the sandbox says
  «Побачення — лише для однолітків», and no event sets the status «crush»/«partner» across the teen/adult line.
  Existing relationships are not changed.
- The built-in Kyiv time rule (browser build without tzdata) gave the October hour that repeats (03:00–04:00) the
  winter offset, so a time in that hour converted back to a timestamp one hour late. It now follows PEP 495 (`fold`)
  and matches the tz database on every instant.

## [0.26.0] — 2026-12-18

### Added
- **The stake on the button** (roadmap GG-1). A choice that can cost a lot says so before the tap: «на кону ⛓💸»,
  read from its worst outcome (`Pet.stake(c)`: level 0–3 and icons; `engine.out_stake`). Icons, never numbers.
- **Scars** (`scar=` effect, `content/scars.py`): a bold choice that fails can leave a lasting mark (a ruined credit
  history, broken trust, a scandal, a hurt back, burnout, burnt bridges). It changes stats once, stays in the life
  story and on the card, and comes back years later as a «Пам'ятаєш, як…» follow-up with a slow way to heal it.
  One per life phase, three per life at most; three scars name the life «Життя пішло шкереберть».
  8 risky events (`content/risks.py`) and 6 scar follow-ups.
- **Adoption** (`adopt=` effect, GG-4): a single grown-up pet can take an egg nobody came for — from лікар Остап,
  from Гаврик, from the shelter (`content/adoption.py`). The egg is the heir, of any species, and counts as a child;
  the «our child grows» chain starts by itself. In the sandbox баба Галя introduces a single pet of 24–45 with
  nobody single of its age around to a new neighbour, once in a life.
- **The consequences line** (GG-6): `Result.key` — the 2–3 biggest changes of a decision with their names
  («❤️ здоров'я −20 · 💰 +300 ₴»), shown at once above the compact notes (`engine.key_changes`).
- **Chapters of life** (GG-5): when a phase ends the sandbox shows its card (years, tiers up and down, skills grown,
  dice, highlights, consequences still waiting). «⏩ Прожити розділ» lives on autopilot until a key decision or the
  end of the chapter (`Sandbox.live_chapter`, action `chapter`). Key decisions — dream steps, story steps, high
  stakes, the closing scene — have no «Хай вирішить пет» button (`pending.auto`, `sandbox.game.key_decision`).
- **Життя дня** (GG-2, browser game): the same egg for everybody on a date — species, genes, name, character,
  dream — no neighbours, a virtual clock from noon and dice seeded by the date and the step. It ends with five
  stars (dream, 80 years, a child, no scars, more wins than losses) and a line to share. Its own save; the dynasty
  waits (`Sandbox(daily=…)`, `bridge.daily` / `bridge.dynasty`).
- **The album as a goal** (GG-3): in the browser game the fox, the horse, the axolotl and the bird open with the
  1st–4th fulfilled dream (species a player has already lived stay open); every fulfilled dream leaves a thing that
  the next pets start with. The album also shows the endings, the kinds of death and the scars, with a hint for what
  is missing, and «Чого ще не бачив рід» (three hints). A grave keeps `final`, `death`, `scars`, `kids`, `adopted`.
- **A metric hook** (GG-8): `engine.ON_LIFE(kind, pet)` on born / heir / hatched / died; the sandbox counts them in
  its chat state (`metrics`). docs/INTEGRATION.md § Metrics says what the bot needs for «second-life starts».
- `docs/ROADMAP.md` (the good-game plan with IDs, statuses and decisions) and `docs/CHECKPOINTS.md`.
- **The family album.** «Щоденник» shows what the player has collected over all the lives of the dynasty: dreams come
  true (of 12), species lived (of 7), supernatural roles (of 8), different achievements and the records (longest
  life, most money, most adventures). `Sandbox.album(owner, pet)`; a grave keeps `life` (`storage.life_summary`).
- **«📤 Поділитися карткою»** next to the life card on devices with a system share sheet.
- A dream step is marked in the adventure («🌟 Крок до мрії · 2 з 3», `pending.dream` in the sandbox view), and the pet
  card says how the dream moves on.

### Changed
- **A pet left alone never ruins its own life:** `auto_choice` (the bot's timeout, «Хай вирішить пет») skips a
  choice with a level-3 stake (it can kill or scar) when another one is open. 56 of 3 769 choices are level 3.
- `Pet.die(..., kind=)` keeps how a life ended (`flags["_death"]`) for the album.
- **Every life gets its dream.** The first step of the pet's dream is queued once the pet is 22 (`engine.DREAM_FROM`,
  `DREAM_WAIT`, `DREAM_GRACE`) instead of coming only by chance: about half of the lives never saw it. Dreams come true
  in 46–57 % of lives (before: 31–39 %; three seeds of 40 pets).
- **Couples get further.** The proposal, the wedding and the talk about a child come up more often (weights 3, 6, 3):
  a neighbourhood of 40 pets had no wedding and no child in 45 days, now 1–3 children and the «our child grows» chain.

### Fixed
- A tournament bet on a corner that does not exist (a crafted request) took the money and then crashed; it is
  refused before anything is paid. «Ти вже поставив» is «Ставку на цей бій уже зроблено» (it was masculine for every
  pet), and «зараз у лікарні» instead of «в лікарні».
- Phones: a neighbour's row in «Сусіди» was a 23 px tap target; it is at least 40 px high on a touch screen.
- Codex review of the good-game rows (GG-9):
  - **Autopilot and lethal choices.** `Pet.stake` read only failures and gambles, so a sure outcome that can kill
    (the grandmother's tincture for appendicitis, −35 ❤️) was level 0 and `auto_choice` could take it with a weak pet.
    Level 3 is now read from every outcome, and a failed check counts the extra hit of a natural 1
    (`engine.CRIT_FAIL_HEALTH`): 56 of 3 769 choices are level 3 (was 41).
  - **A loan is a money stake**: `credit=` counts like `money=` in `out_stake`, so «вкласти в крипту» (−3 000 ₴ in
    debt) shows «на кону 💸» and is a key decision of a chapter.
  - Browser game: the dynasty and «Життя дня» no longer overwrite each other — the host snapshot and the save file
    are always the dynasty (`bridge.dump_dynasty`), `bridge.boot` never takes a save of the day for the dynasty, an
    import during the day replaces the dynasty and goes back to it, and the day and the dynasty's sandbox (with a
    paused duel and its clock) stay in memory across switches. When the browser cannot save, the player is told once.
  - «Життя дня» has one player: the switcher is off and a second egg is refused.
  - A pet that died while time passed was not counted in the sandbox `metrics` (an older chat state overwrote it).
  - The chapter recap stays above a key decision and after it (both front-ends); баба Галя's introduction is shown
    in the result and in the recap.
  - A scar is a `scar` journal entry that goes into the life story, so it stays there after it heals.
  - An adopted heir is «прийомний», not «від пари» (`flags["heir_adopted"]`, `engine.heir_label`; the view sends
    `heir_from`). Old saves: an heir without the flag is a couple's, as before.
- Codex review, round 4 (fixes of the fixes):
  - Browser game: saves say which game they hold (`"mode": "dynasty" | "day"`). An older page's snapshot of
    «Життя дня» before its egg no longer replaces a dynasty with pets; a broken host snapshot falls back to the
    browser's save instead of stopping the game; the host snapshot keeps today's life even after the player went back
    to the dynasty, so a reload without browser storage does not lose it.
  - A life of the day an older page gave to player 2 or 3 is played by that player (the switcher shows them, locked).
  - A scar stays in a full life story; a death at a key decision keeps the chapter recap and the result on screen;
    the recap stays with its player; баба Галя's introduction is not counted as one more adventure.

## [0.25.2] — 2026-12-10

### Changed
- **The first screen is the egg, not the manual.** The rules no longer open by themselves on a first visit; they stay
  behind «?» (sandbox and browser build).
- **Neighbours move in by themselves.** Three neighbours appear when the first pet hatches, so «Сусіди» and «Арена» are
  not empty for a single player; «Меню» → «Заселити ще 3 сусідів» adds more.
- «Грати за» (several players on one device) moved from the header into «Меню»; on phones the game date sits under the
  logo row.
- Tap the line of an outcome («🤬+1 · 😊+10») to read it with names («🤬 токсичність +1 · 😊 настрій +10»).

### Fixed
- **Choices no longer hide under the bottom bar on phones.** The page scrolled to the choices before the scene was
  painted, so the last one or two ended up under «Вирішити». It now follows the scene until it is drawn.
- No «🎲 Пригода!» message over the header for an adventure the player has just asked for.
- 320 px phones: the tab bar no longer makes the page 10 px wider than the screen.

## [0.25.1] — 2026-12-08

### Changed
- **No check is a sure thing.** The success chance of a check is capped at 90 % (before: 95 %). Old pets with high
  skills hit the cap on more than half of their checks and passed 86 % of them; over a whole neighbourhood the share
  of passed checks goes from 72 % to about 69 % (target 45–70 %). Hosts that show `Pet.chance` need no change.

### Fixed
- **A sentence shows the adventures it promises.** A decision behind bars served 12 h on top of the hours the pet
  had already waited for it, so a 24 h sentence usually ended after one scene and most of the jail events never came
  up. Now the wait counts as served time (`flags["_jail_at"]`): an adventure that came 8 h into the sentence takes
  4 h more off, and a 24 h sentence holds its two adventures. How often pets go to jail is unchanged: that stays the
  player's choice.
- The «при смерті» note no longer points to the «Ще…» menu, which only the sandbox has: it says «Потрібен лікар».

## [0.25.0] — 2026-12-07

### Added
- **Life in jail.** 29 new events as a short arc: the first day (a court by video link that freezes, a duty lawyer,
  the first night — convictions take turns, `dsl.JAIL_START`), life inside (visiting day with the owner or the
  partner, a smuggled phone, a choir and prison radio, bread chess, the workshop, a ПТУ diploma inside, an amnesty
  rumour, a fake «юрист», a parcel check, a complaint to the ombudsman, the yard cat Вахта, a snorer, the cell's
  «Директор», a vampire and an angel behind bars), Шрам's story across sentences (the cell → a bakery «Шрам і Булочка»
  or the cell again), the release (who meets the pet at the gate, the first shawarma, a job interview with a record,
  the old crew calling back) and two cellmate events for two jailed pets of one chat.
- `Pet.jail_left()` (decisions left of a sentence) and `Pet.release()`; the sandbox and browser cards show
  «⛓ за ґратами ще ~2 пригоди». New public names: `engine.JAIL_STEP`, `JAIL_TIME`, `RECORD_HOURS`, `ADULT_STAGE`,
  `RELEASE_SCENES`, `JAIL_START` (a minor bump).

### Changed
- **A sentence is measured in decisions.** Each decision behind bars serves 12 game hours of it (24 h ≈ 2 adventures,
  96 h ≈ 8) and costs at most a month of life: the sentence years are charged once, when it begins (before: a 24 h
  sentence could take 12+ decisions and 4–6 extra years). The real-time expiry still works for pets left alone.
  `jail=-12` shortens a sentence; more time on the same stint is not a new conviction.
- A stint of 24 h or more leaves a criminal record (`flags["record"]`, read with `flag="record"`) and queues the
  release scene (`dsl.RELEASE_SCENES`).
- **Minors are never jailed**: a teen is put «на облік у ювенальній поліції» (`flags["oblik"]`) instead.
- The crime line is reachable: a failed exchange-office heist now makes the pet «наш на районі» (crime 3) and the
  old crew can call after a release, so `crime_boss` → `job_bandit` → `crime_retire` happen in simulated lives.
- `job_taxi` and `job_farmer_debt` no longer mention a «дружина».
- `scripts/event_coverage.py` walks the choices of jail events (it skipped them all before) and knows the record flag.

## [0.24.1] — 2026-11-28

### Changed
- **Health matters.** Natural recovery slows with age (a grown-up heals at 30 % of a kid's pace, an old pet at 12 %),
  and from 40 years something aches now and then («прихопило спину», −5…−16 ❤️; more often in old age). A sick pet
  does worse in checks (as before), and an ailment can be the last one for a pet whose health is already below 15:
  «занедбала здоров'я й до лікаря так і не дійшла». In the simulation a careful owner visits the doctor about once
  a life (was: once in 24 lives); cyborgs and the undead do not ail.
- The doctor moved into «Ще…» → «🩺 Лікар»; on the phone dock the button appears only when health drops below 60.

## [0.24.0] — 2026-11-28

### Added
- **The money model** (`docs/ECONOMY.md`): every sum is read against a day of ordinary work (150 ₴): six steps from
  «дрібниця» to «джекпот», what things cost (a vase, a fine, a car, a house), incomes, upkeep and the wealth tax, what
  accrues while the player is away (at most 14 game days), arena prizes and bets. The numbers live in
  `content/economy.py`; `scripts/money_lint.py` checks every sum of the content against them (CI, `content_gate`).
- **The witch** («Ще…» → «🔮 Ворожка»; `engine.witch`, `engine.witch_services`): lifts a supernatural role (1 500 ₴) or
  gives the pet its own body back after a swap or a transformation (1 200 ₴). She does not serve an unkind pet (more
  spite than kindness) until it has done three good deeds; while it owes them, events with a kind choice come by 2.5×
  more often and every kind outcome counts.
- **Education opens work**: new jobs by diploma — welder (ПТУ), teacher (КПІ or Могилянка), engineer (КПІ), lawyer
  (Могилянка); an IT job now needs КПІ or courses (was: 🧠 45). `req edu=[...]` means any of the diplomas.
- **Expelled from school, courses, own business** (`content/school.py`): three strikes and a teachers' council; an
  expelled pet has no graduation and no university until evening school or ПТУ; courses that teach a real skill or
  turn out to be «інфошахраї» (financial literacy opens the safe choice); a small business of one's own («🏪 Власна
  справа», income as it comes) whose opening depends on charisma, mind, luck or a business plan.
- **Background music.** A quiet chiptune that the browser plays itself (no audio files, works offline): «Меню» →
  «🎵 Музика». Off by default, remembered per browser, silent while the tab is hidden.
- **Milestones of a life** (`content/milestones.py`): the first bell and the graduation; the farewell party at work
  from 60 (retire now or work a few more years) and the days of a pensioner; «our child grows» — the first word,
  school, the teenager, leaving home, a grandchild — a chain that starts two years after the first child; the price
  of every supernatural role (a vampire and the beach, an angel that can lose the halo…); a quiet closing scene about
  two years before the end, chosen by the life lived (the dream came true, children, a partner, or alone).
- **Pension.** A pet still at work at 72 retires by itself (a journal line, the pension instead of the wage); the
  owner may send it back to work. Cyborgs do not grow old and do not retire.
- README: screenshots of the game (`scripts/readme_screens.js` retakes them), a livelier introduction, a link to play.

### Changed
- Sums brought to the model: the found wallet holds 4 000 ₴ (was 20 000), a house in a village costs 3 000 ₴ (was
  1 500, cheaper than a motorcycle), a flat in Kyiv 6 000 ₴; homes in the shop cost from 3 000 ₴ (dumps stay cheap),
  the palace 40 000 ₴.
- The adventure picture keeps its own shape in its frame (no empty bands at the sides or above a wide scene).
- Calmer buttons: one frame and a bevel instead of three layers; rows of a list are divided by a line, not boxed.
- **Events agree with the pet's life** (from a review of 124 simulated lives):
  - age: «пацани кличуть на шухер», the gym, the boss, the office party, a startup and a fraud at work no longer come
    after 60–65; old pets do not meet «за гаражами» by chance; a small kid does not run a search party (`st_dog`,
    `st_jubilee` from 7–8 years); the university choice comes at 16–19 and much more often; «Остання велика мрія»
    comes from 74, not from 60;
  - job: пан Богдан (`bg_*`) works in an office (IT, deputies, volunteers), not with cooks and taxi drivers; «Таксуй!»
    is not offered to a taxi driver; nobody teaches a blogger or an IT worker what a smartphone is, and the teacher is
    younger than the pupil; Оксана is at the till only until she opens her bakery;
  - couples: a pet in a couple gets no dates with others by itself (the event about temptation stays); a blind date
    is with a stranger;
  - memory: a wallet donated to the army has its own follow-up (it used to be «якому повернув гаманець»); a dream
    step that comes back after a failure starts with «🔁 Друга спроба.»;
  - repeats: a social event comes by itself once in a life (was twice, often word for word);
  - time: a found wallet or a lottery ticket no longer costs years of life (money won was counted as time worked);
  - a quantum pet slips past death at most twice (lives of 130 years are gone);
  - home: stories about the stairwell, the lift and the ОСББ do not come to a pet that moved to the mountains, the
    sea, a village or a palace (`content/homes.py` adds `nohome` to such events by itself);
  - random tails («податкова все бачила») come half as often and never under an event of a kid under 12.
- New requirements `nojob="taxi" | [...]` (the pet does not work there now) and `nohome="mountains" | [...]`; the validator checks job names in
  `job` / `nojob`.
- New `Pet.event_text(e, other)`: the event text as the player reads it (hosts should show it instead of
  `p.fmt(e.text, other)`; the old call still works, without the «another try» mark).

### Fixed
- «Сіла за стіл першою», «А ти чиє, дитино?», the jail parcel names its sender in the nominative, no «Джентльмен!»
  to a girl, doubled sentences in the anniversary and the Easter eggs events.
- Language in the November batch: «на якого теж треба глянути», «упевнено не заводиться», «санки асфальтом», the
  doctor's follow-up matches its root (the office, not the queue), the cake is found at the fifth address, the
  «оселедець» outcome no longer promises a month; the club blackout choice is «Оголосити темряву перформансом».
- Arena refusal reads «туди пускають із підліткового віку».

## [0.23.2] — 2026-11-22

### Fixed
- Browser and sandbox: after «Спадкоємець» the screen no longer keeps the last adventure of the pet that died.
- The death line under an adventure has no verb of the wrong gender («Киця Пухнаста помер» → «Киця Пухнаста — заснула…»).
- Arena texts follow the pet's gender: «зникла у тарілці», «Чемпіонка турніру», «фіналістка».
- A fight that runs out of time ends with the judges' line, not with «здається й просить шаурму»; the verdict is shown
  once, under the log.
- A refusal says who and why: «Хвилька ще мала для арени», «…зараз у лікарні», «…ще малий для побачень» instead of
  «Сьогодні нічого не трапилось». After a refused date the player stays on the neighbours tab.
- Small language fixes: «в обміні ударами», «з усмішкою», «Коли захочеш» (no gender for the player), the sum in
  «найбільше мала 14 015 ₴» no longer breaks across lines.

### Changed
- **Stuns do not chain.** A fighter who has just missed a turn cannot be stunned again for two turns (👽 Викрадення +
  🤗 Обійми used to take three rounds of seven).
- Neighbours: the list shows who is in hospital or behind bars; the arena offers only those who can fight; a row
  opens from the keyboard.
- Messages on phones appear at the top and close on a tap: they no longer cover the choices or the «Бій» button.
- Pictures in the wardrobe, the bazaar and homes are larger (72 px); watching someone else's fight is faster.
- Help: a life is «150–200 пригод»; the arena hint points to «Меню» → «Заселити 3 сусідів».

## [0.23.1] — 2026-11-13

### Fixed
- Browser build: after an update the installed app could hang on launch and «Перезапустити» did nothing. The worker
  of 0.21–0.22 stored the 2 MB page before handing it over, and a request stuck there kept the new worker waiting
  for ever. The page of the GitHub Pages build is now small (the game code is a file of its own, `py-<hash>.json`,
  cached for offline play), a waiting version is switched on at launch before the game starts, and when the old
  worker does not answer in 4 seconds the page drops it and loads without one. A deploy no longer downloads the
  game code twice.

## [0.23.0] — 2026-11-13

### Added
- **Redrawable art.** `src/kit_the_cat/assets/` holds 295 PNG files: scenes, wearable items, the shapes of shop items, ears,
  tails, faces, marks, extras, the markers between two pets and the life card's icons. Draw over a file and the bot and
  the browser build use it; an untouched file changes nothing, the code keeps drawing it. How to: `assets/README.md`.
  `scripts/art.py` exports the originals and reports what is redrawn or broken; `tests/test_art.py` keeps them in step
  with the code. Head and body shapes, fur patterns, eyes, role overlays and eggs are still code.
- Browser and sandbox: pictures in the wardrobe, the bazaar and homes (your pet wearing the thing, or standing in the
  place); the diary starts with this life's quests, achievements and ancestors.
- The result of an adventure keeps its picture, and the pet looks happy or sad depending on how it went.
- Between adventures the pet does something that fits its age, not one line for a whole life.
- **17 пригод** (`content/arcs_week_20261112.py`): по одній новій для професій, що мали дві (кухар, діджей, лікар, фермер,
  кур'єр, волонтер, блогер, нічний сторож, екзорцист, покерист), три листопадові (перший сніг, темрява о пів на п'яту,
  зимова гума) і чотири наслідки через роки (шаурмична з генератором, пан Василь, сусід Степан, аукціон на тепловізор).

### Changed
- **The arena is a duel in rounds.** A spar is now up to 7 rounds; every round you pick ⚔️ Удар, 🛡 Захист or 🎭 Хитрість
  (strike beats trick, trick beats guard, guard beats strike), or a named move of the pet's character, or the
  ultimate of its role. What a move does comes from skills, level and worn things: every button shows the damage to
  expect, armour blunts strikes but not tricks, and the screen lists the things that count. Before each round the
  opponent gives itself away with a look that is honest more often for a smart pet (45–80%). The opponent answers
  a repeated move. New in `battle`: `duel`, `duel_round`, `duel_moves`, `duel_tell`, `auto_move`, `Duel`, `MOVES`,
  `DUEL`; `fight` / `resume` are unchanged. In a tournament your own pet's match is a duel too («▶ Бій»); the
  other matches, and everything under «⏭ До фіналу», play by themselves as before. A duel that was left is fought
  out by the pets: there is no second try. Sandbox API: `spar` returns a duel, `spar_move` plays a round, `t_next`
  takes `duel: true`; `spar_tactic` is gone.
- **Scenes step back, the pet stands out.** Outlines in the scenes take the colour of what they outline instead of
  the pet's dark line, and scene colours are a little calmer.
- **One frame per screen in adventures.** The story is plain text in the card, a result is marked by a line on the
  left, choices have no border of their own: no more frame in a frame in a frame.
- **Phones.** The pet card is a strip (portrait, name, health and mood) until «Докладніше про пета» or the «Пет»
  button opens it; the tabs stay at the top while scrolling; after a decision the story is on screen without
  scrolling; larger buttons for choices and tabs.
- **New look of the pets: chibi.** A big head on a small body, flat bold colours with a thin shade line instead of a
  gradient, round eyes with a glint, the face low on the head, a wider blush, whiskers for cat faces. Ears scale with
  the head, the tail moved to the left so that a held thing is visible on the right. Genes, ages, moods, roles and items
  work as before; backgrounds are unchanged. The anchors moved (`sprites.GEOM`, `FACE_DY`), so a picture redrawn for
  the old body has to be redrawn. The old look is the git tag `style-classic`.
- **All 31 scenes are redrawn** in the same flat sticker look as the pets: big simple shapes, a floor band across the
  bottom, the middle left free for the pet. They are pictures in `assets/backgrounds/` (one 48×48 frame each, so scenes
  no longer animate by themselves); night, seasons and weather are still added on top. Delete a file and run
  `scripts/art.py export` to get the code-drawn scene back.
- A pet alone in an adventure now gets the season and the night on outdoor scenes, like two-pet scenes always did.
- `sprites.describe` names the genes in Ukrainian («вуха: звислі», it was «ears: звислі»).

### Fixed
- **The browser game hung on an endless load for a returning player after every new deploy**: the service worker waited
  for the page to reach its cache before giving it to the browser, which stalls Chrome on a page this big.
- «Кексик потрібна довідка» → «Кексикові потрібна», also in the surgery event.
- `scripts/case_scan.py` catches a nominative name before «потрібна / треба / можна…».
- A language review of the oldest content (chains, daily, jobs, life, twists, species, social, status, health), about 150
  fixes: gender pairs that inflected somebody else («Суддя… {випустив|випустила}», «{вилетів|вилетіла} джин»), words that
  fit only a boy pet («Розумник!», «Козак росте!», job names in the job hunt), russisms («білет», «завіщання»,
  «сокамерник», «поварешка», «заглох», «включити»), typos and stories that contradicted themselves (a barista who changed
  sex, a router switched off where «вайфаю немає», «рік життя» for two years).
- Age and state: collectors and «Продати нирку» only for grown-ups, the naked Kupala swim and the garage night only for
  adults, the dating app only without a partner, the blogger's living grandmother closes at 40 like the others.
- «Хай вирішить сам» said to a girl → «Хай вирішить пет». The «Є оновлення гри» banner stays on one line on a phone.

## [0.22.1] — 2026-11-07

### Added
- **Three new recurring characters, each with a quest** (`content/quests.py`, 27 events): пані Ірина, бібліотекарка
  («Бібліотека на Райдужній»: readers, a flood, the district council, money for the roof), дід Петро, голуб'ятник
  («Голуби з даху»: find the champion Сизий, train him, save the dovecote from the ОСББ, the race) and Ярослав
  Іванович, краєзнавець («Карта 1912 року»: a map, a dig permit, a time capsule of 1912, the letter's descendants).
  A quest is a series: episodes months apart, «📺 Раніше», three endings by the hidden scores and a coda years later.
  It starts only for a pet who met the character and did not fall out with them; баба Галя, Мирон, лікар Остап and
  Соломія Андріївна open extra choices on the way, a drone opens a 🔒 choice. In 100 playtest lives about a quarter
  meet each of the pigeon and the map quests and one in ten the library one.

### Changed
- `scripts/playtest_checks.py`: no lifespan>105 lead — long lives are by design.

## [0.22.0] — 2026-11-05

### Fixed (an automated playtest: 140 whole lives, journals read by Haiku, findings verified by Sonnet and by scripts)
- **Grown-up things for kids.** Beer on the bench for 3-year-olds (`soc_meet_bench` → компот), «дружнє пиво» with a
  foe (→ чай), champagne at the prom, cigarettes behind the school, a beer heist (`crime_shoplift` → energy drinks),
  самогон for the pig's uncle and the grandmother's liqueur for appendicitis (now grown-ups only), the night club on a
  15-year-old's date, a positive «try the vape». The kum's самогон tail and the lottery tail need `years=(18, …)`.
- **Romance stays within an age bracket.** `engine.same_bracket`: every event that can start or deepen a romance
  (`engine.ROMANCE`: dates, crush/partner statuses, a baby) is for two teens or two grown-ups; the built-in `_date`
  keeps the proposal and «think about kids» for grown-ups. `soc_baby` is for two adults of working age, not 80-year-olds.
- **Newborns live newborn events.** The baby guard (`engine.for_infants`): under INFANT_YEARS only `baby*` events and
  events whose `years`/`age` start below that age; `family.py`'s age caps no longer open an event to newborns. The
  teacher Соломія Андріївна meets the pet at 6–17, not at 0.
- **«🔒 потрібно 0 ₴ (є −731)»** in debt → «бракує 1031 ₴».
- **«First meetings» only with strangers.** `status=[""]` (the eight `soc_meet_*`) now means never met: a cooled-down
  acquaintance is not a stranger.
- **Tails** may have a req (`(text, fx, weight, req)`): the boss tail needs a job, «коли вже онуки» is for 20–50, and
  «{застряг|застрягла} у ліфті» has a feminine form. «Покликати маму» in a fight is for kids and teens; grown-ups call
  the кум. A random `_date` no longer happens with a rival, an enemy or an ex (the owners can still arrange one).
- Work words for a pet without a job (the alarm story, «завтра на роботу», «продати сало колегам»); a dream event after
  the dream came true; the parents' chat for a pet with no kids; a teen's microcredit shawarma business (grown-ups).
- Text: «Синку»/«синочку» to a girl, «Тихо зник», Барон «{втік|втекла}», «{name} записано», «той {налив|налила}»,
  «грате», «найкращою деревом», «одна одному» for two boys, «ніжно-пастельним» for a girl, the job and the new
  temperament in notes in the pet's gender; money in notes is always whole hryvnias.

### Added
- `scripts/integrity_audit.py --static`: alcohol, tobacco, vape, microcredit and mortgage words a pet under 18 could
  be offered (the youngest age comes from the event's gate, the baby guard, follow-up parents, story openings and
  dream chains), the same for tails; a wider WORK regex (роботу, нарада, «— робота»). Reviewed exceptions:
  `OTHERS["grown_up"]`.
- `scripts/playtest_lives.py` (whole lives through the sandbox → one readable journal per life, 100 lives in ~2 min)
  and `scripts/playtest_checks.py --strict` (deterministic checks over the journals); how to run them and how to brief
  an LLM read: `docs/PLAYTEST.md`.

## [0.21.0] — 2026-11-04

### Added
- **Install as an app, play offline (GitHub Pages build).** `web/manifest.webmanifest`, pixel-cat icons drawn by
  `scripts/make_icons.py` with the game's sprites (`web/icons/`), and a service worker `web/sw.js`: the page is
  network-first with a 3 s timeout, `pyodide/*`, the icons and the manifest are cache-first. `build_web.stamp_sw()` names
  the cache after a hash of the build, so a new deploy drops the old cache; a waiting update is never swapped under a
  running game: a banner «Є оновлення гри» asks first. «📲 Встановити гру» shows up when the browser offers it, iPhones
  get a one-time «Поділитися → На екран „Додому“» hint, and `navigator.storage.persist()` asks Safari not to evict the
  save. All of this runs only on a normal https/localhost origin, never on the Artifact host; the manifest links live in
  `build_web.standalone(page, pwa=True)`, used by `deploy_pages.py`, which also checks that every precached file exists.
- **Save file backup (both hosts).** «💾 Зберегти сейв у файл» downloads `kit-the-cat-YYYY-MM-DD.json`; «📂 Відновити з
  файлу» asks before replacing the game and calls the new `bridge.restore(text)`: the file is untrusted, capped at 5 MB,
  parsed as JSON and checked on a scratch store (format, shapes, every pet loads) before it replaces anything; a broken
  file leaves the current game untouched.

## [0.20.0] — 2026-11-04

### Added
- **Income you can see.** `engine.income_preview(pet)` and `engine.income_line(pet)`; the daily step stores the last payout
  in `pet.flags["_last_pay"]`. `_daily` and the preview share one set of functions (`_base_income`, `_extras`, `_upkeep`),
  the numbers are unchanged. The card and both browser UIs show «💼 Касир АТБ · ≈ +420 ₴/день, побут −60 ₴» (or the
  allowance, pension, pocket money), a toast «💰 Зарплата: +432 ₴ · побут −60 ₴ → 💰 1 872 ₴» once per game day, and the
  job centre says «+2% за кожен день стажу (до +60%)».
- **Items with visible stats and a small effect in adventures.** `content.economy.ITEM_SKILL` (30 items, +2…+5; a generated
  item gives +1), counted by `Pet.skill` while the item is worn, at most +8 per skill (`ITEM_SKILL_CAP`). The wardrobe, the
  shop and the skill chips show «🗡️+6 · 💪+3» (`battle.item_label`). Worn items lift the floor of «стиль» by 2 each.
- **Skills you can read on every check.** Choice buttons show «💪 65%» with a tooltip from `Pet.chance_parts`;
  `chance()` is built from the same pieces (the number is unchanged). The result line reads «🎲 14 · шанс 65% → вдалося ·
  💪 сила 42 (річ +3) проти складності 30», and when a worn item decided a check the result says «🗡 Шабля — дуже до речі»
  (`Result.check`, `Result.helped`).

- **A readable arena fight.** The log now plays at 1.1 s a line (1.6 s for a crit, a special or an ultimate, 0.7 s for a
  miss), the key lines are bold, the HP bars glide, a ticker under them shows «Раунд 4 · 🐷 63 ❤️ · 🐱 41 ❤️», and
  «⏸ Пауза», «⏩ ×2» (remembered) and «⏭ До фіналу» (only the highlights) sit under the log. `BattleResult.highlights`
  (≤ 8 log entries: the opening, the last lead change, crits, specials, ultimates, the finishing blow, the verdict);
  log entries have a kind `k` (`crit`, `miss`, `special`, `ult`, `dot`, `skip`, `tactic`, `surrender`) and an index `i`.
- **One decision mid-fight.** `battle.fight(a, b, rng, stop_at=0.5)` returns a `FightState` when a fighter first
  drops below half health and `battle.resume(state, tactic_a, tactic_b, rng)` plays the rest: «🔥 Ва-банк» (attack +30%,
  defence −30%), «🛡 В оборону» (defence +40%, attack −20%), «🏳 Здатися» (lose now, keep the health). The old one-call
  `fight()` is unchanged; `auto_tactic(fighter)` is what NPCs pick. The sandbox pauses a spar for 20 s (`spar_tactic`;
  the fight id is single-use and belongs to the player who started the spar).
- **A reason to fight.** The result screen lists everything the fight gave (Elo with the new total, XP, strength, mood,
  fame; health for the loser) and the record with the next achievement. `battle.rank(p)` (Новачок / Боєць / Гроза
  району / Легенда арени by Elo), `battle.record(p)`, `battle.next_goal(p)`; the rank is on the pet card. A win gives
  fame +1 (from tier 2 fame pays «реклама» every day), five wins set the flag `arena_vet`, a tournament title
  (`battle.crown`) gives fame +5 and the flag `arena_champ`.
- **6 arena events** (`content/arena.py`): a sports-drink ad, a kid from the yard, a rival at the market, a local
  paper interview, a fan club of two grandmothers, an old coach (for `arena_vet` / `arena_champ`).

- **30 new dates** (`content/dates.py`, ids `dt_*`) and 3 short follow-ups a year later (`fu_dt_*`): strangers and friends
  (5 teen: a school disco, an АТБ queue, a joint project, a rink, the last row of a cinema; 5 grown-up: a blind date,
  a 2017 photo, salsa, a shelter, the night train), a crush (4 teen, 7 grown-up: the Carpathians in the rain, a dinner
  by candles during a blackout, dumplings, IKEA, a dance for the 60+, meteors, a cat café), partners (6: a renovation,
  a ficus, the parents, a day without phones, the place they met, the dacha) and exes (3). Romance stays teen+, couples
  grown-up; a teen date is innocent (nothing above `party=1`, no alcohol, a teen's date is a teen).
- New event attribute `ev(..., date=True)`: marks a romantic scene as a member of the date pool (`engine.is_date_event`).
  `soc_proposal`, `soc_valentine` and `soc_ex_things` are marked; `DATE_HINTS` stays as a fallback for old ids.
- The pair remembers its dates (`Pet.had_date`, flags `dt:<pid>`, 60 per pair): `pick_event(kind="date")` offers a date the
  pair has not had yet before it repeats one, and once they have had all of them, the one longest ago.
- **Skills and items open choices in adventures.** 83 new choices on existing events (`content/gated.py`, appended after the
  old choices): 50 behind a skill (13 🧠, 13 😎, 12 💪, 12 🍀; kids 19–22, teens 21–30, adults 28–52 — set from where real
  pets' skills are) and 33 behind an item the shop sells (guitar, sabre, helmet, book, sunglasses, mic, laptop, monocle…).
  They skip the dice, give a slightly better reward and name the skill or the item in the text.
- **Locked buttons for them.** `Pet.locked_why(e, other) -> [(idx, reason)]` (at most `LOCK_MAX` = 2) lists the choices that
  only a skill, an item or money separate the pet from («потрібно 🧠 40 (зараз 31)», «потрібна річ: 🗡 Шабля», «бракує 300 ₴»);
  role, cast, flag and every other requirement stay hidden. Both browser UIs draw «🔒 label» with the reason under it
  (`pending.locked` is `{i, label, why}` now, was `{i, label, need}`). `Pet.locked` keeps its money-only form.
- **A hint that skills matter.** `Result.hint`: after an event that had a locked choice, 1 time in 3 and at most once per game
  day, «🔒 З 🧠 40 тут був би ще один варіант».

### Changed
- `/pet_date` and the date pool: the built-in `_date` no longer competes with real dates (it was drawn at full weight and
  was the repeat players saw). It is a fallback only for a pair with nothing to do, and now has three variants
  (`_date`, `_date2`, `_date3`) picked at random.
- **Body swap is now visible.** `swap_genes` exchanges the bodies (genes, so the species too — emoji, battle bonuses and
  species events follow the body) and leaves the souls (name, skills, bonds, items). For 3 game days both pets carry
  `flags["_swap"] = [other_pid, until_day, other_gender]`, and the card shows «🔄 У тілі <імені>» (`Pet.swap_label`,
  `Pet.swap_with`). Swapping back while it is on clears the mark. In the sandbox and the browser build the outcome
  gets a highlighted banner («Обмін тілами!») and the avatar flashes and reloads at once; a swap started by a neighbour
  or by the autopilot reaches the other player through `view()["pet"]["news"]` (shown once) instead of going unnoticed.
- «ур.» (a russism) became «рів.» in the card and both UIs.

### Fixed
- A pet of 65 got «a lesson at school». Two causes. (1) A follow-up (`then=("id", "8y")`) came any time in the 15 years
  after it was due, so «the last bell» of a first-grader could ring at 30. Now it has a grace window,
  `max(1 year, half of its delay)` («in 8y» → until +4y); the queue entry is `[id, due, grace]`, and an old two-item entry
  of a saved pet keeps the 15 years. `kid_first_class_fu` also has `years=(13, 19)`. (2) A scalar `stage=2` means
  «12 years and older», not «a teenager»: `teen_vyshyvanka_day`, `soc_teen_cheat/chat/earphone/skip` and
  `hol_valentine_card` (a note in the school bag) now say `stage=(2, 2)`; `teen_uni`, `teen_hair`, `teen_tattoo`
  got `years=` (up to 24). `hol_valentine_single` (the Valentine's event for grown-ups) is twice as likely, since the card is
  for teens now.
- `integrity_audit.py`: a school scene (lesson, homework, test, «до школи», class chat…) in an event that a pet older than
  25 can get is a static problem (a follow-up is also bounded by its parent's age + delay + grace); events that are
  memories, a kid NPC or a classmate met later are listed in `OTHERS["school"]` with the reason. Also: a `kid_`/`teen_`
  event open to a pet older than 25, the oldest pet that lived a school scene, and follow-ups that came more than 3 years
  after they were due (the dynamic part).

## [0.19.1] — 2026-11-04

### Fixed
- The grandmother's 80th birthday came again in every new life of the same player (a pet dies, the heir hatches and
  meets «Бабусі вісімдесят!» once more). `once="dynasty"` marks a family one-off that the heirs remember: the jubilee, the
  cousin's wedding, the two-clubs wedding, the grandmother's recipe, the embroidered shirt in the chest, the
  grandmother's smartphone. `integrity_audit.py` counts the family one-offs a dynasty lived twice (155 of 200 before the fix, 0 now).

## [0.19.0] — 2026-11-04

### Added
- **23 modern events** (`content/modern.py`): the story «Акція в «Аврорі»» (a pot for twelve litres, a cat-shaped kettle,
  three endings and a kettle that comes back for a return), the story «Борщ без сметани» in Threads (a flame war, a poll
  of 41 thousand votes, three endings), the pigeon conspiracy of ЖЕК, a reply guy, a night of scrolling and its
  follow-up, an AI chatbot (a shawarma business plan; a teen's homework), subscriptions, a QR menu, a delivery robot and
  a four-minute voice message.
- New effect `dream="sea"`: the pet's dream comes true if its goal is this one and it is not fulfilled yet. A pet that
  dreams of the sea in Odesa now gets the dream on the Odesa vacation (and on an army leave, a vampire's holiday,
  the Odesa story, the last wish); the same for Mars, the mayor, the drone and the bestseller.
- Jobs can grow a new title with a flag (`titles={flag: (name, name_f)}`): the taxi's radio goes from «Ялинка FM» to
  «Класика FM» after the choice «Вмикати класику, а не шансон».

### Changed
- The taxi driver is «Ялинка FM», not «Шансон FM»; classical music in the car changes it to «Класика FM».
- The family does not live forever (`content/family.py`): events about the pet's mother, father or parents close at
  50 years, those about a living grandmother or grandfather at 40 (a mother no longer calls an 86-year-old to dig potatoes).
- `__version__` of the package matches the release.

## [0.18.0] — 2026-11-03

### Added
- **Life card** («картка життя»): `card.render_life_card(look, summary)` draws a whole life as one PNG — the pet on its
  scene (a ghost at the cemetery for the dead), name, title, cause of death, facts with pixel icons, up to six
  highlights, family and the epitaph. Pure stdlib: a baked bitmap font (`cardfont.py`, Spleen 6×12, BSD-2; regenerate
  with `scripts/bake_font.py`), pixel icons and a zlib PNG encoder, so it needs no Pillow and works in the browser build.
  Both game UIs have a «🖼 Картка життя» button on the screen of a dead pet (sandbox route `/img/card/<owner>.png`,
  browser bridge `card_png`); `tests/test_card.py` checks the PNG and that no letter the game writes is missing from
  the font.

- **Integrity of stories** (`scripts/integrity_audit.py`, `tests/test_integrity.py`): lives of simulated pets are read
  for events that disagree with the state of the pet or come back too often.
- New requirement `tenure=(min, max)`: years in the current job. «Перший тиждень на новій роботі» and «Перша зарплата»
  came 30 years into a job (a hire stamps `flags["_job_y"]`; a pet hired before this version simply never meets them).
- Five jail events (`jail_library`, `jail_lawyer`, `jail_kitchen`, `jail_letter`, `jail_yard`): there were three, so
  every second event behind bars was a repeat.

- **39 social events** (`content/social_more.py`; there were 52, a third of them repeats): sandbox, swing, desk and stickers
  for kids; cheating, prom, class chat and skipping for teens; a queue at Нова пошта, an air-raid shelter, rain, a charger
  and a courtyard for strangers; moving a piano, barbecue, karaoke, secret Santa, pysanky for friends; a drill on Sunday,
  snow, a review for foes; anniversary, dinner, a trip, Valentine's day, an ex's wedding and a box of things for couples.
- New requirement `kids=N` (the pet has had at least N children): grandchildren belong only to a pet that has some.
  «Онуки приїхали на літо» now needs it; `old_yard_kids` is the same story with the yard's children for the childless.
- `integrity_audit.py` also reads the text against the state: a boss, an office or colleagues need a job, grandchildren
  need `kids=`; the simulation lists the events that speak of a job or grandchildren the pet does not have.

### Changed
- Baby events (`baby_*`) have an age window: «перше слово» no longer comes at ten years old, after the first class.
- A pet younger than 3 (`INFANT_YEARS`) lives only events written for its age (an explicit stage, years or phase):
  no pranks, gossip or queues at АТБ for a baby.
- A social event is offered at most twice per life (`SOCIAL_LIFE_MAX`); when the pool of fresh ones is empty the pet lives
  a solo event instead of the same prank again (a third of all social events were repeats).
- «Кинув офіс» (a pet that never had one), a boss who «списує на ремонт офісу», «колеги» in the blood-donation event and the
  quantum boss no longer come to a pet without a job (`job=` or neutral wording); «смартфон від онуків» is from the neighbours.
- «Шлюб врятовано» → «Стосунки врятовано» (a pair is not always married).
- `life_summary` tells a repeating highlight once («мав загинути, але вижив» no longer fills the list three times).

## [0.17.0] — 2026-11-03

### Added
- **Recurring characters** («постійні персонажі», `content/cast.py`): seven people who live next to every pet and
  remember how they were treated — баба Галя (neighbour), лікар Остап (vet), двірняга Гаврик, Оксана з АТБ, пан Богдан
  (colleague), сусід Мирон (garage), Соломія Андріївна (teacher). A pet meets each of them in its own way; every
  decision moves a bond (−6..6), and they age, move away, write letters and come back. 40 events in
  `cast_home.py` / `cast_town.py` (11 follow-ups), e.g. a stairwell neighbour who moves to Poznań and returns, a vet who
  comes at night when the pet's health is low, a dog from the garages who leads the yard, a cashier who opens a bakery.
- New DSL keys: effects `cast={"galya": +1}` (meet or change the bond) and `cast_state={"galya": "away"}`; requirements
  `cast` (bond at least / within a range, the character is around), `cast_state`, `cast_for` (known for N years) and
  `nocast` (not met yet). Contract in `content/dsl.py`, regenerated `docs/DSL.md`, validation of character ids in
  `content/validate.py`.
- `Pet.cast` (new field, old documents load with `{}`), `Pet.meet()`, `Pet.cast_list()`; the sandbox state has `cast`
  and both game UIs show the people in «Навички й статус»; the life summary lists the closest ones. Events about the cast
  come `CAST_BOOST` (×2.5) more often.
- Achievements «Свій у під'їзді» and «Друг з гаражів».
- Tools: `event_coverage.py` and `content_stats.py` understand characters; `tests/test_cast.py`.
- **Series** — serials of 5–8 episodes that come years apart, with a recap («📺 Раніше: …») at the start of each
  episode, hidden scores kept for the whole life and several endings, then a coda («second season») years later.
  Four of them in `content/series.py` (33 events): «Шалаш за гаражами» (childhood, 3 endings + coda), «Лист у
  пляшці» (teen → young, 3 endings incl. a rare one + coda), «Кав'ярня на розі» (adult, 4 endings + coda), «Нічний
  маршрут» (mystic, 3 endings, a rare one gives a coda).
- DSL: effects `ss={"hut.team": 1}` (series scores), `recap=("hut", "line")`, `finale=("hut", "legend")`; requirements
  `ss={"hut.team": 4}` and `finale={"hut": "any"}`; `then=` takes a list of ids and picks the first whose req holds
  (write `ss=` before it) — the ending depends on the scores. `ev(..., series="hut")`, placeholder `{recap_hut}`.
- `Pet.series` (id → ep, vars, recap, end; a new field with a default: old documents load as is), `Result.series`
  (`id`, `title`, `ep`, `finale`, `ending`), the sandbox shows «📺 серія N» on an episode and the ending of a season.
- `validate.py` checks series (ids, endings, recap length, every outcome of an episode goes on or ends).

### Changed
- **Economy: money is a choice, not an accident.** A choice whose every outcome loses money now has a *price*
  (`Pet.price(choice)`): a pet that cannot pay does not get it among `Pet.options()`. `Pet.locked(event, other)` lists
  those choices with the ₴ missing, and the sandbox shows them as locked buttons («🔒 … бракує N ₴»). An autopilot pet
  never picks a choice it cannot pay for. Hosts that draw buttons from `options()` need no change; showing locked ones is
  optional.
- Losses stop at `DEBT_FLOOR` (−500 ₴): what could not be taken becomes consequences (mood, sometimes an item). Debt
  deeper than that exists only as a deliberate loan: the new effect `credit=-1500` (iPhone on credit, mortgage, a new
  loan to close the old one, the café opened on credit, a failed crypto bet), which sets the flag `loan` until the pet is
  back above zero. A dying pet is treated on credit (the doctor does not turn it away).
- `WELFARE` 40 → 65 ₴/day: an unemployed adult can pay the cost of living and slowly climb out of a small debt.
- Every event keeps a choice that costs nothing (`validate.py` checks it; 6 events got one). `arc_wallet_camera`: denying
  everything now costs 70% of the savings and a day in custody instead of a fixed bill of 20 000 ₴.
- `scripts/balance.py` targets: debt share ≤ 10%, median wallet ≥ 500 ₴.
- **Names in the text.** Events and the journal call a pet by its short name («Мурчик»); the tail («Великий»,
  «з Троєщини») stays on the card. The whole name returns only when it would be confusing: the other pet in the scene
  has the same short name, or the pet shares a name with a character it knows. New: `persona.short_name`,
  `Pet.called()`, `Pet.called_in(case)`. New pets get a tail in 30% of cases (was ~80%) and, when possible, a name whose
  short form is not taken by a neighbour.

## [0.16.0] — 2026-11-03

### Added
- Mystic arcs in `arcs_soul.py` (8 events): a mirror in the stairwell and its advice, a magpie that predicts guests,
  Tarot on a night train, a staircase dream and a blue candle during a blackout.

### Changed
- Stories: the rare special endings are now reachable (about 30% of random playthroughs instead of 6–13%): the fox raid
  («greed»), the dog show («Золотий нашийник»), the pickup fundraiser («reach»).
- 54 choices that already granted the **mystic** or **patriot** trait now carry the matching `auto=`, so pets of that
  temperament act in character more often; the personality gaps of `content_stats.py` are closed.

## [0.15.2] — 2026-11-03

### Changed
- Browser game: the gender picker has just ♂ Хлопчик / ♀ Дівчинка (the «🎲 Будь-яка» button is gone); one of them is
  preselected by a coin flip.
- Browser game, UX leftovers of the review: on phones the empty adventure view no longer repeats the «▶ Пригода» button
  the dock already has; the «Грати за» selector has a visible label (wide screens) and a tooltip; the «Казино» button is
  disabled with an explanation while the casino is closed to the pet; lists (bazaar, wardrobe…) no longer scroll inside
  the page; a toast stays up longer when the message is long.

## [0.15.1] — 2026-11-03

### Changed
- Browser game: **«Як це працює»** — a short intro and a legend of the symbols (🎭, the % on a button, ❤️/😊, perks like 🧠+9,
  level, rarity, dream steps, the result chips, the tabs). It opens once on the first visit without a pet, then from the
  «?» button in the header; one column on phones, closes with a tap on the backdrop or Esc. Both pages.
- Browser game, small UX fixes (both pages): the arena hint no longer points at a «⚙️» that does not exist («вкладка «Сусіди» →
  «Заселити 3 сусідів»»); an egg's card shows only «Яйце», not money/level/rarity; «Лікар» is disabled for a healthy pet
  (a mis-tap used to cost mood); the bazaar dims what you cannot afford and says «не вистачає»; the sub-tabs of «Ще…» are
  32 px high.

### Fixed
- Story endings: in a random-picks player, 88% of «Весілля», 72% of «Говерла» and «Кав'ярня» ended in the fallback and the
  special endings were almost out of reach. Thresholds lowered (`st_wedding_end_duty/star` 5→4, `st_coffee_end_hit` 5→4,
  `st_hov_end_rescue` 3→2): wedding 45/39/16%, Говерла 64/23/13%, кав'ярня 49/25/26%. A test now plays every story with
  random picks for both genders and requires every ending to be reachable (≥ 2%) and nobody to die on the way.

## [0.15.0] — 2026-11-03

### Added
- **Event reachability** (`scripts/event_coverage.py`): walks the content like a player who tries every choice and
  outcome, forges a pet for every event's `req`, and says which events can never happen (contradictory `req`, a
  follow-up nobody schedules, story state nothing gives, a follow-up its own root makes ineligible or that comes due at
  the wrong age). `content_stats.py --strict` (and so `content_gate.py`) fails on them. `--sim [--union N]` splits the
  balance run's «never fired» list into categories. Report: `docs/reports/event-coverage.md`.
- `Pet.candidates(other, kind, twist)`: the weighted pool `pick_event` draws from (same weights, now inspectable).
- **Holidays** (`content/holidays.py`, 31 events: 25 + 6 follow-ups): the Ukrainian calendar through `season=`.
  Christmas (вертеп + районний фестиваль, Святвечір з кутею, ярмарок), Щедрий вечір, the New Year tree (+ the yard
  that copied it), Андрія (вишнева гілочка), Valentine's Day (teen+: анонімна валентинка + підпис через рік, вечір «без
  сердець»), Easter (кошик, писанки + писанка на виставці, паска, Подоляночка, реванш крашанками after
  `daily_easter`), День вишиванки, Купала (вінок, цвіт папороті — rare `sparkles@9` —, стрибок через вогонь for two pets),
  День Незалежності (парад вишиванок + фото в музеї, ярмарок «Усе для ЗСУ» + лист подяки), День захисників (волонтерський
  центр + відповідь з війська) and Halloween (костюм з рідкісною роллю вампіра, цукерка чи капость, гарбуз, страшилки).
  Gaps: `patriot` and `mystic` choices.
- Holiday windows `malanka` (12–14 Jan), `vyshyvanka` (15–21 May: the third Thursday), `pokrova` (12–16 Oct) for `req=dict(season=…)`;
  `dsl.SEASONS` lists every valid value and `content.validate` rejects an unknown one (a typo used to make an event
  silently dead).
- `tests/test_holidays.py`: every window holds its dates; every holiday event is eligible in its days and not in September.
- **Видові пригоди й арки** (`content/species_more.py`, 32 події, по 4–5 на кожен вид): лис — історія «Набіг на курник»
  (жадібність, пес Бровко, наслідок через роки); кіт — історія «Котяче пограбування» (Зломщик / Відволікач / Технар) і подкаст
  дільничного; свиня — «Рити» (трюфель, клумба біля мерії, монета з наслідками) і дегустація соусу; пес — історія
  «Виставка «Золотий нашийник»» (догляд проти «Найщиріший погляд»); кінь — гурток верхової їзди (+ вершниця через
  8 років), весілля, електропастух, Купала; аксолотль — заплив «Дніпрова хвиля» (+ реванш), біологи, світний ставок;
  птах — годівничка взимку (+ весняний садочок), птахи на дротах, кільцювання (+ лист з маршрутом).

### Fixed
- Language and logic review of the 0.13.0 «побут» events (`arcs_week_20261102.py`; ids unchanged): «Борщ» → «Бограч» in the
  bograch story, «той, хто приносить капусту» / «не одеський» / «шерсть» / «для кота» (wrong for a girl or another species),
  «в кухні», «першою чи після кави», «змагання у танцях», «чаєм з малиною», «Дві посилки… обидві чужі», the heating chat no
  longer calls the pet its founder when the pet only went to the housing office, a failed Lviv password no longer throws
  the pet out before the café scene, and the like. Seasonal sense: the Odesa story is summer/early-autumn, the bograch
  festival May–October; `clean=-5` removed from the exploding jar.
- **The favourite food is declined.** `{food}` was always the accusative, so 22 texts said «Головне — шаурму»,
  «Вам би поменше шаурму», «банок з-під шаурму», «ящик борщ». New placeholders `{food_nom}`, `{food_gen}`,
  `{food_dat}`, `{food_ins}`, `{food_loc}` from a hand-written table (`persona.FOOD_FORMS`, `persona.food_in`); `{food}`
  stays the accusative. Old pet documents keep their stored `persona.food`; a food missing from the table is used as
  it is. Texts with an agreeing adjective or verb («домашній {food}», «{food} дарує») were rephrased, since a food can
  be plural. `scripts/food_scan.py` is a new gate in `content_gate.py`. The food «кулешик» (a russism) is now «куліш»;
  pets that already have the old word keep it in every case.
- Sandbox: a neighbour's story stopped after its second step (the auto-resolve of a pending step cleared the next step
  it had just started); stories now finish for NPCs.
- `balance.py` is reproducible: the sandbox clock was real time (season, holidays, hour of the day and the seconds the
  run took leaked into the result — `check_success` jumped between 62% and 72%), `Pet.hatch` used the global random.
  `Sandbox(..., epoch=)` gives a purely virtual clock; `balance.py --start YYYY-MM-DD` picks the simulated date.

## [0.14.0] — 2026-11-02

### Added
- **Inner voice of the temperament**: over about 40% of events the pet's character says one line —
  «🎭 хуліганка: «Правила — це рекомендації для тих, хто боїться.»». 36 temperaments × 6 lines
  (`content/voices.py`); when a choice is in character (🎭) the voice often leans towards it. Never over grave events
  (death, hospital, jail, a big health hit, the army: `engine.is_grave_event`). `Pet.inner_voice(e, other)`; the
  sandbox state has `pet.pending.voice`; both pages show it. Hosts: show `p.inner_voice(e, other)` under the event text (a no-op on older games:
  guard with `getattr`).

## [0.13.0] — 2026-11-02

### Added
- **Побут і календар** (`arcs_week_20261102.py`): «Опалювальний сезон» (+ чат стояка), «Борщ із квасолею чи без» (+ дворовий
  фестиваль), «Закрутки» (+ вибухова банка), Святий Миколай, Масляна, Водохреща, ожеледиця.
- **Цифрова дрібниця**: «Дія» без потрібної довідки (+ довідка на ім'я кума), зум із бабусею (+ сімейний зум), поштомат із чужою посилкою.
- **Чотири короткі історії про регіони** (3 кроки, 3 кінцівки кожна): «Одеський привіз», «Бограч на фестивалі»
  (Закарпаття), «Кав'ярня з паролем» (Львів), «Два клуби на весіллі». Без війни, переселенців і шахраїв.

## [0.12.1] — 2026-10-30

### Fixed
- Language: «Перепідарувати чужий подарунок» → «Передарувати…»; the four events that put a fear into the wrong case
  («що огірків заважає жити») now say «страх {fear}»; «мерка» → «міська голова»; «командир черги»,
  «Кримінальна лідерка»; `ua_lint` flags «перепідар*» and «сперечальник*».
- Language, review pass over the new feminine forms: «нащадкиня», «добровольчиня», «шефиня», «сіра еміненція»,
  «екомажор», «криптоінфлюенсер», «фітнес-тренер», «охоронниця скарбу», «єдинорогиня», «гніда» (not «вороная»),
  «старша по камері»; the unused case of «хтось» in `NOBODY.loc`.

## [0.12.0] — 2026-10-30

### Added
- **The story «Холостяк / Холостячка»** (phase 4): a TV dating show with the pet as its star, five decisions in a row
  (casting, limousine and the first rose, a group date in the Carpathians, a leaked-chat scandal, meeting the
  parents) and six endings picked by hidden scores (heart, show, drama): «Справжнє кохання», «Шоу-зірка», «Скандал
  сезону», a quiet one, and a secret one that needs the third rose at the very start. A boy's season is «Холостяк»,
  a girl's is «Холостячка» (the contestants are the other sex). «Піти на Холостяка» in `blog_viral` now sends the pet
  to the casting (`tv_cast`); a charming pet (cha 60) can be scouted on the street. New achievements «Остання
  троянда» and «Зірка реаліті». Story titles are now formatted like any text (`Pet.fmt`), which also fixes
  «{Застряг|Застрягла} у ліфті».
- **Pets have a gender** (phase 2; texts are not converted yet): `Pet.gender` `"m"` | `"f"` (saved in the document; old
  documents load as `"m"`), `new_pet(..., gender=None)` (a coin flip; an heir gets a fresh one). Name pools are split
  into boys' and girls' (≥ 12 each per species, `make_name(..., gender)`), tails agree with the gender («Мурка
  Велика», «Мурчик Великий»), names decline by gender (a feminine name on a consonant stays indeclinable).
- **Gender pairs in texts**: `{вилупився|вилупилася}` for the pet and `{other:відмовив|відмовила}` for the other pet,
  resolved by `Pet.fmt` before the name is substituted (`grammar.pick`); `content/validate.py` rejects a malformed
  pair. Epitaphs, role names/descriptions (Вампірка, Перевертниця…), relationship words (подруга, суперниця…),
  species words (Кішечка) and 70 achievement titles (`ACH_F`, shown through `Pet.ach_name`) have feminine forms.
- **Browser game: choose the gender** (phase 5): under the species buttons — ♂ Хлопчик / ♀ Дівчинка / 🎲 Будь-яка
  (default 🎲, a coin flip); the card shows a small ♂/♀ next to the name. The sandbox API `create` takes an optional
  `gender` (`"m"` | `"f"`), the state has `pet.gender`; both pages (`sandbox/static/index.html`, `web/index.html`) updated.
- API: `Pet.g`, `Pet.role_name`, `Pet.role_desc`, `Pet.ach_name`, `engine.role_name/role_desc/status_name/species_name`.
  Breaking for hosts that read the data directly: `persona.NAMES[species]` is `{"m": …, "f": …}`, `NAME_SUFFIX` holds
  `(masculine, feminine)` pairs, `FALLBACK_NAMES` is split by gender.

- **The texts speak about a girl in the feminine** (phase 3): ~1100 masculine words about the pet in 698 events and
  the engine's notes became `{знайшов|знайшла}` pairs (verbs, predicate adjectives, «Ти — {герой|героїня}»,
  «{Депутат|Депутатка} {name}», `{other:…|…}` for the other pet); death causes, epitaphs, life-summary titles,
  casino/world/care/battle texts, temperaments (`TEMPER_F`), tier titles (`TIER_F`), life stages (`STAGES_F`) and job
  names (`name_f` in `economy.JOBS`, `Pet.job_name`) have feminine forms. New `scripts/gender_scan.py` finds the
  masculine words that are left; its `--strict` is a gate in `content_gate.py` (`scripts/gender_allow.txt` lists the
  sentences that are about somebody else). Achievement keys stay masculine; `content/validate.py` measures texts as the
  player reads them.

### Fixed
- **Pet names are declined**: «Під дверима Крилатий з Троєщини пищить кошеня» is now «Під дверима Крилатого з
  Троєщини…». New `grammar.py` (`decline`, `inflect`) gives all seven cases of a name (adjectives, nouns on a
  consonant / «-ь» / «-й» / «-о» / «-а» / «-я»; a tail after «з», «із», «від», «№» stays as it is; indeclinable and
  foreign words stay put). Texts use `{name_gen}`, `{name_dat}`, `{name_acc}`, `{name_ins}`, `{name_loc}`,
  `{name_voc}` and the same `{other_*}`; `{name}` is still the nominative, so old content and hosts keep working.
  About 300 texts and the engine's notes were moved to the right case; `scripts/case_scan.py` lists the doubtful
  ones and its `--strict` check (a preposition right before `{name}`) is part of `content_gate.py`.

## [0.11.3] — 2026-10-29

### Changed
- **Thinner frames**: buttons, cards, fields, the menu, toasts and the header/dock lines use 2 px borders instead of
  3 px; the dialog's double frame is 9 px wide instead of 12 px.
- **Choices look like buttons**: each choice is a framed tile with an always-visible ▶ (before, the cursor showed only
  on hover, so on a phone the choices read as plain text); hover/focus highlights it, a press sinks it, and «Хай
  вирішить сам» has a dashed frame.

## [0.11.2] — 2026-10-29

### Changed
- **No pixel type in anything you read**: buttons, the menu, the pet's name, story titles and numbers use the system
  font too (sentence case instead of capitals); only the «Kit the Cat» logo keeps the pixel typeface. The pixel look
  stays in the graphics: sprites, dialog frames, segmented meters, the ▶ cursor and bevelled buttons.

## [0.11.1] — 2026-10-29

### Changed
- **Easier to read**: the pixel typeface stays on the title, the pet's name, buttons, the menu, story titles and
  numbers; the story text, choices, results, journal and notes use the system font, a little larger (17 px in the
  dialog) with more line spacing.

## [0.11.0] — 2026-10-29

### Changed
- **The browser game looks like a pixel RPG**: one night palette, the Pixelify Sans pixel typeface everywhere
  (bundled in `web/fonts/`, embedded in the page — the game still works offline and contacts no font server), the
  scene on a stage at the top and the story in a dialog box with a ▶ cursor on the choice, health and mood as
  segmented pixel meters (blinking when low), bevelled pixel buttons, the tab menu with a ▶ marker. Replaces the
  exercise-book look from 0.10.0.
- **Fits every common screen**: the scene's height follows the screen height, so the story and all choices fit
  without scrolling from 1280×720 up; on monitors 1600 px and wider the layout is wider (1360 px) with larger text;
  tablets in portrait (up to 900 px) get the phone layout with the bottom dock. Checked at 1280×720, 1366×768,
  1440×900, 1536×864, 1920×1080, 2560×1440, 1024×768, 768×1024, 375×812, 390×844 and 412×915.
- The menu lost its emoji and the theme toggle (the game has one deliberate night theme).

### Added
- **MIT licence** (`LICENSE`, also in the package metadata): free to use, change and share, provided as is; no
  support is promised. The README and the game menu say so.

## [0.10.0] — 2026-10-29

### Added
- **10 more stories** (`content/stories_more.py`): «Дванадцять годин без світла», «Застряг у ліфті», «Перший
  тиждень» (new job), «Говерла», «Ремонт у ванній», «Бабусин ювілей» and «Пропав пес» (kids too), «Перше
  побачення» (teens), «Черга на кордоні», «Кава з собою». 18 stories in all; new achievements «Підкорив Говерлу»,
  «Знайшов Барона», «Своя кав'ярня». Pricey choices are hidden from pets who can't afford them.

### Changed
- **The browser game has its own look instead of a generic app style**: a squared school exercise book by day
  (ballpoint-blue ink, the red margin line, the adventure written on squared paper in a book serif) and the school
  chalkboard by night (chalk text, chalk-yellow accent); square corners and pressed buttons to match the pixel
  sprites; notebook-style tabs; words instead of emoji in the interface («Лікар», «Казино», «Ще…», «Меню»); stats as
  plain text with tabular numbers instead of pills; no accent bars on rounded cards; the journal tab is «Щоденник».
  On wide screens the scene picture is capped so the story text stays in view.

### Fixed
- A story no longer breaks when a choice's hidden time makes the pet grow up in the middle of a step (the answered
  event was still pending while the age checks ran).

## [0.9.1] — 2026-10-29

### Changed
- **Stories cost less and never push a broke pet into debt**: the car story starts only with 2 500 ₴ of savings and
  its sums are roughly halved (deposit 200, prepayment 800, the car 1 200), rent commission 500, the first donation
  300; pricey choices (prepayment, buying the car, paying the commission, donating) are hidden when the pet can't
  afford them.
- **A small debt no longer kills**: below 0 ₴ a pet stops healing, but debt collectors hurt its health only below
  −1 000 ₴ (`DEBT_SOFT`), and faster below −3 000 ₴ as before. Weak pets used to die from a short dip under zero
  because they could neither heal nor pay the doctor. Debt deaths: balance 7 of 129 over 4 seeds (was 17 of 136),
  the bot's simulation 4 of 20 over 3 seeds (was 11 of 20).

### Fixed
- `test_health_recovers_slowly_and_the_doctor_costs_money` failed after 14:00 (ten ticked hours crossed midnight
  and daily upkeep changed the wallet).

## [0.9.0] — 2026-10-29

### Added
- **Stories — several decisions in a row** (`content/stories.py`): 8 small real-life Ukrainian situations played as
  2–4 decisions without pressing 🎲 again — «Ніч тривоги», «Потяг до Ужгорода», «Авто з OLX», «Весілля в селі»,
  «Збір на пікап», «Довідка з ЦНАПу», «Не та посилка», «Квартира в Києві». Hidden story scores pick one of 2–3
  endings, and the last result lists every decision with «Разом за історію» totals.
- DSL: effect `step="id" | [ids]` (the next step starts at once; a list picks the first whose `req` holds, the last
  is the fallback), effect `sv={...}` and requirement `sv={...}` (story scores), `ev(..., story="Назва")`.
  `Result.next` and `Result.story` tell hosts to show the next step right away and the recap at the end; the
  story being played lives in `Pet.tale`. The validator checks steps, loops and depth (≤ 6).
- Browser game: «📖 Назва · крок N», the previous step's outcome above the next one, the recap in the result card;
  on phones the adventure scrolls so its choices sit right above the bottom dock.

### Fixed
- `test_tournament` was flaky after the longer childhood: the test now grows pets through all of childhood.

## [0.8.1] — 2026-10-29

### Changed
- **Childhood lasts longer**: a kid ages 4 years per game day instead of 7 — about three real days and twice as many
  childhood adventures (≈16 instead of ≈8); a whole life still takes 35–39 real days.
- **Phone layout of the browser game**: a compact pet header (small sprite beside the name), skills and life stats
  folded under «📊 Навички й статус», the four tabs in one row, and a bottom dock with «🎲 Нова пригода» /
  «❗ Вирішити пригоду», 💊 and 🐾 that jumps straight to the adventure; the scene picture has a fixed height so
  every choice fits above the dock. Desktop is unchanged.

### Fixed
- An unanswered adventure the pet has outgrown is dropped (a 17-year-old no longer gets «ріжуться зуби» from the
  baby days): `Pet.age_fits()` re-checks stage, phase and years as the pet ages.

## [0.8.0] — 2026-10-29

### Added
- **31 childhood and youth events** (`content/youth.py`): St Nicholas night, chickenpox, lessons in the school
  shelter, the tooth fairy, the icy sledding hill, the first pocket money, the school play «Котигорошко», chess
  club, fishing with grandpa; for teens — the ID-card photo, a cruel meme in the class chat, the smartwatch cheat,
  the skatepark, the first concert, school president elections, teaching grandma her smartphone, a fake-news
  panic, esports, the exchange trip, tutoring, a sleepover, the basketball team.
- **Childhood echoes**: three choices come back in adulthood — the new kid from Kharkiv offers a job (16 years
  later), the yard HQ reunites by its old password (20 years), the school president is asked to run for council.

### Changed
- Events written for the pet's current life phase (`req phase=`) come up twice as often, so kids and teens live
  kid and teen stories instead of generic ones.

## [0.7.1] — 2026-10-29

### Changed
- **Only risky choices kill**: a choice that leaves health at 0 kills only if it took at least `LETHAL_HIT = 30`
  health at once; smaller hits (one more episode, a toothache) leave the pet at 1 ❤️ with a warning, and random
  tails never kill.
- **Every stat is named**: the card shows «❤️ здоров'я 80 · 😊 настрій 65», «💪сила 13 🧠розум 12…», life stats and
  traits with their names; the browser game labels the bars and stat chips too (and the bar grid fits the numbers).

## [0.7.0] — 2026-10-29

### Added
- **Life phases** (`engine.PHASES`, `Pet.phase()`, `req=dict(phase=…)`): childhood 0–12, youth 12–18, young
  adulthood 18–30, maturity 30–60, old age 60+. The card shows the phase instead of the stage.
- **33 events by age** (`ages.py`): a childhood dream (`dream_seed` makes the dream's quest come sooner), the
  first class, a summer in the village, selling apples; driving school, camouflage nets, a hackathon, streaming;
  roommates, the wedding summer, **the quarter-life crisis (24–30)** with four branches (travel, therapy, IT
  courses, back to the parents); the parents' chat, a bad back, **the midlife crisis (40–50)** with four branches
  (motorbike, garage band, Ironman, garlic in the village); a smartphone that turns a grandparent into a blogger,
  the university of the third age, romance in a sanatorium, nets with the neighbours.

### Changed
- The old «Криза середнього віку» event comes only at 38–55, not to every adult.

### Fixed
- The card game with Death and the genie's «eternal youth» said «днів» but added 20–38 years (left over from
  day-based ages): now +10 / +15 / −5 / +8 years, as the text says.

## [0.6.1] — 2026-10-29

### Fixed
- A failed dream step could come back after every few adventures (a weak pet repeated `dr_drone_2` endlessly):
  every follow-up is scheduled at most `FOLLOWUP_MAX = 3` times per life, and dream retries wait ≥ 2 years.
- The fair world event no longer uses an ethnic stereotype («ворожка з картами»).

## [0.6.0] — 2026-10-29

### Changed
- **Decisions cost life time again, hidden from the player**: `Choice.time` / `Event.time`, `dsl.infer_time`,
  module bases and `CHOICE_TIME` are back, but `Pet.button()` shows no time and outcomes add no «⏳» note.
  `Result.time` tells hosts how many years a decision took (to pace their world); `Pet.spend()` charges hidden
  time for actions — casino (1d/3d/1w), job interview (2w), doctor (1w). Jail and hospital eat years again.
  The clock is slower (`YEARS_PER_DAY` 7/2/1.4/1.4): a life is ~86 years ≈ 38 days in the bot.
- **Health matters**: natural recovery is slow (`HEAL_PER_H = 0.3`, faster in a good mood); health at 0 after a
  choice kills («не пережив пригоду «…»»); the doctor (💊) costs `HEAL_PRICE` 150 ₴ for adults.
- **Sandbox / browser game: no time button.** The egg has a one-time «🐣 Вилупити» (`hatch` action); every action
  moves the world on by the life time it cost (`Sandbox._pass`); your own pets never live without you.

### Added
- **Temperament perks** (`persona.PERKS`, `Pet.perk()`, `perk_text()`): base-stat modifiers for all 36
  temperaments, counted in every check; in-character choices get +8, come up more often, feed the lean trait more
  and are marked 🎭 on buttons («🎭 конспіролог: у своїй стихії» in the result).
- **Dreams are goals** (`persona.GOALS`, `req=dict(goal=…)`, `Pet.goal_step()`, `goal_text()`): 12 dreams, each
  with a three-step quest (36 events in `dreams.py`), retries after failures, «Мрія збулася» achievement, a life
  title and a summary line. Old pets get a goal on load.
- **11 health events** (`health.py`): tooth, check-up, gym, Truskavets, a roof at sunset, an e-scooter, running,
  sleep, blood pressure, blood donation, appendicitis.
- 12 пригод у трьох арках: тривога в коридорі й сусіди, грибний ліс (лісовик, луна), різдвяні колядники
  (`arcs_week_20261029.py`, перший тижневий PR).
- Balance: `dream_share` target (25–85% of lives fulfil the dream); event deaths up to 25%.

## [0.5.0] — 2026-10-28

### Changed
- **Decisions cost no life time again** (no labels, no inference; `Pet.button()` returns the plain label;
  `Choice.time`/`Event.time` removed). The clock ages pets: a life is ~80 years ≈ 30 real days. Story outcomes
  may still skip years (`o(..., time="5y")`). The casino costs no time; `CASINO` tuples lost the time field.
- **Energy is automatic** like food and sleep (`EVENT_ENERGY = 0`); the card shows only ❤️ and 😊. Hosts pace
  manual adventures with their own cooldowns.

### Added
- 🐦 **Bird**, the 7th species: crest / parrot crest, beak / hooked beak, feather fan / swallow tail, wings,
  three-toed feet; sparrow, tit, canary, robin, parrot, pigeon, crow and bullfinch colours; 🐦 Політ battle
  passive (+12% dodge, fast); names; 6 bird events; a twist can turn a pet into a bird.
- **92 new events as branching life arcs** (`arcs.py`, `arcs_adult.py`, `arcs_soul.py`): every choice of a root
  event schedules its own consequence, some chain further — the drawing on the wallpaper, the music school, the
  school bully, the love note, the olympiad, the stray puppy, the time capsule, flooding the neighbours, the found
  wallet, a loan to a friend, the ОСББ chair, a car from Lithuania, grandma's recipe, great-grandpa's house, fraud
  at work, the stairwell generator, the bench committee, a charity run, fortune tellers, the домовик, Andriy's
  Eve, prophetic dreams, grandpa's telescope, switching to Ukrainian, grandma's vyshyvanka, the veteran next
  door, the drone jar. 478 events / 1598 choices in total.

## [0.4.0] — 2026-10-28

### Changed
- **Decisions weigh more, the clock less.** Choices without a hand-set `time` get one computed from what they
  do (`dsl.infer_time`: studying, a job, moving, a serious relationship, a story step, skills learned, money
  earned), so options within an event differ (events where every choice costs the same: 328 → ~60). Prison and
  hospital cost life time (`jail=48` ≈ 1 year). Adult clock 2.0 → 1.05 years/day: decisions now eat ~35% of a
  life (was ~15%); a life is ~45 real days. Hand-tuned times for the most common everyday events.
- Personality steers what happens: situations where a pet can act in character come up more often.

### Added
- **Consequences:** `then=("fu_id", "2y")` schedules a follow-up event after that much of the pet's life;
  `ev(..., followup=True)` events never fire at random. 21 follow-ups (`content/consequences.py`) for common
  choices — the scam call, «КумКоїн», the kum's wedding, ЦНАП, the socket, the shelter, the TikTok video…
- Life summary: «рішення забрали N років життя» (`counters["dec_years"]`).
- Content pipeline: `scripts/ua_lint.py` (Ukrainian lint over every player-facing string: Russian letters, Latin
  look-alikes, apostrophes, placeholders, «», russisms/surzhyk, typography; strict in CI), `scripts/content_gate.py`
  (all content gates in one command), the `kit-event-writer` skill as a plan → write → gate → review → simulate
  pipeline, a stronger `content-reviewer` agent; balance target `decision_share`.

## [0.3.0] — 2026-10-28

### Changed — the life model (breaking for hosts that show care)
- **Upkeep is automatic.** Food, washing and sleep happen by themselves; adults pay a daily cost of living by
  wealth tier. Debt shows on the sprite (hungry, dirty), brings poverty events and slowly hurts health.
  Pets no longer die of neglect. `care()`/`feed()` still work but are no longer needed (healing is).
- **Age is in years.** `Pet.years`: the clock ages a pet (faster in childhood), and **every decision costs time**
  (`time=` on choices/outcomes, module defaults; `Pet.button()` shows it: «Вступити в КПІ · 4 р.»). A life is
  ~75–90 years ≈ 30 real days; stages at 12/18/60 years; `lifespan` is in years.
- **Life stats with tiers:** 📈 популярність, 🕶 авторитет, 🤝 блат, 📊 фінграмотність, ✨ привабливість (0–100) and
  💰 wealth tiers. Tiers bring income (ads, «дах», interest, better pay) and risks (raids, NABU, scandals, tax
  checks), are announced, and are recorded in the life summary. Personality in outcomes echoes into them.
- Old pet documents migrate on load (age → years, life stats guessed from skills, traits, job and record).

### Added
- 🎰 Casino: `engine.casino(p, venue, stake, rng)`, venues per wealth tier (`CASINO`, `casino_venues`).
- 47 new events (`content/status.py`): blogging and fame, money and investments, «крипта від кума», street
  authority, connections, style, big life decisions with years, casino; per-choice time on key older events.
- DSL: effects `fame auth blat fin attr time`; requirements `life tier tier_max years`; `dsl.years()`.
- Sandbox: life stats with tier names, casino, time on choice buttons, age in years; care buttons removed.

## [0.2.0] — 2026-10-27

### Added
- Developer tooling: `scripts/balance.py` (headless neighbourhood simulation with balance targets),
  `scripts/content_stats.py` (content map, gaps, dead-end chains, hard checks), `scripts/gen_dsl_docs.py`
  (`docs/DSL.md` generated from code), `scripts/ui_audit.js` (mobile layout audit).
- Docs: `docs/CONTENT_GUIDE.md` (how to write events — Ukrainian reality, language, boundaries, balance),
  `docs/ARCHITECTURE.md`, `docs/INTEGRATION.md`, `CONTRIBUTING.md`.
- Claude Code skills (`.claude/skills/`) for writing events, sprites, balance, playtesting and releases, and a
  content-review agent; GitHub issue/PR templates; CI checks for generated docs and content.
- `unequip` and `noedu` are now documented in the DSL reference.
- Life summary after death: `engine.life_summary()` (title for the life, facts, highlights, family, epitaph) and
  `engine.obituary()` (caption-sized HTML); the dead pet's `card()` and the sandbox show it. `engine.plural()`.
- Pet documents gain `seen` (events lived) and `story` (highlights); old documents load with empty defaults.

### Changed
- Events repeat much less: a pet doesn't get any of its last 40 events (was 12) while something else fits, and
  every earlier time it lived an event cuts that event's weight ×0.3 for the rest of its life. Social events also
  skip what the other pet just lived. Simulation: repeats within a life 24 % → 10 %.
- Sandbox shows the role's name instead of its id.

## [0.1.1] — 2026-10-27

### Fixed
- Sandbox on phones: no horizontal overflow, popups stay on screen, larger touch targets, wrapping rows, 2×2 tabs.
- Tournaments with byes no longer stall; hidden browser tabs no longer freeze animation waits.

## [0.1.0] — 2026-10-27

### Added
- The «Кошеня» pet life-sim as a standalone package: engine, 313 events / 1134 choices in the DSL, 6 species,
  procedural sprites with a chat-unique genome, 8 roles, jobs and economy, battles and tournaments, `MemoryStore`,
  sandbox (aiohttp server and Pyodide browser build on GitHub Pages).

[Unreleased]: https://github.com/ifurs/kit-the-cat/compare/v0.27.1...HEAD
[0.27.1]: https://github.com/ifurs/kit-the-cat/compare/v0.27.0...v0.27.1
[0.27.0]: https://github.com/ifurs/kit-the-cat/compare/v0.26.0...v0.27.0
[0.26.0]: https://github.com/ifurs/kit-the-cat/compare/v0.25.2...v0.26.0
[0.25.2]: https://github.com/ifurs/kit-the-cat/compare/v0.25.1...v0.25.2
[0.25.1]: https://github.com/ifurs/kit-the-cat/compare/v0.25.0...v0.25.1
[0.25.0]: https://github.com/ifurs/kit-the-cat/compare/v0.24.1...v0.25.0
[0.24.1]: https://github.com/ifurs/kit-the-cat/compare/v0.24.0...v0.24.1
[0.24.0]: https://github.com/ifurs/kit-the-cat/compare/v0.23.2...v0.24.0
[0.23.2]: https://github.com/ifurs/kit-the-cat/compare/v0.23.1...v0.23.2
[0.23.1]: https://github.com/ifurs/kit-the-cat/compare/v0.23.0...v0.23.1
[0.23.0]: https://github.com/ifurs/kit-the-cat/compare/v0.22.1...v0.23.0
[0.22.1]: https://github.com/ifurs/kit-the-cat/compare/v0.22.0...v0.22.1
[0.22.0]: https://github.com/ifurs/kit-the-cat/compare/v0.21.0...v0.22.0
[0.21.0]: https://github.com/ifurs/kit-the-cat/compare/v0.20.0...v0.21.0
[0.20.0]: https://github.com/ifurs/kit-the-cat/compare/v0.19.1...v0.20.0
[0.19.1]: https://github.com/ifurs/kit-the-cat/compare/v0.19.0...v0.19.1
[0.19.0]: https://github.com/ifurs/kit-the-cat/compare/v0.18.0...v0.19.0
[0.18.0]: https://github.com/ifurs/kit-the-cat/compare/v0.17.0...v0.18.0
[0.17.0]: https://github.com/ifurs/kit-the-cat/compare/v0.16.0...v0.17.0
[0.16.0]: https://github.com/ifurs/kit-the-cat/compare/v0.15.2...v0.16.0
[0.15.2]: https://github.com/ifurs/kit-the-cat/compare/v0.15.1...v0.15.2
[0.15.1]: https://github.com/ifurs/kit-the-cat/compare/v0.15.0...v0.15.1
[0.15.0]: https://github.com/ifurs/kit-the-cat/compare/v0.14.0...v0.15.0
[0.14.0]: https://github.com/ifurs/kit-the-cat/compare/v0.13.0...v0.14.0
[0.13.0]: https://github.com/ifurs/kit-the-cat/compare/v0.12.1...v0.13.0
[0.12.1]: https://github.com/ifurs/kit-the-cat/compare/v0.12.0...v0.12.1
[0.12.0]: https://github.com/ifurs/kit-the-cat/compare/v0.11.3...v0.12.0
[0.11.3]: https://github.com/ifurs/kit-the-cat/compare/v0.11.2...v0.11.3
[0.11.2]: https://github.com/ifurs/kit-the-cat/compare/v0.11.1...v0.11.2
[0.11.1]: https://github.com/ifurs/kit-the-cat/compare/v0.11.0...v0.11.1
[0.11.0]: https://github.com/ifurs/kit-the-cat/compare/v0.10.0...v0.11.0
[0.10.0]: https://github.com/ifurs/kit-the-cat/compare/v0.9.1...v0.10.0
[0.9.1]: https://github.com/ifurs/kit-the-cat/compare/v0.9.0...v0.9.1
[0.9.0]: https://github.com/ifurs/kit-the-cat/compare/v0.8.1...v0.9.0
[0.8.1]: https://github.com/ifurs/kit-the-cat/compare/v0.8.0...v0.8.1
[0.8.0]: https://github.com/ifurs/kit-the-cat/compare/v0.7.1...v0.8.0
[0.7.1]: https://github.com/ifurs/kit-the-cat/compare/v0.7.0...v0.7.1
[0.7.0]: https://github.com/ifurs/kit-the-cat/compare/v0.6.1...v0.7.0
[0.6.1]: https://github.com/ifurs/kit-the-cat/compare/v0.6.0...v0.6.1
[0.6.0]: https://github.com/ifurs/kit-the-cat/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/ifurs/kit-the-cat/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/ifurs/kit-the-cat/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/ifurs/kit-the-cat/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/ifurs/kit-the-cat/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/ifurs/kit-the-cat/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/ifurs/kit-the-cat/releases/tag/v0.1.0
