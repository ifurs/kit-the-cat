"""Events agree with the pet's life: age ceilings, the job, the couple, no verbatim repeats (the 124-lives review)."""
import random

from kit_the_cat import engine as E


def _pet(owner: int, name: str, stage: int = 3, years: float = 30.0) -> E.Pet:
    p = E.new_pet(1, owner, name, "cat", [], random.Random(owner))
    p.hatch(E.now())
    p.stage, p.years = stage, years
    return p


def _old(owner: int = 1) -> E.Pet:
    return _pet(owner, "Дід", 4, 78.0)


def test_nojob_keeps_an_event_from_those_who_work_there():
    p = _pet(1, "Мурчик")
    assert p.meets(dict(nojob="taxi")) and p.meets(dict(nojob=["it", "blogger"]))   # a jobless pet passes
    p.job = "taxi"
    assert not p.meets(dict(nojob="taxi")) and not p.meets(dict(nojob=["it", "taxi"]))
    assert p.meets(dict(nojob="it"))


def test_a_taxi_driver_is_not_told_to_start_driving_a_taxi():
    p = _pet(1, "Мурчик")
    e = E.EVENTS["arc_car_taxi"]
    assert any(c.label.startswith("Таксувати") for _, c in p.options(e))
    p.job = "taxi"
    assert not any(c.label.startswith("Таксувати") for _, c in p.options(e))


def test_events_for_the_young_do_not_come_in_old_age():
    p = _old()
    p.job = "cook"
    for eid in ("crime_start", "adult_gym", "adult_boss", "adult_corporate", "arc_work_fraud", "st_startup", "bg_meet"):
        assert not p.eligible(E.EVENTS[eid], None), eid
    young = _pet(2, "Мурчик", 3, 30.0)
    young.job = "cook"
    for eid in ("crime_start", "adult_gym", "adult_boss", "adult_corporate", "st_startup"):
        assert young.eligible(E.EVENTS[eid], None), eid


def test_a_small_kid_does_not_run_a_search_party_or_pick_a_university():
    kid = _pet(1, "Мала", 1, 4.0)
    for eid in ("st_dog", "st_jubilee", "st_university_choice"):
        assert not kid.eligible(E.EVENTS[eid], None), eid
    teen = _pet(2, "Школяр", 2, 14.0)
    assert not teen.eligible(E.EVENTS["st_university_choice"], None)
    teen.years = 17.0
    assert teen.eligible(E.EVENTS["st_university_choice"], None)


def test_pan_bohdan_works_in_an_office():
    p = _pet(1, "Мурчик")
    for job, ok in (("cook", False), ("taxi", False), ("atb", False), ("it", True), ("deputy", True)):
        p.job = job
        assert p.eligible(E.EVENTS["bg_meet"], None) is ok, job


def test_nobody_teaches_a_blogger_what_a_smartphone_is():
    a, b = _old(1), _pet(2, "Онука")
    e = E.EVENTS["soc_mentor_phone"]
    assert a.eligible(e, b)
    a.job = "blogger"
    assert not a.eligible(e, b)
    a.job = ""
    assert not a.eligible(e, _old(3))            # the teacher is younger
    assert not E.EVENTS["grand_smartphone"].req["years"][1] > 80


def test_the_last_wish_comes_near_the_end():
    p = _pet(1, "Дід", 4, 62.0)
    assert not p.eligible(E.EVENTS["old_last_wish"], None)
    p.years = 76.0
    assert p.eligible(E.EVENTS["old_last_wish"], None)


def test_a_donated_wallet_is_not_called_a_returned_one():
    donate = next(c for c in E.EVENTS["arc_wallet"].choices if "ЗСУ" in c.label)
    assert donate.outs[0].fx["then"][0] == "arc_wallet_donor"
    assert "повернув" not in E.EVENTS["arc_wallet_donor"].text
    p = _pet(1, "Мурчик")
    before = p.years
    p.resolve(E.EVENTS["arc_wallet"], 1, None, random.Random(1))    # «Гроші собі»: +20 000 ₴ is not five years of work
    assert p.years - before < 0.1


