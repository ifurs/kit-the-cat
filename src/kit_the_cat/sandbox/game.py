"""Sandbox: the pet game without Telegram. Same engine, content and sprites; plus NPCs.

One sandbox "chat" (SANDBOX) holds your pets (owners 1..9, switch between them to play as different people)
and NPC neighbours (owners ≥ 100) that live on their own. Time is game time: engine.clock = real time + offset.
There is no time button: every action costs hidden life time (engine), and the world moves on by a matching
amount (`_pass`): salaries, NPC lives, holidays by date, world events. Only the egg has a one-time «🐣 Вилупити».
"""
import asyncio
import random
import secrets
import time
import zlib
from collections import OrderedDict
from dataclasses import asdict, replace
from datetime import datetime

from .. import battle as B
from .. import card
from .. import engine as E
from .. import sprites
from ..grammar import inflect
from ..content.economy import FOOD, JOBS
from ..storage import MemoryStore, life_summary
from ..tz import TZ

SANDBOX = -777
FIGHT_TTL, FIGHT_CAP = 600, 32   # an unfinished duel waits this long (s) / at most this many of them
NPC_BASE = 100
MOODS = ("happy", "sad")  # the face after a decision worked out or didn't
# between adventures, by age: {name} and the {він|вона} pairs go through Pet.fmt
IDLE = {
    "kid": ["{name} будує фортецю з подушок. Фортеці бракує ворога.", "{name} питає «чому» вже двадцятий раз. Час для пригоди.",
            "{name} {знайшов|знайшла} палицю. Це найкраща палиця у світі.", "{name} нудьгує. Час для пригоди."],
    "teen": ["{name} лежить і дивиться в стелю. Стеля мовчить.", "{name} гортає стрічку. Нічого нового, крім реклами.",
             "{name} {сказав|сказала}, що все нудно. Перевіримо.", "{name} нудьгує. Час для пригоди."],
    "young": ["{name} {поставив|поставила} чайник і чекає, поки життя почне робити хоч щось.", "У {name_gen} вільна хвилина. Підозріло.",
              "{name} перевіряє телефон утретє за хвилину. Нічого нового.", "{name} нудьгує. Час для пригоди."],
    "middle": ["{name} {поставив|поставила} чайник і чекає, поки життя почне робити хоч щось.", "У {name_gen} вільна хвилина. Підозріло.",
               "{name} дивиться у вікно. Там щось відбувається без {name_gen}.", "{name} нудьгує. Час для пригоди."],
    "grand": ["{name} сидить на лавці й оцінює перехожих. Перехожі не проходять.", "{name} розв'язує кросворд. Слово із семи літер: «пригода».",
              "{name} {згадав|згадала} молодість. Час додати ще спогадів.", "{name} нудьгує. Час для пригоди."],
}
HUMANS = {1: "Ти", 2: "Друг", 3: "Сусідка"}
START_SPECIES = ("cat", "dog", "pig")   # the album opens the rest: one more species per fulfilled dream
PORTRAIT = 40                              # a species on the start screen: pixels to a side
SHADOW, SHADOW_BG = (13, 14, 28), (52, 56, 92)   # …and the colours of one that is still locked
SPECIES_UNLOCK = (("fox", 1), ("horse", 2), ("axolotl", 3), ("bird", 4), ("frog", 5))
ORDINAL = {1: "перша", 2: "друга", 3: "третя", 4: "четверта", 5: "п'ята"}
# a thing on the memory of a fulfilled dream: every new pet of the player starts with it (no skill bonus: sideways)
DREAM_RELIC = {"mayor": "tie", "blogger": "phone", "shawarma": "apron", "sea": "backpack", "eurovision": "notes",
               "flat": "chain", "drone": "drone", "mars": "spacesuit", "cheese": "chef", "treasure": "cap", "book": "coffee",
               "dnipro": "vinok"}
FINALS = {"old_final_dream": ("Мрія наприкінці", "дожити до старості зі здійсненою мрією"),
          "old_final_family": ("Родина поруч", "дожити до старості, коли є діти"),
          "old_final_love": ("Удвох до кінця", "дожити до старості в парі"),
          "old_final": ("Тихий вечір", "просто дожити до глибокої старості")}
SCAR_HINTS = {"debt": "позичити, коли грошей нема, і не віддати", "trust": "не втримати чужого секрету",
              "scandal": "написати пост про начальника з назвою фірми", "back": "переоцінити свою спину",
              "burnout": "узяти три зміни поспіль", "bridges": "звільнитися гучним листом на всю компанію"}
MATCH_YEARS = (24, 45)   # the age at which баба Галя looks for a pair for a single pet (Sandbox._matchmaker)
NPC_NAMES = ["Тьотя Валя", "Дядько Толік", "Кума Оксана", "Петрович", "Студент Діма", "Баба Галя", "Айтішник Ігор",
             "Бариста Соня", "Таксист Вітя", "Вчителька Ніна"]


def _where(p: "E.Pet") -> str:
    """Why a living pet is away, for the list of neighbours: «🏥 у лікарні», «⛓ за ґратами» or nothing."""
    return "" if not p.alive else "⛓ за ґратами" if p.jailed else "🏥 у лікарні" if p.in_hospital else ""


def _sentence(p: "E.Pet") -> str:
    """What is left of the sentence for the pet card: «⛓ за ґратами ще ~2 пригоди» (each decision serves part of it)."""
    n = p.jail_left()
    return f"⛓ за ґратами ще ~{n} {E.plural(n, 'пригода', 'пригоди', 'пригод')}" if n and p.alive else ""


def _unfit(p: "E.Pet") -> str:
    """Why this pet cannot fight now (battle.eligible said no)."""
    if not p.alive:
        return f"{p.name} не б'ється: {p.g('він', 'вона')} уже на тому світі"
    if p.stage < 2:
        return f"{p.name} ще {p.g('малий', 'мала')} для арени: туди пускають із підліткового віку"
    return f"{p.name} зараз {'за ґратами' if p.jailed else 'у лікарні'}: бій доведеться відкласти"


def _no_meeting(p: "E.Pet", other: "E.Pet", kind: str) -> str:
    """Why nothing came of a date or a quarrel with this neighbour."""
    for x in (other, p):
        if x.stage < (2 if kind == "date" else 1):
            what = "побачень" if kind == "date" else "сварок"
            return f"{x.name} ще {x.g('малий', 'мала')} для {what}"
    if kind == "date" and not E.same_bracket(p, other):
        return "Побачення — лише для однолітків: підлітки з підлітками, дорослі з дорослими"
    for x in (other, p):
        if x.jailed:
            return f"{x.name} зараз за ґратами"
    what = "побачення" if kind == "date" else "сварки"
    return f"Для {what} з {inflect(other.name, 'ins', other.gender)} зараз немає нагоди"


