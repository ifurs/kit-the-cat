"""Roadmap GG-1…GG-8 (docs/ROADMAP.md): stakes and scars, the consequences line, adoption, chapters, the album as a
goal, the life of the day and the metric hook — and that the bot's old pets live through all of it."""
import asyncio
import json
import random
from pathlib import Path

import pytest

from kit_the_cat import engine as E
from kit_the_cat.content.scars import SCARS
from kit_the_cat.sandbox import api
from kit_the_cat.sandbox.game import Sandbox, key_decision
from kit_the_cat.storage import MemoryStore

FIXTURES = sorted((Path(__file__).parent / "fixtures").glob("pet_v*.json"))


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


# --- GG-1 · stakes and scars ------------------------------------------------------------------------------------
def test_stake_reads_the_worst_failure_and_a_sure_outcome_is_no_stake():
    p = grown()
    bold, movers, boards = (p.stake(c) for c in E.EVENTS["risk_wardrobe"].choices)
    assert bold["level"] == 3 and "🩹" in bold["icons"]
    assert movers == dict(level=0, icons=[])          # one sure outcome: a price, not a stake
    assert boards["level"] == 0
    assert E.out_stake(dict(die="впав")) == {"die": 3}
    assert E.out_stake(dict(jail=48, money=-1500))["jail"] == 2


def test_a_scar_is_a_flag_with_its_follow_up_and_is_capped():
    p = grown()
    note = p.scar("back", random.Random(1))
    assert note == SCARS["back"]["name"] and p.flags["scar_back"] == 30.0
    assert any(f[0] == "fu_scar_back" for f in p.followups)
    assert p.scar("debt") == ""                       # one per life phase
    p.years = 65.0
    assert p.scar("back") == ""                       # never twice the same
    assert p.scar("debt")
    p.counters["scars"] = E.SCAR_MAX
    p.years, p.flags["_scar_ph"] = 70.0, "x"
    assert p.scar("trust") == ""                      # SCAR_MAX per life
    assert p.scars() == ["back", "debt"]
    assert any("Рубці" in f for f in E.life_summary(p)["facts"])


def test_every_scar_has_a_follow_up_that_can_heal_it():
    for sid, s in SCARS.items():
        e = E.EVENTS[s["fu"]]
        assert e.followup and "Пам'ята" in e.text
        heals = [o for c in e.choices for o in c.outs if o.fx.get("unflag") == f"scar_{sid}"]
        assert heals, sid


def test_left_alone_a_pet_never_takes_a_choice_that_can_scar_it():
    rng = random.Random(3)
    p = grown()
    e = E.EVENTS["risk_wardrobe"]
    p.persona["lean"] = "party"   # the bold choice is in its character
    for _ in range(40):
        idx, _ = p.auto_choice(e, None, rng)
        assert p.stake(e.choices[idx])["level"] < 3


def test_three_scars_name_the_life():
    p = grown()
    p.counters["scars"] = E.SCAR_TITLE
    assert "шкереберть" in E.life_summary(p)["title"]


# --- GG-6 · the consequences line -------------------------------------------------------------------------------
def test_key_changes_names_the_biggest_first():
    assert E.key_changes(["😊+5", "❤️-20", "+300 ₴", "🧠+1", "🤬+1"]) == ["❤️ здоров'я −20", "💰 +300 ₴", "🧠 розум +1"]
    assert E.key_changes(["🎭 Ботан: у своїй стихії", "😊+2"]) == []           # nothing big: no line
    assert E.key_changes(["😊+10", "🥚 яйце-спадкоємець"])[0] == "🥚 яйце-спадкоємець"


def test_resolve_fills_the_key_line():
    p = grown()
    res = p.resolve(E.EVENTS["risk_secret"], 1, None, random.Random(1))
    assert res.key and all(" " in k for k in res.key)


# --- GG-4 · adoption --------------------------------------------------------------------------------------------
def test_adoption_gives_an_heir_of_any_species_without_a_partner():
    p = grown()
    assert p.adopt("fox", random.Random(1))
    assert p.children == 1 and p.heir["species"] == "fox" and p.flags["adopted"] == 1
    heir = E.new_pet(1, 1, "x", "cat", [], random.Random(2), predecessor=p)
    assert heir.species == "fox" and heir.gen == 2
    kid = E.new_pet(1, 1, "x", "cat", [], random.Random(1))
    kid.hatch(E.now())
    assert kid.adopt(True) == ""                    # adults only