def test_no_dates_on_the_side_for_a_pet_in_a_couple():
    a, b, c = _pet(1, "Мурчик"), _pet(2, "Мурка"), _pet(3, "Хвилька")
    for x, y, st in ((a, b, "partner"), (b, a, "partner"), (a, c, "crush"), (c, a, "crush")):
        x.status[y.pid], x.rel[y.pid] = st, 60
    a.partner, b.partner = b.pid, a.pid
    side = [e.id for e in a.candidates(c)[0] if e.id in E.ROMANCE]
    assert side == [], side
    assert [e.id for e in c.candidates(a)[0] if e.id in E.ROMANCE] == []      # …and nobody dates the taken one
    assert any(e.id in E.ROMANCE for e in a.candidates(b)[0])                 # the couple still has its dates
    assert a.eligible(E.EVENTS["soc_temptation"], _pet(4, "Сусід"))           # the event about temptation says so itself
    a.partner = b.partner = ""
    assert any(e.id in E.ROMANCE for e in a.candidates(c)[0])


def test_a_social_event_does_not_come_twice_by_itself():
    assert E.SOCIAL_LIFE_MAX == 1
    a, b = _pet(1, "Мурчик"), _pet(2, "Мурка")
    rng = random.Random(3)
    lived = []
    for _ in range(60):
        e, other = a.pick_event([b], rng, "")
        if other:
            assert e.id not in lived, e.id
            lived.append(e.id)
            a.lived(e.id)
            a.recent = []                # long ago: only the once-in-a-life rule is left
    assert lived


def test_old_pets_do_not_meet_behind_the_garages_by_chance():
    a, b = _old(1), _old(2)
    assert "_fight" not in [e.id for e in a.candidates(b)[0]]
    assert "_fight" in [e.id for e in a.candidates(b, "fight")[0]] or a.pick_event([b], random.Random(1), "fight")[0]
    x, y = _pet(3, "Мурчик"), _pet(4, "Мурка")
    assert "_fight" in [e.id for e in x.candidates(y)[0]]


def test_a_quantum_pet_slips_past_death_only_so_many_times():
    most = 0
    for seed in range(30):
        p = _pet(1, "Шредінгер")
        p.role = "quantum"
        rng = random.Random(seed)
        for _ in range(200):
            if not p.alive:
                break
            p.die("від цікавості", rng, natural=True)
        assert not p.alive
        most = max(most, p.counters.get("dodged", 0))
    assert most == E.QUANTUM_DODGES


def test_a_dream_step_that_comes_back_says_it_is_another_try():
    p = _pet(1, "Мурчик")
    e = E.EVENTS["dr_drone_2"]
    first = p.event_text(e)
    assert first == p.fmt(e.text)
    p.lived(e.id)
    assert p.event_text(e) == "🔁 Друга спроба. " + first
    p.lived(e.id)
    assert p.event_text(e).startswith("🔁 Ще одна спроба. ")
    other = E.EVENTS["arc_wallet_owner"]
    p.lived(other.id)
    assert p.event_text(other) == p.fmt(other.text)       # only dream steps retry


# --- milestones ------------------------------------------------------------------------------
def test_nohome_and_the_apartment_block_guard():
    p = _pet(1, "Мурчик")
    assert p.meets(dict(nohome=["mountains", "sea"]))
    p.home = "mountains"
    assert not p.meets(dict(nohome=["mountains", "sea"])) and not p.meets(dict(nohome="mountains"))
    guarded = [e for e in E.EVENTS.values() if "nohome" in e.req]
    assert len(guarded) >= 25 and not any(e.followup for e in guarded)
    assert "nohome" in E.EVENTS["daily_osbb_chat"].req
    assert not p.eligible(E.EVENTS["daily_osbb_chat"], None)      # no ОСББ chat in the Carpathians


def test_a_pet_still_at_work_retires_by_itself():
    p = _pet(1, "Дід", 4, E.RETIRE_YEARS + 0.5)
    p.lifespan, p.job = 95, "cook"
    assert p._age_checks(random.Random(1))
    assert p.job == "" and p.flags.get("retired")
    assert p._base_income(lambda lo, hi: lo)[2] == "pension"
    p.job = "cook"                                                 # the owner may send it back to work: no second farewell
    p._age_checks(random.Random(1))
    assert p.job == "cook"
    robot = _pet(2, "Робот", 3, 80.0)
    robot.role, robot.job, robot.lifespan = "cyborg", "it", 200
    robot._age_checks(random.Random(1))
    assert robot.job == "it"


