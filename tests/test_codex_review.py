"""Roadmap GG-9: the Codex review of the good-game branch. Each test failed before its fix."""
import asyncio
import json
import random
import sys
from pathlib import Path

import pytest

from kit_the_cat import engine as E
from kit_the_cat.content.dsl import ch, o
from kit_the_cat.sandbox import api
from kit_the_cat.sandbox.game import NPC_BASE, SANDBOX, Sandbox, key_decision
from kit_the_cat.storage import MemoryStore

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "web")]
DAY = "2026-12-14"


def grown(seed: int = 1, years: float = 30.0) -> E.Pet:
    p = E.new_pet(1, 1, "x", "cat", [], random.Random(seed))
    p.hatch(E.now())
    p.years, p.stage = years, 3
    return p


@pytest.fixture
def clock():
    old = E.clock
    yield
    E.clock = old


# --- 4 · a sure lethal outcome and the critical failure are stakes ---------------------------------------------
def test_a_sure_outcome_that_can_kill_is_a_stake_and_autopilot_avoids_it():
    p = grown()
    p.persona["lean"] = "glutton"          # the tincture is in its character
    p.health = 30.0
    e = E.EVENTS["hl_appendix"]
    tincture = next(i for i, c in enumerate(e.choices) if c.auto == "glutton")
    assert e.choices[tincture].outs[0].fx["health"] <= -E.LETHAL_HIT
    assert p.stake(e.choices[tincture])["level"] == 3 and "❤️" in p.stake(e.choices[tincture])["icons"]
    rng = random.Random(5)
    for _ in range(60):
        idx, _ = p.auto_choice(e, None, rng)
        assert idx != tincture


def test_a_critical_failure_that_would_kill_is_a_stake():
    c = ch("Ризикнути", o("Вийшло."), check=("str", 50), fail=[o("Не вийшло.", health=-E.LETHAL_HIT + E.CRIT_FAIL_HEALTH)])
    assert grown().stake(c)["level"] == 3       # −20 on a failure, −30 on a natural 1
    mild = ch("Спробувати", o("Вийшло."), check=("str", 50))
    assert grown().stake(mild)["level"] == 0   # the default failure stays harmless, even on a 1


def test_a_sure_price_is_still_no_stake():
    p = grown()
    assert p.stake(ch("Заплатити", o("Заплачено.", money=-400)))["level"] == 0
    assert p.stake(ch("Купити в кредит", o("Куплено.", credit=-1500)))["level"] == 0


# --- 5 · a loan is a money stake ---------------------------------------------------------------------------------
def test_a_loan_that_can_go_wrong_is_a_money_stake_and_a_key_decision():
    p = grown()
    e = E.EVENTS["adult_credit"]
    crypto = e.choices[1]
    assert any(x.fx.get("credit", 0) <= -3000 for x in crypto.outs)
    s = p.stake(crypto)
    assert s["level"] == 2 and "💸" in s["icons"]
    assert key_decision(p, e, None)
    assert E.out_stake(dict(credit=-600)) == {"money": 1}


# --- 6 · the life of the day has one owner -----------------------------------------------------------------------
def test_the_life_of_the_day_takes_one_player(clock):
    async def go():
        sb = Sandbox(MemoryStore(), daily=DAY)
        await sb.init()
        await sb.create(1, "cat")
        msg = await sb.create(2, "cat")
        return msg, [p.owner_id for p in await sb.pets(tick=False)]
    msg, owners = asyncio.run(go())
    assert owners == [1] and "одне" in msg


def test_the_bridge_plays_the_life_of_the_day_as_the_first_player(clock):
    import bridge

    async def go():
        await bridge.boot("")
        await bridge.daily(DAY, "")
        await bridge.call("do", 2, json.dumps({"action": "create", "x": "cat"}))
        st = json.loads(await bridge.call("state", 3))
        await bridge.dynasty()
        return st
    st = asyncio.run(go())
    assert st["owner"] == 1 and st["pet"] and [x["owner"] for x in st["players"]] == [1]


