# kit-the-cat

Kit the Cat: the pet life-sim of the Ukrainian Telegram bot «Кошеня», as a standalone public package
(`kit_the_cat`). The bot (private repo `koshenyat`) installs it as a dependency; never import bot code here.

## Map
- `engine.py` — Pet (JSON document), years/ageing (decisions cost time), automatic upkeep, life stats with tiers
  (`LIFE`, `MONEY_TIERS`), events, effects, roles, world events, economy, casino, scheduling plan
- `content/` — 360 life events in a tiny DSL (`status.py`: life-stat events); `content/dsl.py` is the contract (KNOWN_FX / KNOWN_REQ) the engine implements;
  `content/cast.py` + `cast_home.py` / `cast_town.py` — the recurring characters (bonds, away/back) and their events;
  `content/species.py` + `species_more.py` / `species_frog.py` — events of one species;
  `content/quests.py` — the characters' quests (series that start for a pet who knows the character)
  `content/social.py` + `social_more.py` — two-pet events (kids, teens, strangers, friends, foes, couples, exes, holidays)
  `content/modern.py` — modern everyday life («Аврора», Threads, ШІ-чат, підписки); `content/family.py` — the age limits
  of parents and grandparents (an event about a living mother closes at 50 years); `content/homes.py` — events about
  an apartment block do not come to a pet that moved away (`nohome`); `content/school.py` — expelled from school, courses, the pet's own business;
  `content/milestones.py` — school, pension, the
  child-grows chain, the price of roles, the closing scene (the engine schedules `dsl.ENGINE_FOLLOWUPS` itself)
- `content/gated.py` — extra choices (a skill or an owned item opens them) appended to existing events by id; locked ones show as 🔒 buttons (`Pet.locked_why`)
- `grammar.py` — declension of pet names into 7 cases (`decline`, `inflect`; `{name_gen}`…) and the `{він|вона}` gender pairs (`pick`); pure stdlib
- `sprites*.py` — procedural pixel art: genome, species, roles, items (fixed + generated), backgrounds, groups
- `art.py` + `assets/` — redrawable art: PNG files that replace what the code draws, one asset at a time (`assets/README.md`); after a change in the sprite code run `scripts/art.py export`
- `card.py` + `cardfont.py` — the life card: a whole life as one PNG (stdlib only: baked bitmap font, pixel icons, zlib
  PNG encoder); `scripts/bake_font.py` regenerates `cardfont.py` from a Spleen BDF file (BSD-2)
- `battle.py` — fighters, battles, tournaments (brackets, Elo)
- `storage.py` — MemoryStore (in-memory, JSON dump/load); hosts may provide their own with the same methods
- `sandbox/` — Sandbox game service, HTTP-free `api.py`, aiohttp `server.py` (`kit-the-cat`), static UI
- `web/` — browser build (Pyodide): `bridge.py` + `index.html`; `scripts/build_web.py`, `scripts/deploy_pages.py`

## Rules
- Core stays dependency-free: stdlib only. Pillow is optional (`images` extra) and imported lazily; aiohttp only in
  `sandbox/server.py`. CI checks the browser bundle imports with `python -I -S`.
- Time zone: `tz.TZ` (zoneinfo, falls back to a built-in Europe/Kyiv rule — Pyodide has no tzdata).
- User-facing text: Ukrainian, no russisms; dark humour OK, no hate by identity; romance only teen+ (couples adult).
- Content uses only dsl.KNOWN_FX / KNOWN_REQ; run `uv run python -m kit_the_cat.content.validate`.
- Public API used by the bot: `engine` (Pet, new_pet, EVENTS, ROLES, WORLD, BUDGET, plan, care, feed, buy, …),
  `sprites` (Look, render_gif, render_png, render_group, frame_canvases), `content.economy` (FOOD, JOBS),
  `battle`. Changing these is a breaking change → bump the version, tag, update the bot's pin.

## Docs and skills
- `docs/ECONOMY.md` — the money model (every sum is read against a day of work, 150 ₴; steps, prices of things, income,
  offline accrual, arena); `scripts/money_lint.py` checks the content against it. Read it before touching any sum.
- `docs/CONTENT_GUIDE.md` — how to write events (tone, Ukrainian, boundaries, difficulty/magnitude tables). Read it
  before writing content. `docs/DSL.md` is generated from code (`scripts/gen_dsl_docs.py`) — never edit by hand.
- `docs/ARCHITECTURE.md`, `docs/INTEGRATION.md` (public API, storage contract), `CONTRIBUTING.md` (versioning),
  `docs/RELEASING.md` (releases come from CI on a merged version-bump PR — `.github/workflows/release.yml`; never tag by hand).
- Skills in `.claude/skills/`: `kit-event-writer`, `kit-sprite-artist`, `kit-balance`, `kit-playtest`,
  `kit-release`. Agent `.claude/agents/content-reviewer.md` reviews language and boundaries.
- Content pipeline: `scripts/content_gate.py` runs every content check; `scripts/ua_lint.py` is the Ukrainian lint
  (strict in CI); the `content-reviewer` agent does the human-level language review.
- Tools: `scripts/integrity_audit.py` (do stories agree with the pet — age, job, children — and not repeat; `--static` is instant), `scripts/case_scan.py` (names in the wrong case), `scripts/food_scan.py` (favourite food in the wrong case), `scripts/gender_scan.py` (masculine words about a pet), `scripts/content_stats.py` (gaps, dead ends, hard checks), `scripts/balance.py` (simulation vs targets; reproducible: fixed seed and start date), `scripts/event_coverage.py` (events that can never happen; `--sim --union 12` explains the «never fired» list),
  `scripts/preview.py` (sprite sheets, `--smoke`), `scripts/ui_audit.js` (layout audit in a browser).
- New DSL key = contract in `dsl.py` + its docstring + `engine.apply/meets` + test + regenerate `docs/DSL.md`.
- Every user-visible change goes into `CHANGELOG.md` → Unreleased.

## Check
uv run ruff check src scripts tests web && uv run pytest -q && uv run python -m kit_the_cat.content.validate
uv run python scripts/gen_dsl_docs.py --check && uv run python scripts/content_stats.py --strict
uv run python scripts/ua_lint.py --strict && uv run python scripts/money_lint.py --strict
uv run python scripts/balance.py && uv run python scripts/preview.py --smoke
uv run python scripts/art.py export --check