def test_the_farewell_party_comes_from_sixty_and_retires_the_pet():
    e = E.EVENTS["old_retire"]
    p = _pet(1, "Дід", 4, 61.0)
    assert not p.eligible(e, None)                                 # no job, no farewell
    p.job = "cook"
    assert p.eligible(e, None) and e.once
    retiring = [c for c in e.choices if any(o.fx.get("job") == "" and o.fx.get("flag", {}).get("retired") for o in c.outs)]
    assert retiring
    for c in E.EVENTS["old_retire_again"].choices:                 # the second farewell is the last one
        assert all(o.fx.get("job") == "" and o.fx.get("flag", {}).get("retired") for o in c.outs + c.fail), c.label


def test_the_closing_scene_is_scheduled_before_the_end_and_fits_the_life():
    for setup, want in ((lambda p: p.flags.update(dream_done=1), "old_final_dream"),
                        (lambda p: setattr(p, "children", 2), "old_final_family"),
                        (lambda p: setattr(p, "partner", "1:9:1"), "old_final_love"),
                        (lambda p: None, "old_final")):
        p = _pet(1, "Дід", 4, 80.0)
        p.lifespan = 81.5
        setup(p)
        assert p._age_checks(random.Random(1))
        assert [f[0] for f in p.followups] == [want]
        p._age_checks(random.Random(1))
        assert len(p.followups) == 1                               # once
        e, other = p.pick_event([], random.Random(1))
        assert e.id == want and other is None
        for c in e.choices:
            assert not any("die" in o.fx or "lifespan" in o.fx for o in c.outs + c.fail), (e.id, c.label)
    young = _pet(2, "Мурчик", 3, 40.0)
    young._age_checks(random.Random(1))
    assert not [f for f in young.followups if f[0] in E.FINAL_SCENES]


def test_the_first_step_of_the_dream_is_queued_for_every_life():
    for goal in E.GOALS:
        p = _pet(1, "Мурчик", 3, E.DREAM_FROM)
        p.persona.update(goal=goal, dream=E.GOALS[goal])
        p._age_checks(random.Random(1))
        assert [f[0] for f in p.followups] == [f"dr_{goal}_1"], goal
        p._age_checks(random.Random(1))
        assert len(p.followups) == 1                               # once
        p.years += E.DREAM_WAIT
        e, other = p.pick_event([], random.Random(1))
        assert e.id == f"dr_{goal}_1" and other is None
    started = _pet(1, "Мурчик", 3, E.DREAM_FROM)
    teen = _pet(1, "Мурчик", 2, 15.0)                              # a teen's dream may come by chance, but is not pushed: it fails too often at 15
    teen._age_checks(random.Random(1))
    assert not teen.followups
    started.flags[f"dr_{started.persona['goal']}"] = 1              # the dream is already on its way: nothing to queue
    started._age_checks(random.Random(1))
    assert not started.followups
    old = _pet(1, "Дід", 4, 70.0)
    old._age_checks(random.Random(1))
    assert not old.followups


def test_the_first_child_starts_the_chain_and_every_outcome_continues_it():
    a, b = _pet(1, "Мурчик"), _pet(2, "Мурка")
    a.apply(dict(baby=True), b, random.Random(1))
    for p in (a, b):
        assert [f[0] for f in p.followups] == ["kid_1_word"] and p.followups[0][1] == p.years + E.CHILD_FIRST
    a.apply(dict(baby=True), b, random.Random(1))
    assert len(a.followups) == 1                                   # the chain follows the first child only
    chain = ["kid_1_word", "kid_2_school", "kid_3_teen", "kid_4_leaves", "kid_5_grand"]
    for cur, nxt in zip(chain, chain[1:]):
        e = E.EVENTS[cur]
        assert e.followup and e.req.get("kids") == 1
        for c in e.choices:
            for o in c.outs + c.fail:
                assert o.fx.get("then", ("",))[0] == nxt, (cur, c.label)
    a.years += E.CHILD_FIRST + 0.1
    assert a.pick_event([], random.Random(1))[0].id == "kid_1_word"


def test_no_random_tail_under_a_small_kids_event():
    kid = _pet(1, "Мала", 1, 7.0)
    e = E.EVENTS["baby_bath"] if "baby_bath" in E.EVENTS else next(x for x in E.EVENTS.values() if not x.social and not x.followup)
    rng = random.Random(5)
    for _ in range(300):
        kid.years, kid.health = 7.0, 100
        assert not kid.resolve(e, 0, None, rng).tail