# --- 8 · a death during advance() is counted ---------------------------------------------------------------------
def test_a_death_while_time_passes_stays_in_the_metrics(clock):
    async def go():
        sb = Sandbox(MemoryStore(), seed=3, epoch=1765000000)
        await sb.init()
        await sb.create(1, "cat")
        await sb.hatch(1)
        p = await sb.pet(1)
        p.state, p.cause = "dead", "x"
        await sb.db.save_pets([p.to_dict()])   # dies off-stage: the next save inside advance() counts it
        await sb.advance(2)
        st = await sb.db.pet_chat(SANDBOX)
        return st.get("metrics", {}), (await sb.pet(1, tick=False)).flags.get("_m_died")
    m, flag = asyncio.run(go())
    assert flag == 1 and m.get("died") == 1 and m.get("born") == 1


# --- 10 · the matchmaker's introduction reaches the chapter recap ------------------------------------------------
def test_the_matchmaker_line_goes_into_the_chapter_recap(clock):
    async def go():
        sb = Sandbox(MemoryStore(), seed=7, epoch=1765000000)
        await sb.init()
        await sb.create(1, "cat", "f")
        await sb.hatch(1)
        p = await sb.pet(1)
        p.years, p.stage = 30.0, 3
        await sb.save(p)
        for _ in range(8):
            out = await api.dispatch(sb, 1, dict(action="chapter"))
            if any("Баба Галя" in x for x in out["lived"]):
                return out["lived"], True
            p = await sb.pet(1)
            if p.pending:
                await sb.choose(1, None)
        return [], (await sb.pet(1, tick=False)).flags.get("_matched")
    lived, matched = asyncio.run(go())
    assert matched and any("Баба Галя" in x for x in lived)


# --- 11 · a healed scar stays in the life story ------------------------------------------------------------------
def test_a_scar_is_in_the_story_and_stays_there_after_healing():
    p = grown()
    assert p.scar("back", random.Random(1))
    p.flags.pop("scar_back")                # healed by its follow-up (unflag=)
    story = E.life_summary(p)["story"]
    assert p.scars() == [] and any("рубець" in x for x in story)


# --- 12 · an adopted heir is not «від пари» ----------------------------------------------------------------------
def test_an_adopted_heir_is_called_adopted(clock):
    p = grown()
    p.adopt("fox", random.Random(1))
    p.state, p.cause = "dead", "x"
    assert "від пари" not in E.card(p, {}) and "прийомн" in E.card(p, {})
    q = grown(2)
    q.heir = dict(q.genes)                  # an old save: an heir from a couple, no flag
    q.state, q.cause = "dead", "x"
    assert "від пари" in E.card(q, {})

    async def go():
        sb = Sandbox(MemoryStore(), seed=1, epoch=1765000000)
        await sb.init()
        await sb.create(1, "cat")
        await sb.hatch(1)
        x = await sb.pet(1)
        x.years, x.stage = 30.0, 3
        x.adopt("pig", random.Random(1))
        x.state, x.cause = "dead", "x"
        await sb.save(x)
        return (await sb.view(1))["pet"]
    v = asyncio.run(go())
    assert v["heir"] and v["heir_from"] == "adopt"


def test_a_baby_after_an_adoption_makes_the_heir_from_the_pair():
    a, b = grown(1), grown(2)
    a.adopt("fox", random.Random(1))
    a.apply(dict(baby=True), b, random.Random(1))
    a.state, a.cause = "dead", "x"
    assert "від пари" in E.card(a, {})


# --- 1, 2, 3, 7 · the browser bridge keeps the dynasty and the life of the day apart -----------------------------
def _with_pet(text: str) -> bool:
    return bool(json.loads(text)["pets"])


