# Overnight review — ideas that need a decision (2026-12-20)

Found during the overnight bug hunt on `claude/overnight-1220`. The fixes are in that branch and in `CHANGELOG.md`
(Unreleased → Fixed). This file covers what was not changed: each item changes live pets, the public API or game
balance, so it needs a decision first.

## Releasing the fixes

- **The date fix reaches hosts only with a release.** `claude/overnight-1220` is based on `feat/good-game`, which
  has not been released. For the fix to ship without the unreleased good-game work, cherry-pick the `pick_event` and
  `apply(status=…)` change and `tests/test_playtest_fixes.py::test_an_arranged_date_never_crosses_the_age_bracket`
  onto a branch from `v0.26.0` and release it as **0.26.1** (patch: a fix, no API change). The bot already refuses
  such invites on its side.

## Time

- **`game_day()` uses a fixed +3 h offset.** In winter (EET, UTC+2) the game day turns at 23:00 Kyiv time, not at
  midnight. `game_hour()` is right because it uses `kyiv(t).hour`. Using the real offset would move the day number
  back by one for an hour at the switch. `_step` runs `_daily` whenever `d != self.gday`, so a step back gives every
  pet an extra daily payout and an extra ailment roll.
  *Safe path:* first release `if d > self.gday` (no visible change), then switch to the Kyiv date in a later
  release. *Live pets:* they survive. Each pet's game day would shift by up to an hour, once.
- **Catch-up ticks use `now()` instead of the step's own time.** When a pet that has been offline catches up in
  `tick()`, several fields get stamped with the moment of loading instead of the moment in the past they belong to:
  - `_daily` job risk sets `jail_until = max(jail_until, now()) + 24 h`. A pet "caught at work" five game days ago
    is jailed for 24 h from the moment its owner comes back.
  - `die()` sets `died = now()`, so `age_days` and grave dates come out late.
  - `note()` timestamps every journal line with the loading moment.

  Passing the step time (`at`) through `_step` → `_daily` / `die` fixes this. *Live pets:* they survive. Offline
  pets would serve shorter jail time, which is a balance change. Run `scripts/balance.py` before and after.

## Relationships

- **A vampire or zombie bite can take a pet's health to 0** (`chat_daily`: `v._add("health", -12)`). The pet then
  dies on its next step with an unrelated cause («згас від туги й самотності»). A death check right after the
  bite, with its own cause, would fix the text. *Live pets:* unchanged until it happens.
- **A widow(er) can be told the partner "vanished without a trace".** If a host replaces a dead pet with its heir
  before `mourn()` has run, `fix_partners()` no longer finds the partner and writes «друга половинка зникла без
  сліду» instead of widowhood. Hosts could call `mourn()` before saving an heir, or the heir could carry
  `predecessor` so `fix_partners()` can tell.
- **Every fallback in `pick_event` could go through `eligible()`.** The date fallback now checks the age bracket.
  The `_fight` fallback still relies on the pool filter and `meets()` alone. Routing both through one helper would
  stop the next requirement from being missed the same way.

## Public API

- **Dropped pending events and their bets.** `pending` is cleared silently by `die()`, by `_age_checks()` (when an
  event no longer fits the pet's age or jail state) and by `resolve()`. A host that lets people bet on an event (the
  Telegram bot) has to compare `pending` before and after `tick()` to give the stakes back; the bot now does this. A
  `Pet.dropped` list, or a `pending["void"]` the host consumes, would make this explicit. It is an API addition, so
  it needs a minor version.
