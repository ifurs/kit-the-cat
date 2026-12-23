"""The frog: the eighth species. Its eyes sit on top of the head, so everything that hangs on eyes has to follow."""
import random

import pytest

from kit_the_cat import battle as B, engine as E, sprites as S
from kit_the_cat.content.species_frog import FROG
from kit_the_cat.sandbox.game import ORDINAL, SPECIES_UNLOCK

MOODS = ("happy", "ok", "sad", "sick", "sleep", "dead", "angry")


def frog(seed: int = 1, **genes) -> S.Genome:
    g = S.random_genome("frog", random.Random(seed), 0)
    for k, v in genes.items():
        setattr(g, k, v)
    return g


def px(lk: S.Look, f: int = 0) -> dict:
    return S.pet_layer(lk, f)[0].px


def test_new_gene_values_stand_after_the_old_ones():
    """dna_code() prints positions: a value added in the middle would rename every pet that already lives."""
    for gene, last_old in (("ears", "devil"), ("tail", "devil_tail"), ("face", "heart_nose")):
        names = list(S.GENES[gene])
        assert all(not n.startswith("frog") and n != "tadpole" for n in names[:names.index(last_old) + 1]), gene
    assert S.SPECIES[-1] == "frog"
    assert S.dna_code(frog())[0] != S.dna_code(S.random_genome("fox", random.Random(1)))[0]


@pytest.mark.parametrize("stage", (1, 2, 3, 4))
def test_every_mood_and_role_draws_and_differs(stage):
    seen = {mood: px(S.Look(genes=frog(eyes="dot"), stage=stage, mood=mood)) for mood in MOODS}
    assert len({tuple(sorted(p.items())) for p in seen.values()}) == len(MOODS)
    plain = seen["ok"]
    for role in S.ROLES:
        f = 1 if role == "quantum" else 0   # a ghost on every second frame
        assert px(S.Look(genes=frog(eyes="dot"), stage=stage, mood="ok", role=role), f) != (px(
            S.Look(genes=frog(eyes="dot"), stage=stage, mood="ok"), 1) if f else plain), role


def test_a_tadpole_tail_drops_off_when_the_frog_grows_up():
    baby, plain = frog(tail="frog_none"), frog(tail="tadpole")
    assert px(S.Look(genes=baby, stage=1)) == px(S.Look(genes=plain, stage=1))
    assert px(S.Look(genes=baby, stage=2)) != px(S.Look(genes=plain, stage=2))


@pytest.mark.parametrize("item", ("sunglasses", "nerd", "vr", "monocle", "eyepatch"))
def test_glasses_sit_on_the_eyes_and_hats_above_them(item):
    g = frog(eyes="dot", ears="frog_eyes", mark="none", extra="none", pattern="none")
    _, body = S.pet_layer(S.Look(genes=g, stage=3), 0)
    ey = S._high_eye(body.head, body.ex, 1)[1]
    bare = px(S.Look(genes=g, stage=3))
    worn = {q for q, c in px(S.Look(genes=g, stage=3, items=[item])).items() if bare.get(q) != c}
    assert worn and min(y for _, y in worn) <= ey, item


def test_hats_leave_the_eyes_open():
    g = frog(eyes="dot", ears="frog_eyes", mark="none", extra="none", pattern="none")
    _, body = S.pet_layer(S.Look(genes=g, stage=3), 0)
    for item in ("helmet", "beanie", "cowboy", "wizard", "crown", "chef"):
        layer = px(S.Look(genes=g, stage=3, items=[item]))
        for s in (-1, 1):
            assert layer[S._high_eye(body.head, body.ex, s)] == S.BLACK, item


def test_frog_parts_are_inherited():
    a, b = frog(3), S.random_genome("cat", random.Random(4), 0)
    kids = [S.breed(a, b, random.Random(i), 0) for i in range(60)]
    assert {k.species for k in kids} == {"frog", "cat"}
    assert any(k.species == "cat" and k.ears in S._HIGH_EYES for k in kids)
    assert any(k.species == "frog" and k.ears not in S._HIGH_EYES for k in kids)
    for k in kids[:12]:
        assert px(S.Look(genes=k, stage=3))


def test_an_old_pet_can_become_a_frog():
    p = E.new_pet(1, 1, "x", "fox", [], random.Random(1))
    assert p.transform("frog", random.Random(1)) and p.genome.ears in S._HIGH_EYES and p.genome.face in S._FROG_FACES
    assert E.species_name("frog") == "Жабка" and E.SPECIES_EMOJI["frog"] == "🐸"


def test_adventures_of_its_own_for_every_age():
    roots = [e for e in FROG if not e.followup]
    assert len(roots) >= 12 and all(e.req["species"] == "frog" for e in roots)
    p = E.new_pet(1, 1, "x", "frog", [], random.Random(1))
    p.hatch(E.now())
    for stage, years in ((1, 5), (2, 15), (3, 30), (4, 70)):
        p.stage, p.years = stage, years
        assert sum(p.eligible(e, None, fresh=False) for e in roots) >= 3, stage


def test_it_opens_with_the_fifth_dream():
    assert dict(SPECIES_UNLOCK)["frog"] == 5 and ORDINAL[5] == "п'ята"


def test_the_sticky_tongue_weakens_and_costs_other_fights_no_dice():
    def fighter(sp):
        p = E.new_pet(1, 1, "x", sp, [], random.Random(1))
        p.stage, p.traits = 3, {}
        return B.Fighter.of(p)
    a, b = fighter("frog"), fighter("cat")
    rng = random.Random(1)
    assert any(B._stick(a, b, rng) for _ in range(20)) and b.weak == 2
    assert not B._stick(a, b, rng), "one tongue at a time"
    state = rng.getstate()
    assert B._stick(b, a, rng) == "" and rng.getstate() == state


def test_the_start_screen_draws_every_species_and_the_shadow_of_a_locked_one():
    from kit_the_cat.sandbox.game import PORTRAIT, SHADOW, SHADOW_BG, Sandbox
    seen = set()
    for sp in S.SPECIES:
        cv, dark = Sandbox.species_canvas(sp), Sandbox.species_canvas(sp, locked=True)
        assert (cv.w, cv.h) == (PORTRAIT, PORTRAIT) and len(cv.px) == len(dark.px) == PORTRAIT ** 2
        assert set(dark.px.values()) == {SHADOW, SHADOW_BG}
        assert cv.px == Sandbox.species_canvas(sp).px, "the same picture every time"
        seen.add(frozenset(q for q, c in dark.px.items() if c == SHADOW))
    assert len(seen) == len(S.SPECIES), "every shadow is its own"
    assert Sandbox.species_canvas("dragon") is None