def test_every_role_has_its_price_event():
    for role, eid in (("vampire", "rp_vampire_garlic"), ("angel", "rp_angel_temptation"), ("werewolf", "rp_werewolf_moon"),
                      ("demon", "rp_demon_contract"), ("cyborg", "rp_cyborg_update"), ("alien", "rp_alien_papers"),
                      ("zombie", "rp_zombie_smell"), ("quantum", "rp_quantum_queue")):
        assert E.EVENTS[eid].req.get("role") == role, eid
    assert any(o.fx.get("role") == "" for c in E.EVENTS["rp_angel_temptation"].choices for o in c.outs + c.fail)


def test_age_milestones_come_first_in_line():
    kid = _pet(1, "Мала", 1, 6.3)
    kid._age_checks(random.Random(1))
    assert kid.pick_event([], random.Random(1))[0].id == "ms_first_class"
    kid._age_checks(random.Random(1))
    assert not kid.followups                                       # once
    teen = _pet(2, "Школяр", 2, 17.5)
    teen._age_checks(random.Random(1))
    got = []
    for _ in range(2):
        e, _o = teen.pick_event([], random.Random(1))
        got.append(e.id)
        teen.lived(e.id)
        teen.flags[f"seen_{e.id}"] = 1
    assert got == ["ms_graduation", "st_university_choice"]
    old = _pet(3, "Дід", 4, 61.5)
    old._age_checks(random.Random(1))
    assert old.pick_event([], random.Random(1))[0].id != "old_retire"   # no job: the farewell waits
    old.job = "cook"
    assert old.pick_event([], random.Random(1))[0].id == "old_retire"
    for mid, at, wait in E.AGE_MILESTONES:
        assert mid in E.EVENTS and E.EVENTS[mid].once, mid


def test_a_pensioner_is_not_offered_a_job_hunt():
    p = _pet(1, "Дід", 4, 70.0)
    assert p.eligible(E.EVENTS["adult_job_hunt"], None)
    p.flags["retired"] = 1
    for eid in ("adult_job_hunt", "hire_night_guard", "hire_exorcist"):
        assert "retired" in E.EVENTS[eid].req["noflag"], eid
    assert not p.eligible(E.EVENTS["adult_job_hunt"], None)


# --- the witch -------------------------------------------------------------------------------
def test_the_witch_lifts_a_role_for_a_kind_pet_at_the_model_price():
    p = _pet(1, "Мурчик")
    p.money = 2000
    assert E.witch_services(p) == []                               # nothing to lift
    p.set_role("vampire")
    (s,) = E.witch_services(p)
    assert s["id"] == "role" and s["ok"] and s["price"] == E.WITCH["role"][1]
    text, notes = E.witch(p, "role", random.Random(1))
    assert p.role == "" and p.money < 2000 - E.WITCH["role"][1] + 200 and "вже не" in " ".join(notes) and text
    p.set_role("demon")
    p.money = 10
    assert not E.witch_services(p)[0]["ok"] and isinstance(E.witch(p, "role", random.Random(1)), str) and p.role == "demon"


def test_the_witch_sends_an_unkind_pet_to_do_good_first():
    p = _pet(1, "Мурчик")
    p.money, p.traits = 5000, {"toxic": 20, "dark": 5, "love": 2}
    p.set_role("vampire")
    assert E.unkind(p)
    r = E.witch(p, "role", random.Random(1))
    assert isinstance(r, str) and "Допоможи трьом" in r and p.flags["penance"] == E.PENANCE and p.role == "vampire"
    assert "Ще 3" in E.witch(p, "role", random.Random(1))    # she repeats herself and takes no money
    assert p.money == 5000 and "добрі справи" in E.witch_services(p)[0]["why"]
    kind = next(e for e in E.EVENTS.values() if not e.social and not e.followup and p.meets(e.req)
                and any(c.auto == "love" and not c.check and all(o.fx.get("love", 0) > 0 and "die" not in o.fx for o in c.outs)
                        for c in e.choices))
    plain = [E.REPEAT_DECAY ** 0 for _ in range(1)]
    cands, ws = p.candidates(None)
    w_with = dict(zip([e.id for e in cands], ws))[kind.id]
    saved = p.flags.pop("penance")
    cands, ws = p.candidates(None)
    assert w_with == dict(zip([e.id for e in cands], ws))[kind.id] * E.PENANCE_BOOST and plain
    p.flags["penance"] = saved
    idx = next(i for i, c in enumerate(kind.choices) if c.auto == "love" and not c.check
               and all(o.fx.get("love", 0) > 0 and "die" not in o.fx for o in c.outs))
    for left in (2, 1):
        res = p.resolve(kind, idx, None, random.Random(1))
        assert p.flags["penance"] == left and any("добра справа" in n for n in res.notes)
    p.resolve(kind, idx, None, random.Random(1))
    assert "penance" not in p.flags and p.flags.get("absolved")
    p.money = 5000
    assert not isinstance(E.witch(p, "role", random.Random(1)), str) and p.role == "" and "absolved" not in p.flags