def test_boot_never_takes_a_life_of_the_day_for_the_dynasty(clock):
    import bridge

    async def go():
        await bridge.boot("")
        await bridge.call("do", 1, json.dumps({"action": "create", "x": "cat"}))
        dyn = bridge.dump()
        await bridge.daily(DAY, "")
        await bridge.call("do", 1, json.dumps({"action": "create", "x": "cat"}))
        day = bridge.dump()
        assert bridge.dump_dynasty() == dyn          # the snapshot takes the dynasty while the day is open
        await bridge.dynasty()
        bridge.DB.load(json.dumps({"v": 1, "pets": {}, "logs": [], "graves": [], "chats": {}, "next_id": 1}))
        ok = await bridge.boot(day, dyn)             # an old snapshot of the day: the dynasty comes from the fallback
        pets = json.loads(bridge.dump())["pets"]
        return ok, pets, bridge.mode()
    ok, pets, mode = asyncio.run(go())
    assert ok and mode == "" and pets and not any(d["flags"].get("daily") for d in pets.values())


def test_import_during_the_life_of_the_day_goes_to_the_dynasty(clock):
    import bridge

    async def go():
        await bridge.boot("")
        await bridge.call("do", 1, json.dumps({"action": "npcs", "x": 2}))
        file = bridge.dump()
        await bridge.daily(DAY, "")
        await bridge.call("do", 1, json.dumps({"action": "create", "x": "cat"}))
        day = bridge.dump()
        assert await bridge.restore(file)
        after = bridge.mode(), bridge.dump_dynasty() == file
        await bridge.daily(DAY, "")
        return after, bridge.dump() == day, await bridge.restore(day)
    (mode, dyn_ok), day_kept, took_day = asyncio.run(go())
    assert mode == "" and dyn_ok, "the import replaces the dynasty and the page is back in it"
    assert day_kept, "the life of the day is untouched"
    assert not took_day, "a life of the day is not a dynasty save"
    asyncio.run(bridge.dynasty())


def test_the_life_of_the_day_survives_a_detour_without_storage(clock):
    import bridge

    async def go():
        await bridge.boot("")
        await bridge.daily(DAY, "")
        await bridge.call("do", 1, json.dumps({"action": "create", "x": "cat"}))
        await bridge.call("do", 1, json.dumps({"action": "hatch"}))
        before = json.loads(await bridge.call("state", 1))["pet"]["name"]
        await bridge.dynasty()
        await bridge.daily(DAY, "")                  # the browser could not keep the save
        after = json.loads(await bridge.call("state", 1))["pet"]
        await bridge.dynasty()
        return before, after
    before, after = asyncio.run(go())
    assert after and after["name"] == before


def test_a_paused_duel_survives_a_daily_detour(clock):
    import bridge

    async def go():
        await bridge.boot("")
        bridge.DB.load(json.dumps({"v": 1, "pets": {}, "logs": [], "graves": [], "chats": {}, "next_id": 1}))
        await bridge.boot("")
        await bridge.call("do", 1, json.dumps({"action": "create", "x": "cat"}))
        await bridge.call("do", 1, json.dumps({"action": "hatch"}))
        await bridge.call("do", 1, json.dumps({"action": "npcs", "x": 2}))
        pets = await bridge.SB.pets(tick=False)
        for p in pets:
            p.years, p.stage = 20.0, 3
        await bridge.SB.save(*pets)
        foe = next(p.owner_id for p in pets if p.owner_id >= NPC_BASE)
        d = json.loads(await bridge.call("do", 1, json.dumps({"action": "spar", "with": foe})))["battle"]
        assert d.get("paused"), d
        offset = bridge.SB.offset
        await bridge.daily(DAY, "")
        await bridge.dynasty()
        clock_back = abs(E.now() - (__import__("time").time() + offset)) < 5
        move = d["moves"][0]["key"]
        r = json.loads(await bridge.call("do", 1, json.dumps({"action": "spar_move", "x": move, "fight": d["fight"]})))
        return r["battle"], clock_back
    r, clock_back = asyncio.run(go())
    assert "error" not in r and clock_back