def test_adoption_does_not_replace_a_waiting_heir():
    p = grown()
    p.heir = dict(p.genes)
    p.adopt("pig", random.Random(1))
    assert p.heir == p.genes and p.children == 1


# --- old saves live through the new features --------------------------------------------------------------------
@pytest.mark.parametrize("path", FIXTURES, ids=lambda x: x.stem)
def test_old_saves_take_stakes_scars_adoption_and_chapters(path, clock):
    data = json.loads(path.read_text(encoding="utf-8"))
    last = max(e[0] for d in data["pets"] for e in d.get("log", []) if isinstance(e, list) and e)
    E.clock = lambda: float(last) + 3600
    rng = random.Random(1)
    from kit_the_cat.sandbox.game import chapter_open
    for d in data["pets"]:
        p = E.Pet.from_dict(d)
        assert p.scars() == []
        for e in list(E.EVENTS.values())[:50]:
            for c in e.choices:
                p.stake(c)
        chapter_open(p)
        assert p.flags["_ch"]["ph"] == p.phase()
        if p.stage >= 3:
            p.scar("back", rng)
            p.adopt(True, rng)
        assert E.life_summary(p, {})
        again = E.Pet.from_dict(json.loads(json.dumps(p.to_dict(), ensure_ascii=False)))
        assert again.to_dict() == p.to_dict()


# --- GG-5 · chapters and key decisions (sandbox) ----------------------------------------------------------------
def test_key_decisions_have_no_auto_button():
    p = grown()
    assert key_decision(p, E.EVENTS["risk_wardrobe"], None)
    assert key_decision(p, E.EVENTS["dr_sea_1"], None) if "dr_sea_1" in E.EVENTS else True
    plain = next(e for e in E.EVENTS.values() if not e.story and not e.id.startswith("dr_")
                 and all(p.stake(c)["level"] < 2 for c in e.choices) and not e.social)
    assert not key_decision(p, plain, None)


def test_a_life_has_chapters_and_a_chapter_can_be_lived_on_autopilot(clock):
    async def go():
        sb = Sandbox(MemoryStore(), seed=11, epoch=1765000000)
        await sb.init()
        await sb.create(1, "cat", "f")
        await sb.hatch(1)
        cards, lived = [], 0
        for _ in range(60):   # how many key decisions a chapter holds depends on the events of the day
            out = await api.dispatch(sb, 1, dict(action="chapter"))
            lived += len(out["lived"])
            if out["result"] and out["result"].get("chapter"):
                cards.append(out["result"]["chapter"])
            p = await sb.pet(1)
            if p.pending:   # a key decision waits for the player
                v = await sb.view(1)
                assert v["pet"]["pending"]["auto"] is False
                await sb.choose(1, v["pet"]["pending"]["choices"][0]["i"])
            if len(cards) >= 2 or not p.alive:
                break
        return cards, lived
    cards, lived = asyncio.run(go())
    assert lived > 5
    assert cards and cards[0]["title"] and cards[0]["next"] and cards[0]["lines"]


# --- GG-3 · the album as a goal ---------------------------------------------------------------------------------
def _grave(goal: str, dream: bool, species: str = "cat", **kw) -> dict:
    life = dict(years=80, species=species, adventures=100, money=1000, goal=goal, dream=dream, ach=[], roles=[], **kw)
    return dict(chat_id=-777, owner_id=1, gen=1, name="X", cause="", died=0, life=life)


def test_species_open_by_dreams_and_lived_species_stay_open(clock):
    sb = Sandbox(MemoryStore(), seed=1, epoch=1765000000, locks=True)
    assert sb.unlocked(1) == {"cat", "dog", "pig"}
    sb.db.graves.append(_grave("sea", True))
    assert "fox" in sb.unlocked(1) and "horse" not in sb.unlocked(1)
    sb.db.graves.append(_grave("mars", False, species="bird"))     # a bird lived before the locks: it stays open
    assert "bird" in sb.unlocked(1)
    assert Sandbox(MemoryStore(), seed=1).unlocked(1) >= {"fox", "horse", "axolotl", "bird"}   # the local sandbox