def test_the_witch_gives_the_own_body_back_after_a_swap():
    a, b = _pet(1, "Мурчик"), _pet(2, "Мурка")
    a.money = 3000
    mine = dict(a.genes)
    a.apply(dict(swap_genes=True), b, random.Random(1))
    assert a.genes != mine and [s["id"] for s in E.witch_services(a)] == ["body"]
    E.witch(a, "body", random.Random(1))
    assert a.genes == mine and "_own_body" not in a.flags and not a.swap_with() and E.witch_services(a) == []
    kid = _pet(3, "Мала", 1, 6.0)
    kid.set_role("vampire")
    assert E.witch_services(kid) == []                             # the witch is not for small kids


# --- education and work ----------------------------------------------------------------------
def test_a_diploma_opens_skilled_jobs():
    p = _pet(1, "Мурчик")
    p.skills = {s: 50 for s in E.SKILLS}
    offers = set(E.job_offers(p))
    assert not offers & {"it", "engineer", "lawyer", "teacher", "welder", "doctor", "business"}   # no diploma, no skilled work
    assert {"atb", "cook", "taxi"} <= offers
    for edu, jobs in (("ptu", {"welder"}), ("courses", {"it"}), ("kpi", {"it", "engineer", "teacher"}),
                      ("mohyla", {"lawyer", "teacher"}), ("med", {"doctor"})):
        p.edu = [edu]
        got = set(E.job_offers(p)) & {"it", "engineer", "lawyer", "teacher", "welder", "doctor"}
        assert got == jobs, (edu, got)
    assert p.meets(dict(edu=["kpi", "med"])) and not p.meets(dict(edu=["kpi", "ptu"])) and p.meets(dict(edu="med"))


def test_an_expelled_pet_has_no_graduation_and_no_university():
    p = _pet(1, "Школяр", 2, 17.0)
    for eid in ("ms_graduation", "st_university_choice", "teen_uni"):
        assert p.eligible(E.EVENTS[eid], None), eid
    p.flags["expelled"] = 1
    for eid in ("ms_graduation", "st_university_choice", "teen_uni"):
        assert not p.eligible(E.EVENTS[eid], None), eid


# --- health ----------------------------------------------------------------------------------
def _day(p, rng, days=1):
    t = p.last_tick or E.now()
    for _ in range(days):
        t += 24 * E.hour()
        p.tick(t, rng)


def test_recovery_slows_with_age():
    got = {}
    for stage, years in ((2, 14.0), (3, 30.0), (4, 62.0)):
        p = _pet(1, "Мурчик", stage, years)
        p.lifespan, p.health, p.money, p.last_tick = 200, 40.0, 5000, E.now()
        p.mood = 50
        E_AIL, E.AILMENT = E.AILMENT, {}            # no aches: only the recovery
        try:
            _day(p, random.Random(1))
        finally:
            E.AILMENT = E_AIL
        got[stage] = p.health - 40
    assert got[2] > got[3] > got[4] > 0 and got[3] < got[2] * 0.5, got


def test_age_brings_ailments_and_a_neglected_one_can_be_the_last():
    young = _pet(1, "Мурчик", 3, 25.0)
    young.lifespan, young.money, young.last_tick = 200, 5000, E.now()
    _day(young, random.Random(1), 5)
    assert young.health == 100 and not young.flags.get("_ailing")       # nothing aches before forty
    old = _pet(2, "Дід", 4, 62.0)
    old.lifespan, old.money, old.last_tick = 200, 5000, E.now()
    rng = random.Random(1)
    lows = []
    for _ in range(40):
        _day(old, rng)
        lows.append(old.health)
        if not old.alive:
            break
    assert min(lows) < 60 and any("🤒" in x[2] for x in old.log)
    assert not old.alive and "до лікаря" in old.cause                     # nobody took it to the doctor
    robot = _pet(3, "Робот", 3, 70.0)
    robot.role, robot.lifespan, robot.money, robot.last_tick = "cyborg", 300, 5000, E.now()
    _day(robot, random.Random(1), 20)
    assert robot.health == 100