class Sandbox:
    def __init__(self, db: MemoryStore, seed: int | None = None, epoch: float | None = None, daily: str = "",
                 locks: bool = False):
        """`epoch` (unix time) makes the clock purely virtual: epoch + offset, no real time in it — for reproducible
        simulations (scripts/balance.py). Without it the clock is real time + offset, like the bot.
        `daily` ("YYYY-MM-DD") makes it the life of the day: one pet for everyone on that date (no neighbours), a
        virtual clock from noon of that day and dice seeded by the date and the step (daily_seed).
        `locks`: species beyond START_SPECIES open by fulfilled dreams (the browser game; the local sandbox and the
        scripts keep every species open)."""
        self.db = db
        self.daily = daily
        self.locks = locks
        if daily:
            seed = daily_seed(daily)
            if epoch is None:
                epoch = datetime.fromisoformat(daily).replace(hour=12, tzinfo=TZ).timestamp()
        self.rng = random.Random(seed)
        self.offset = 0.0
        self.lock = asyncio.Lock()
        self.world_feed: list[str] = []
        self.news: dict[int, list[str]] = {}  # owner -> things that happened to their pet while they were not looking
        self.last_scene: dict[int, tuple] = {}  # owner -> (background, other pet's pid) of the latest adventure
        self._fights: OrderedDict[str, dict] = OrderedDict()   # spars paused at the decision: fight id -> state (in memory)
        self.epoch = epoch
        self.use_clock()

    def use_clock(self) -> None:
        """Make this sandbox's clock the engine's (a host that keeps two sandboxes — the browser game's dynasty and
        its life of the day — calls it when it switches back to one)."""
        epoch = self.epoch
        E.clock = (lambda: time.time() + self.offset) if epoch is None else (lambda: epoch + self.offset)

    # --- persistence ---------------------------------------------------------------------------
    async def init(self) -> None:
        st = await self.db.pet_chat(SANDBOX)
        self.offset = float(st.get("sandbox_offset", 0.0))
        self.world_feed = st.get("sandbox_feed", [])

    async def _state(self) -> dict:
        return E.chat_state(await self.db.pet_chat(SANDBOX))

    async def _save_state(self, st: dict) -> None:
        st["sandbox_offset"], st["sandbox_feed"] = self.offset, self.world_feed[-30:]
        cur = (await self.db.pet_chat(SANDBOX)).get("metrics")
        if cur is not None:     # metric() writes the counts straight to the store: a state read earlier must not undo them
            st["metrics"] = cur
        await self.db.set_pet_chat(SANDBOX, st)

    async def pets(self, tick: bool = True) -> list[E.Pet]:
        pets = [E.Pet.from_dict(d) for d in await self.db.chat_pets(SANDBOX)]
        if tick:
            for p in pets:
                p.tick(rng=self.rng)
        return pets

    async def pet(self, owner: int, tick: bool = True) -> E.Pet | None:
        return next((p for p in await self.pets(tick) if p.owner_id == owner), None)

    async def metric(self, kind: str) -> None:
        """Count a moment of a player's life in the chat state (GG-8): born, died, heir, new_after_death. The first
        time of each is kept too, so «how many reach the first death and start a second life» can be read later."""
        st = await self.db.pet_chat(SANDBOX)
        m = st.setdefault("metrics", {})
        m[kind] = m.get(kind, 0) + 1
        m.setdefault(f"{kind}_first", int(E.now()))
        await self.db.set_pet_chat(SANDBOX, st)

    async def save(self, *pets: E.Pet | None) -> None:
        pets = [p for p in pets if p]
        for p in pets:
            if p.state == "dead" and p.owner_id < NPC_BASE and not p.flags.get("_m_died") and not self.daily:
                p.flags["_m_died"] = 1
                await self.metric("died")
        await self.db.save_pets([p.to_dict() for p in pets])
        for p in pets:
            p.log = []

    # --- views -----------------------------------------------------------------------------------
    async def view(self, owner: int) -> dict:
        async with self.lock:
            pets = await self.pets()
            await self.save(*pets)
        p = next((x for x in pets if x.owner_id == owner), None)
        names = {x.pid: x.name for x in pets if x.state != "dead"}
        st = await self._state()
        out = dict(owner=owner, owner_name=HUMANS.get(owner, f"Гравець {owner}"), clock=E.kyiv().strftime("%d.%m.%Y %H:%M"),
                   offset_days=round(self.offset / 86400, 2), species=[(s, E.SPECIES_EMOJI.get(s, "🐾"),
                                                                            E.SPECIES_NAME.get(s, s)) for s in sprites.SPECIES],
                   locked={s: dict(SPECIES_UNLOCK)[s] for s in sprites.SPECIES if s not in self.unlocked(owner, p)},
                   pet=None, players=[], world=None, world_feed=self.world_feed[-8:][::-1])
        for x in sorted(pets, key=lambda x: x.owner_id):
            out["players"].append(dict(owner=x.owner_id, owner_name=x.owner_name, name=x.name, state=x.state,
                                       stage=E.stage_name(x.stage, x.gender), npc=x.owner_id >= NPC_BASE,
                                       emoji=E.SPECIES_EMOJI.get(x.species, "🥚"),
                                       fit=B.eligible(x), where=_where(x),
                                       status=(p.status.get(x.pid, "") if p and x is not p else ""),
                                       rel=round(p.rel.get(x.pid, 0)) if p and x is not p else 0))
        w = st.get("world")
        if w and not w.get("closed"):
            out["world"] = dict(id=w["id"], title=E.WORLD[w["key"]]["title"], text=E.WORLD[w["key"]]["text"],
                                button=E.WORLD[w["key"]]["button"], claimed=len(w["claimed"]),
                                n=E.WORLD[w["key"]]["n"], results=w["results"][-5:], mine=owner in w["claimed"])
        if self.daily:
            out["daily"] = daily_view(self.daily, p)
        if not p:
            return out
        out["pet"] = dict(
            name=p.name, gender=p.gender, state=p.state, stage=E.phase_name(p.phase(), p.gender) if p.alive else E.stage_name(p.stage, p.gender),
            card=E.card(p, names),
            stats={k: round(getattr(p, k)) for k in E.STATS}, money=int(p.money), level=p.level,
            age=round(p.age_days, 1), years=int(p.years),
            life=[dict(key=k, icon=v[0], name=v[1], value=round(p.life.get(k, 0)), tier=p.tier_name(k)[2:])
                  for k, v in E.LIFE.items()],
            money_tier=p.tier_name("money"), income=E.income_line(p), pay=_pay_view(p), last_pay=_last_pay(p),
            witch=E.witch_services(p), penance=int(p.flags.get("penance", 0)),
            casino=[dict(id=k, name=E.CASINO[k][0], lo=E.CASINO[k][2], hi=min(E.CASINO[k][3], int(p.money)))
                    for k in E.casino_venues(p)],
            role=p.role_name() if p.role in E.ROLES else "", job=p.job_name() if p.job in JOBS else "",
            traits={E.TRAITS[t]: round(p.traits.get(t, 0), 1) for t in p.top_traits()},
            skills={k: round(p.skills.get(k, 0)) for k in E.SKILLS}, jailed=p.jailed, jail_left=p.jail_left(),
            jail=_sentence(p), pending=None,
            genes=sprites.describe(p.genome), dna=sprites.dna_code(p.genome), rarity=sprites.rarity(p.genome)[1],
            rank=B.rank(p), elo=int(p.flags.get("elo", 1000)),
            gen=p.gen, dynasty=p.dynasty, achievements=[p.ach_name(a) for a in p.achievements[-12:]], ach_total=len(p.achievements), heir=bool(p.heir), heir_from=E.heir_label(p, "adopt", "pair"), look=_look_key(p),
            quests=_quests(p), ancestors=self._ancestors(owner), album=self.album(owner, p), idle=_idle(p),
            persona=dict(temper=p.temper_name(), dream=p.dream_text(), fear=p.persona.get("fear", "")), emoji=E.SPECIES_EMOJI.get(p.species, "🐾"),
            swap=p.swap_label(names), news=self.news.pop(owner, []),
            cast=p.cast_list(), perk=E.perk_text(p), goal_step=p.goal_step(), dream_done=bool(p.flags.get("dream_done")),
            power={k: round(p.skill(k)) for k in E.SKILLS},
            item_bonus={k: p.item_bonus(k) for k in E.SKILLS},
            egg_left=max(0, round((E.EGG_HOURS * E.hour() - (E.now() - p.born)) / 60)) if p.state == "egg" else 0,
            cause=p.cause,
            summary=E.life_summary(p, {x.pid: x.name for x in pets}) if p.state == "dead" else None,
        )
        e = E.EVENTS.get(p.pending.get("id", "")) if p.pending else None
        if e:
            other = next((x for x in pets if x.pid == p.pending.get("other")), None)
            out["pet"]["pending"] = dict(
                id=e.id, text=p.event_text(e, other), other=other.name if other else "",
                voice=p.inner_voice(e, other), twist=E.is_twist_event(e), mode=p.pending.get("mode", ""),
                story=dict(title=p.fmt(e.story), step=len(p.tale.get("path", [])) + 1 if e.followup else 1) if e.story else None,
                series=dict(title=E.SERIES[e.series]["title"], ep=p.series.get(e.series, {}).get("ep", 0) + 1) if e.series else None,
                dream=int(e.id.rsplit("_", 1)[1]) if e.id.startswith("dr_") and e.id.rsplit("_", 1)[1].isdigit() else 0,
                choices=[dict(i=i, label=p.button(e, i, other), chance=p.chance(c), skill=c.check[0] if c.check else "",
                              parts=p.chance_parts(c), stake=p.stake(c)) for i, c in p.options(e, other)],
                auto=not key_decision(p, e, other),
                locked=[dict(i=i, label=p.button(e, i, other), why=why) for i, why in p.locked_why(e, other)])
        rows = await self.db.pet_log(SANDBOX, owner, p.gen, 40)
        out["journal"] = [dict(ts=E.kyiv(r["ts"]).strftime("%d.%m %H:%M"), kind=r["kind"], text=r["text"])
                          for r in rows][::-1]
        return out

    # --- pet lifecycle ---------------------------------------------------------------------------
    async def create(self, owner: int, species: str, gender: str | None = None) -> str:
        """`gender` is "m", "f" or None for a coin flip."""
        if species not in sprites.SPECIES:
            return "Невідомий вид"
        if gender and gender not in E.GENDERS:
            return "Невідома стать"
        async with self.lock:
            pets = await self.pets()
            old = next((x for x in pets if x.owner_id == owner), None)
            if old and old.state != "dead":
                return "У тебе вже є пет"
            if self.daily:   # everybody gets the same pet that day: species, gender, genes, name, character, dream
                if old:
                    return "Життя дня вже прожито. Нове — завтра 🌅"
                if any(x.owner_id < NPC_BASE for x in pets):
                    return "Життя дня — одне на день, і його вже живе інший гравець на цьому пристрої 🌅"
                r = random.Random(daily_seed(self.daily) + "|pet")
                species, gender = r.choice(sorted(sprites.SPECIES)), r.choice(E.GENDERS)
                p = E.new_pet(SANDBOX, owner, HUMANS.get(owner, f"Гравець {owner}"), species, [], r, gender=gender)
                p.flags["daily"] = self.daily
                await self.save(p)
                return f"🌅 Життя дня {self.daily[8:]}.{self.daily[5:7]}: таке саме яйце сьогодні в усіх. Тисни «🐣 Вилупити»."
            if species not in self.unlocked(owner):
                n = dict(SPECIES_UNLOCK).get(species, 0)
                return f"🔒 {E.species_name(species)}: відкриється, коли в роду збудеться {ORDINAL.get(n, n)} мрія (📒 Альбом роду)"
            p = E.new_pet(SANDBOX, owner, HUMANS.get(owner, f"Гравець {owner}"), species,
                          [x for x in pets if x.owner_id != owner], self.rng, gender=gender or None)
            if old:
                p.gen = old.gen + 1
            p.items += [r for r in self.relics(owner) if r not in p.items]
            await self.save(p)
            await self.metric("new_after_death" if old else "born")
        return "🥚 Яйце знесено! Коли захочеш, тисни «🐣 Вилупити»."

    async def hatch(self, owner: int) -> str:
        async with self.lock:
            p = await self.pet(owner)
            if not p or p.state != "egg":
                return "Нема що вилуплювати"
            p.hatch(E.now(), random.Random(daily_seed(self.daily) + "|hatch") if self.daily else self.rng)
            await self.save(p)
        return f"🐣 {p.g('Вилупився', 'Вилупилася')} {p.name}! Характер: {p.temper_name()}. Мрія: {p.persona.get('dream', '')}."

    async def _pass(self, years: float) -> None:
        """The world moves on while your pet lives: a few hours for a small thing, up to a day and a half."""
        await self.advance(min(36.0, 3 + 12 * years), auto_me=False)

    async def _timed(self, owner: int, coro):
        """Run an action and let the world move on by the life time it cost the pet (hidden from the player)."""
        p0 = await self.pet(owner, tick=False)
        y0 = p0.years if p0 else 0.0
        out = await coro
        p1 = await self.pet(owner, tick=False)
        if p1 and p1.alive and p1.years > y0:
            await self._pass(p1.years - y0)
        return out

    async def heir(self, owner: int) -> str:
        async with self.lock:
            pets = await self.pets()
            old = next((x for x in pets if x.owner_id == owner), None)
            if not old or old.state != "dead":
                return "Пет ще живий"
            if self.daily:
                return "Життя дня одне: рід продовжується у твоїй звичайній грі"
            partner = None
            if old.partner and not old.heir:
                po = next((x for x in pets if x.pid == old.partner), None)
                partner = po.genes if po else None
            p = E.new_pet(SANDBOX, owner, old.owner_name, old.species, [x for x in pets if x.owner_id != owner],
                          self.rng, predecessor=old, partner_genes=partner)
            p.items += [r for r in self.relics(owner) if r not in p.items]
            await self.save(p)
            await self.metric("heir")
        return f"👑 {p.dynasty} продовжується! Покоління {p.gen}. Спадок: {int(p.money)} ₴"

    async def care(self, owner: int, action: str, actor_id: int | None = None) -> str:
        if action not in E.CARE:
            return "Невідома дія"
        actor_id = actor_id or owner
        async with self.lock:
            pets = await self.pets()
            p = next((x for x in pets if x.owner_id == owner), None)
            if not p or not p.alive:
                return "Нема кого доглядати"
            if p.jailed and action != "pat":
                return "⛓ Пет за ґратами"
            left = p.cooldown_left(actor_id, action, E.CARE[action][2])
            if left > 0:
                return "Лікар щойно був. Спробуй трохи згодом." if action == "heal" else \
                    f"Зарано, дай {p.g('йому', 'їй')} перепочити"
            by_owner = actor_id == owner
            actor = None if by_owner else next((x for x in pets if x.owner_id == actor_id and x.alive), None)
            text, notes = E.care(p, action, self.rng, actor, by_owner, HUMANS.get(actor_id, "Гість"))
            p.mark_cool(actor_id, action)
            await self.save(p, actor)
        return f"{text}\n{' · '.join(notes)}"

    async def feed(self, owner: int, food: str) -> str:
        if food not in FOOD:
            return "Такої їжі нема"
        async with self.lock:
            p = await self.pet(owner)
            if not p or not p.alive:
                return "Нема кого годувати"
            r = E.feed(p, food, self.rng, p)
            if isinstance(r, str):
                return r
            await self.save(p)
        return f"{r[0]}\n{' · '.join(r[1])}"

    async def casino(self, owner: int, venue: str, stake: int) -> str:
        async with self.lock:
            p = await self.pet(owner)
            if not p:
                return "Спершу заведи пета"
            r = E.casino(p, venue, stake, self.rng)
            if isinstance(r, str):
                return r
            await self.save(p)
        return f"{E.CASINO[venue][0]}: {r[0]}\n{' · '.join(r[1])}"

    async def witch(self, owner: int, service: str) -> str:
        async with self.lock:
            p = await self.pet(owner)
            if not p:
                return "Спершу заведи пета"
            r = E.witch(p, service, self.rng)
            await self.save(p)                     # a refusal also changes the pet: it now owes good deeds
            if isinstance(r, str):
                return r
        return f"🔮 {r[0]}\n{' · '.join(r[1])}"

    def foods(self, p_role: str = "") -> list[dict]:
        return [dict(id=k, name=v[0], price=v[1]) for k, v in FOOD.items()
                if not (k in E.ROLE_FOOD and E.ROLE_FOOD[k] != p_role)]

    # --- adventures ------------------------------------------------------------------------------
    async def adventure(self, owner: int, kind: str = "", with_owner: int = 0) -> str:
        """kind '' = any, 'date' / 'fight' = with a chosen pet."""
        async with self.lock:
            pets = await self.pets()
            p = next((x for x in pets if x.owner_id == owner), None)
            if not p or not p.alive:
                return "Пригоди — для живих 🪦"
            if p.pending:
                return "Спершу дорозв'яжи поточну пригоду"
            if self.daily:   # the same step draws the same adventure for everybody
                self.rng.seed(f"{daily_seed(self.daily)}|{p.events_done}|pick")
            if kind:
                other = next((x for x in pets if x.owner_id == with_owner and x.alive and x is not p), None)
                if not other:
                    return "Обери живого пета-сусіда"
                e, with_ = p.pick_event([other], self.rng, kind)
                if not e:
                    return _no_meeting(p, other, kind)
                other = with_
            else:
                e, other = p.pick_event(pets, self.rng)
            if not e:
                return "Сьогодні нічого не трапилось. Навіть дивно."
            p.start(e, other, "manual")
            await self.save(p)
        return "🎲 Пригода!"

    async def choose(self, owner: int, idx: int | None) -> dict:
        async with self.lock:
            pets = await self.pets()
            p = next((x for x in pets if x.owner_id == owner), None)
            if not p or not p.pending:
                return dict(error="Нема активної пригоди")
            e = E.EVENTS.get(p.pending.get("id", ""))
            if not e:
                p.pending = {}
                await self.save(p)
                return dict(error="Пригода зникла")
            other = next((x for x in pets if x.pid == p.pending.get("other")), None)
            if self.daily:   # …and the same choice at the same step rolls the same dice
                self.rng.seed(f"{daily_seed(self.daily)}|{p.events_done}|{e.id}|{idx}")
            if idx is None or idx not in {i for i, _ in p.options(e, other)}:
                idx, _ = p.auto_choice(e, other, self.rng)
            text = p.event_text(e, other)
            g0, g_other = dict(p.genes), dict(other.genes) if other else None
            chapter_open(p)
            res = p.resolve(e, idx, other, self.rng)
            chapter = await self._chapter(p) if p.alive else None
            swapped = other is not None and g0 != g_other and p.genes == g_other  # the bodies changed places
            await self.save(p, other)
        if not res.died:
            await self._pass(res.time)
        match = await self._matchmaker(owner) if not res.died and not self.daily else ""
        r = asdict(res)
        r.pop("time")  # the player never learns how much of the life a decision took
        r.update(event=text, other=other.name if other else "", name=p.name, cause=p.cause if res.died else "")
        if chapter:
            r["chapter"] = chapter
        if match:
            r["match"] = match
        if swapped:
            r["swap"] = dict(emoji=E.SPECIES_EMOJI.get(p.species, "🐾"),
                             text=f"{p.name} {p.g('прокинувся', 'прокинулася')} в тілі {other.called_in('gen', p)} "
                                  f"{E.SPECIES_EMOJI.get(p.species, '🐾')}!")
            if other.owner_id < NPC_BASE and other.owner_id != owner:  # the other player's pet changed too
                self.news.setdefault(other.owner_id, []).append(
                    f"{other.name} {other.g('прокинувся', 'прокинулася')} в тілі {p.called_in('gen', other)} "
                    f"{E.SPECIES_EMOJI.get(other.species, '🐾')}!")
        return r

    async def _chapter(self, p: E.Pet) -> dict | None:
        """When a phase of life has just ended: the card of that chapter (and a fresh snapshot for the next one)."""
        ch = p.flags.get("_ch") or {}
        if not ch or ch.get("ph") == p.phase():
            return None
        c = p.counters
        lines = []
        tiers = [(k, ch.get("tiers", {}).get(k, 0), p.tier(k)) for k in ("money", *E.LIFE)]
        for k, a, b in tiers:
            if b != a:
                lines.append(f"{'⬆️' if b > a else '⬇️'} {p.tier_name(k, b)}")
        grown = sorted(((p.skills.get(k, 0) - ch.get("skills", {}).get(k, 0), k) for k in E.SKILLS), reverse=True)
        up = [f"{E.SKILLS[k]} {E.SKILL_NAMES[k]} +{round(d)}" for d, k in grown[:2] if d >= 1]
        if up:
            lines.append("Зросло: " + ", ".join(up))
        ok, fail = c.get("ok", 0) - ch.get("ok", 0), c.get("fail", 0) - ch.get("fail", 0)
        n = p.events_done - ch.get("ev", 0)
        lines.append(f"🎲 {n} {E.plural(n, 'пригода', 'пригоди', 'пригод')}" + (f" · кубик: {ok}✅ {fail}❌" if ok + fail else ""))
        scars = [E.SCARS[k]["name"] for k in p.scars() if p.flags[f"scar_{k}"] >= ch.get("y", 0)]
        if scars:
            lines.append("Рубці: " + " · ".join(scars))
        step = p.goal_step()
        if p.flags.get("dream_done"):
            lines.append(f"🌟 Мрія збулася: {p.dream_text()}")
        elif step:
            lines.append(f"🌟 Мрія: крок {step} з 3")
        rows = await self.db.pet_log(SANDBOX, p.owner_id, p.gen, 400)
        best = [r["text"] for r in rows if r["ts"] >= ch.get("ts", 0) and E.IMPORTANCE.get(r["kind"], 0) >= 2]
        waiting = len(p.followups)
        out = dict(title=E.phase_name(ch["ph"], p.gender), years=f"{int(ch.get('y', 0))}–{int(p.years)}",
                   lines=lines, best=best[-3:], waiting=waiting, next=E.phase_name(p.phase(), p.gender))
        p.flags.pop("_ch", None)
        chapter_open(p)
        return out

    async def _matchmaker(self, owner: int) -> str:
        """A grown-up single pet with nobody single of its age around: once in a life баба Галя introduces somebody
        (a new NPC neighbour of about the same age). Returns the line for the player, or ""."""
        async with self.lock:
            pets = await self.pets(tick=False)
            p = next((x for x in pets if x.owner_id == owner), None)
            if not p or not p.alive or p.partner or p.flags.get("_matched") or not MATCH_YEARS[0] <= p.years <= MATCH_YEARS[1] \
                    or p.jailed or p.role in E.UNDEAD:
                return ""
            if any(x is not p and x.alive and x.stage >= 3 and not x.partner and abs(x.years - p.years) <= 12 for x in pets):
                return ""
            used = {x.owner_id for x in pets}
            oid = next((i for i in range(NPC_BASE, NPC_BASE + 200) if i not in used), 0)
            if not oid:
                return ""
            q = E.new_pet(SANDBOX, oid, self.rng.choice(NPC_NAMES), self.rng.choice(sprites.SPECIES), pets, self.rng,
                          gender="f" if p.gender == "m" else "m")
            q.hatch(E.now(), self.rng)
            q.years, q.stage = max(18.0, p.years + self.rng.uniform(-4, 4)), 3
            q.skills = {k: v + 12 for k, v in q.skills.items()}
            p.flags["_matched"] = 1
            line = (f"👵 Баба Галя познайомила {p.name_in('acc')} з {q.name_in('ins')} "
                    f"{E.SPECIES_EMOJI.get(q.species, '🐾')}: «{q.g('Хороший хлопець', 'Хороша дівчина')}, і живе поруч». "
                    f"{q.g('Новий сусід', 'Нова сусідка')} — у вкладці «Сусіди».")
            p.note("love", line)
            await self.save(p, q)
        return line

    async def live_chapter(self, owner: int, limit: int = 30) -> dict:
        """«⏩ Прожити розділ»: the pet decides by itself until a key decision waits for the player, the chapter
        ends (its card comes back) or `limit` adventures pass. Returns {lived: [lines], result: the last result}."""
        lived, last = [], None
        for _ in range(limit):
            p = await self.pet(owner)
            if not p or not p.alive:
                break
            if not p.pending:
                msg = await self.adventure(owner)
                p = await self.pet(owner, tick=False)
                if not p.pending:
                    return dict(lived=lived, result=last, message=msg)
            e = E.EVENTS.get(p.pending.get("id", ""))
            pets = await self.pets(tick=False)
            other = next((x for x in pets if x.pid == p.pending.get("other")), None)
            if e and key_decision(p, e, other):
                break                      # the player decides this one
            last = await self.choose(owner, None)
            if last.get("error"):
                break
            lived.append(f"«{last['label']}»" + (f" → {' · '.join(last['key'])}" if last.get("key") else "")
                         + (f" · {last['match']}" if last.get("match") else ""))   # one adventure, one line
            if last.get("died") or last.get("chapter"):
                break
        if not lived and last is None:
            return dict(lived=lived, result=None, message="✋ Тут рішення за тобою: обери варіант")
        return dict(lived=lived, result=last)

    # --- wardrobe / shop / homes / jobs ----------------------------------------------------------
    async def wardrobe(self, owner: int) -> list[dict]:
        p = await self.pet(owner, tick=False)
        eq = set(p.equipped.values()) if p else set()
        return [dict(i=i, id=it, name=E.item_name(it), slot=E.item_slot(it), on=it in eq, stats=B.item_label(it))
                for i, it in enumerate(p.items if p else [])]

    async def equip(self, owner: int, i: int) -> str:
        async with self.lock:
            p = await self.pet(owner)
            if not p or i >= len(p.items):
                return "Цієї речі нема"
            it = p.items[i]
            slot = E.item_slot(it)
            if p.equipped.get(slot) == it:
                p.equipped.pop(slot, None)
                msg = f"Знято: {E.item_name(it)}"
            else:
                p.equipped[slot] = it
                msg = f"Одягнено: {E.item_name(it)}"
            await self.save(p)
        return msg

    def stock(self) -> list[dict]:
        day = E.kyiv().strftime("%Y-%m-%d")
        return [dict(i=i, stats=B.item_label(s["id"]) if s["kind"] == "item" else "", **{k: s[k] for k in ("id", "name", "price", "kind")})
                for i, s in enumerate(E.shop_stock(SANDBOX, day))]

    async def buy(self, owner: int, i: int) -> str:
        stock = E.shop_stock(SANDBOX, E.kyiv().strftime("%Y-%m-%d"))
        if i >= len(stock):
            return "Товар скінчився"
        async with self.lock:
            p = await self.pet(owner)
            if not p or not p.alive:
                return "Мертвим знижок нема"
            ok, text = E.buy(p, stock[i], self.rng)
            if ok:
                p.spend("1d", self.rng)  # a trip to the bazaar
                await self.save(p)
        return text

    async def homes(self, owner: int) -> list[dict]:
        p = await self.pet(owner, tick=False)
        return [dict(i=i, bg=h, name=E.bg_name(h), here=h == p.home) for i, h in enumerate(p.homes)] if p else []

    async def move(self, owner: int, i: int) -> str:
        async with self.lock:
            p = await self.pet(owner)
            if not p or i >= len(p.homes):
                return "Нема такого дому"
            p.home = p.homes[i]
            p.spend("2w", self.rng)  # boxes, movers, a new neighbour with a drill
            await self.save(p)
        return f"🚚 Переїзд: {E.bg_name(p.home)}"

    async def jobs(self, owner: int) -> list[dict]:
        p = await self.pet(owner, tick=False)
        return [dict(id=j, name=p.job_name(j), pay=JOBS[j]["pay"], range=list(JOBS[j].get("pay_range") or []))
                for j in E.job_offers(p)] if p else []

    async def apply_job(self, owner: int, jid: str) -> str:
        async with self.lock:
            p = await self.pet(owner)
            if not p or jid not in E.job_offers(p):
                return "Вакансія закрита"
            if p.flags.get("_jobday") == E.game_day():
                return "Сьогодні вже була співбесіда. Спробуй після кількох пригод."
            p.flags["_jobday"] = E.game_day()
            ok, text, notes = E.apply_job(p, jid, self.rng)
            await self.save(p)
        return f"{text}\n{' · '.join(notes)}"

    async def quit_job(self, owner: int) -> str:
        async with self.lock:
            p = await self.pet(owner)
            if not p or not p.job:
                return "Ти й так вільний"
            p.apply({"job": "", "mood": 10, "cha": 1}, None, self.rng)
            await self.save(p)
        return f"🚪 {p.g('Звільнився', 'Звільнилася')}. Свобода! (і голод)"

    async def rename(self, owner: int, name: str) -> str:
        name = "".join(ch for ch in name if ch.isprintable() and ch not in "<>").strip()[:24]
        if not name:
            return "Порожнє ім'я"
        async with self.lock:
            p = await self.pet(owner)
            if not p:
                return "Нема пета"
            p.name = name
            await self.save(p)
        return f"Тепер це {name}"

    # --- NPCs, world, time -----------------------------------------------------------------------
    async def add_npcs(self, n: int) -> str:
        if self.daily:
            return "У житті дня сусідів нема: це життя однакове для всіх"
        async with self.lock:
            pets = await self.pets()
            used = {x.owner_id for x in pets}
            added = 0
            for oid in range(NPC_BASE, NPC_BASE + 200):
                if added >= n:
                    break
                if oid in used:
                    continue
                p = E.new_pet(SANDBOX, oid, self.rng.choice(NPC_NAMES), self.rng.choice(sprites.SPECIES), pets, self.rng)
                p.hatch(E.now(), self.rng)
                pets.append(p)
                await self.save(p)
                added += 1
        return f"🏘 Заселилось сусідів: {added}"

    async def world(self, key: str = "") -> str:
        async with self.lock:
            pets = await self.pets()
            st = await self._state()
            key = key if key in E.WORLD else self.rng.choice(sorted(E.WORLD))
            affected = E.world_start(key, pets, self.rng)
            st["world"] = dict(key=key, id=int(E.now()) % 2_000_000_000, claimed=[], results=[], msg=0,
                               until=E.now() + 3600, affected=affected)
            self.world_feed.append(f"{E.kyiv():%d.%m %H:%M} {E.WORLD[key]['title']}")
            # NPCs rush in too
            for p in pets:
                if p.owner_id >= NPC_BASE and p.alive and self.rng.random() < 0.4 and \
                        len(st["world"]["claimed"]) < E.WORLD[key]["n"] - 1:
                    text, notes, _ = E.world_claim(p, key, self.rng)
                    st["world"]["claimed"].append(p.owner_id)
                    st["world"]["results"].append(text)  # world texts already name the pet
            await self.save(*pets)
            await self._save_state(st)
        return E.WORLD[key]["title"]

    async def claim(self, owner: int) -> str:
        async with self.lock:
            st = await self._state()
            w = st.get("world")
            if not w or w.get("closed"):
                return "Подія вже закінчилась"
            if owner in w["claimed"]:
                return "Ти вже там був 🙃"
            p = await self.pet(owner)
            if not p or not p.alive or p.stage < 1:
                return "Потрібен живий пет"
            text, notes, twist = E.world_claim(p, w["key"], self.rng)
            w["claimed"].append(owner)
            w["results"].append(text)
            if len(w["claimed"]) >= E.WORLD[w["key"]]["n"]:
                w["closed"] = True
            await self.save(p)
            await self._save_state(st)
        return f"{'🌀 ' if twist else ''}{text}\n{' '.join(notes)}"

    def _autocare(self, p: E.Pet) -> None:
        """Food, washing and sleep are automatic now; a reasonable owner only takes a sick pet to the doctor."""
        if p.health < 40:
            E.care(p, "heal", self.rng)

    async def advance(self, hours: float, auto_me: bool = True, care_me: bool = False) -> dict:
        """Fast-forward game time hour by hour: ageing, salaries, NPC lives, your pet's auto-decisions, world events."""
        steps = max(1, int(round(hours)))
        summary = dict(hours=steps, events=0, deaths=[], world=[])
        async with self.lock:
            for _ in range(steps):
                self.offset += 3600 / E.SPEED
                pets = await self.pets()
                st = await self._state()
                gd = E.game_day()
                if st.get("gday") != gd:
                    if st.get("gday"):
                        E.chat_daily(pets, self.rng)
                    st["gday"] = gd
                E.mourn(pets)
                t = E.now()
                swap0 = {p.pid: p.flags.get("_swap") for p in pets}
                for p in pets:
                    if not p.alive or p.stage < 1:
                        continue
                    if p.owner_id >= NPC_BASE or care_me:
                        self._autocare(p)
                    if p.owner_id < NPC_BASE and not auto_me:
                        continue  # your pets only live through you
                    if p.pending and t - p.pending.get("ts", t) > E.BUDGET.decide_hours * 3600:
                        e = E.EVENTS.get(p.pending.get("id", ""))
                        other = next((x for x in pets if x.pid == p.pending.get("other")), None)
                        if e:
                            idx, _ = p.auto_choice(e, other, self.rng)
                            p.resolve(e, idx, other, self.rng)  # clears pending itself, or starts the next story step
                            summary["events"] += 1
                        else:
                            p.pending = {}
                        continue
                    if p.pending or (p.next_ev and p.next_ev > t):
                        if not p.next_ev:
                            p.next_ev = t + self.rng.uniform(*E.BUDGET.every) * E.hour()
                        continue
                    if p.owner_id < NPC_BASE and auto_me and steps <= 12:
                        e, other = p.pick_event(pets, self.rng)  # short skips: an adventure waits for you
                        if e:
                            p.start(e, other, "auto")
                        continue
                    if E.live_silently(p, pets, self.rng):
                        summary["events"] += 1
                w = st.get("world")
                if w and E.now() > w.get("until", 0):
                    st["world"] = None
                if not st.get("world") and sum(p.alive for p in pets) >= 3 and self.rng.random() < 1 / 30:
                    key = self.rng.choice(sorted(E.WORLD))
                    affected = E.world_start(key, pets, self.rng)
                    st["world"] = dict(key=key, id=int(t) % 2_000_000_000, claimed=[], results=[], msg=0,
                                       until=t + 3600, affected=affected)
                    self.world_feed.append(f"{E.kyiv():%d.%m %H:%M} {E.WORLD[key]['title']}")
                    summary["world"].append(E.WORLD[key]["title"])
                E.mourn(pets)
                for p in pets:  # a swap started by a neighbour or the autopilot must not go unnoticed: tell the player
                    if p.owner_id < NPC_BASE and p.alive and p.flags.get("_swap") != swap0.get(p.pid):
                        o = next((x for x in pets if x.pid == p.swap_with()), None)
                        news = self.news.setdefault(p.owner_id, [])
                        news.append(f"{p.name} {p.g('прокинувся', 'прокинулася')} в тілі {o.called_in('gen', p)} "
                                    f"{E.SPECIES_EMOJI.get(p.species, '🐾')}!" if o else f"{p.name} знову у своєму тілі")
                        del news[:-5]
                for p in pets:
                    if p.state == "dead" and p.died >= t - 3600:
                        summary["deaths"].append(f"{p.name}: {p.cause}")
                await self.save(*pets)
                await self._save_state(st)
        return summary

    async def reset(self) -> str:
        async with self.lock:
            await self.db.delete_chat(SANDBOX)
            self.offset, self.world_feed = 0.0, []
        return "🧹 Пісочницю очищено"

    # --- battles & tournament -------------------------------------------------------------------
    async def spar(self, owner: int, foe: int, strategy: str = "") -> dict:
        """Friendly 1-on-1 in rounds. Non-lethal; rating counts. Returns the duel waiting for the first move
        (`paused`, `fight`, `moves`, `tell`); the caller answers every round with `spar_move`."""
        async with self.lock:
            pets = await self.pets()
            await self._flush_fights(owner, pets)
            a = next((x for x in pets if x.owner_id == owner), None)
            b = next((x for x in pets if x.owner_id == foe), None)
            if not a or not b or a is b:
                return dict(error="Обери суперника")
            if not B.eligible(a) or not B.eligible(b):
                return dict(error=_unfit(b if B.eligible(a) else a))
            fa, fb = B.Fighter.of(a, B.DUEL), B.Fighter.of(b, B.DUEL)
            chance = B.win_chance(fa, fb)
            d = B.duel(fa, fb, self.rng)
            for k in [k for k, v in self._fights.items() if time.time() - v["at"] > FIGHT_TTL and not v.get("tour")]:
                del self._fights[k]
            while len(self._fights) >= FIGHT_CAP:
                self._fights.popitem(last=False)
            fid = secrets.token_hex(8)
            self._fights[fid] = dict(owner=owner, foe=foe, d=d, chance=chance, at=time.time())
            return self._duel_view(a, b, fid, d, chance, 0)

    def _duel_view(self, a: E.Pet, b: E.Pet, fid: str, d: B.Duel, chance: float, since: int) -> dict:
        """A duel between rounds: what happened since log line `since`, and what the player can do now."""
        gear = [[dict(name=sprites.item_name(it), label=B.item_label(it)) for it in p.equipped.values() if B.item_label(it)]
                for p in (a, b)]
        return dict(owners=[a.owner_id, b.owner_id], paused=True, duel=True, fight=fid, log=d.log[since:], **{"from": since},
                    fighters=d.info(), round=d.rnd, rounds=d.max_rounds, chance=round(chance, 3), gear=gear,
                    moves=B.duel_moves(d, 0), tell=B.duel_tell(d, 1, self.rng))

    async def spar_move(self, owner: int, fight: str, move: str) -> dict:
        """One round of a duel: the player's move against the opponent's. The fight id belongs to the player who
        started it. Returns the next round to decide (`paused`) or the finished fight; `log` holds only the new lines."""
        async with self.lock:
            ent = self._fights.get(fight)
            if not ent or ent["owner"] != owner:
                return dict(error="Цей бій уже скінчився")
            d: B.Duel = ent["d"]
            if move != B.SURRENDER and move not in {m["key"] for m in B.duel_moves(d, 0)}:
                return dict(error="Такого ходу зараз нема")
            pets = await self.pets()
            a = next((x for x in pets if x.owner_id == owner), None)
            b = next((x for x in pets if x.owner_id == ent["foe"]), None)
            if not a or not b or not B.eligible(a) or not B.eligible(b):
                del self._fights[fight]
                return dict(error="Суперник вибув із бою")
            n = len(d.log)
            r = B.duel_round(d, move, None, self.rng)
            ent["at"] = time.time()
            if not r:
                return self._duel_view(a, b, fight, d, ent["chance"], n)
            del self._fights[fight]
            res = await self._duel_done(ent, pets)
            res.update(log=r.log[n:], duel=True, **{"from": n})
        return res

    async def _duel_done(self, ent: dict, pets: list[E.Pet]) -> dict:
        """A duel is over (or abandoned: then the pets fight it out themselves): the consequences, and the bracket if
        it was a tournament match. Call with the lock held and the entry already taken out of `_fights`."""
        d: B.Duel = ent["d"]
        while not d.done:
            B.duel_round(d, None, None, self.rng)
        by = {x.owner_id: x for x in pets}
        a, b = by[ent["owner"]], by[ent["foe"]]
        res = self._after(a, b, d.result, ent["chance"])
        if ent.get("tour"):
            st = await self._state()
            t = st.get("tour")
            if t and t["status"] == "running" and ent["tour"] not in t["results"]:
                self._tour_record(st, t, by, ent["tour"], res)
                await self.save(*pets)
                await self._save_state(st)
                return res
        await self.save(a, b)
        return res

    async def _flush_fights(self, owner: int, pets: list[E.Pet]) -> None:
        """A duel nobody finished (the page was closed): the pets fight it out themselves."""
        by = {x.owner_id: x for x in pets}
        for fid in [k for k, v in self._fights.items() if v["owner"] == owner]:
            ent = self._fights.pop(fid)
            a, b = by.get(owner), by.get(ent["foe"])
            if a and b and B.eligible(a) and B.eligible(b):
                await self._duel_done(ent, pets)

    def _battle(self, a: E.Pet, b: E.Pet, sa: str, sb: str) -> dict:
        fa, fb = B.Fighter.of(a, sa), B.Fighter.of(b, sb)
        return self._after(a, b, B.fight(fa, fb, self.rng), B.win_chance(fa, fb))

    def _after(self, a: E.Pet, b: E.Pet, r: B.BattleResult, chance: float) -> dict:
        """Apply the consequences of a finished fight; the dict the UI shows (what the fight gave, the record)."""
        w, l = (a, b) if r.winner == 0 else (b, a)
        wn, ln = B.aftermath(w, l, self.rng, surrender=r.surrendered >= 0)
        return dict(owners=[a.owner_id, b.owner_id], winner=[a.owner_id, b.owner_id][r.winner], rounds=r.rounds,
                    log=r.log, fighters=r.fighters, text=r.text, chance=round(chance, 3), highlights=r.highlights,
                    surrendered=r.surrendered, notes={w.owner_id: wn, l.owner_id: ln},
                    rec={p.owner_id: dict(elo=int(p.flags["elo"]), rank=B.rank(p), line=B.record(p)) for p in (a, b)})

    async def tour_view(self, owner: int) -> dict:
        st = await self._state()
        t = st.get("tour")
        pets = {p.owner_id: p for p in await self.pets(tick=False)}
        me = pets.get(owner)
        out = dict(tour=None, eligible=sum(B.eligible(p) for p in pets.values()),
                   history=st.get("tour_hist", [])[-5:][::-1], strategies=[(k, *v) for k, v in B.STRATEGIES.items()],
                   my_strategy=(t or {}).get("strategies", {}).get(str(owner), ""),
                   me=dict(elo=me.flags.get("elo", 1000), rank=B.rank(me), line=B.record(me), wins=me.flags.get("wins", 0),
                           losses=me.flags.get("losses", 0), money=int(me.money)) if me else None)
        if not t:
            return out

        def who(o: int) -> dict | None:
            p = pets.get(o)
            if not o or not p:
                return None
            f = B.Fighter.of(p)
            return dict(owner=o, name=p.name, emoji=E.SPECIES_EMOJI.get(p.species, "🐾"), elo=p.flags.get("elo", 1000),
                        power=f.power, npc=o >= NPC_BASE, mine=o == owner)
        rounds = []
        for ri, rnd in enumerate(t["rounds"]):
            ms = []
            for mi, (a, b) in enumerate(rnd):
                key = f"{ri}-{mi}"
                res = t["results"].get(key)
                bets = t["bets"].get(key, {})
                ms.append(dict(key=key, a=who(a), b=who(b), winner=res["winner"] if res else 0,
                               bye=bool(res and res.get("bye")), my_bet=bets.get(str(owner))))
            rounds.append(ms)
        nxt = self._next_match(t)
        cur = None
        if nxt:
            ri, mi = nxt
            a, b = t["rounds"][ri][mi]
            pa, pb = pets.get(a), pets.get(b)
            if pa and pb:
                ch = B.win_chance(B.Fighter.of(pa), B.Fighter.of(pb))
                cur = dict(key=f"{ri}-{mi}", a=who(a), b=who(b), chance=round(ch, 3),
                           odds=[round(0.9 / max(ch, 0.05), 2), round(0.9 / max(1 - ch, 0.05), 2)])
        out["tour"] = dict(id=t["id"], status=t["status"], rounds=rounds, current=cur, champion=t.get("champion"),
                           prize=t["prize"], last=t.get("last"))
        return out

    @staticmethod
    def _next_match(t: dict) -> tuple[int, int] | None:
        for ri, rnd in enumerate(t["rounds"]):
            for mi, (a, b) in enumerate(rnd):
                if f"{ri}-{mi}" not in t["results"]:
                    if ri > 0 and (not a or not b) and not Sandbox._feeders_done(t, ri, mi):
                        return None
                    return ri, mi
        return None

    @staticmethod
    def _feeders_done(t: dict, ri: int, mi: int) -> bool:
        return all(f"{ri - 1}-{2 * mi + k}" in t["results"] for k in (0, 1))

    async def tour_new(self) -> str:
        async with self.lock:
            st = await self._state()
            if st.get("tour") and st["tour"]["status"] == "running":
                return "Турнір уже йде"
            pets = [p for p in await self.pets() if B.eligible(p)]
            if len(pets) < 3:
                return "Потрібно хоча б 3 пети-підлітки й старші (🏘 сусіди дорослішають, поки ти граєш)"
            rounds = B.bracket(pets, self.rng)
            n = sum(1 for r in rounds[0] for o in r if o)
            st["tour"] = dict(id=int(E.now()), status="running", rounds=rounds, results={}, bets={}, strategies={},
                              prize=300 * n, champion=None, last=None)
            self._skip_byes(st["tour"], {p.owner_id: p for p in pets})
            await self._save_state(st)
        return f"🏆 Турнір на {n} бійців! Призовий фонд {300 * n} ₴"

    async def tour_strategy(self, owner: int, strategy: str) -> str:
        if strategy not in B.STRATEGIES:
            return "Невідома тактика"
        async with self.lock:
            st = await self._state()
            if not st.get("tour"):
                return "Турніру нема"
            st["tour"]["strategies"][str(owner)] = strategy
            await self._save_state(st)
        return f"Тактика на турнір: {B.STRATEGIES[strategy][0]}"

    async def tour_bet(self, owner: int, key: str, side: int, amount: int = 50) -> str:
        if side not in (0, 1):   # a crafted request: there are two corners, and money must not go before the check
            return "Обери, на кого ставиш"
        async with self.lock:
            st = await self._state()
            t = st.get("tour")
            if not t or t["status"] != "running":
                return "Турніру нема"
            nxt = self._next_match(t)
            if not nxt or f"{nxt[0]}-{nxt[1]}" != key:
                return "Ставки приймаються лише на поточний бій"
            pets = await self.pets()
            me = next((x for x in pets if x.owner_id == owner), None)
            ri, mi = nxt
            if not me or not me.alive:
                return "Ставити можна лише гаманцем свого живого пета"
            if owner in t["rounds"][ri][mi]:
                return "На свій бій ставити не можна — це договірняк 🤨"
            if str(owner) in t["bets"].get(key, {}):
                return "Ставку на цей бій уже зроблено"
            if me.money < amount:
                return "Не вистачає грошей"
            a, b = t["rounds"][ri][mi]
            fa = B.Fighter.of(next(x for x in pets if x.owner_id == a))
            fb = B.Fighter.of(next(x for x in pets if x.owner_id == b))
            ch = B.win_chance(fa, fb)
            odds = round(0.9 / max(ch if side == 0 else 1 - ch, 0.05), 2)
            me.money -= amount
            t["bets"].setdefault(key, {})[str(owner)] = [side, amount, odds]
            await self.save(me)
            await self._save_state(st)
        return f"🎰 Ставка {amount} ₴ на {inflect([fa.name, fb.name][side], "acc", [fa.gender, fb.gender][side])} (×{odds})"

    def _skip_byes(self, t: dict, by: dict) -> None:
        """Resolve byes and walkovers until the next match has two fighters (or the bracket is done),
        so the arena always has a real match to show."""
        while (nxt := self._next_match(t)):
            ri, mi = nxt
            a, b = t["rounds"][ri][mi]
            ok_a, ok_b = bool(by.get(a) and B.eligible(by[a])), bool(by.get(b) and B.eligible(by[b]))
            if ok_a and ok_b:
                return
            win = a if ok_a else b if ok_b else 0
            key = f"{ri}-{mi}"
            t["results"][key] = dict(winner=win, bye=True)
            self._promote(t, ri, mi, win)
            self._refund(t, key, by)

    async def tour_next(self, owner: int = 0, duel: bool = False) -> dict:
        """Play the next match (byes and walkovers resolve instantly). Returns the battle or a status. With `duel`,
        a match of `owner`'s own pet is a duel in rounds: the answer is the duel waiting for a move (see `spar`),
        and `spar_move` plays it; the bracket moves on when it ends."""
        async with self.lock:
            st = await self._state()
            t = st.get("tour")
            if not t or t["status"] != "running":
                return dict(error="Турніру нема")
            pets = await self.pets()
            by = {p.owner_id: p for p in pets}
            while True:
                nxt = self._next_match(t)
                if not nxt:
                    break
                ri, mi = nxt
                key = f"{ri}-{mi}"
                a, b = t["rounds"][ri][mi]
                pa, pb = by.get(a), by.get(b)
                ok_a, ok_b = bool(pa and B.eligible(pa)), bool(pb and B.eligible(pb))
                left = next((k for k, v in self._fights.items() if v.get("tour") == key), None)
                if left:  # this match was started as a duel and left: the pets finish it, no second try
                    ent = self._fights.pop(left)
                    if ok_a and ok_b:
                        return await self._duel_done(ent, pets)
                if not (ok_a and ok_b):  # bye or walkover (pet died / jailed / in hospital)
                    win = a if ok_a else b if ok_b else 0
                    t["results"][key] = dict(winner=win, bye=True)
                    self._promote(t, ri, mi, win)
                    self._refund(t, key, by)
                    continue
                if duel and owner in (a, b) and owner < NPC_BASE:
                    me, foe = (pa, pb) if owner == a else (pb, pa)
                    fa, fb = B.Fighter.of(me, B.DUEL), B.Fighter.of(foe, B.DUEL)
                    chance = B.win_chance(fa, fb)
                    d = B.duel(fa, fb, self.rng)
                    fid = secrets.token_hex(8)
                    self._fights[fid] = dict(owner=owner, foe=foe.owner_id, d=d, chance=chance, at=time.time(), tour=key)
                    await self.save(*pets)
                    await self._save_state(st)
                    return dict(self._duel_view(me, foe, fid, d, chance, 0), key=key)
                strat = t["strategies"]
                sa = strat.get(str(a)) or B.auto_strategy(pa, self.rng)
                sb = strat.get(str(b)) or B.auto_strategy(pb, self.rng)
                res = self._battle(pa, pb, sa, sb)
                self._tour_record(st, t, by, key, res)
                await self.save(*pets)
                await self._save_state(st)
                return res
            champ = self._finish(t, by, st) if t["status"] == "running" else t.get("champion")
            await self.save(*pets)
            await self._save_state(st)
            return dict(done=True, champion=champ)

    def _tour_record(self, st: dict, t: dict, by: dict, key: str, res: dict) -> None:
        """Write a played match into the bracket: the winner moves on, bets are paid, the champion is crowned."""
        ri, mi = (int(x) for x in key.split("-"))
        a = t["rounds"][ri][mi][0]
        res["key"], res["round"] = key, ri
        t["results"][key] = dict(winner=res["winner"])
        self._promote(t, ri, mi, res["winner"])
        res["bets"] = self._settle(t, key, 0 if res["winner"] == a else 1, by)
        t["last"] = key
        self._skip_byes(t, by)
        if not self._next_match(t):
            res["champion"] = self._finish(t, by, st)

    @staticmethod
    def _promote(t: dict, ri: int, mi: int, win: int) -> None:
        if ri + 1 < len(t["rounds"]):
            t["rounds"][ri + 1][mi // 2][mi % 2] = win

    def _refund(self, t: dict, key: str, by: dict) -> None:
        for o, (side, amount, odds) in t["bets"].get(key, {}).items():
            if by.get(int(o)):
                by[int(o)].money += amount

    def _settle(self, t: dict, key: str, won_side: int, by: dict) -> list[str]:
        lines = []
        for o, (side, amount, odds) in t["bets"].get(key, {}).items():
            p = by.get(int(o))
            if not p:
                continue
            if side == won_side:
                pay = int(amount * odds)
                p.money += pay
                lines.append(f"✅ {p.name}: +{pay} ₴")
            else:
                lines.append(f"❌ {p.name}: −{amount} ₴")
        return lines

    def _finish(self, t: dict, by: dict, st: dict) -> dict | None:
        t["status"] = "done"
        final = t["rounds"][-1][0]
        champ_id = t["results"].get(f"{len(t['rounds']) - 1}-0", {}).get("winner") or final[0] or final[1]
        champ = by.get(champ_id)
        if not champ:
            return None
        second = next((o for o in final if o and o != champ_id), 0)
        B.crown(champ, t["prize"], self.rng)
        title = champ.g("Чемпіон", "Чемпіонка")
        champ.note("battle", f"🏆 {champ.name} — {title.upper()} ТУРНІРУ! +{t['prize']} ₴ і золота корона")
        if by.get(second):
            s2 = by[second]
            s2.apply(dict(money=t["prize"] // 3, item="medal@11", xp=20), None, self.rng)
            s2.note("battle", f"🥈 {s2.name} — {s2.g('фіналіст', 'фіналістка')} турніру (+{t['prize'] // 3} ₴)")
        t["champion"] = dict(owner=champ_id, name=champ.name, emoji=E.SPECIES_EMOJI.get(champ.species, "🐾"), title=title)
        st.setdefault("tour_hist", []).append(f"{E.kyiv():%d.%m} 🏆 {champ.name} (з {len(t['rounds'][0]) * 2} учасників)")
        self.world_feed.append(f"{E.kyiv():%d.%m %H:%M} 🏆 {title} турніру: {champ.name}")
        return t["champion"]

    async def fight_png(self, a: int, b: int) -> bytes | None:
        pets = {p.owner_id: p for p in await self.pets(tick=False)}
        if a not in pets or b not in pets:
            return None
        return await asyncio.to_thread(sprites.render_group, [pets[a].look("club"), pets[b].look("club")], "club", 2,
                                       "fight")

    # --- images ----------------------------------------------------------------------------------
    async def pet_gif(self, owner: int) -> bytes | None:
        p = await self.pet(owner, tick=False)
        return await asyncio.to_thread(sprites.render_gif, p.look()) if p else None

    async def card_png(self, owner: int) -> bytes | None:
        """The life card (a whole life on one picture) of the pet — alive or dead."""
        pets = await self.pets(tick=False)
        p = next((x for x in pets if x.owner_id == owner and x.state != "egg"), None)
        if not p:
            return None
        summary = E.life_summary(p, {x.pid: x.name for x in pets})
        return await asyncio.to_thread(card.render_life_card, p.look(), summary)

    async def scene(self, owner: int, mood: str = "") -> tuple | None:
        """The adventure picture: (looks, background, between); between is None for a pet alone. With nothing pending
        it is the latest adventure again (the result screen), and `mood` sets the pet's face."""
        pets = await self.pets(tick=False)
        p = next((x for x in pets if x.owner_id == owner), None)
        e = E.EVENTS.get(p.pending.get("id", "")) if p and p.pending else None
        if e:
            self.last_scene[owner] = (e.bg if E.bg_ok(e.bg) else "", p.pending.get("other"))
        if not p or owner not in self.last_scene:
            return None
        bg, pid = self.last_scene[owner]
        bgx = E.scene(bg or p.home, p.flags)  # the season and the night, like the two-pet scenes always had
        me = p.look(bgx)
        if p.alive and mood in MOODS:
            me = replace(me, mood=mood)
        other = next((x for x in pets if x.pid == pid), None) if pid else None
        if not other:
            return [me], bgx, None
        st = p.status.get(other.pid, "")
        between = ("heart" if st in ("crush", "partner") else "fight" if st in ("rival", "enemy")
                   else "broken" if st == "ex" else "chat")
        return [me, other.look(bgx)], bgx if E.bg_ok(bgx) else "meadow", between

    async def event_png(self, owner: int, mood: str = "") -> bytes | None:
        got = await self.scene(owner, mood)
        if not got:
            return None
        looks, bg, between = got
        if between is None:
            return await asyncio.to_thread(sprites.render_png, looks[0])
        return await asyncio.to_thread(sprites.render_group, looks, bg, 2, between)

    async def tryon(self, owner: int, item: str = "", bg: str = "") -> sprites.Look | None:
        """The pet in an item it owns or could buy today, or in a place: the pictures of the wardrobe, bazaar and homes."""
        p = await self.pet(owner, tick=False)
        if not p or p.state == "egg":
            return None
        look = p.look(bg if E.bg_ok(bg) else "")
        if item:
            sold = {s["id"] for s in E.shop_stock(SANDBOX, E.kyiv().strftime("%Y-%m-%d")) if s["kind"] == "item"}
            if item not in sold and item not in p.items:
                return None
            slot = E.item_slot(item)
            look = replace(look, items=[i for i in look.items if E.item_slot(i) != slot] + [item])
        return look

    @staticmethod
    def species_canvas(species: str, locked: bool = False) -> "sprites.Canvas | None":
        """The start screen: a typical grown-up of a species, 40×40 (the empty edge of the 48×48 scene is cut off).
        A locked one is its shadow. The same picture every time: genes are the first natural ones, not random."""
        if species not in sprites.SPECIES:
            return None
        own = {gene: next(k for k, v in sprites.GENES[gene].items() if v[1] == species) for gene in ("ears", "tail", "face")}
        h, s, v = sprites.NATURAL[species][0]
        look = sprites.Look(genes=sprites.Genome(species=species, hue=h, sat=s, val=v, **own), stage=3, mood="ok")
        cv = sprites.Canvas(PORTRAIT, PORTRAIT)
        pet = sprites.pet_layer(look, 0)[0].px
        scene = {} if locked else sprites.frame_canvases(look, 1)[0].px
        for x in range(PORTRAIT):
            for y in range(PORTRAIT):
                q = (x + (sprites.N - PORTRAIT) // 2, y + (sprites.N - PORTRAIT) // 2)
                cv.px[(x, y)] = scene[q] if scene else SHADOW if q in pet else SHADOW_BG
        return cv

    async def tryon_png(self, owner: int, item: str = "", bg: str = "") -> bytes | None:
        look = await self.tryon(owner, item, bg)
        return await asyncio.to_thread(sprites.render_png, look) if look else None

    def _lives(self, owner: int, p: "E.Pet | None" = None) -> list[dict]:
        """What every life of this player left (graves), plus the pet that lives now. The life of the day is not
        part of the dynasty and does not count."""
        lives = [r.get("life") or {} for r in self.db.graves if r["chat_id"] == SANDBOX and r["owner_id"] == owner]
        if p and p.state != "dead" and p.state != "egg":
            lives.append(life_summary(p.to_dict()))
        return [x for x in lives if x and not x.get("daily")]

    def unlocked(self, owner: int, p: "E.Pet | None" = None) -> set[str]:
        """Species this player may start a new line with: the first three, one more per fulfilled dream, and every
        species a life of theirs has already been (so nothing a player had before the locks disappears)."""
        if self.daily or not self.locks:
            return set(sprites.SPECIES)
        lives = self._lives(owner, p)
        dreams = len({x["goal"] for x in lives if x.get("dream")})
        return set(START_SPECIES) | {sp for sp, n in SPECIES_UNLOCK if dreams >= n} | \
            {x["species"] for x in lives if x.get("species") in E.SPECIES_EMOJI}

    def relics(self, owner: int, p: "E.Pet | None" = None) -> list[str]:
        """Things a new pet of this player starts with: one for every dream any life of theirs fulfilled."""
        if self.daily:
            return []
        return [DREAM_RELIC[g] for g in sorted({x["goal"] for x in self._lives(owner, p) if x.get("dream")})
                if DREAM_RELIC.get(g) in sprites.ITEMS]

    def album(self, owner: int, p: "E.Pet | None" = None) -> dict:
        """The family album: what this player has collected over all the lives of the dynasty (finished ones from the
        graves, plus the pet that lives now). Counted, not scored: dreams come true, species, roles, achievements,
        records, the endings and the kinds of death, scars; what is not seen yet comes with a hint (`hint`)."""
        lives = self._lives(owner, p)
        dreams = {x["goal"] for x in lives if x.get("dream") and x.get("goal") in E.GOALS}
        species = {x["species"] for x in lives if x.get("species") in E.SPECIES_EMOJI}
        roles = {r for x in lives for r in x.get("roles", ()) if r in E.ROLES}
        ach = {a for x in lives for a in x.get("ach", ())}
        finals = {x["final"] for x in lives if x.get("final")}
        deaths = {x["death"] for x in lives if x.get("death")}
        scars = {s for x in lives for s in x.get("scars", ()) if s in E.SCARS}
        unlocked = self.unlocked(owner, p)
        need = dict(SPECIES_UNLOCK)

        def sp_hint(k: str) -> str:
            return "" if k in unlocked else f"🔒 відкриється, коли збудеться {ORDINAL[need[k]]} мрія"
        return dict(
            lives=len(lives),
            dreams=dict(got=len(dreams), of=len(E.GOALS), items=[dict(name=E.GOALS[g], done=g in dreams,
                        hint="" if g in dreams else f"річ на згадку: {E.item_name(DREAM_RELIC[g])}") for g in sorted(E.GOALS)]),
            species=dict(got=len(species), of=len(E.SPECIES_EMOJI), items=[dict(name=f"{e} {E.species_name(k)}", done=k in species,
                         hint=sp_hint(k)) for k, e in E.SPECIES_EMOJI.items()]),
            roles=dict(got=len(roles), of=len(E.ROLES), items=[dict(name=v["name"], done=k in roles) for k, v in E.ROLES.items()]),
            finals=dict(got=len(finals), of=len(FINALS), items=[dict(name=n, done=k in finals, hint="" if k in finals else h)
                                                                for k, (n, h) in FINALS.items()]),
            deaths=dict(got=len(deaths), of=len(E.DEATH_KINDS), items=[dict(name=n, done=k in deaths, hint="" if k in deaths else h)
                                                                      for k, (n, h) in E.DEATH_KINDS.items()]),
            scars=dict(got=len(scars), of=len(E.SCARS), items=[dict(name=v["name"], done=k in scars, hint="" if k in scars else SCAR_HINTS.get(k, ""))
                                                              for k, v in E.SCARS.items()]),
            unseen=self._unseen(lives, dreams, unlocked, finals, deaths),
            achievements=len(ach),
            records=dict(years=max((x.get("years", 0) for x in lives), default=0), money=max((x.get("money", 0) for x in lives), default=0),
                         adventures=max((x.get("adventures", 0) for x in lives), default=0)))

    @staticmethod
    def _unseen(lives: list[dict], dreams: set, unlocked: set, finals: set, deaths: set) -> list[str]:
        """«Чого ще не бачив»: three hints, stable between two deaths (picked by the number of lives)."""
        out = []
        locked = [k for k, _ in SPECIES_UNLOCK if k not in unlocked]
        if locked:
            n = dict(SPECIES_UNLOCK)[locked[0]]
            out.append(f"{E.SPECIES_EMOJI[locked[0]]} новий вид відкриється, коли збудеться {ORDINAL[n]} мрія (уже збулося: {len(dreams)})")
        out += [f"📖 фінал «{n}»: {h}" for k, (n, h) in FINALS.items() if k not in finals]
        out += [f"⚰️ {n}: {h}" for k, (n, h) in E.DEATH_KINDS.items() if k not in deaths and k != "old"]
        if not any(x.get("kids") for x in lives):
            out.append("🥚 дитина: пара з сусідом або прийомне яйце від лікаря Остапа чи Гаврика")
        if not out:
            return []
        k = len(lives) % len(out)
        return (out[k:] + out[:k])[:3]

    def _ancestors(self, owner: int) -> list[dict]:
        rows = [r for r in self.db.graves if r["chat_id"] == SANDBOX and r["owner_id"] == owner]
        return [dict(name=r["name"], gen=r["gen"], cause=r["cause"]) for r in rows[-8:][::-1]]

    async def zoo_png(self) -> bytes | None:
        pets = [p for p in await self.pets(tick=False) if p.state != "dead"][:12]
        if not pets:
            return None
        return await asyncio.to_thread(sprites.render_group, [p.look() for p in pets], "meadow", 4, "",
                                       [p.name[:12] for p in pets])


def daily_seed(date: str) -> str:
    """The seed of the life of the day: the date and the content (a new build with other events is another life)."""
    return f"daily|{date}|{zlib.crc32(','.join(sorted(E.EVENTS)).encode()):08x}"


DAILY_STARS = (("🌟", "мрія збулася"), ("📅", "80 років і більше"), ("🥚", "є дитина"), ("🩹", "без рубців"),
               ("🎲", "удач більше, ніж провалів"))


def daily_stars(p: E.Pet) -> list[tuple[str, str, bool]]:
    """Five yes/no stars of the life of the day: easy to compare at a glance, no hidden formula."""
    c = p.counters
    got = (bool(p.flags.get("dream_done")), p.years >= 80, p.children > 0, not p.scars(), c.get("ok", 0) > c.get("fail", 0))
    return [(i, t, g) for (i, t), g in zip(DAILY_STARS, got)]


def daily_view(date: str, p: "E.Pet | None") -> dict:
    """What the page shows in the life of the day: the date, the stars so far and, at the end, the text to share."""
    out = dict(date=date, label=f"{date[8:]}.{date[5:7]}", stars=[], n=0, share="")
    if not p or p.state == "egg":
        return out
    stars = daily_stars(p)
    n = sum(g for _, _, g in stars)
    c = p.counters
    out.update(stars=[dict(icon=i, text=t, got=g) for i, t, g in stars], n=n)
    if p.state == "dead":
        money = f"{c.get('money_max', 0):,}".replace(",", "\u00a0")
        out["share"] = (f"Kit the Cat · Життя дня {out['label']} · {p.name} {E.SPECIES_EMOJI.get(p.species, '🐾')}\n"
                        f"{'⭐' * n}{'☆' * (5 - n)} · 📅 {int(p.years)} · 💰 {money} ₴ · 🎲 {c.get('ok', 0)}✅ {c.get('fail', 0)}❌"
                        + (f" · 🩹 {len(p.scars())}" if p.scars() else "") + (" · 🌟 мрія" if p.flags.get("dream_done") else ""))
    return out


def key_decision(p: E.Pet, e: "E.Event", other: "E.Pet | None") -> bool:
    """A decision the player makes by hand (no «Хай вирішить пет»): a dream step, a story step, the closing scene of
    a life, or a choice with a high stake."""
    if e.id.startswith("dr_") or e.story or e.id in E.FINAL_SCENES:
        return True
    return any(p.stake(c)["level"] >= 2 for _, c in p.options(e, other))


def chapter_open(p: E.Pet) -> None:
    """The snapshot a chapter card is measured against (kept in flags, so old saves just start one now)."""
    if p.flags.get("_ch") or not p.alive:
        return
    p.flags["_ch"] = dict(ph=p.phase(), y=round(p.years, 2), ts=int(E.now()), ev=p.events_done,
                          ok=p.counters.get("ok", 0), fail=p.counters.get("fail", 0),
                          tiers={k: p.tier(k) for k in ("money", *E.LIFE)},
                          skills={k: round(p.skills.get(k, 0), 1) for k in E.SKILLS})


def _quests(p: E.Pet) -> list[dict]:
    """The serials and quests of this life: how far they went and how they ended."""
    out = []
    for sid, st in p.series.items():
        s = E.SERIES.get(sid)
        if s:
            out.append(dict(title=s["title"], ep=st.get("ep", 0), end=p.fmt(s["ends"].get(st.get("end"), "")) if st.get("end") else ""))
    return out


def _idle(p: E.Pet) -> str:
    """What the pet is up to between adventures; stays the same until the next decision moves the clock."""
    lines = IDLE[p.phase()]
    return p.fmt(lines[zlib.crc32(f"{p.pid}:{p.years}".encode()) % len(lines)])


def _pay_view(p: E.Pet) -> dict:
    """The income preview as JSON for the browser: base range, extras, upkeep, tax and net."""
    pv = E.income_preview(p)
    return dict(pv, job=list(pv["job"]) if pv["job"] else None, net=list(pv["net"]), extra=[list(x) for x in pv["extra"]])


def _last_pay(p: E.Pet) -> dict | None:
    """The last daily payout [game_day, income, cost of living, tax] from the pet's flags, with the money after it."""
    lp = p.flags.get("_last_pay")
    return dict(day=lp[0], inc=lp[1], cost=lp[2], tax=lp[3], money=int(p.money)) if lp else None


def _look_key(p: E.Pet) -> str:
    """Changes whenever the sprite would change → the UI reloads the GIF only then."""
    return str(abs(hash(repr(p.look()))))