def test_a_locked_species_cannot_start_and_relics_come_with_new_pets(clock):
    async def go():
        sb = Sandbox(MemoryStore(), seed=1, epoch=1765000000, locks=True)
        await sb.init()
        assert "🔒" in await sb.create(1, "horse")
        sb.db.graves.append(_grave("mars", True))
        await sb.create(1, "fox")
        return await sb.pet(1), sb.album(1, await sb.pet(1))
    p, album = asyncio.run(go())
    assert p.species == "fox" and "spacesuit" in p.items
    assert album["finals"]["of"] == 4 and album["deaths"]["of"] == len(E.DEATH_KINDS) and album["scars"]["of"] == len(SCARS)
    assert all(i["hint"] for i in album["deaths"]["items"] if not i["done"])
    assert album["unseen"] and len(album["unseen"]) <= 3


def test_a_grave_remembers_the_ending_the_death_and_the_scars():
    from kit_the_cat.storage import life_summary
    p = grown(years=40)
    p.scar("debt", random.Random(1))
    p.seen["old_final_love"] = 1
    p.die("впав", random.Random(5), kind="risk")
    s = life_summary(p.to_dict()) if p.state == "dead" else None
    if s:   # a zombie rising (RESURRECT) is not a death
        assert s["final"] == "old_final_love" and s["death"] == "risk" and s["scars"] == ["debt"]
    assert life_summary({})["death"] == "" and life_summary({})["scars"] == []   # an old grave


# --- GG-2 · the life of the day ---------------------------------------------------------------------------------
def test_the_life_of_the_day_is_the_same_for_everybody(clock):
    async def run(date):
        sb = Sandbox(MemoryStore(), daily=date)
        await sb.init()
        await sb.create(1, "cat")
        await sb.hatch(1)
        assert "сусідів нема" in await sb.add_npcs(3)
        ids = []
        for _ in range(25):
            p = await sb.pet(1)
            if not p.alive:
                break
            if not p.pending:
                await sb.adventure(1)
                p = await sb.pet(1)
            if p.pending:
                ids.append(p.pending["id"])
                await sb.choose(1, None)
        p = await sb.pet(1)
        return p.name, p.species, p.gender, ids, await sb.view(1)
    a, b, c = (asyncio.run(run(d)) for d in ("2026-12-14", "2026-12-14", "2026-12-15"))
    assert a[:4] == b[:4] and a[3] != c[3]
    d = a[4]["daily"]
    assert d["label"] == "14.12" and len(d["stars"]) == 5 and d["share"] == ""


def test_the_life_of_the_day_ends_with_stars_to_share(clock):
    from kit_the_cat.sandbox.game import daily_view
    p = grown(years=85)
    p.flags["dream_done"] = 1
    p.counters.update(ok=5, fail=2)
    p.state = "dead"
    v = daily_view("2026-12-14", p)
    assert v["n"] == 4 and "⭐⭐⭐⭐☆" in v["share"] and "14.12" in v["share"]


# --- GG-8 · the metric hook -------------------------------------------------------------------------------------
def test_the_life_hook_and_the_sandbox_counts(clock):
    seen = []
    E.ON_LIFE = lambda kind, p: seen.append(kind)
    try:
        p = grown()
        E.new_pet(1, 1, "x", "cat", [], random.Random(2), predecessor=p)
        E.ON_LIFE = lambda kind, p: 1 / 0          # a broken hook never breaks the game
        grown()
    finally:
        E.ON_LIFE = None
    assert seen[:3] == ["born", "hatched", "heir"]

    async def go():
        sb = Sandbox(MemoryStore(), seed=3, epoch=1765000000)
        await sb.init()
        await sb.create(1, "cat")
        await sb.hatch(1)
        p = await sb.pet(1)
        p.state, p.cause = "dead", "x"
        await sb.save(p)
        await sb.create(1, "dog")
        return (await sb.db.pet_chat(-777))["metrics"]
    m = asyncio.run(go())
    assert m["born"] == 1 and m["died"] == 1 and m["new_after_death"] == 1 and m["died_first"]


# --- GG-7 · arena fixes -----------------------------------------------------------------------------------------
def test_a_bet_on_a_corner_that_does_not_exist_is_refused_before_paying(clock):
    async def go():
        sb = Sandbox(MemoryStore(), seed=1, epoch=1765000000)
        await sb.init()
        await sb.create(1, "cat")
        before = (await sb.pet(1)).money
        msg = await sb.tour_bet(1, "0-0", 2)
        return msg, before, (await sb.pet(1)).money
    msg, before, after = asyncio.run(go())
    assert msg == "Обери, на кого ставиш" and before == after