def test_a_doctor_keeps_an_old_pet_alive():
    old = _pet(1, "Дід", 4, 62.0)
    old.lifespan, old.money, old.last_tick = 200, 50000, E.now()
    rng = random.Random(1)
    visits = 0
    for _ in range(25):
        _day(old, rng)
        if old.alive and old.health < 40:
            E.care(old, "heal", rng)
            visits += 1
    assert old.alive and visits >= 2


def _yard(p: E.Pet, n: int) -> None:
    """`n` quiet decisions behind bars (pigeon-watching in the yard: no jail, no free in the outcome)."""
    rng = random.Random(7)
    for _ in range(n):
        p.resolve(E.EVENTS["jail_yard"], 0, None, rng)


def test_a_sentence_is_served_in_decisions_and_does_not_eat_years():
    p = _pet(1, "Мурчик")
    p.apply({"jail": 48}, None, random.Random(1))
    assert p.jailed and p.jail_left() == 48 // E.JAIL_STEP
    y0 = p.years
    _yard(p, 48 // E.JAIL_STEP - 1)
    assert p.jailed and p.jail_left() == 1
    _yard(p, 1)
    assert not p.jailed
    assert p.years - y0 <= 48 / E.JAIL_STEP * E.JAIL_TIME + 1e-9   # the sentence years were charged at once


def test_the_wait_for_an_adventure_counts_as_served_time(monkeypatch):
    p = _pet(1, "Мурчик")
    p.apply({"jail": 24}, None, random.Random(1))
    t0 = E.now()
    monkeypatch.setattr(E, "clock", lambda: t0 + 8 * E.hour())      # the adventure came 8 h into the sentence
    _yard(p, 1)
    assert p.jailed and abs((p.jail_until - E.now()) / E.hour() - 12) < 1e-6   # 8 h waited + 4 h more, not 8 + 12
    assert p.jail_left() == 1                                       # the second adventure still happens behind bars
    monkeypatch.setattr(E, "clock", lambda: t0 + 16 * E.hour())
    assert p.jailed                                                 # (before: free at 12 h, with one adventure seen)
    _yard(p, 1)
    assert not p.jailed and "_jail_at" not in p.flags


def test_release_leaves_a_record_and_queues_the_release_scene():
    p = _pet(1, "Мурчик")
    p.apply({"jail": 24}, None, random.Random(1))
    assert [f[0] for f in p.followups] == [E.JAIL_START[0]]        # the first day: the court by video link
    p.followups = []
    _yard(p, 2)
    assert not p.jailed and p.flags["record"] == 1 and p.meets(dict(flag="record"))
    assert [f[0] for f in p.followups if not f[0].startswith("dr_")] == ["jail_out_gate"]
    e, _ = p.pick_event([], random.Random(2))
    assert e.id == "jail_out_gate"


def test_a_night_in_a_cell_is_not_a_record():
    p = _pet(1, "Мурчик")
    p.apply({"jail": 12}, None, random.Random(1))
    _yard(p, 1)
    assert not p.jailed and not p.flags.get("record") and not [f for f in p.followups if not f[0].startswith("dr_")]


def test_a_minor_is_put_on_the_list_instead_of_jail():
    p = _pet(1, "Мурчик", stage=2, years=15.0)
    p.apply({"jail": 48}, None, random.Random(1))
    assert not p.jailed and p.flags["oblik"] == 1 and not p.flags.get("jailed_times")


def test_good_behaviour_shortens_the_sentence_and_extensions_are_not_new_convictions():
    p = _pet(1, "Мурчик")
    p.apply({"jail": 48}, None, random.Random(1))
    p.apply({"jail": -24}, None, random.Random(1))
    assert p.jail_left() == 2
    p.apply({"jail": 24}, None, random.Random(1))
    assert p.jail_left() == 4 and p.flags["jailed_times"] == 1


def test_cellmates_meet_only_each_other():
    a, b, c = _pet(1, "Мурчик"), _pet(2, "Барсик"), _pet(3, "Рудик")
    for p in (a, b):
        p.apply({"jail": 96}, None, random.Random(1))
        p.followups = []
    rng = random.Random(3)
    seen = {getattr(a.pick_event([a, b, c], rng)[1], "pid", None) for _ in range(40)}
    assert c.pid not in seen and b.pid in seen
    assert all(c.pick_event([a, b, c], rng)[1] is None for _ in range(20))
