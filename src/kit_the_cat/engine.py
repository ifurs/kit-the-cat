"""Pet life simulation — pure logic, no Telegram.

A Pet is one JSON document per (chat, owner). Time is simulated lazily: tick() advances everything since
the last tick in ≤1 h steps (stats decay, role passives, ageing, daily pay/bills, jail, death). Life events
come from the content/ DSL (content/dsl.py is the contract: every KNOWN_FX / KNOWN_REQ key is implemented
in Pet.apply / Pet.meets). The owner picks a choice; the chat can advise (votes) and bet; if nobody answers
the pet decides by its personality. Everything that happens is journaled into Pet.log (drained by the DB).

The clock is pluggable (engine.clock) so scripts/simulate.py can run 40 days in seconds.
"""
import inspect
import math
import re
import random
import time
from dataclasses import dataclass, field
from datetime import datetime

from .tz import TZ
from . import sprites
from .grammar import CASES, GENDERS, inflect, pick
from .content import events as event_content
from .content.dsl import years as parse_years
from .content.cast import BOND_MAX, BOND_MIN, CAST, bond_word
from .content.dsl import (AGE_MILESTONES, CAST_STATES, FINAL_SCENES, FIRST_CHILD, JAIL_START, KNOWN_REQ, RELEASE_SCENES, Choice,
                          Event, Out, ch, ev, o)
from .content.economy import (BACKGROUND_PRICES, EDUCATION, FOOD, HOME_UPKEEP, ITEM_SKILL, ITEM_SKILL_CAP, JOBS,
                              MYSTERY_BOX, PENSION, POCKET, POTION, PRICES, ROLE_FOOD, WEALTH_TAX, WELFARE)
from .content.series import SERIES
from .content.scars import SCARS
from .content.persona import (EPITAPHS, FEARS, FOOD_CASES, FOODS, GOALS, NAME_SUFFIX, NAMES, PERKS, QUIRKS, TEMPER_F,
                              short_name,
                              TEMPERAMENTS, food_in)
from .content.voices import VOICES

VOICE_CHANCE = 0.4   # share of events with the pet's inner voice over them
VOICE_PUSH = 0.6     # …when a choice is in its character: how often the voice leans towards it instead
NOBODY = dict(gen="когось", dat="комусь", acc="когось", ins="кимось", loc="комусь", voc="хтосю")  # no second pet
SPEED = 1.0          # >1 = game time runs faster (set from PET_SPEED)
DAY = 86400
clock = time.time    # replaced by the simulator


ON_LIFE = None   # host hook: ON_LIFE(kind, pet) on "born" / "heir" (a new egg), "hatched", "died" (docs/INTEGRATION.md § Metrics)


def life_hook(kind: str, p: "Pet") -> None:
    """Tell the host about a moment of a life (metrics: how many reach the first death and start a second life).
    A failing hook never breaks the game."""
    if ON_LIFE is not None:
        try:
            ON_LIFE(kind, p)
        except Exception:
            pass


def now() -> float:
    return clock()


def hour() -> float:
    """Real seconds in one game hour."""
    return 3600 / SPEED


def kyiv(t: float | None = None) -> datetime:
    return datetime.fromtimestamp(now() if t is None else t, TZ)


def game_hour(t: float | None = None) -> int:
    t = now() if t is None else t
    if SPEED == 1:
        return kyiv(t).hour
    return int(((t + 3 * 3600) * SPEED % DAY) // 3600)


def is_night(t: float | None = None) -> bool:
    h = game_hour(t)
    return h >= 22 or h < 6


def game_day(t: float | None = None) -> int:
    t = now() if t is None else t
    return int((t + 3 * 3600) * SPEED // DAY)


TRAITS = {
    "toxic": "🤬 токсичність", "gambler": "🎰 азарт", "dark": "💀 темрява", "party": "🌙 тусовки",
    "patriot": "🇺🇦 патріотизм", "glutton": "🍔 ненажерливість", "love": "💖 ніжність", "mystic": "🔮 містика",
}
SKILLS = {"str": "💪", "int": "🧠", "cha": "😎", "luck": "🍀"}
SKILL_NAMES = {"str": "сила", "int": "розум", "cha": "харизма", "luck": "удача"}
STATS = {"hunger": "🍖", "mood": "😊", "clean": "🧼", "health": "❤️", "energy": "⚡"}
STAGES = {0: "🥚 Яйце", 1: "👶 Малюк", 2: "🧒 Підліток", 3: "🧑 Дорослий", 4: "👴 Старий"}
STAGES_F = {**STAGES, 1: "👶 Малятко", 3: "🧑 Доросла", 4: "👵 Старенька"}
SPECIES_EMOJI = {"pig": "🐷", "cat": "🐱", "dog": "🐶", "fox": "🦊", "horse": "🐴", "axolotl": "🦎", "bird": "🐦", "frog": "🐸"}
SPECIES_NAME = {"pig": "Свинка", "cat": "Котик", "dog": "Песик", "fox": "Лисичка", "horse": "Конячка",
                "axolotl": "Аксолотль", "bird": "Пташка", "frog": "Жабка"}
SPECIES_NAME_F = {**SPECIES_NAME, "cat": "Кішечка", "dog": "Собачка"}   # the rest sound the same for a girl
FALLBACK_NAMES = {"m": ["Бублик", "Пончик", "Шпротик", "Кексик", "Пиріжок", "Ґудзик", "Мармелад", "Чіпс", "Сирник",
                        "Кавунчик", "Буряк", "Крендель"],
                  "f": ["Тефтелька", "Пельмінка", "Галушка", "Шкварка", "Цукерка", "Булочка", "Пампушка", "Смаколик"]}
EGG_HOURS = 1.0
# life: upkeep is automatic, age is in years, life stats have tiers. Every decision costs hidden life time
# (content/events.py), the clock adds a slow drift on top: a life of ~80 years takes ~30 real days in the bot.
YEARS_PER_DAY = {1: 4.0, 2: 2.0, 3: 1.4, 4: 1.4}   # passive ageing per game day, by stage (childhood ≈ 3 days)
GOAL_BY_DREAM = {v: k for k, v in GOALS.items()}
LEAN_BONUS = 8           # skill bonus for a choice in the pet's character (temperament lean)
LEAN_OUT = 1.6           # weight × for outcomes that feed the pet's lean trait
LOCK_REQ = ("skill", "has", "money")   # the only requirements a locked button may reveal; any other one stays hidden
LOCK_MAX = 2             # locked buttons shown under one event (Pet.locked_why)
LOCK_HINT = 1 / 3        # chance of the «🔒 З 🧠 40 тут був би ще один варіант» line after an event that showed locked buttons
HEAL_PER_H = 0.3         # natural recovery per game hour for a kid or a teen (hospital: 3)
HEAL_BY_STAGE = {3: 0.3, 4: 0.12}   # × for grown-ups and the old: damage lasts for years, the doctor is worth the money
AILMENT = {3: (0.25, 5, 10), 4: (0.6, 8, 16)}   # per game day by stage: (chance, min, max health lost) — from 40 years
AILMENT_FATAL = 15       # an ailment can kill only a pet whose health is already this low (the «при смерті» warning comes at 30)
AILMENT_FROM = 40        # years: before that nothing aches by itself
AILMENTS = ["прихопило спину", "підскочив тиск", "занило коліно на погоду", "продуло на протязі", "серце нагадало про себе",
            "зуб розболівся саме на вихідні", "поперек сказав «досить»"]
HEAL_PRICE = 150         # 💊 a doctor's visit
LETHAL_HIT = 30          # a choice kills (health → 0) only if it takes at least this much health at once
CRIT_FAIL_HEALTH = 10    # a natural 1 on a check costs this much more health (and mood) on top of the failure
DONE_ACH = "Мрія збулася"  # content/dreams.py gives it when a dream comes true
STAGE_YEARS = {2: 12, 3: 18, 4: 60}
# life phases by age in years (req phase=…): finer than stages, so a 22-year-old and a 48-year-old live different lives
PHASES = {"kid": (0, 12), "teen": (12, 18), "young": (18, 30), "middle": (30, 60), "grand": (60, 999)}
PHASE_NAMES = {"kid": "👶 Дитинство", "teen": "🧒 Юність", "young": "🧑 Молодість", "middle": "🧔 Зрілість",
               "grand": "👴 Старість"}
PHASE_NAMES_F = {**PHASE_NAMES, "middle": "🧑 Зрілість", "grand": "👵 Старість"}
# dreams are stored as text (and GOAL_BY_DREAM maps them back); a girl reads these two in the feminine
DREAM_F = {GOALS["mayor"]: "стати очільницею Конотопа", GOALS["blogger"]: "стати блогеркою-мільйонеркою"}
LIFESPAN_YEARS = (74, 92)
LIFE = {  # key: (icon, name, tier titles at LIFE_STEPS)
    "fame": ("📈", "популярність", ["Ніхто", "Зірка під'їзду", "Мікроблогер", "Медійна персона", "Зірка Євробачення"]),
    "auth": ("🕶", "авторитет", ["Чистий перед законом", "Хуліган з району", "Решала", "Авторитет", "Хрещений батько"]),
    "blat": ("🤝", "блат", ["Ніхто нікого не знає", "Кум у ЦНАПі", "Свій у міськраді", "Людина зі зв'язками",
                           "Телефонне право"]),
    "fin": ("📊", "фінграмотність", ["Гроші під матрацом", "Знає, що таке відсоток", "Веде таблицю витрат", "Інвестор",
                                    "Фінансовий гуру"]),
    "attr": ("✨", "привабливість", ["Звичайний", "Охайний", "Стильний", "Красунчик району", "Ікона стилю"]),
}
LIFE_STEPS = (0, 20, 45, 70, 90)
LIFE_SHORT = {"fame": "слава", "auth": "авторитет", "blat": "блат", "fin": "фінграм.", "attr": "стиль"}
# how a lived choice echoes into life stats: personality builds a reputation (positive deltas only)
LIFE_ECHO = {"party": (("fame", 1.0),), "cha": (("fame", 0.5), ("attr", 0.4), ("blat", 0.3)), "toxic": (("auth", 0.8),),
             "dark": (("auth", 0.5),), "str": (("auth", 0.3),), "int": (("fin", 0.8),), "love": (("attr", 0.4),),
             "patriot": (("blat", 0.4),), "gambler": (("fin", -0.3),)}
# tier titles that differ for a girl (everything else is the same for both)
TIER_F = {"Бідний студент": "Бідна студентка", "Мажор": "Мажорка", "Олігарх": "Олігархиня", "Мікроблогер": "Мікроблогерка",
          "Чистий перед законом": "Чиста перед законом", "Хуліган з району": "Хуліганка з району",
          "Хрещений батько": "Хрещена мати", "Кум у ЦНАПі": "Кума в ЦНАПі", "Свій у міськраді": "Своя в міськраді",
          "Інвестор": "Інвесторка", "Звичайний": "Звичайна", "Охайний": "Охайна", "Стильний": "Стильна",
          "Красунчик району": "Красуня району"}
MONEY_TIERS = [(-1e12, "🕳 У боргах"), (0, "🥫 Бідний студент"), (1000, "🧾 Середній клас"), (5000, "🚗 Мажор"),
               (20000, "🛥 Олігарх")]
UPKEEP = [10, 20, 60, 180, 600]   # ₴/day cost of living by money tier (food, bills, «статус»); adults only
DEBT_FLOOR = -500                  # ordinary losses stop here (a pet does not stumble into a deeper hole); only `credit` goes lower
DEBT_SOFT = 1000                   # a small debt only stops healing; collectors start hurting below this
DEBT_HARD = 3000                   # deeper debt hurts health faster
EVENT_ENERGY = 0          # energy is automatic (kept for hosts that still check it); pace adventures with cooldowns
FOLLOWUP_LEGACY_GRACE = 15  # years a follow-up saved without its own grace window may wait (pets saved before the window existed)
FOLLOWUP_MAX = 3         # a follow-up (e.g. a dream step after a failure) is scheduled at most this often per life
RECENT = 40              # last N events of a pet are not offered again (unless nothing else fits)
SOCIAL_LIFE_MAX = 1      # a social event comes by itself once in a life (then a solo event comes); owners may still arrange a repeat
INFANT_YEARS = 3         # younger pets only live events written for their age (baby_*, an explicit stage/years/phase)
REPEAT_DECAY = 0.3       # weight × this per earlier time the pet lived the event: fresh content first
CAST_BOOST = 2.5         # weight × for events about the recurring characters (content/cast.py): people come back
STORY_MAX = 10           # highlights kept for the life summary
RECAP_KEEP = 8           # lines of «Раніше в серіалі» a series remembers…
RECAP_SHOWN = 4          # …and the last of them an episode shows ({recap_<series>})
TWIST_TAIL = 0.03        # chance of a random mini-twist after any outcome
TWIST_DAILY = 0.04       # chance per pet per game day to queue a twist event
RESURRECT = 0.10         # dead → zombie
RETIRE_YEARS = 72        # a pet still at work retires by itself (the farewell event `old_retire` comes from 60)
FINAL_YEARS = 2.0        # the closing scene (dsl.FINAL_SCENES) is scheduled this long before the lifespan ends
DREAM_FROM = 22.0        # from this age the first step of the pet's dream (dr_<goal>_1) is queued as soon as its req holds…
DREAM_WAIT = 1.0         # …to come this many years later (before: only by chance, and about half of the lives never saw it;
                         # at 14 it was pushed too early: teens failed the first steps and fewer dreams came true)
DREAM_GRACE = 15.0       # …and it may wait this long for a free moment
# how a life can end, for the family album: (name, how it happens — the hint for a kind not seen yet)
DEATH_KINDS = {"old": ("🕯 Від старості", "дожити до кінця відміряного віку"),
               "risk": ("🎲 Ризикована пригода", "сміливий вибір, коли здоров'я вже мало"),
               "event": ("🌀 Раптово в пригоді", "деякі пригоди закінчуються несподівано"),
               "ill": ("🤒 Занедбане здоров'я", "буває, коли після сорока не ходити до лікаря"),
               "debt": ("📞 Борги", "глибокі борги й колектори"),
               "sad": ("🌧 Туга", "довго жити без настрою")}
SCAR_MAX = 3             # scars a life can get (content/scars.py), at most one per life phase
SCAR_TITLE = 3           # …and this many give the life title «Життя пішло шкереберть»
CHILD_FIRST = 2.0        # years after the first child when the «our child grows» chain starts (dsl.FIRST_CHILD)
AGELESS = {"cyborg"}     # roles that do not grow old (no old age, no pension)
JAIL_STEP = 12           # game hours of a sentence each decision behind bars serves, the wait since the previous one
                         # included: an adventure that came 8 h later takes only 4 h more off (24 h ≈ 2 adventures, 96 h ≈ 8)
JAIL_TIME = 1 / 12       # years of life a decision behind bars costs at most: the sentence years were charged at once
RECORD_HOURS = 24        # a stint this long leaves a criminal record (flags["record"]) and a release scene; less is a night in a cell
ADULT_STAGE = 3          # younger pets are never jailed: a minor is put «на облік» instead (flags["oblik"])
TAIL_MIN_YEARS = 12      # no random tail («податкова все бачила») under an event of a small kid
KIND_TRAITS = ("love", "patriot")   # an outcome that grows one of these is a good deed
PENANCE = 3              # good deeds the witch asks of an unkind pet before she helps (engine.witch)
PENANCE_BOOST = 2.5      # weight × for events with a kind choice while the pet owes good deeds
UNKIND = 10              # toxic + dark above love + patriot by this much: the witch looks through the pet
QUANTUM_DODGES = 2       # deaths a quantum pet can slip past in one life (it used to be endless: lives of 130 years)
ROMANTIC = {"crush", "partner", "ex"}
ROMANCE_MIN_STAGE = {"crush": 2, "partner": 3}  # crushes from teen age, couples and children only for adults
STATUS_NAMES = {"friend": "🤝 друг", "bestie": "💛 найкращий друг", "rival": "😤 суперник", "enemy": "⚔️ ворог",
                "crush": "😳 закоханість", "partner": "💍 партнер", "ex": "💔 колишній"}
STATUS_NAMES_F = {**STATUS_NAMES, "friend": "🤝 подруга", "bestie": "💛 найкраща подруга", "rival": "😤 суперниця",
                  "enemy": "⚔️ ворогиня", "partner": "💍 партнерка", "ex": "💔 колишня"}  # of the pet it is about
# journal kinds worth a place in the chronicle / notices (importance 1..3)
IMPORTANCE = {"died": 3, "twist": 3, "role": 3, "heir": 2, "ach": 2, "love": 2, "jail": 2, "tier": 2, "series": 2, "scar": 2,
              "world": 1,
              "job": 1,
              "casino": 1,
              "grew": 1, "hatched": 1, "social": 1, "hungry": 1}


def followup_grace(delay: float) -> float:
    """How long after it is due a follow-up may still come: half its delay, at least a year («in 8y» → until +4y)."""
    return max(1.0, 0.5 * delay)


def followup_window(f: list) -> float:
    """The grace of a queue entry [id, due, grace]; an old two-item entry keeps the old 15-year window."""
    return f[2] if len(f) > 2 else FOLLOWUP_LEGACY_GRACE


# --- supernatural roles -------------------------------------------------------------------------
# genes/items are applied only to the rendered Look (curing restores the pet); if sprites.py draws
# role overlays itself (Look.role), the engine skips its own overrides.
ROLES = {
    "vampire": dict(name="🧛 Вампір", desc="голод майже не мучить, вдень депресує, вночі — король. Кусає ворогів.",
                    name_f="🧛 Вампірка", desc_f="голод майже не мучить, вдень депресує, вночі — королева. Кусає ворогів.",
                    genes={"extra": "fangs"}, items=["cape@10"], undead=True,
                    bonus={"cha": 10}, night_bonus={"cha": 10, "str": 10},
                    ach=("Сто років без сонця", 3)),
    "werewolf": dict(name="🐺 Перевертень", desc="сильний, а вночі злий і ще сильніший.",
                     name_f="🐺 Перевертниця", desc_f="сильна, а вночі зла і ще сильніша.",
                     genes={"ears": "dog_pointy", "extra": "fangs"}, items=["scar"],
                     bonus={"str": 5}, night_bonus={"str": 15},
                     ach=("Дитя повні", 2)),
    "zombie": dict(name="🧟 Зомбі", desc="не лікується сам, зате майже не вмирає з голоду й живе довше.",
                   desc_f="не лікується сама, зате майже не вмирає з голоду й живе довше.",
                   genes={"color": "zombie"}, items=["flies", "plaster"], undead=True,
                   bonus={"str": 10, "cha": -10}, ach=("Живіший за живих", 5)),
    "demon": dict(name="😈 Демон", desc="токсичнішає щодня, але гроші до нього липнуть.",
                  name_f="😈 Демониця", desc_f="токсичнішає щодня, але гроші до неї липнуть.",
                  genes={"ears": "devil", "tail": "devil_tail"}, items=["horns", "flames"],
                  bonus={"luck": 12}, ach=("Продав душу вигідно", 0)),
    "angel": dict(name="😇 Ангел", desc="лікує друзів, ніжнішає, приносить удачу в любові.",
                  genes={}, items=["halo", "angel_wings"], bonus={"cha": 10},
                  ach=("Ангел-охоронець", 0)),
    "cyborg": dict(name="🤖 Кіборг", desc="не старіє, розумніший, їсть менше. Боїться відключень світла.",
                   desc_f="не старіє, розумніша, їсть менше. Боїться відключень світла.",
                   genes={"eyes": "button"}, items=["vr@11"], bonus={"int": 15},
                   ach=("Оновлення прошивки", 3)),
    "alien": dict(name="👽 Іншопланетянин", desc="з ним щодня трапляється щось дивне.",
                  name_f="👽 Іншопланетянка", desc_f="з нею щодня трапляється щось дивне.",
                  genes={"extra": "antennae", "eyes": "three"}, items=["foil"], bonus={"int": 5},
                  rand_bonus=True, ach=("Контакт встановлено", 3)),
    "quantum": dict(name="⚛️ Квантовий", desc="існує в суперпозиції: 50% пережити будь-яку смерть.",
                    name_f="⚛️ Квантова",
                    genes={}, items=["sparkles"], bonus={"luck": 8}, ach=("Кіт Шредінгера", 0)),
}
UNDEAD = {r for r, d in ROLES.items() if d.get("undead")}


def role_name(role: str, gender: str = "m") -> str:
    """«🧛 Вампір» / «🧛 Вампірка»; the masculine name when a role has no feminine one (Ангел, Кіборг, Зомбі)."""
    r = ROLES.get(role, {})
    return r.get("name_f", r.get("name", "")) if gender == "f" else r.get("name", "")


def role_desc(role: str, gender: str = "m") -> str:
    r = ROLES.get(role, {})
    return r.get("desc_f", r.get("desc", "")) if gender == "f" else r.get("desc", "")


def status_name(status: str, gender: str = "m") -> str:
    """The relationship as a word about the pet it is about: «🤝 друг» / «🤝 подруга»."""
    return (STATUS_NAMES_F if gender == "f" else STATUS_NAMES).get(status, status)


def job_name(job: str, gender: str = "m", flags: dict | None = None) -> str:
    """«🛒 Касир АТБ» / «🛒 Касирка АТБ»; the job's id when it is unknown. A job may grow a new title with a flag
    (`titles={flag: (name, name_f)}`): the taxi's radio goes from «Ялинка FM» to «Класика FM»."""
    j = JOBS.get(job)
    if not j:
        return job
    name, name_f = j["name"], j.get("name_f", j["name"])
    for flag, (new, new_f) in j.get("titles", {}).items():
        if flags and flags.get(flag):
            name, name_f = new, new_f
    return name_f if gender == "f" else name


def phase_name(phase: str, gender: str = "m") -> str:
    return (PHASE_NAMES_F if gender == "f" else PHASE_NAMES)[phase]


def stage_name(stage: int, gender: str = "m") -> str:
    return (STAGES_F if gender == "f" else STAGES).get(stage, "")


def species_name(species: str, gender: str = "m") -> str:
    return (SPECIES_NAME_F if gender == "f" else SPECIES_NAME).get(species, species)


# Achievements are stored under their masculine key (old documents keep working); a girl sees the feminine title.
# Keys that are the same for both (Династія, Нічна зміна…) are simply not listed.
ACH_F = {
    "Антикорупціонер": "Антикорупціонерка", "Багатодітний": "Багатодітна", "Безлімітний": "Безлімітна",
    "Блогер року": "Блогерка року", "Був там": "Була там", "Ветеран праці": "Ветеранка праці",
    "Ветеран пригод": "Ветеранка пригод", "Винахідник борщурми": "Винахідниця борщурми",
    "Власник квартири": "Власниця квартири", "Вовк ОСББ": "Вовчиця ОСББ", "Герой": "Героїня",
    "Довгожитель": "Довгожителька", "Дуелянт": "Дуелянтка", "Дід-інфлюенсер": "Бабуся-інфлюенсерка", "Інвестор у часі": "Інвесторка у часі",
    "Живіший за живих": "Живіша за живих", "Задонатив на дрон": "Задонатила на дрон",
    "Засновник релігії": "Засновниця релігії", "Захисник сала": "Захисниця сала", "Знайшов Барона": "Знайшла Барона",
    "Зібрав на пікап": "Зібрала на пікап", "Зірвав джекпот": "Зірвала джекпот",
    "Козак із майбутнього": "Козачка з майбутнього", "Козацький кінь": "Козацька конячка",
    "Король Марса": "Королева Марса", "Король помідорів": "Королева помідорів", "Кіт Шредінгера": "Кішка Шредінгера",
    "Кіт-домушник": "Кішка-домушниця", "Ледь не став зіркою": "Ледь не стала зіркою", "Лис Микита": "Лисичка Микитівна",
    "Мер міста": "Міська голова", "Меценат": "Меценатка", "Мрійник": "Мрійниця", "Мучитель шахраїв": "Мучителька шахраїв",
    "Мільйонер (майже)": "Мільйонерка (майже)", "Небесний посланець": "Небесна посланниця",
    "Ні живий, ні мертвий": "Ні жива, ні мертва", "Об'єднувач": "Об'єднувачка", "Обдурив чорта": "Обдурила чорта",
    "Обраний": "Обрана", "Обіграв Смерть": "Обіграла Смерть", "Одружений": "Одружена", "Олімпіадник": "Олімпіадниця",
    "Орденоносець": "Орденоносиця", "Пенсіонер-авторитет": "Пенсіонерка-авторитет",
    "Переможець жука": "Переможниця жука", "Переміг злого двійника": "Перемогла злу двійницю",
    "Переміг квантову фізику бюрократією": "Перемогла квантову фізику бюрократією",
    "Перший у стратосфері": "Перша в стратосфері", "Побачив море": "Побачила море",
    "Повернувся з космосу": "Повернулася з космосу", "Повернувся з того світу": "Повернулася з того світу",
    "Подвиг онука": "Подвиг онуки", "Президент чату": "Президентка чату", "Продав душу вигідно": "Продала душу вигідно",
    "Професор-аксолотль": "Професорка-аксолотль", "Підкорив Говерлу": "Підкорила Говерлу", "Пілот FPV": "Пілотка FPV",
    "Рецидивіст": "Рецидивістка", "Свідок року": "Свідкиня року", "Скандаліст": "Скандалістка",
    "Рятівник ставка": "Рятівниця ставка", "Скарбошукач": "Скарбошукачка", "Водій нічного маршруту": "Водійка нічного маршруту", "Хрещений батько": "Хрещена мати", "Чемпіон крашанок": "Чемпіонка крашанок",
    "Чемпіон покеру": "Чемпіонка покеру", "Чемпіон породи": "Чемпіонка породи", "Чемпіон турніру": "Чемпіонка турніру",
    "Щасливчик": "Щасливиця", "Ясновельможний": "Ясновельможна", "Непереможний": "Непереможна",
    "Олігарх": "Олігархиня", "Свій у під'їзді": "Своя в під'їзді", "Друг з гаражів": "Подруга з гаражів",
}

EVENTS: dict[str, Event] = {e.id: e for e in event_content.ALL}


def is_grave_event(e: Event) -> bool:
    """Too heavy for a joke from the pet's inner voice: death, hospital, jail, a big health hit, the army."""
    if e.id.startswith(("army_", "fu_army")):
        return True
    fx = [x.fx for c in e.choices for x in c.outs + c.fail]
    return any("die" in f or "hospital" in f or "jail" in f or f.get("health", 0) <= -25 for f in fx)


def is_twist_event(e: Event) -> bool:
    return e.id.startswith("twist_") or any(out.fx.get("twist") for c in e.choices for out in c.outs + c.fail)


TWIST_IDS = {e.id for e in EVENTS.values() if is_twist_event(e)}

# Built-in social scenes: used for /pet_date and /pet_fight when content has nothing fitting,
# and as a low-weight extra in the social pool. Ids start with "_" so they never clash with content.
BUILTIN = [
    ev("_date", "{name} і {other} пішли на побачення в «Пузату хату». Свічки, компот, напруга.",
       ch("Запросити на танець", o("Танцювали до закриття. Між ними іскра! ✨", rel=15, mood=15, love=1,
                                   other=dict(mood=15, love=1)), check=("cha", 30),
          fail=[o("{name} {наступив|наступила} {other_dat} на лапу. Тричі. "
                  "Незручно.", rel=-3, mood=-10)], auto="party"),
       ch("Освідчитися в коханні", o("{other} {other:почервонів|почервоніла} і {other:сказав|сказала} «так»! "
                                     "💘", status="crush", rel=20, love=3,
                                     other=dict(love=2, mood=20)), check=("cha", 40),
          fail=[o("«Давай залишимось друзями». Це боляче.", rel=-5, mood=-25, dark=1)],
          req=dict(nostatus=["partner", "crush"]), auto="love"),
       ch("Зробити пропозицію 💍", o("{other} плаче і каже «ТАК»! Весілля року!", status="partner", rel=25,
                                    achievement="Весілля року", mood=30, other=dict(mood=30)), check=("cha", 30),
          fail=[o("{other} {other:сказав|сказала}, що ще не {other:готовий|готова}. Каблучку з'їв "
                  "офіціант.", rel=-10, mood=-30, money=-300)],
          req=dict(status=["crush"], partner=False, other_partner=False, stage=(3, 4), other_stage=(3, 4)), auto="love"),
       ch("Подумати про дітей 🥚", o("Через кілька днів у гнізді з'явилось яйце. Династія росте!", baby=True, love=3,
                                    mood=20, other=dict(love=3, mood=20)), req=dict(status=["partner"], stage=(3, 3), other_stage=(3, 3)),
          auto="love"),
       ch("Втекти через вікно туалету", o("Класика. {other} досі чекає з компотом.", rel=-12, toxic=1), auto="toxic"),
       social=True, bg="love", req=dict(stage=(2, 4), other_stage=(2, 4))),
    ev("_date2", "{name} і {other} гуляють Маріїнським парком. Лавка, морозиво, незручна пауза.",
       ch("Взяти за руку", o("Долоні спітніли в обох, але це нікому не заважало. До фонтана дійшли, не відпускаючи рук.", rel=15,
                             mood=15, love=1, other=dict(mood=15, love=1)), check=("cha", 30),
          fail=[o("{name} {схопив|схопила} {other_acc} за рукав. Рукав залишився в руці. Незручно.", rel=-3, mood=-10)],
          auto="love"),
       ch("Розповісти жарт", o("{other} {other:сміявся|сміялася} так, що голуби розлетілись. Вечір вдався!", rel=12, cha=1,
                               mood=10), check=("cha", 25),
          fail=[o("Жарт про бабусю й маршрутку не зайшов. Пауза була довгою.", rel=-4, mood=-8)], auto="party"),
       ch("Купити два морозива", o("Одне з'їли, друге розтануло. Романтика коштує ціле морозиво.", rel=10, money=-60,
                                  glutton=1), auto="glutton"),
       ch("Піти «в туалет»", o("Туалет у парку зачинений, тож {name} просто {пішов|пішла} додому. {other} {other:чекав|чекала} на лавці до темряви.", rel=-12, toxic=1), auto="toxic"),
       social=True, bg="love", req=dict(stage=(2, 4), other_stage=(2, 4))),
    ev("_date3", "{name} і {other} сидять у кав'ярні навпроти одне одного. На столі два капучино й один телефон на двох.",
       ch("Поговорити по-справжньому", o("Дві години розмови, а кава охолола. Ніхто не помітив.", rel=18, love=1, mood=12,
                                          other=dict(mood=12)), check=("cha", 28),
          fail=[o("Розмова скотилась до погоди. Потім до погоди в Дніпрі. Потім до тиші.", rel=-3, mood=-8)],
          auto="love"),
       ch("Зробити спільне селфі", o("Фото вийшло смішне: {name} із заплющеними очима, {other} з піною на носі. "
                                     "Обоє в захваті.", rel=15, mood=10, cha=1), auto="party"),
       ch("Заплатити за каву", o("Дві кави, кешбек 1 %. Жест оцінено.", rel=12, money=-120), auto="love"),
       ch("Дивитися в телефон", o("Новини, мемчики, ще мемчики. {other} {other:вдав|вдала}, що не "
                                  "{other:образився|образилась}.", rel=-10, mood=-5), auto="dark"),
       social=True, bg="love", req=dict(stage=(2, 4), other_stage=(2, 4))),
    ev("_fight", "{name} і {other} зустрілися за гаражами. Повітря пахне насінням і бійкою.",
       ch("Битися до кінця", o("{name} {переміг|перемогла}! {other} {other:втік|втекла}, ображено "
                               "сопучи.", rel=-10, xp=10, str=2, cha=1,
                               other=dict(health=-15, mood=-15)), check=("str", 30),
          fail=[o("{other} {other:надавав|надавала} {name_dat} по пиці. "
                  "Принизливо.", rel=-10, health=-15, mood=-15, other=dict(xp=10, str=1))],
          auto="toxic"),
       ch("Кинути капцем", o("Капець влучив точно в лоб {other_gen}. Легендарно.", rel=-8, luck=1, cha=2,
                             other=dict(health=-8)), check=("luck", 25),
          fail=[o("Капець полетів у вікно сусідки. Тепер воюють утрьох.", rel=-5, mood=-10, money=-100)],
          auto="gambler"),
       ch("Помиритися", o("Обнялися. Тепер найкращі вороги.", rel=18, love=1, other=dict(love=1)), check=("cha", 30),
          fail=[o("{Простягнув|Простягнула} лапу — {отримав|отримала} ляпаса.", rel=-5, mood=-10)], auto="love"),
       ch("Покликати маму", o("Мама прийшла і надавала обом. Справедливо.", rel=5, health=-5, mood=-10,
                              other=dict(health=-5, mood=-10)), req=dict(stage=(1, 2))),
       ch("Покликати кума", o("Кум розборонив обох і покликав на шашлик. Конфлікт заморожено до весни.", rel=8, mood=5,
                              other=dict(mood=5)), req=dict(stage=(3, 4))),
       social=True, bg="kyiv"),
    ev("_hangout", "{name} випадково {зустрів|зустріла} {other_acc} біля кіоску з шаурмою.",
       ch("Пригостити шаурмою", o("{other} {other:оцінив|оцінила}. Тепер вони кенти.", rel=10, money=-70, love=1,
                                  other=dict(hunger=40, mood=10))),
       ch("Позичити грошей", o("{other} {other:позичив|позичила} 200 ₴ «до п'ятниці». П'ятниця не "
                               "настане.", rel=-3, money=200,
                               other=dict(money=-200)), auto="gambler"),
       ch("Пліткувати про інших", o("Перемили кістки всьому чату. Зблизились.", rel=8, toxic=1, cha=1,
                                    other=dict(toxic=1)), auto="toxic"),
       ch("Зробити вигляд, що не {помітив|помітила}", o("{other} {other:помітив|помітила}, що ти не "
                                                        "{помітив|помітила}.", rel=-5, dark=1), auto="dark"),
       social=True, w=0.5),
]
for _e in BUILTIN:
    EVENTS[_e.id] = _e
DATE_HINTS = ("date", "love", "crush", "kiss", "romance", "flirt", "wedding", "partner", "dating")  # fallback for events not marked date=True
DATE_FALLBACKS = ("_date", "_date2", "_date3")  # the built-in dates: only for a pair with nothing else to do (see pick_event)
DATE_PAIR_KEEP = 60      # dates a pair remembers having had (per pet, per partner), oldest forgotten first
DATE_PAIRS_KEEP = 40     # pairs a pet remembers dates with


def for_infants(e: Event) -> bool:
    """A pet under INFANT_YEARS only lives `baby*` events and events whose `years`/`age` explicitly start below that
    age; a bare stage=1 or phase="kid" means "a kid", not "a newborn"."""
    r = e.req
    return e.id.startswith("baby") or "age" in r or ("years" in r and r["years"][0] < INFANT_YEARS)


def same_bracket(a: "Pet", b: "Pet") -> bool:
    """Romance is for two teens (stage 2) or two grown-ups (stage 3–4)."""
    return a.stage >= 2 and b.stage >= 2 and (a.stage == 2) == (b.stage == 2)


def is_date_event(e: Event) -> bool:
    """A romantic scene of two pets: marked `date=True`, or (older events) named or tagged like one."""
    return (e.social and not e.followup and not e.id.startswith("_")
            and (e.date or any(h in e.id for h in DATE_HINTS) or "love" in e.aff))
FIGHT_HINTS = ("fight", "duel", "beef", "rival", "enemy", "war", "brawl", "battle", "bully")


def _romantic(e: Event) -> bool:
    outs = [x for c in e.choices for x in c.outs + c.fail]
    return is_date_event(e) or e.id in DATE_FALLBACKS or any(
        x.fx.get("status") in ("crush", "partner") or x.fx.get("baby") for x in outs)


# events that can start or deepen a romance (a date, a crush/partner status, a baby): checked by same_bracket
ROMANCE = {e.id for e in EVENTS.values() if e.social and _romantic(e)}

# --- twist tails: (text, fx, weight[, req]) — req is checked like an event's (an age, a job) --------------------------------------------------------------
TAILS = [
    ("А потім виявилось, що це все був сон. Але гроші справжні.", dict(money=100), 1),
    ("Раптом подзвонила податкова. Вона все бачила.", dict(money_mult=0.85), 1),
    ("Сусідський кіт усе бачив і тепер шантажує {name_acc}.", dict(money=-60, dark=1), 1),
    ("На шум прибіг журналіст ТСН. {name} — зірка вечірнього випуску!", dict(cha=3, mood=10), 1),
    ("Поруч ударила блискавка. {name} тепер трохи {інший|інша}…", dict(mutate=1, health=-10), 0.6),
    ("Бабця на лавці прокляла {name_acc} просто так, для профілактики.", dict(luck=-3, mystic=1), 1),
    ("Голуб влучив {name_dat} просто в маківку. Кажуть, на гроші.", dict(money=77, clean=-25), 1),
    ("У кишені знайшовся забутий лотерейний квиток — і він виграшний!", dict(money=300, gambler=1), 0.8,
     dict(years=(18, 999))),
    ("Над головою закружляла зграя ворон. Погана прикмета.", dict(dark=2, mood=-5), 1),
    ("Вночі {name_acc} вкусив дивний блідий кажан…", dict(role="vampire", twist=True), 0.12),
    ("У повню {name_acc} подряпав дуже волохатий «пес»…", dict(role="werewolf", twist=True), 0.12),
    ("{name} {погладив|погладила} кота Шредінгера. Тепер {name} одночасно є і "
     "нема.", dict(role="quantum", twist=True), 0.08),
    ("Посеред ночі {name_acc} забрали на НЛО і повернули… не зовсім таким.", dict(role="alien", twist=True), 0.08),
    ("{name} {впав|впала} у радіоактивну калюжу за гаражами.", dict(mutate=2, health=-15), 0.4),
    ("Відключили світло. Усе в холодильнику зіпсувалось.", dict(hunger=-20, mood=-5), 1),
    ("На смітнику {name} {знайшов|знайшла} цілком нормальну річ!", dict(item_slot="head"), 0.7),
    ("Подзвонила мама й спитала, коли вже онуки.", dict(love=2, mood=-8), 1, dict(years=(20, 50))),
    ("Хтось з чату вночі лайкнув стару фотку {name_gen}. Підозріло.", dict(cha=1, mood=5), 1),
    ("Злива змила весь бруд. Безкоштовний душ!", dict(clean=100), 1),
    ("У новинах сказали, що безсмертя дарує щоденна порція {food_gen}. {name} {повірив|повірила}.", dict(lifespan=5, glutton=1), 0.6),
    ("Чорний кіт перейшов {name_dat} дорогу. Двічі. Туди й назад.", dict(luck=-2), 1),
    ("Ворожка на базарі прошепотіла: «Ти {обраний|обрана}». Тепер {name} у це вірить.", dict(mystic=3, cha=1), 1),
    ("Сусід віддав {name_dat} старий ноутбук «бо все одно гальмує».", dict(item="laptop"), 0.3),
    ("Невідомий доброчинець задонатив {name_dat} 500 ₴.", dict(money=500, love=1), 0.6),
    ("Блогер зняв {name_acc} у тікток. 2 мільйони переглядів!", dict(cha=3, money=200), 0.7),
    ("Таксист-філософ прочитав {name_dat} лекцію про сенс життя.", dict(int=2, mystic=1), 1),
    ("{name} {застряг|застрягла} у ліфті на 4 години. Без вайфаю.", dict(mood=-15, dark=1), 1),
    ("На городі {name} {викопав|викопала} козацький скарб!", dict(money=1000, patriot=2, item="sabre"), 0.15),
    ("Кум приніс самогон «на пробу».", dict(party=2, health=-6, mood=10), 1, dict(years=(18, 999))),
    ("Сонце, кава і жодного повідомлення від начальника. Ідеальний день.", dict(mood=20), 1, dict(job="any")),
    ("З'явився двійник {name_gen}. Хто з них справжній — тепер невідомо.", dict(reroll_persona=True, twist=True), 0.12),
    ("{name} {лизнув|лизнула} батарейку. Тепер розуміє фізику.", dict(int=3, health=-8), 0.8),
    ("{name} {прокинувся|прокинулася}… іншим видом. Лікарі розводять "
     "руками.", dict(species="random", twist=True), 0.06),
    ("Священник окропив {name_acc} свяченою водою. Сильно.", dict(role="", clean=30, mood=-5), 0.5),
    ("Зранку на подушці знайшлася пір'їнка. Біла. Світиться.", dict(role="angel", twist=True), 0.06),
    ("{name} {підписав|підписала} якийсь договір дрібним шрифтом. Червоним "
     "чорнилом.", dict(role="demon", twist=True, money=666), 0.06),
    ("Сусід-айтішник «трохи поапгрейдив» {name_acc}.", dict(role="cyborg", twist=True), 0.06),
    ("{name} {знайшов|знайшла} на дорозі 50 гривень і не {віддав|віддала}. Карма "
     "записала.", dict(money=50, toxic=1), 1),
]


class SafeDict(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def item_slot(item: str) -> str:
    fn = getattr(sprites, "item_slot", None)
    if fn:
        try:
            return fn(item)
        except Exception:
            pass
    if item.startswith("gen:"):
        return item.split(":")[1]
    return sprites._item(item)[1]


def item_name(item: str) -> str:
    try:
        return sprites.item_name(item)
    except Exception:
        return item.split("@")[0]


def item_skill(item: str) -> dict:
    """Skill bonus of one worn item: {skill: n} from ITEM_SKILL; a generated (`gen:`) item gives +1 to a skill
    picked from its seed. Tints (`sabre@3`) do not matter. Unknown items give nothing."""
    if item.startswith("gen:"):
        return {random.Random(item).choice(list(SKILLS)): 1}
    return dict(ITEM_SKILL.get(item.split("@")[0], {}))


def bg_base(bg: str) -> str:
    return (bg or "").split("~")[0]


def bg_name(bg: str) -> str:
    fn = getattr(sprites, "bg_name", None)
    if fn:
        try:
            return fn(bg)
        except Exception:
            pass
    v = sprites.BACKGROUNDS.get(bg_base(bg))
    return v[0] if v else bg


def bg_ok(bg: str) -> bool:
    return bool(bg) and bg_base(bg) in sprites.BACKGROUNDS


BG_MODS = getattr(sprites, "BG_MODS", {})
OUTDOOR = getattr(sprites, "OUTDOOR", set())
SEASON_OF_MONTH = {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring", 6: "summer",
                   7: "summer", 8: "summer", 9: "autumn", 10: "autumn", 11: "autumn"}
# named windows for req season=...: (month, day) from..to inclusive, may wrap the new year
HOLIDAYS = {"newyear": ((12, 20), (1, 14)), "christmas": ((12, 20), (1, 10)), "andriy": ((12, 8), (12, 16)),
            "easter": ((3, 25), (5, 10)), "kupala": ((6, 20), (7, 10)), "halloween": ((10, 25), (11, 2)),
            "valentine": ((2, 10), (2, 16)), "independence": ((8, 20), (8, 27)),
            "malanka": ((1, 12), (1, 14)), "vyshyvanka": ((5, 15), (5, 21)), "pokrova": ((10, 12), (10, 16))}


def in_season(v) -> bool:
    """season req: "winter" | "newyear" | ["spring", "summer"] | (12, 1, 2) month numbers. Real Kyiv date."""
    k = kyiv()
    md = (k.month, k.day)
    for x in ([v] if isinstance(v, (str, int)) else v):
        if isinstance(x, int):
            if k.month == x:
                return True
        elif x in HOLIDAYS:
            a, b = HOLIDAYS[x]
            if (a <= md <= b) if a <= b else (md >= a or md <= b):
                return True
        elif SEASON_OF_MONTH[k.month] == x:
            return True
    return False


def scene(bg: str, flags: dict | None = None) -> str:
    """Add sprite background mods (season, night, temporary world-event mods) when sprites supports them."""
    if not BG_MODS or not bg_ok(bg):
        return bg
    base, mods = bg.split("~")[0], bg.split("~")[1:]
    mod = (flags or {}).get("_mod")
    if mod and mod[1] > now() and mod[0] in BG_MODS:
        mods.append(mod[0])
    if base in OUTDOOR:
        season = SEASON_OF_MONTH[kyiv().month]
        if season in BG_MODS and not any(BG_MODS.get(m, ("", -1))[1] == 0 for m in mods):
            mods.append(season)
        if is_night() and "night" in BG_MODS and not any(BG_MODS.get(m, ("", -1))[1] == 1 for m in mods):
            mods.append("night")
    return "~".join([base] + list(dict.fromkeys(mods)))


_SPRITE_ROLES: bool | None = None


def sprites_draw_roles() -> bool:
    global _SPRITE_ROLES
    if _SPRITE_ROLES is None:
        try:
            _SPRITE_ROLES = hasattr(sprites, "roles_of") or "lk.role" in inspect.getsource(sprites)
        except Exception:
            _SPRITE_ROLES = False
    return _SPRITE_ROLES


LOOK_FIELDS = set(getattr(sprites.Look, "__dataclass_fields__", {}))


def fx_note(k: str, v: float) -> str:
    """«😊+5», «🧠-1», «+300 ₴»: a short note for one effect."""
    if k == "money":
        return f"{'+' if v > 0 else ''}{v:g} ₴"
    icon = STATS.get(k) or SKILLS.get(k) or (LIFE[k][0] if k in LIFE else TRAITS[k].split()[0])
    return f"{icon}{'+' if v > 0 else ''}{round(v, 1):g}"


NOTE_NAMES = {"hunger": "ситість", "mood": "настрій", "clean": "чистота", "health": "здоров'я", "energy": "енергія",
              **SKILL_NAMES}
# how much one point of a note weighs when the biggest changes of a decision are picked (key_changes); ₴ by /25
NOTE_WEIGHT = {"health": 1.0, "mood": 0.5, "hunger": 0.3, "clean": 0.3, "energy": 0.3, **{k: 4.0 for k in SKILLS},
               **{k: 3.0 for k in TRAITS}, **{k: 1.5 for k in LIFE}}
KEY_WORDED = ("☠️", "🌟", "🥚", "⛓", "🩹", "📉", "💔", "🗞", "🕯", "🔥", "💼", "🎓", "🏠", "🎁", "💨", "🧬", "💸", "🏥", "🚨")
KEY_MIN = 4.0            # a numeric change lighter than this is not «the biggest» (😊+5 is 2.5)


def _note_key(icon: str) -> str:
    """The stat key of a note's icon («❤️» → "health"), "" if it is not a number note."""
    for k in (*STATS, *SKILLS):
        if (STATS.get(k) or SKILLS.get(k)) == icon:
            return k
    for k, v in TRAITS.items():
        if v.split()[0] == icon:
            return k
    for k, v in LIFE.items():
        if v[0] == icon:
            return k
    return ""


def key_changes(notes: list[str], n: int = 3) -> list[str]:
    """The `n` biggest changes among the notes of a decision, named: worded notes that change a life first (a death,
    a dream, an egg, jail, a scar, a job, a thing), then numbers by weight («❤️ здоров'я −20», «💰 +300 ₴»)."""
    worded, nums = [], []
    for x in notes:
        if x.startswith(KEY_WORDED):
            worded.append(x)
            continue
        m = re.match(r"^([+-]?\d+(?:\.\d+)?) ₴$", x)
        if m:
            v = float(m.group(1))
            nums.append((abs(v) / 25, f"💰 {'+' if v > 0 else '−'}{abs(v):g} ₴"))
            continue
        m = re.match(r"^(\S+?)([+-]\d+(?:\.\d+)?)$", x)
        k = _note_key(m.group(1)) if m else ""
        if k:
            v = float(m.group(2))
            name = NOTE_NAMES.get(k) or (LIFE[k][1].lower() if k in LIFE else TRAITS[k].split(maxsplit=1)[1].lower())
            nums.append((abs(v) * NOTE_WEIGHT.get(k, 1.0), f"{m.group(1)} {name} {'+' if v > 0 else '−'}{abs(v):g}"))
    nums.sort(key=lambda t: -t[0])
    return (worded + [t for w, t in nums if w >= KEY_MIN])[:n]


# what a choice can cost at worst (Pet.stake): level 3 can end or scar a life, 2 hurts for long, 1 stings
STAKE_ICONS = {"die": "⚰️", "scar": "🩹", "health": "❤️", "jail": "⛓", "lose_item": "💨", "money": "💸", "lifespan": "🕯",
               "job": "🔥"}


def out_stake(fx: dict, crit: bool = False) -> dict[str, int]:
    """Stake of one outcome: {what: level 1..3}. `crit`: the outcome of a failed check, which a natural 1 makes
    CRIT_FAIL_HEALTH worse — when that extra hit makes it lethal, the health stake is level 3."""
    num = lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) else 0  # noqa: E731
    got: dict[str, int] = {}
    if fx.get("die"):
        got["die"] = 3
    if fx.get("scar"):
        got["scar"] = 3
    h = num(fx.get("health", 0))
    if crit and h - CRIT_FAIL_HEALTH <= -LETHAL_HIT:
        got["health"] = 3
    elif h <= -8:
        got["health"] = 3 if h <= -LETHAL_HIT else 2 if h <= -15 else 1
    j = num(fx.get("jail", 0))
    if j > 0:
        got["jail"] = 2 if j >= RECORD_HOURS else 1
    if fx.get("lose_item"):
        got["lose_item"] = 2
    m = num(fx.get("money", 0)) + num(fx.get("credit", 0))   # a loan gone wrong is lost money too
    if m <= -300 or (num(fx.get("money_mult", 1)) < 1 and "money_mult" in fx):
        got["money"] = 2 if m <= -1000 or "money_mult" in fx else 1
    if num(fx.get("lifespan", 0)) < 0:
        got["lifespan"] = 2
    if fx.get("job") == "":
        got["job"] = 1
    return got


@dataclass
class Result:
    text: str
    notes: list
    ok: bool | None = None       # None = no skill check
    crit: str = ""               # "win" / "fail"
    roll: int = 0                # d20
    chance: float | None = None
    twist: bool = False
    rare: bool = False
    tail: str = ""
    tail_notes: list = field(default_factory=list)
    died: bool = False
    label: str = ""
    time: float = 0.0            # years the decision cost (hidden from players; hosts use it to pace the world)
    next: str = ""               # story: id of the step that is pending now (hosts show it right away)
    story: dict = field(default_factory=dict)  # story: {title, step} mid-way; {title, steps, notes} at the end
    series: dict = field(default_factory=dict)  # series: {id, title, ep, finale, ending} of the episode just lived
    check: dict = field(default_factory=dict)   # a skill check: {skill, value, item, diff, parts}; empty without one
    helped: str = ""             # the check passed only thanks to a worn item: «🗡 Шабля — дуже до речі»
    hint: str = ""               # sometimes: «🔒 З 🧠 40 тут був би ще один варіант» (the event had a locked choice)
    key: list = field(default_factory=list)     # the 2–3 biggest changes with their names: «❤️ здоров'я −20» (key_changes)


def _plain_sum(xs) -> float:
    """Left-to-right sum (the builtin `sum` compensates floats, which would move the golden chances by 1e-16)."""
    t = 0
    for x in xs:
        t += x
    return t


@dataclass
class Pet:
    chat_id: int
    owner_id: int
    owner_name: str = ""
    name: str = ""
    gender: str = "m"                               # "m" | "f": names, texts ({він|вона}), role and status words
    gen: int = 1
    dynasty: str = ""
    ancestors: list = field(default_factory=list)   # "Name (cause)" of previous generations
    genes: dict = field(default_factory=dict)
    state: str = "egg"
    stage: int = 0
    born: float = field(default_factory=now)
    hatched: float = 0.0
    last_tick: float = field(default_factory=now)
    lifespan: float = 82.0                        # years
    years: float = 0.0                            # age in years: the clock + the time decisions cost
    life: dict = field(default_factory=dict)      # fame / auth / blat / fin / attr, 0..100
    hunger: float = 80.0
    mood: float = 80.0
    clean: float = 100.0
    health: float = 100.0
    energy: float = 100.0
    skills: dict = field(default_factory=dict)
    traits: dict = field(default_factory=dict)
    money: float = 100.0
    xp: float = 0.0
    items: list = field(default_factory=list)
    equipped: dict = field(default_factory=dict)
    home: str = "khrushchovka"
    homes: list = field(default_factory=lambda: ["khrushchovka", "meadow"])
    job: str = ""
    job_days: int = 0
    edu: list = field(default_factory=list)
    flags: dict = field(default_factory=dict)
    rel: dict = field(default_factory=dict)       # pid -> -100..100
    status: dict = field(default_factory=dict)    # pid -> friend/bestie/rival/enemy/crush/partner/ex
    partner: str = ""                             # pid
    heir: dict = field(default_factory=dict)      # genes of the egg waiting for the next generation
    children: int = 0
    pending: dict = field(default_factory=dict)
    tale: dict = field(default_factory=dict)      # the multi-step story being played: id, title, path, vars, fx
    cast: dict = field(default_factory=dict)      # recurring characters met: id -> {"b": bond, "since": years, "st": state}
    next_ev: float = 0.0
    recent: list = field(default_factory=list)
    seen: dict = field(default_factory=dict)      # event id -> times lived (this life)
    story: list = field(default_factory=list)     # [ts, kind, text] highlights for the life summary
    followups: list = field(default_factory=list)  # [event id, due at age in years, grace in years]: consequences of earlier choices
    series: dict = field(default_factory=dict)    # series id -> {ep, vars, recap, end}: serials lived across years
    persona: dict = field(default_factory=dict)
    achievements: list = field(default_factory=list)
    jail_until: float = 0.0
    hospital_until: float = 0.0
    cause: str = ""
    epitaph: str = ""
    died: float = 0.0
    gday: int = 0
    cool: dict = field(default_factory=dict)
    events_done: int = 0
    role: str = ""
    role_since: float = 0.0
    counters: dict = field(default_factory=dict)
    posted: list = field(default_factory=lambda: ["", 0])   # [kyiv day, auto posts that day]
    log: list = field(default_factory=list)                  # [ts, kind, text] — drained into pet_log on save

    # --- persistence -------------------------------------------------------------------------
    def to_dict(self) -> dict:
        """Shallow snapshot for JSON (asdict deep-copies and is ~20× slower)."""
        d = {k: getattr(self, k) for k in FIELDS}
        d.update(_age=round(self.age_days, 2), _level=self.level)
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Pet":
        p = cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})
        if p.gender not in GENDERS:  # documents from ≤ 0.11 have no gender: every pet was a he
            p.gender = "m"
        if isinstance(p.partner, int):  # old drafts stored the owner id
            p.partner = ""
        p.cast = {k: v for k, v in p.cast.items() if k in CAST and isinstance(v, dict)}  # a retired character is dropped
        if p.persona and "goal" not in p.persona:  # ≤ 0.5: dreams were flavour; now every pet has a goal
            goal = GOAL_BY_DREAM.get(p.persona.get("dream", "")) or \
                random.Random(f"{p.chat_id}:{p.owner_id}:{p.gen}").choice(sorted(GOALS))
            p.persona.update(goal=goal, dream=GOALS[goal])
        if "years" not in d:  # documents from ≤ 0.2 counted real days; convert to years and seed life stats
            p.years, p.lifespan = days_to_years(p.age_days), max(days_to_years(p.lifespan), 74.0)
            p.life = seed_life(p)
            for k in ("money", *LIFE):
                p.counters.setdefault(f"tier_{k}", p.tier(k))
        return p

    # --- derived -----------------------------------------------------------------------------
    @property
    def pid(self) -> str:
        return f"{self.owner_id}:{self.gen}"

    @property
    def genome(self) -> sprites.Genome:
        return sprites.Genome.from_dict(self.genes)

    @property
    def species(self) -> str:
        return self.genes.get("species", "cat")

    @property
    def alive(self) -> bool:
        return self.state == "alive"

    @property
    def age_days(self) -> float:
        end = self.died or now()
        return max(0.0, (end - self.hatched) * SPEED / DAY) if self.hatched else 0.0

    @property
    def level(self) -> int:
        return 1 + int(math.sqrt(max(0, self.xp) / 20))

    @property
    def jailed(self) -> bool:
        return self.jail_until > now()

    @property
    def in_hospital(self) -> bool:
        return self.hospital_until > now()

    def jail_left(self) -> int:
        """Decisions left until the sentence ends (each serves JAIL_STEP game hours); 0 when the pet is free."""
        return math.ceil((self.jail_until - now()) / (JAIL_STEP * hour()) - 1e-9) if self.jailed else 0

    def release(self) -> None:
        """Out of jail. A stint of RECORD_HOURS or more leaves a criminal record (flags["record"]: convictions)
        and queues the release scene (dsl.RELEASE_SCENES: the first whose req holds)."""
        self.jail_until = 0.0
        self.flags.pop("_jail_at", None)
        if self.flags.pop("_stint", 0) < RECORD_HOURS or not self.alive:
            return
        self.flags["record"] = self.flags.get("record", 0) + 1
        fid = next((i for i in RELEASE_SCENES if i in EVENTS and self.meets(EVENTS[i].req, None)), "")
        if fid and all(f[0] not in RELEASE_SCENES for f in self.followups):
            self.followups = (self.followups + [[fid, self.years, 3.0]])[-8:]

    @property
    def rarity(self) -> tuple[int, str]:
        return sprites.rarity(self.genome)

    def tier(self, key: str) -> int:
        if key == "money":
            return max(i for i, (lo, _) in enumerate(MONEY_TIERS) if self.money >= lo)
        v = self.life.get(key, 0)
        return max(i for i, lo in enumerate(LIFE_STEPS) if v >= lo)

    def tier_name(self, key: str, t: int | None = None) -> str:
        t = self.tier(key) if t is None else t
        if key == "money":
            icon, title = MONEY_TIERS[t][1].split(" ", 1)
            return f"{icon} {self.girl(TIER_F, title)}"
        return f"{LIFE[key][0]} {self.girl(TIER_F, LIFE[key][2][t])}"

    def girl(self, feminine: dict, word: str) -> str:
        """The feminine form of a word from a table, for a girl; the word itself otherwise."""
        return feminine.get(word, word) if self.gender == "f" else word

    def dream_text(self) -> str:
        return self.girl(DREAM_F, self.persona.get("dream", ""))

    def temper_name(self) -> str:
        t = self.persona.get("temper", "")
        return self.girl(TEMPER_F, t)

    def _tiers(self) -> None:
        """Announce new peaks of money and life-stat tiers (journal, story, achievements at the top)."""
        for key in ("money", *LIFE):
            t = self.tier(key)
            best = self.counters.get(f"tier_{key}", 1 if key == "money" else 0)  # hosts set it at birth/migration
            if t > best:
                self.counters[f"tier_{key}"] = t
                self.note("tier", f"{self.tier_name(key)} — {self.called()} {self.g('піднявся', 'піднялася')} на новий рівень!")
                if t == 4:
                    self.ach(MONEY_TIERS[4][1][2:] if key == "money" else LIFE[key][2][4])

    def note(self, kind: str, text: str) -> None:
        self.log.append([int(now()), kind, text[:500]])
        self.log = self.log[-60:]
        if IMPORTANCE.get(kind, 0) >= 2 and kind not in ("died", "heir") and all(x[2] != text[:200] for x in self.story):
            self.story.append([int(now()), kind, text[:200]])
            if len(self.story) > STORY_MAX:  # keep the first moment and the scars (SCAR_MAX of them, they last a
                # life, even healed); drop the oldest of the least important
                out = [i for i in range(1, len(self.story)) if self.story[i][1] != "scar"] or list(range(1, len(self.story)))
                low = min(IMPORTANCE.get(self.story[i][1], 0) for i in out)
                del self.story[next(i for i in out if IMPORTANCE.get(self.story[i][1], 0) == low)]

    def ach(self, name: str) -> str | None:
        if name in self.achievements:
            return None
        self.achievements.append(name)
        self.note("ach", f"🏆 {self.called()}: досягнення «{self.ach_name(name)}»")
        return f"🏆 {self.ach_name(name)}"

    def ach_name(self, key: str) -> str:
        """The title to show for a stored achievement key (a girl gets the feminine form where there is one)."""
        return ACH_F.get(key, key) if self.gender == "f" else key

    def top_traits(self, n: int = 3) -> list[str]:
        return [t for t in sorted(TRAITS, key=lambda t: -self.traits.get(t, 0)) if self.traits.get(t, 0) >= 3][:n]

    def item_bonus(self, s: str) -> int:
        """Skill bonus from the items the pet wears right now (ITEM_SKILL), at most ITEM_SKILL_CAP per skill."""
        return min(ITEM_SKILL_CAP, sum(item_skill(it).get(s, 0) for it in self.equipped.values()))

    def _skill_terms(self, s: str, items: bool = True) -> list[tuple[str, float]]:
        """What `skill` adds up: [(key, n)] with keys base / temper / role / health / mood / items."""
        t: list[tuple[str, float]] = [("base", self.skills.get(s, 10)), ("temper", self.perk().get(s, 0))]
        r = ROLES.get(self.role)
        if r:
            v = r.get("bonus", {}).get(s, 0)
            if is_night():
                v += r.get("night_bonus", {}).get(s, 0)
            if r.get("rand_bonus"):
                v += random.Random(f"{self.pid}:{game_day()}:{s}").randint(-10, 20)
            t.append(("role", v))
        if self.health < 30:
            t.append(("health", -10))
        if self.mood > 80:
            t.append(("mood", 5))
        if items:
            t.append(("items", self.item_bonus(s)))
        return t

    def skill(self, s: str, items: bool = True) -> float:
        """Effective skill: base + temperament + role bonuses (+ night bonuses, alien chaos) + worn items
        (ITEM_SKILL, capped), −10 when sick, +5 in a great mood. `items=False` leaves the worn items out."""
        return _plain_sum(v for _, v in self._skill_terms(s, items))

    def phase(self) -> str:
        """kid / teen / young / middle / grand by age in years (PHASES)."""
        return next((k for k, (lo, hi) in PHASES.items() if lo <= self.years < hi), "grand")

    def perk(self) -> dict:
        """Temperament base-stat modifiers (content/persona.PERKS): they count in every check of the pet's life."""
        return PERKS.get(self.persona.get("temper", ""), {})

    def in_character(self, c: Choice) -> bool:
        return bool(c.auto) and c.auto == self.persona.get("lean")

    def inner_voice(self, e: Event, other: "Pet | None" = None) -> str:
        """One line of the pet's temperament over an event (content/voices.py), or "". It shows over a share of
        events (VOICE_CHANCE), never over a grave one (is_grave_event), and is the same every time the same event
        is shown to the same pet in the same year. When a choice is «in character» (🎭) the voice often leans
        towards it."""
        lines = VOICES.get(self.persona.get("temper", ""))
        if not lines or is_grave_event(e):
            return ""
        rng = random.Random(f"{self.pid}|{e.id}|{int(self.years)}")
        if rng.random() >= VOICE_CHANCE:
            return ""
        push = lines.get("push") if any(self.in_character(c) for c in e.choices) else None
        return self.fmt(rng.choice(push if push and rng.random() < VOICE_PUSH else lines["any"]), other)

    def mood_face(self) -> str:
        if self.state == "dead":
            return "dead"
        night = is_night()
        if self.role == "werewolf" and night:
            return "angry"
        if night and game_hour() < 7 and not self.pending and self.role != "vampire":
            return "sleep"
        if self.health < 35:
            return "sick"
        if self.traits.get("toxic", 0) > 25 and self.mood < 60:
            return "angry"
        if self.mood < 30 or self.hunger < 15:
            return "sad"
        if self.mood > 70 and self.hunger > 40:
            return "happy"
        return "ok"

    def look(self, background: str = "") -> sprites.Look:
        genes = dict(self.genes)
        eq = dict(self.equipped)
        role = ROLES.get(self.role)
        if role and not sprites_draw_roles():
            genes.update({k: v for k, v in role["genes"].items() if v in sprites.GENES.get(k, {})})
            for it in role["items"]:
                if sprites._item(it)[2]:
                    eq[item_slot(it)] = it
        items = list(eq.values())
        bg = background or self.home
        if self.jailed:
            items = [i for i in items if item_slot(i) not in ("outfit",)] + ["prison", "bars"]
            bg = "prison"
        elif self.in_hospital:
            items = [i for i in items if item_slot(i) not in ("outfit", "held")] + ["plaster"]
            bg = "hospital"
        if self.stage == 4 and not any(item_slot(i) == "held" for i in items):
            items.append("cane")
        if self.mood < 15 and self.alive and not any(item_slot(i) == "aura" for i in items):
            items.append("storm")
        kw = dict(genes=sprites.Genome.from_dict(genes), stage=self.stage, mood=self.mood_face(), items=items,
                  background=scene(bg, self.flags) if bg_ok(bg) else "meadow", fat=min(1.0, self.traits.get("glutton", 0) / 40),
                  dirty=self.clean < 25, hungry=self.hunger < 25 and self.alive, ghost=self.state == "dead",
                  egg_cracks=0 if self.state != "egg" else (2 if now() - self.born > EGG_HOURS * hour() * 0.7 else 1),
                  quantum=self.role == "quantum" and self.alive, role=self.role if self.alive else "")
        if self.stage == 0:
            kw["stage"] = 0
        return sprites.Look(**{k: v for k, v in kw.items() if k in LOOK_FIELDS})

    def fmt(self, text: str, other: "Pet | None" = None) -> str:
        p = self.persona
        food = p.get("food", "борщ")
        try:
            return pick(text, self.gender, other.gender if other else None).format_map(SafeDict(
                name=self.called(other), owner=self.owner_name, food=food, dream=self.dream_text(),
                fear=p.get("fear", ""), quirk=p.get("quirk", ""), temper=self.temper_name(),
                other=other.called(self) if other else "хтось", other_owner=other.owner_name if other else "хтось",
                money=f"{int(self.money)}", role=self.role_name(),
                **{f"food_{c}": food_in(food, c) for c in FOOD_CASES},
                **{f"name_{c}": self.called_in(c, other) for c in CASES[1:]},
                **{f"other_{c}": other.called_in(c, self) if other else NOBODY[c] for c in CASES[1:]},
                **{f"recap_{k}": self.recap_text(k) for k in SERIES},
            ))
        except (ValueError, IndexError, AttributeError):
            return text

    def name_in(self, case: str) -> str:
        """The name in a grammatical case: "gen" «Мурки», "dat", "acc", "ins", "loc", "voc" (see grammar.py)."""
        return inflect(self.name, case, self.gender)

    def called(self, other: "Pet | None" = None) -> str:
        """How the text names this pet: «Мурчик», not «Мурчик Великий з Троєщини». The whole name comes back only
        when it would be confusing: the other pet in the scene has the same short name, or a character this pet knows
        (content/cast.py) does."""
        return self.name if self._ambiguous(other) else short_name(self.name)

    def called_in(self, case: str, other: "Pet | None" = None) -> str:
        """`called()` in a grammatical case."""
        return inflect(self.called(other), case, self.gender)

    def _ambiguous(self, other: "Pet | None") -> bool:
        short = short_name(self.name).casefold()
        if other is not None and other is not self and short_name(other.name).casefold() == short:
            return True
        return any(short in CAST[c]["name"].casefold().split() for c in self.cast if c in CAST)

    def meet(self, cid: str, delta: float = 0) -> str | None:
        """Meet a recurring character (content/cast.py) or move the bond by `delta` (−6..6). Returns a short note."""
        if cid not in CAST:
            return None
        who = CAST[cid]["name"]
        rec = self.cast.get(cid)
        if rec is None:
            rec = self.cast[cid] = dict(b=0, since=round(self.years, 2), st="here")
            self.note("cast", f"👋 {self.called()} знайомиться: {who}")
            first = True
        else:
            first = False
        old = rec["b"]
        rec["b"] = int(max(BOND_MIN, min(BOND_MAX, old + round(delta))))
        if first:
            return f"👋 Знайомство: {who}" + (f" · {'🤝' if rec['b'] > 0 else '💢'} {rec['b']:+d}".replace("-", "−") if rec["b"] else "")
        if rec["b"] != old:
            return f"{'🤝' if rec['b'] > old else '💢'} {who} {rec['b'] - old:+d}".replace("-", "−")
        return None

    def cast_list(self) -> list[dict]:
        """The characters this pet knows, closest first: id, name, who, icon, bond, word (how they are), state, years."""
        rows = [dict(id=cid, name=CAST[cid]["name"], who=CAST[cid]["who"], icon=CAST[cid]["icon"], bond=r["b"],
                     word=bond_word(r["b"]), state=r["st"], years=int(self.years - r["since"]))
                for cid, r in self.cast.items() if cid in CAST]
        return sorted(rows, key=lambda r: (r["state"] == "gone", -r["bond"]))

    def g(self, masculine: str, feminine: str) -> str:
        """A gendered word for engine notes: p.g("вилупився", "вилупилася")."""
        return feminine if self.gender == "f" else masculine

    def job_name(self, job: str | None = None) -> str:
        return job_name(self.job if job is None else job, self.gender, self.flags)

    def role_name(self, role: str | None = None) -> str:
        return role_name(self.role if role is None else role, self.gender)

    def role_desc(self, role: str | None = None) -> str:
        return role_desc(self.role if role is None else role, self.gender)

    # --- lifecycle ---------------------------------------------------------------------------
    def hatch(self, t: float, rng: random.Random | None = None) -> None:
        self.state, self.stage, self.hatched, self.last_tick, self.gday = "alive", 1, t, t, game_day(t)
        self.next_ev = t + (rng or random).uniform(1, 3) * hour()
        self.note("hatched", f"🐣 {self.g('Вилупився', 'Вилупилася')} {self.name} ({species_name(self.species, self.gender)})!")
        life_hook("hatched", self)

    def die(self, cause: str, rng: random.Random | None = None, natural: bool = False, kind: str = "") -> bool:
        """Returns True if the pet really died (quantum and zombie twists can cancel it). `kind` (DEATH_KINDS) is kept
        for the family album; left out, it is "old" for a natural death and "event" otherwise."""
        rng = rng or random.Random()
        if not self.alive:
            return False
        if self.role == "quantum" and self.counters.get("dodged", 0) < QUANTUM_DODGES and rng.random() < 0.5:
            self.health, self.hunger = max(self.health, 45.0), max(self.hunger, 30.0)
            self.lifespan = max(self.lifespan, self.years + 8)
            self.counters["dodged"] = self.counters.get("dodged", 0) + 1
            self.note("twist", f"⚛️ {self.called()} {self.g('мав', 'мала')} загинути ({cause}), але в цьому всесвіті {self.g('вижив', 'вижила')}. В іншому — ні.")
            self.ach("Кіт Шредінгера")
            return False
        if not natural and self.role not in UNDEAD and rng.random() < RESURRECT:
            self.set_role("zombie")
            self.health, self.hunger, self.mood = 60.0, 50.0, 40.0
            self.lifespan = max(self.lifespan, self.years + 30)
            self.note("twist", f"🧟 СЮЖЕТНИЙ ПОВОРОТ! {self.called()} {cause}… а на третю ніч {self.g('виліз', 'вилізла')} з могили. Тепер це зомбі.")
            return False
        self.state, self.cause, self.died = "dead", cause, now()
        self.flags["_death"] = kind if kind in DEATH_KINDS else "old" if natural else "event"
        if natural:
            self.counters["natural"] = 1
        self.epitaph = self.fmt(rng.choice(EPITAPHS))
        self.pending, self.tale = {}, {}
        self.jail_until = self.hospital_until = 0.0
        life_hook("died", self)
        self.note("died", f"⚰️ {self.name} {cause}. {self.g('Прожив', 'Прожила')} {int(self.years)} {plural(int(self.years), 'рік', 'роки', 'років')}, рівень {self.level}.")
        return True

    def scars(self) -> list[str]:
        """The scars this life carries now (content/scars.py ids), oldest first."""
        got = [(self.flags[f"scar_{k}"], k) for k in SCARS if self.flags.get(f"scar_{k}")]
        return [k for _, k in sorted(got)]

    def scar(self, sid: str, rng: random.Random | None = None) -> str:
        """A lasting mark (content/scars.py): its one-off effect, a line in the life story and its follow-up later.
        Capped: one per life phase, SCAR_MAX per life; a scar the pet already has is not given twice. Returns the note."""
        s = SCARS.get(sid)
        if not s or self.flags.get(f"scar_{sid}") or self.counters.get("scars", 0) >= SCAR_MAX \
                or self.flags.get("_scar_ph") == self.phase():
            return ""
        self.flags[f"scar_{sid}"] = round(max(self.years, 0.01), 2)
        self.flags["_scar_ph"] = self.phase()
        self.counters["scars"] = self.counters.get("scars", 0) + 1
        self.counters[f"scar_{sid}"] = 1        # ever had it (the album): the flag goes when the scar heals
        self.apply(dict(s["fx"]), None, rng)
        self.note("scar", f"{s['name']}: {self.called()} {self.g('отримав', 'отримала')} рубець на все життя")
        if s.get("fu") in EVENTS:
            self.apply({"then": (s["fu"], s.get("after", "3y"))}, None, rng)
        return s["name"]

    def adopt(self, v, rng: random.Random | None = None) -> str:
        """A child without a partner: an egg of any species (`True` = a random one) becomes the heir and counts as a
        child. A biological heir already waiting stays the heir; the adopted one is then a brother or a sister."""
        if self.stage < ROMANCE_MIN_STAGE["partner"]:
            return ""
        rng = rng or random.Random()
        species = v if isinstance(v, str) and v in sprites.SPECIES else rng.choice(sprites.SPECIES)
        if not self.heir:
            self.heir = sprites.unique_genome(species, [], rng).to_dict()
            self.flags["heir_adopted"] = 1      # the egg the next generation hatches from is the adopted one
        self.children += 1
        self.flags["adopted"] = self.flags.get("adopted", 0) + 1
        if self.children == 1 and FIRST_CHILD in EVENTS:
            self.followups = (self.followups + [[FIRST_CHILD, self.years + CHILD_FIRST, 6.0]])[-8:]
        self.note("heir", f"🥚 {self.called()} {self.g('взяв', 'взяла')} у родину прийомне яйце {SPECIES_EMOJI.get(species, '🐾')}. Тепер є кому передати рід.")
        return f"🥚 у родині прийомне яйце ({SPECIES_EMOJI.get(species, '🐾')})"

    def set_role(self, role: str) -> str | None:
        if role == self.role or (role and role not in ROLES):
            return None
        old = self.role
        self.role, self.role_since = role, now()
        if role:
            if role == "zombie":
                self.lifespan += 25
            if role == "cyborg" and self.stage == 4:
                self.stage = 3
            self.counters[f"role_{role}"] = 1
            self.note("role", f"🌀 {self.called()} тепер {self.role_name()}! ({self.role_desc()})")
            return f"🌀 {self.role_name()}"
        self.note("role", f"✨ {self.called()} {self.g('зцілився', 'зцілилася')}: більше не {self.role_name(old)}")
        return f"✨ вже не {self.role_name(old)}"

    def tick(self, t: float | None = None, rng: random.Random | None = None) -> None:
        """Advance time to t in ≤1 game-hour steps. Everything notable lands in self.log."""
        t = now() if t is None else t
        rng = rng or random.Random()
        if self.state == "egg":
            if (t - self.born) / hour() < EGG_HOURS:
                self.last_tick = t
                return
            self.hatch(min(t, self.born + EGG_HOURS * hour()), rng)
        if not self.alive:
            self.last_tick = t
            return
        hours = min(max(0.0, (t - self.last_tick) / hour()), 24 * 14)
        at = t - hours * hour()
        while hours > 1e-6 and self.alive:
            step = min(1.0, hours)
            at += step * hour()
            self._step(step, at, rng)
            hours -= step
        self.last_tick = t

    def _step(self, h: float, at: float, rng: random.Random) -> None:
        role = self.role
        night = is_night(at)
        self.years += YEARS_PER_DAY.get(self.stage, 1.4) * h / 24 * (0.5 if role == "vampire" else 1)
        # upkeep is automatic: fed and washed while there is money; debt shows on the sprite and hurts
        broke = self.money < 0 and self.stage >= 3
        k = min(1.0, 0.2 * h)
        self.hunger += ((25.0 if broke else 85.0) - self.hunger) * k
        self.clean += ((30.0 if broke else 90.0) * (0.6 if role == "zombie" else 1) - self.clean) * k
        self.mood += ((35.0 if broke else 65.0) - self.mood) * min(1.0, 0.03 * h)
        if role == "vampire":
            self.mood = max(0.0, min(100.0, self.mood + (1.0 if night else -0.5) * h))
        elif role == "werewolf" and night:
            self.traits["toxic"] = self.traits.get("toxic", 0) + 0.05 * h
        if self.in_hospital:
            self.health = min(100.0, self.health + 3 * h)
        self.energy = 100.0  # automatic, like food and sleep
        if broke and self.money < -DEBT_SOFT:
            self.health -= (0.8 if self.money < -DEBT_HARD else 0.3) * h * (0.25 if role == "zombie" else 1)
        elif broke:
            pass  # a small debt: no healing until it is paid off, but it doesn't kill
        elif self.mood < 10:
            self.health -= 0.5 * h
        elif role != "zombie":
            self.health = min(100.0, self.health + HEAL_PER_H * h * (1.5 if role == "angel" else 1)
                              * HEAL_BY_STAGE.get(self.stage, 1) * (1.5 if self.mood > 70 else 1))
        if self.health <= 0:
            self.die(self.g("не витримав", "не витримала") + " боргів і дзвінків колекторів" if broke
                     else self.g("згас", "згасла") + " від туги й самотності", rng, kind="debt" if broke else "sad")
            return
        if not self._age_checks(rng):
            return
        if self.jail_until and at >= self.jail_until:
            self.release()
            self.note("jail", f"🔓 {self.called()} {self.g('вийшов', 'вийшла')} на волю")
        if self.hospital_until and at >= self.hospital_until:
            self.hospital_until = 0.0
        if broke and not self.flags.get("_warned"):
            self.flags["_warned"] = 1
            self.note("hungry", f"🕳 {self.called()} у боргах: економить на їжі й митті. Треба заробити!")
        elif not broke:
            self.flags.pop("_warned", None)
        if self.health < 30 and not self.flags.get("_dying"):
            self.flags["_dying"] = 1
            self.note("hungry", f"❗ {self.called()} при смерті (здоров'я {self.health:.0f}). Потрібен лікар.")
        elif self.health > 50:
            self.flags.pop("_dying", None)
        d = game_day(at)
        if d != self.gday:
            if self.gday:
                self._daily(rng)
            self.gday = d

    def _age_checks(self, rng: random.Random) -> bool:
        """Grow up by years, die of old age. False if the pet died."""
        if self.years >= self.lifespan:
            self.die(pick(rng.choice(["{помер|померла} від старості у теплому ліжку, як справжн{ій дід|я бабця}",
                                      "{заснув|заснула} і не {прокинувся|прокинулася}. Тихо, з усмішкою",
                                      "{пішов|пішла} на вічну пенсію, яку нарешті проіндексували"]), self.gender),
                     rng, natural=True)
            return self.alive
        for st, yrs in STAGE_YEARS.items():
            if self.stage < st and self.years >= yrs and not (st == 4 and self.role in AGELESS):
                self.stage = st
                for sk in rng.sample(list(SKILLS), 3):
                    self._add(sk, 4)
                self.note("grew", f"{stage_name(st, self.gender)}: {self.called()} {self.g('подорослішав', 'подорослішала')} (навички підросли)")
                if st == 4 and "cane" not in self.items:
                    self.items.append("cane")
        for mid, at, wait in AGE_MILESTONES:    # school, graduation, the university, the farewell party: first in line
            if at <= self.years < at + wait and mid in EVENTS and mid not in self.flags.get("_ms", ()):
                self.flags["_ms"] = [*self.flags.get("_ms", ()), mid]
                if not self.seen.get(mid):
                    self.followups = (self.followups + [[mid, self.years, wait]])[-8:]
        goal = self.persona.get("goal", "") if self.persona else ""
        first = EVENTS.get(f"dr_{goal}_1")
        if first and not self.flags.get("_dream_q") and self.stage < 4 and not self.jailed and self.years >= DREAM_FROM and not self.flags.get(f"dr_{goal}") \
                and self.meets(first.req, None):
            self.flags["_dream_q"] = 1          # every life gets its chance: the first step of the dream comes for sure
            if not self.seen.get(first.id):
                self.followups = (self.followups + [[first.id, self.years + DREAM_WAIT, DREAM_GRACE]])[-8:]
        if self.job and self.years >= RETIRE_YEARS and not self.flags.get("retired") and self.role not in AGELESS:
            self.job, self.job_days = "", 0     # nobody answered the farewell party (old_retire): the pension comes anyway
            self.flags["retired"] = 1
            self.note("job", f"🧓 {self.called()} {self.g('вийшов', 'вийшла')} на пенсію. Трудову книжку віддали в рамочці.")
        if self.stage >= 4 and self.years >= self.lifespan - FINAL_YEARS and not self.flags.get("_final"):
            self.flags["_final"] = 1            # the closing scene of the life: the first that fits (dream, family, love, plain)
            fid = next((i for i in FINAL_SCENES if i in EVENTS and self.meets(EVENTS[i].req | {"jail": self.jailed}, None)), "")
            if fid:
                self.followups = (self.followups + [[fid, self.years, FINAL_YEARS + 1]])[-8:]
        if self.pending and not self.age_fits(EVENTS.get(self.pending.get("id", ""))):
            self.pending, self.tale = {}, {}  # outgrown while nobody answered: a teen no longer teethes
        return True

    def _wage(self, pay: int) -> int:
        """What a job pays on a day for a rolled `pay`: +2% per day of tenure (up to +60%), «блат» up to +50%,
        half in hospital."""
        inc = int(pay * (1 + min(self.job_days, 30) * 0.02) * (1 + self.life.get("blat", 0) / 200))
        return inc // 2 if self.in_hospital else inc

    def _base_income(self, roll) -> tuple[int, str, str]:
        """(₴, why, kind) of the day before extras. kind: job / pocket / pension / welfare, or "" for no income
        (a jailed adult). `roll(lo, hi)` picks the job's pay in its range: rng.randint for a payout, `lambda lo, hi:
        lo` / `hi` for the preview. Demons earn ×1.3."""
        if self.job in JOBS and not self.jailed:
            lo, hi = JOBS[self.job].get("pay_range", (JOBS[self.job]["pay"],) * 2)
            inc, why, kind = self._wage(roll(lo, hi)), self.job_name(), "job"
        elif self.stage <= 2:
            inc, why, kind = POCKET, "кишенькові від бабусі", "pocket"
        elif not self.job and not self.jailed:
            inc, why, kind = (PENSION, "пенсія", "pension") if self.stage == 4 else (WELFARE, "соцдопомога", "welfare")
        else:
            inc, why, kind = 0, "", ""
        if self.role == "demon" and inc > 0:
            inc = int(inc * 1.3)
        return inc, why, kind

    def _extras(self) -> list[tuple[str, int]]:
        """Daily extras of a reputation: advertising (fame), «дах» (authority), interest (financial literacy)."""
        L, extra = self.life, []
        if not self.jailed and self.tier("fame") >= 2:
            extra.append(("реклама", int(L["fame"] * 4)))
        if not self.jailed and self.tier("auth") >= 2:
            extra.append(("«дах»", int(L["auth"] * 3)))
        if self.money > 0 and L.get("fin", 0) >= 20:
            extra.append(("відсотки", int(self.money * 0.004 * L["fin"] / 100)))
        return extra

    def _upkeep(self) -> tuple[int, int]:
        """(cost of living, wealth tax) a day."""
        cost = HOME_UPKEEP.get(self.home, int(BACKGROUND_PRICES.get(self.home, 500) * 0.01))
        cost += UPKEEP[self.tier("money")] if self.stage >= 3 else 0
        return cost, int(max(0, self.money - WEALTH_TAX[0]) * WEALTH_TAX[1])

    def _daily(self, rng: random.Random) -> None:
        """Once per game day: money in/out, role passives, achievements, twist roll."""
        inc, why, kind = self._base_income(rng.randint)
        if kind == "job":
            j = JOBS[self.job]
            self.job_days += 1
            self.xp += 3
            for k, v in j["drift"].items():
                self._add(k, v)
            risk = j.get("risk")
            if risk and rng.random() < risk[1]:
                fresh = not self.jailed
                self.jail_until = max(self.jail_until, now()) + 24 * hour()
                self.flags["_stint"] = (0 if fresh else self.flags.get("_stint", 0)) + 24
                if fresh:
                    self.flags["_jail_at"] = now()
                self.flags["jailed_times"] = self.flags.get("jailed_times", 0) + 1
                self.note("jail", f"⛓ {self.called()} {self.g('спалився', 'спалилася')} на роботі ({self.job_name()}) і {self.g('сів', 'сіла')} на добу")
            if self.job_days == 30:
                self.ach("Ветеран праці")
        extra = self._extras()
        inc += sum(v for _, v in extra)
        cost, tax = self._upkeep()
        self.money += inc - cost - tax
        self.flags["_last_pay"] = [game_day(), inc, cost, tax]   # the hosts show it: «💰 Зарплата: +432 ₴ · побут −60 ₴»
        self.note("money", f"💰 {why or 'без доходу'}" + "".join(f" + {w}" for w, _ in extra)
                  + f": {inc:+d} ₴, побут −{cost} ₴" + (f", податок −{tax} ₴" if tax else ""))
        self._life_daily(rng)
        ail = AILMENT.get(self.stage)
        if ail and self.years >= AILMENT_FROM and self.role not in UNDEAD | AGELESS and rng.random() < ail[0]:
            hit = rng.randint(ail[1], ail[2])   # age: something aches; it does not kill by itself, it wears down
            self.health = max(0.0 if self.health <= AILMENT_FATAL else 1.0, self.health - hit)   # only a neglected pet dies of it
            self.flags["_ailing"] = 1
            if self.health <= 0:
                self.die(self.g("занедбав", "занедбала") + " здоров'я й до лікаря так і не " + self.g("дійшов", "дійшла"), rng, kind="ill")
                return
            self.note("life", f"🤒 {self.called()}: {rng.choice(AILMENTS)} (−{hit} ❤️)")
        elif self.health > 80:
            self.flags.pop("_ailing", None)
        # role passives
        role, r = self.role, ROLES.get(self.role)
        if role == "vampire":
            self._add("dark", 0.5)
        elif role == "demon":
            self._add("toxic", 1)
            if self.money >= 5000:
                self.ach("Продав душу вигідно")
        elif role == "angel":
            self._add("love", 0.5)
        elif role == "alien" and rng.random() < 0.5:
            self.counters["weird"] = self.counters.get("weird", 0) + 1
            kind = rng.randrange(4)
            if kind == 0:
                self.apply({"mutate": 1}, None, rng)
                self.note("twist", f"👽 {self.called()} {self.g('прокинувся', 'прокинулася')} з новою частиною тіла. Звідки — не каже.")
            elif kind == 1:
                a, b = rng.sample(list(SKILLS), 2)
                self.skills[a], self.skills[b] = self.skills.get(b, 10), self.skills.get(a, 10)
                self.note("life", f"👽 У {self.called_in('gen')} помінялися місцями {SKILL_NAMES[a]} і {SKILL_NAMES[b]}.")
            elif kind == 2:
                t = rng.choice(list(TRAITS))
                self._add(t, 4)
                self.note("life", f"👽 {self.called()} всю ніч {self.g('передавав', 'передавала')} сигнали в космос. +{TRAITS[t]}")
            else:
                self.money += 250
                self.note("life", f"👽 {self.called()} {self.g('продав', 'продала')} вченим пробірку власного слизу. +250 ₴")
        if r and r.get("ach") and r["ach"][1] and (now() - self.role_since) * SPEED / DAY >= r["ach"][1]:
            self.ach(r["ach"][0])
        if self.years >= 85:
            self.ach("Довгожитель")
        if self.events_done >= 50:
            self.ach("Ветеран пригод")
        if self.money < -3000 and not self.flags.get("_collectors"):
            self.flags["_collectors"] = 1
            self.apply({"lose_item": "random", "mood": -20}, None, rng)
            self.note("twist", f"📞 До {self.called_in('gen')} прийшли колектори. Забрали річ і гідність.")
        elif self.money > -1000:
            self.flags.pop("_collectors", None)
        if self.money >= 0:
            self.flags.pop("loan", None)
        if rng.random() < TWIST_DAILY:
            self.flags["_twist"] = 1

    def _life_daily(self, rng: random.Random) -> None:
        """Life stats fade a little, and high tiers bring their own trouble."""
        L = self.life
        worn = len(self.equipped)
        style = 15 + 2 * worn   # worn items count toward «стиль»: they lift its floor and slowly build it up to it
        for k, fade, floor in (("fame", 0.4, 10), ("auth", 0.3, 5), ("attr", 0.3, style)):
            if L.get(k, 0) > floor:
                L[k] = max(floor, L[k] - fade)
        if worn and L.get("attr", 0) < style:
            L["attr"] = min(style, L.get("attr", 0) + 0.1 * worn)
        a = L.get("auth", 0)
        if a >= 45 and not self.jailed and rng.random() < (a - 40) / 500:
            self.apply({"jail": 24, "money_mult": 0.85, "auth": 3}, None, rng)
            self.note("jail", f"🚔 Облава! {self.called_in('acc')} взяли разом з усім «районом». Авторитет росте навіть за ґратами.")
        if L.get("blat", 0) >= 70 and rng.random() < 0.02:
            self.apply({"money_mult": 0.7, "blat": -15}, None, rng)
            self.note("twist", f"🕵️ НАБУ зацікавилося, звідки в {self.called_in('gen')} стільки «кумів». Частину статків довелося віддати.")
        if L.get("fame", 0) >= 70 and rng.random() < 0.04:
            self.apply({"mood": -15, "fame": -5}, None, rng)
            self.note("life", f"📰 Скандал! Хтось злив старі пости {self.called_in('gen')}. Хейтери в коментарях, хайп у трендах.")
        if self.tier("money") == 4 and rng.random() < 0.03:
            self.apply({"money_mult": 0.9}, None, rng)
            self.note("life", f"🧾 До {self.called_in('gen')} прийшла податкова «просто поговорити». Розмова коштувала 10% статків.")
        self._tiers()

    # --- effects -----------------------------------------------------------------------------
    def _add(self, key: str, delta: float) -> None:
        if key in STATS:
            setattr(self, key, max(0.0, min(100.0, getattr(self, key) + delta)))
        elif key in SKILLS:
            self.skills[key] = max(0.0, min(100.0, self.skills.get(key, 10) + delta))
        elif key in TRAITS:
            self.traits[key] = max(0.0, min(100.0, self.traits.get(key, 0) + delta))
        elif key in LIFE:
            self.life[key] = max(0.0, min(100.0, self.life.get(key, 0) + delta))

    def give(self, item: str, equip: bool = True) -> str:
        if item not in self.items:
            self.items.append(item)
            if len(self.items) > 60:
                old = next((i for i in self.items if i not in self.equipped.values()), None)
                if old:
                    self.items.remove(old)
        slot = item_slot(item)
        if equip and slot:
            self.equipped[slot] = item
        return item_name(item)

    def random_item(self, slot: str, rng: random.Random) -> str:
        gen = getattr(sprites, "random_item", None)
        if gen and rng.random() < 0.45:
            try:
                it = gen(slot, rng)
                if item_slot(it) == slot or slot not in sprites.SLOTS:
                    return it
            except Exception:
                pass
        pool = [i for i, v in sprites.ITEMS.items() if v[1] == slot and i not in ("prison", "bars", "plaster")]
        if not pool:
            pool = [i for i in PRICES if i in sprites.ITEMS]
        it = rng.choice(pool)
        return it + (f"@{rng.randrange(1, len(sprites.TINTS))}" if rng.random() < 0.5 else "")

    def mutate(self, n: int, rng: random.Random) -> list[str]:
        genes = ["ears", "tail", "face", "eyes", "pattern", "mark", "extra", "color"]
        out = []
        for gene in rng.sample(genes, min(n, len(genes))):
            vals = [v for v in sprites.GENES[gene] if v != self.genes.get(gene)]
            if vals:
                self.genes[gene] = rng.choice(vals)
                out.append(sprites.GENES[gene][self.genes[gene]][0])
        return out

    SWAP_DAYS = 3

    def _swap_marks(self, other: "Pet") -> None:
        """Remember a body swap for SWAP_DAYS game days (`flags["_swap"] = [other_pid, until_day, other_gender]`),
        which `swap_label` shows under the name. Swapping back while it is still on undoes it."""
        back = self.swap_with() == other.pid and other.swap_with() == self.pid
        for a, b in ((self, other), (other, self)):
            if back:
                a.flags.pop("_swap", None)
            else:
                a.flags["_swap"] = [b.pid, game_day() + self.SWAP_DAYS, b.gender]

    def swap_with(self) -> str:
        """pid of the pet whose body this one is in right now (a swap in the last SWAP_DAYS game days), or ''."""
        m = self.flags.get("_swap")
        return m[0] if m and m[1] > game_day() else ""

    def swap_label(self, names: dict[str, str]) -> str:
        """«🔄 У тілі Сосиски» while the swap is fresh (names: pid -> pet name); '' otherwise."""
        pid = self.swap_with()
        if not pid or pid not in names:
            return ""
        return f"🔄 У тілі {inflect(short_name(names[pid]), 'gen', self.flags['_swap'][2])}"

    def transform(self, species: str, rng: random.Random) -> bool:
        if species == "random":
            species = rng.choice([s for s in sprites.SPECIES if s != self.species])
        if species not in sprites.SPECIES or species == self.species:
            return False
        self.genes["species"] = species
        for gene in ("ears", "tail", "face"):
            nat = [k for k, v in sprites.GENES[gene].items() if v[1] == species]
            if nat:
                self.genes[gene] = rng.choice(nat)
        return True

    def apply(self, fx: dict, other: "Pet | None" = None, rng: random.Random | None = None) -> list[str]:
        """Apply DSL effects. Returns short human notes (plain text)."""
        rng = rng or random.Random()
        notes: list[str] = []
        for k, v in fx.items():
            if k in STATS or k in SKILLS or k in TRAITS or k in LIFE:
                if k == "fame" and v > 0:  # charm helps to go viral
                    v = round(v * (1 + self.life.get("attr", 0) / 200), 1)
                self._add(k, v)
                notes.append(fx_note(k, v))
                self._tally(k, v)
            elif k == "money":
                v = round(v)
                if v < 0 and self.life.get("fin", 0) > 0:  # financially literate pets lose less
                    v = round(v * (1 - self.life["fin"] / 300))
                short = 0
                if v < 0:  # a loss never digs deeper than DEBT_FLOOR: the rest is written off with consequences
                    paid = round(max(v, min(self.money, DEBT_FLOOR) - self.money))
                    short, v = paid - v, paid
                self.money += v
                if v:
                    notes.append(fx_note(k, v))
                    self._tally(k, v)
                if short >= 100:
                    notes += self.apply({"mood": -min(20, round(short / 100))}, None, rng)
                    if short >= 1000:
                        notes.append("📞 Решту списали: брати нема чого")
                        notes += self.apply({"lose_item": "random"}, None, rng)
            elif k == "credit":  # the one sanctioned way into debt: a loan the pet takes on purpose
                self.money += v
                notes.append(fx_note("money", v))
                self._tally("money", v)
                if v < 0:
                    self.flags["loan"] = 1
            elif k == "then":
                fid, after = v
                if not isinstance(fid, str):  # a list: the ending the scores (ss= before then=) pick; the last is the fallback
                    fid = next((i for i in fid[:-1] if i in EVENTS and self.meets(EVENTS[i].req, None)), fid[-1])
                n = self.counters.get(f"then_{fid}", 0)
                if fid in EVENTS and n < FOLLOWUP_MAX and all(f[0] != fid for f in self.followups):
                    self.counters[f"then_{fid}"] = n + 1  # retries end: no event comes back forever
                    delay = parse_years(after)
                    self.followups = (self.followups + [[fid, self.years + delay, followup_grace(delay)]])[-8:]
            elif k == "time":
                self.years += parse_years(v)  # hidden: the player sees only the age
            elif k == "money_mult":
                if self.money > 0:
                    lost = self.money - round(self.money * v)
                    self.money = round(self.money * v)
                    notes.append(f"💸 {'−' if lost > 0 else '+'}{abs(lost):.0f} ₴" if v != 0 else f"💸 {self.g('втратив', 'втратила')} усі гроші")
            elif k == "xp":
                self.xp += v
            elif k == "lifespan":
                self.lifespan += v
                notes.append(f"🕯{'+' if v > 0 else ''}{v:g} р. життя")
            elif k == "item":
                for it in ([v] if isinstance(v, str) else v):
                    notes.append(f"🎁 {self.give(it)}")
            elif k == "item_slot":
                notes.append(f"🎁 {self.give(self.random_item(v, rng))}")
            elif k == "lose_item":
                pool = [i for i in self.items if i != "cane"]
                it = (rng.choice(pool) if pool else None) if v == "random" else \
                    next((i for i in self.items if i == v or i.split("@")[0] == v), None)
                if it:
                    self.items.remove(it)
                    self.equipped = {s: i for s, i in self.equipped.items() if i != it}
                    notes.append(f"💨 {self.g('втратив', 'втратила')} {item_name(it)}")
            elif k == "unequip":
                if v in ("all", True):
                    self.equipped = {}
                else:
                    self.equipped.pop(v, None)
            elif k == "flag":
                if isinstance(v, dict):
                    self.flags.update(v)
                else:
                    self.flags.update({f: 1 for f in ([v] if isinstance(v, str) else v)})
            elif k == "unflag":
                for f in ([v] if isinstance(v, str) else v):
                    self.flags.pop(f, None)
            elif k == "job":
                if v and v in JOBS:
                    if self.job != v:
                        self.job, self.job_days = v, 0
                        self.flags["_job_y"] = round(self.years, 3)  # req tenure=
                        for it in JOBS[v]["items"]:
                            self.give(it)
                        notes.append(f"💼 {self.job_name(v)}")
                        self.note("job", f"💼 {self.called()} тепер {self.job_name(v)}")
                        self.ach("Перша робота")
                elif not v and self.job:
                    notes.append(f"🔥 {self.g('звільнений', 'звільнена')}: {self.job_name()}")
                    self.note("job", f"🔥 {self.called_in('acc')} звільнили з роботи")
                    self.job = ""
                    self.flags.pop("_job_y", None)
            elif k == "edu":
                if v not in self.edu:
                    self.edu.append(v)
                    notes.append(f"🎓 {EDUCATION.get(v, v)}")
            elif k == "home":
                if bg_ok(v):
                    if v not in self.homes:
                        self.homes.append(v)
                    self.home = v
                    notes.append(f"🏠 {bg_name(v)}")
            elif k == "jail":
                if self.stage < ADULT_STAGE:   # minors are not jailed: the juvenile police put them on its list
                    self.flags["oblik"] = self.flags.get("oblik", 0) + 1
                    notes.append("🚨 на облік у ювенальній поліції")
                    self.note("jail", f"🚨 {self.called_in('acc')} поставили на облік у ювенальній поліції. Батьки в курсі.")
                    continue
                inside = self.jailed
                if v < 0:       # good behaviour, a lawyer, an angel: the sentence gets shorter
                    if inside:
                        self.jail_until += v * hour()
                        notes.append(f"⛓ строк коротший на {-v} год.")
                        if self.jail_until <= now():
                            self.release()
                            notes.append("🔓 на волі")
                    continue
                self.jail_until = max(self.jail_until, now()) + v * hour()
                self.years += v / 48  # a sentence eats years of life (48 h behind bars ≈ a year)
                self.flags["_stint"] = (self.flags.get("_stint", 0) if inside else 0) + v
                if inside:      # more time on the same stint: not a new conviction
                    notes.append(f"⛓ +{v} год. до строку")
                    self.note("jail", f"⛓ {self.called_in('dat')} додали {v} год. до строку")
                    continue
                self.flags["jailed_times"] = self.flags.get("jailed_times", 0) + 1
                self.flags["_jail_at"] = now()   # the clock of the first decision behind bars starts here
                if v >= RECORD_HOURS:   # the first day: a court by video link, a duty lawyer or the first night
                    fid = JAIL_START[(self.flags["jailed_times"] - 1) % len(JAIL_START)]
                    if fid in EVENTS and all(f[0] != fid for f in self.followups):
                        self.followups = (self.followups + [[fid, self.years, 1.0]])[-8:]
                notes.append(f"⛓ {v} год. за ґратами")
                self.note("jail", f"⛓ {self.called()} {self.g('сів', 'сіла')} на {v} год.")
                if self.flags["jailed_times"] >= 3:
                    self.ach("Рецидивіст")
            elif k == "hospital":
                self.hospital_until = max(self.hospital_until, now()) + v * hour()
                self.years += v / 24 / 12
                notes.append(f"🏥 {v} год. у лікарні")
            elif k == "free":
                if v and self.jail_until:
                    self.release()
                    notes.append("🔓 на волі")
            elif k == "achievement":
                n = self.ach(v)
                if n:
                    notes.append(n)
            elif k == "dream":  # the pet's dream comes true — if it is this one and it has not come true yet
                if self.persona.get("goal") == v and not self.flags.get("dream_done"):
                    notes += self.apply(dict(flag={f"dr_{v}": 3, "dream_done": 1}, achievement="Мрія збулася", mood=30, xp=40),
                                        None, rng)
                    notes.append(f"🌟 Мрія збулася: {self.dream_text()}")
            elif k == "scar":
                n = self.scar(v, rng)
                if n:
                    notes.append(n)
            elif k == "adopt":
                n = self.adopt(v, rng)
                if n:
                    notes.append(n)
            elif k == "die":
                if self.die(pick(v, self.gender), rng):
                    notes.append(f"☠️ {self.g('помер', 'померла')}")
                else:
                    notes.append("🌀 …але не до кінця")
            elif k == "gene":
                changed = [g for g, val in v.items() if g in sprites.GENES and val in sprites.GENES[g]
                           or g in ("hue", "sat", "val", "hue2", "sat2", "val2", "iris", "iris2")]
                for g in changed:
                    self.genes[g] = v[g]
                if changed:
                    notes.append("🧬 зовнішність змінилась")
            elif k == "mutate":
                got = self.mutate(int(v), rng)
                if got:
                    notes.append("🧬 мутація: " + ", ".join(got))
            elif k == "species":
                own = dict(self.genes)
                if self.transform(v, rng):
                    self.flags.setdefault("_own_body", own)
                    notes.append(f"🧬 тепер {species_name(self.species, self.gender)}")
                    self.note("twist", f"🧬 {self.called()} {self.g('перетворився', 'перетворилася')} на {species_name(self.species, self.gender)}!")
            elif k == "role":
                n = self.set_role(v)
                if n:
                    notes.append(n)
            elif k == "reroll_persona":
                if v:
                    t, lean = rng.choice(TEMPERAMENTS)
                    goal = rng.choice(sorted(GOALS))
                    self.persona.update(temper=t, lean=lean, goal=goal, dream=GOALS[goal], fear=rng.choice(FEARS),
                                        quirk=rng.choice(QUIRKS))
                    notes.append(f"🌀 новий характер: {self.temper_name()}")
            elif k == "twist":
                pass  # marker, handled by resolve()
            elif k == "sv":
                if self.tale:  # hidden story scores: later steps and the ending read them (req sv=)
                    for var, d in v.items():
                        self.tale["vars"][var] = self.tale["vars"].get(var, 0) + d
            elif k == "step":
                pass  # handled by resolve(): the next story step starts right away
            elif k == "cast":
                for cid, d in v.items():
                    n = self.meet(cid, d)
                    if n:
                        notes.append(n)
            elif k == "cast_state":
                for cid, st in v.items():
                    if cid in self.cast and st in CAST_STATES:
                        self.cast[cid]["st"] = st
            elif k == "ss":  # series scores, kept between episodes: "<series>.<score>"
                for key, d in v.items():
                    sid, var = key.split(".", 1)
                    st = self.series_state(sid)
                    st["vars"][var] = st["vars"].get(var, 0) + d
            elif k == "recap":
                st = self.series_state(v[0])
                st["recap"] = (st["recap"] + [self.fmt(v[1], other)[:90]])[-RECAP_KEEP:]
            elif k == "finale":
                st = self.series_state(v[0])
                st["end"] = v[1]
                title = SERIES.get(v[0], {}).get("title", v[0])
                self.note("series", f"📺 «{title}»: {self.fmt(SERIES.get(v[0], {}).get('ends', {}).get(v[1], v[1]), other)}")
            elif other is None:
                continue  # social-only effects without a partner pet
            elif k == "rel":
                self.set_rel(other, v)
                notes.append(f"{'💞' if v > 0 else '💢'}{'+' if v > 0 else ''}{v:g} стосунки")
            elif k == "status":
                if v in ROMANCE_MIN_STAGE and (min(self.stage, other.stage) < ROMANCE_MIN_STAGE[v]
                                               or not same_bracket(self, other)):
                    continue  # no romance for kids or across teen/adult: relationship points count, the status doesn't
                self.set_status(other, v)
                notes.append(status_name(v, other.gender))
            elif k == "other":
                sub = other.apply(v, self, rng)
                if sub:
                    notes.append(f"{other.called(self)}: " + " ".join(sub))
            elif k == "baby":
                if v and min(self.stage, other.stage) >= ROMANCE_MIN_STAGE["partner"]:
                    try:
                        heir = sprites.breed(self.genome, other.genome, rng).to_dict()
                    except Exception:
                        heir = dict(self.genes)
                    for p in (self, other):
                        p.heir, p.children = heir, p.children + 1
                        p.flags.pop("heir_adopted", None)
                        if p.children == 1 and FIRST_CHILD in EVENTS:   # the first child grows: first word, school, leaving home
                            p.followups = (p.followups + [[FIRST_CHILD, p.years + CHILD_FIRST, 6.0]])[-8:]
                        p.note("heir", f"🥚 У {self.called_in('gen', other)} і {other.called_in('gen', self)} з'явилося яйце-спадкоємець!")
                    notes.append("🥚 яйце-спадкоємець")
                    if self.children >= 3:
                        self.ach("Багатодітний")
            elif k == "swap_genes":
                if v:
                    # The BODY moves (all genes, so species too: `species` is read from genes — looks, battle bonuses,
                    # species events, emoji all follow); the SOUL stays (name, persona, skills, bonds, items).
                    for p in (self, other):
                        p.flags.setdefault("_own_body", dict(p.genes))   # the witch can give it back (engine.witch)
                    self.genes, other.genes = other.genes, self.genes
                    self._swap_marks(other)
                    notes.append(f"🔄 {self.called(other)} і {other.called(self)} помінялися тілами")
                    for p in (self, other):
                        p.note("twist", f"🔄 {self.called(other)} і {other.called(self)} прокинулися в тілах одне одного!")
        echo: dict[str, float] = {}
        for k, v in fx.items():
            if k in LIFE_ECHO and isinstance(v, (int, float)) and v > 0:
                for stat, m in LIFE_ECHO[k]:
                    echo[stat] = echo.get(stat, 0) + v * m
        if fx.get("jail"):
            echo["auth"] = echo.get("auth", 0) + 4
        for stat, v in echo.items():
            if stat not in fx:
                self._add(stat, v)
                if abs(v) >= 1:
                    notes.append(f"{LIFE[stat][0]}{'+' if v > 0 else ''}{v:.0f}")
        if self.money >= 10000:
            self.ach("Мільйонер (майже)")
        self._tiers()
        return notes

    def set_rel(self, other: "Pet", delta: float) -> None:
        for a, b in ((self, other), (other, self)):
            a.rel[b.pid] = max(-100.0, min(100.0, a.rel.get(b.pid, 0.0) + delta))
            cur = a.status.get(b.pid, "")
            if cur not in ROMANTIC:
                s = a.rel[b.pid]
                new = "bestie" if s >= 70 else "friend" if s >= 30 else "enemy" if s <= -70 else "rival" if s <= -30 else ""
                if new:
                    a.status[b.pid] = new
                else:
                    a.status.pop(b.pid, None)
            if sum(1 for s in a.status.values() if s == "enemy") >= 5:
                a.ach("Скандаліст")
            if a.rel[b.pid] <= -60 and delta < 0 and cur == "partner":
                a.set_status_one(b, "ex")
        if len(self.rel) > 80:   # forget the least important acquaintances
            for k in sorted(self.rel, key=lambda k: abs(self.rel[k]))[:len(self.rel) - 80]:
                self.rel.pop(k, None)
                self.status.pop(k, None)

    def set_status_one(self, b: "Pet", status: str) -> None:
        if status == "partner" and self.partner and self.partner != b.pid:
            # no bigamy: the old partner becomes an ex; their side is updated by fix_partners()
            old = self.partner
            self.status[old] = "ex"
            self.rel[old] = min(self.rel.get(old, 0.0), -40.0)
            self.partner = ""
            self.note("love", f"💔 {self.called(b)} {self.g('кинув', 'кинула')} свою пару заради {b.called_in('gen', self)}. Скандал на весь район!")
            self.traits["toxic"] = self.traits.get("toxic", 0) + 3
        self.status[b.pid] = status
        if status == "partner":
            self.partner = b.pid
            self.note("love", f"💍 {self.called(b)} і {b.called(self)} тепер пара!")
        elif status == "ex" and self.partner == b.pid:
            self.partner = ""
            self.note("love", f"💔 {self.called(b)} і {b.called(self)} розійшлися")
            if sum(1 for s in self.status.values() if s == "ex") >= 3:
                self.ach("Казанова")
        elif status == "crush":
            self.note("love", f"😳 {self.called(b)} {self.g('закохався', 'закохалася')} в {b.called_in('acc', self)}")

    def set_status(self, other: "Pet", status: str) -> None:
        self.set_status_one(other, status)
        other.set_status_one(self, status)

    # --- requirements ------------------------------------------------------------------------
    def meets(self, req: dict, other: "Pet | None" = None) -> bool:
        if self.jailed and not req.get("jail"):
            return False
        if not req.keys() <= KNOWN_REQ:  # fail closed on typos / keys from a newer contract
            return False
        for k, v in req.items():
            if k == "stage":
                if isinstance(v, (tuple, list)):
                    if not v[0] <= self.stage <= v[1]:
                        return False
                elif self.stage < v:
                    return False
            elif k == "species" and self.species not in ([v] if isinstance(v, str) else v):
                return False
            elif k == "flag":
                if isinstance(v, str):
                    if not self.flags.get(v):
                        return False
                elif isinstance(v, dict):
                    if any(self.flags.get(f, 0) != n for f, n in v.items()):
                        return False
                elif not all(self.flags.get(f) for f in v):
                    return False
            elif k == "noflag" and any(self.flags.get(f) for f in ([v] if isinstance(v, str) else v)):
                return False
            elif k == "trait" and any(self.traits.get(t, 0) < n for t, n in v.items()):
                return False
            elif k == "goal" and self.persona.get("goal") != v:
                return False
            elif k == "skill" and any(self.skill(s) < n for s, n in v.items()):
                return False
            elif k == "money" and self.money < v:
                return False
            elif k == "debt" and self.money > -v:
                return False
            elif k == "job":
                if (v == "any" and not self.job) or (v == "none" and self.job) or \
                        (v not in ("any", "none") and self.job not in ([v] if isinstance(v, str) else v)):
                    return False
            elif k == "nojob" and self.job in ([v] if isinstance(v, str) else v):
                return False
            elif k == "nohome" and self.home in ([v] if isinstance(v, str) else v):
                return False
            elif k == "tenure":
                since = self.flags.get("_job_y")
                if not self.job or since is None or not v[0] <= self.years - since <= v[1]:
                    return False
            elif k == "edu" and not any(x in self.edu for x in ([v] if isinstance(v, str) else v)):
                return False
            elif k == "noedu" and v in self.edu:
                return False
            elif k == "has" and not any(i == v or i.split("@")[0] == v for i in self.items):
                return False
            elif k == "partner" and bool(self.partner) != bool(v):
                return False
            elif k == "kids" and self.children < v:
                return False
            elif k == "night" and is_night() != bool(v):
                return False
            elif k == "jail" and self.jailed != bool(v):
                return False
            elif k == "age" and not v[0] <= self.age_days <= v[1]:
                return False
            elif k == "years" and not v[0] <= self.years <= v[1]:
                return False
            elif k == "sv" and not all((lambda x, r: r[0] <= x <= r[1] if isinstance(r, (tuple, list)) else x >= r)(
                    self.tale.get("vars", {}).get(var, 0), want) for var, want in v.items()):
                return False
            elif k == "ss" and not all((lambda x, r: r[0] <= x <= r[1] if isinstance(r, (tuple, list)) else x >= r)(
                    self.series.get(key.split(".", 1)[0], {}).get("vars", {}).get(key.split(".", 1)[-1], 0), want)
                    for key, want in v.items()):
                return False
            elif k == "finale" and any(
                    not (self.series.get(sid, {}).get("end") if tag == "any" else self.series.get(sid, {}).get("end") == tag)
                    for sid, tag in v.items()):
                return False
            elif k == "phase" and self.phase() not in ([v] if isinstance(v, str) else v):
                return False
            elif k == "cast":
                states = req.get("cast_state", {})
                for cid, want in v.items():
                    rec = self.cast.get(cid)
                    lo, hi = want if isinstance(want, (tuple, list)) else (want, BOND_MAX)
                    if not rec or rec["st"] != states.get(cid, "here") or not lo <= rec["b"] <= hi:
                        return False
            elif k == "cast_state":
                if any(cid not in self.cast or self.cast[cid]["st"] != st for cid, st in v.items()):
                    return False
            elif k == "cast_for":
                if any(cid not in self.cast or self.years - self.cast[cid]["since"] < n for cid, n in v.items()):
                    return False
            elif k == "nocast" and any(cid in self.cast for cid in ([v] if isinstance(v, str) else v)):
                return False
            elif k == "life" and any(self.life.get(s, 0) < n for s, n in v.items()):
                return False
            elif k == "tier" and any(self.tier(s) < n for s, n in v.items()):
                return False
            elif k == "tier_max" and any(self.tier(s) > n for s, n in v.items()):
                return False
            elif k == "low" and any(getattr(self, s, 0) > n for s, n in v.items()):
                return False
            elif k == "role":
                if v == "any":
                    if not self.role:
                        return False
                elif self.role not in ([v] if isinstance(v, str) else v):
                    return False
            elif k == "norole":
                if v and self.role and (v is True or self.role in ([v] if isinstance(v, str) else v)):
                    return False
            elif k == "status":
                cur = self.status.get(other.pid, "") if other else None
                if cur not in ([v] if isinstance(v, str) else v):
                    return False
                if list(v) == [""] and other.pid in self.rel:
                    return False  # status "" is also a cooled-down acquaintance: "strangers" means never met
            elif k == "nostatus" and other and self.status.get(other.pid, "") in ([v] if isinstance(v, str) else v):
                return False
            elif k == "other_stage":
                if not other:
                    return False
                if isinstance(v, (tuple, list)):
                    if not v[0] <= other.stage <= v[1]:
                        return False
                elif other.stage < v:
                    return False
            elif k == "season" and not in_season(v):
                return False
            elif k == "other_stage_max" and (not other or other.stage > v):
                return False
            elif k == "other_partner" and other and bool(other.partner) != bool(v):
                return False
            elif k == "other_role":
                if not other:
                    return False
                if v == "any":
                    if not other.role:
                        return False
                elif other.role not in ([v] if isinstance(v, str) else v):
                    return False
        return True

    # --- events ------------------------------------------------------------------------------
    def age_fits(self, e: Event | None) -> bool:
        """The event's age requirements (stage, phase, years) still hold — the rest may have changed meanwhile."""
        req = {k: v for k, v in e.req.items() if k in ("stage", "phase", "years")} if e else {}
        return bool(e) and self.meets(req | {"jail": self.jailed}, None)  # jail state is not an age matter

    def eligible(self, e: Event, other: "Pet | None", fresh: bool = True) -> bool:
        if e.social != bool(other) or (fresh and e.id in self.recent):
            return False
        if e.once and self.flags.get(f"seen_{e.id}"):
            return False
        if self.years < INFANT_YEARS and not e.followup and not for_infants(e):
            return False  # no school, pranks or АТБ queues for a baby: only events written for that age
        if other and e.id in ROMANCE and not same_bracket(self, other):
            return False  # romance: two teens or two grown-ups, never a kid and never across the line
        if other and e.id in ROMANCE and self._taken(other) and not e.req.get("partner") and "ex" not in e.req.get("status", ()):
            return False  # no dates on the side: a pet in a couple dates its partner (events about temptation and exes say so in req)
        return self.meets(e.req, other) and bool(self.options(e, other))

    def _taken(self, other: "Pet") -> bool:
        """One of the two is in a couple with somebody else."""
        return bool(self.partner and self.partner != other.pid or other.partner and other.partner != self.pid)

    def event_text(self, e: Event, other: "Pet | None" = None) -> str:
        """The event's text as the player reads it. A dream step that comes back after a failure says it is another
        try, so the same words are not read as a new story."""
        text = self.fmt(e.text, other)
        n = self.seen.get(e.id, 0)
        if n and e.followup and e.id.startswith("dr_"):
            text = ("🔁 Друга спроба. " if n == 1 else "🔁 Ще одна спроба. ") + text
        return text

    def candidates(self, other: "Pet | None", kind: str = "", twist: bool = False) -> tuple[list[Event], list[float]]:
        """Events this pet could live right now with their weights (before the "not seen recently" filter)."""
        cands, ws = [], []
        for e in EVENTS.values():
            if e.followup or (twist and e.id not in TWIST_IDS):
                continue
            if kind == "date" and not is_date_event(e):
                continue
            if e.id in DATE_FALLBACKS[1:]:
                continue    # the spare built-in dates are picked by pick_event, never drawn from the pool
            if (kind != "date" and e.id in DATE_FALLBACKS and other
                    and self.status.get(other.pid, "") in ("rival", "enemy", "ex")):
                continue    # a date with a foe only when the owners arrange it (/pet_date), not out of the blue
            if not kind and e.id == "_fight" and other and max(self.stage, other.stage) >= 4:
                continue    # nobody meets behind the garages at seventy (owners may still call a fight)
            if kind == "fight" and not (any(h in e.id for h in FIGHT_HINTS) or "toxic" in e.aff):
                continue
            if not self.eligible(e, other, fresh=False):
                continue
            w = e.w * (1 + sum(self.traits.get(t, 0) for t in e.aff) / 15) * REPEAT_DECAY ** self.seen.get(e.id, 0)
            # personality: situations where the pet can act in character come up more often
            w *= 1 + sum(self.traits.get(c.auto, 0) for c in e.choices if c.auto) / len(e.choices) / 40
            if self.flags.get("penance", 0) > 0 and any(c.auto in KIND_TRAITS for c in e.choices):
                w *= PENANCE_BOOST   # the witch said «спершу зроби добро»: chances to help come by more often
            if any(self.in_character(c) for c in e.choices):
                w *= 1.3  # the temperament seeks out its own kind of trouble
            if e.id.startswith("dr_") and self.flags.get("dream_seed"):
                w *= 2.0    # a dream nursed since childhood comes calling sooner
            if "flag" in e.req:
                w *= 3.0    # storylines move forward
            elif any(k in e.req for k in CAST_REQ):
                w *= CAST_BOOST   # the people the pet knows come by (and strangers show up)
            elif any(k in e.req for k in ("job", "jail", "role", "season")):
                w *= 1.6    # situations the pet is in right now
            if "phase" in e.req:
                w *= 2.0    # the age the pet is living through right now: kid and teen stories beat generic ones
            if e.id.startswith("_"):
                w *= 0.4 if not kind else 1
            cands.append(e)
            ws.append(w)
        return cands, ws

    def dates_had(self, other: "Pet") -> list[str]:
        """Date events this pair has lived, the longest ago first (kept on both pets, under flags `dt:<pid>`)."""
        mine, theirs = self.flags.get(f"dt:{other.pid}", []), other.flags.get(f"dt:{self.pid}", [])
        return [i for i in theirs if i not in mine] + list(mine)

    def had_date(self, other: "Pet", eid: str) -> None:
        """Remember that this pair has lived the date `eid` (it moves to the end: the freshest memory)."""
        key = f"dt:{other.pid}"
        self.flags[key] = [i for i in self.flags.pop(key, []) if i != eid][-(DATE_PAIR_KEEP - 1):] + [eid]
        for old in [k for k in self.flags if k.startswith("dt:")][:-DATE_PAIRS_KEEP]:
            del self.flags[old]

    def unseen_dates(self, cands: list[Event], ws: list[float], other: "Pet") -> tuple[list[Event], list[float]]:
        """Narrow the date pool: what the pair has not had yet; when it has had everything, the one longest ago."""
        had = self.dates_had(other)
        idx = [i for i, e in enumerate(cands) if e.id not in had]
        if not idx:
            oldest = min(had.index(e.id) for e in cands)
            idx = [i for i, e in enumerate(cands) if had.index(e.id) == oldest]
        return [cands[i] for i in idx], [ws[i] for i in idx]

    def pick_event(self, others: list["Pet"], rng: random.Random, kind: str = "") -> tuple[Event | None, "Pet | None"]:
        """kind: "" any, "solo", "social", "twist", "date", "fight". Others = other pets in the chat."""
        if kind in ("", "solo") and self.followups:  # an earlier choice comes back
            self.followups = [f for f in self.followups if f[0] in EVENTS and self.years - f[1] <= followup_window(f)]
            for f in sorted(self.followups, key=lambda f: f[1]):
                e = EVENTS[f[0]]
                if self.years >= f[1] and self.eligible(e, None, fresh=False):
                    self.followups.remove(f)
                    return e, None
        pool = [x for x in others if x.alive and x.pid != self.pid and x.stage >= 1 and x.jailed == self.jailed]  # cellmates meet only each other
        twist = kind == "twist" or (not kind and self.flags.get("_twist"))
        other = None
        if kind in ("social", "date", "fight") and pool:
            other = pool[0] if len(pool) == 1 else None
        if other is None and pool and (kind in ("social", "date", "fight") or (not kind and rng.random() < 0.35)):
            weights = [abs(self.rel.get(x.pid, 0)) + 5 + (40 if x.pid == self.partner else 0) for x in pool]
            other = rng.choices(pool, weights)[0]
        if kind == "solo":
            other = None
        cands, ws = self.candidates(other, kind, twist)
        if kind == "date" and other and cands:  # dates this pair has not had yet come first; then the longest ago
            cands, ws = self.unseen_dates(cands, ws, other)
        fresh = [i for i, e in enumerate(cands) if e.id not in self.recent and not (other and e.id in other.recent)
                 and not (e.social and kind in ("", "solo") and self.seen.get(e.id, 0) >= SOCIAL_LIFE_MAX)]
        if fresh:  # a recent event comes back only when nothing else fits
            cands, ws = [cands[i] for i in fresh], [ws[i] for i in fresh]
        elif other and not kind and cands:  # the pool of social events is small: live a solo event instead of a repeat
            return self.pick_event(others, rng, "solo")
        if not cands:
            if kind == "date":
                if not (other and same_bracket(self, other)):  # the fallback skips eligible(): keep a teen and a grown-up apart
                    return None, None
                e = EVENTS[rng.choice(DATE_FALLBACKS)]
            elif kind == "fight":
                e = EVENTS["_fight"]
            elif twist:
                self.flags.pop("_twist", None)
                return self.pick_event(others, rng)
            elif other:
                return self.pick_event(others, rng, "solo")
            else:
                return None, None
            ok = other and self.meets(e.req, other) and self.options(e, other)
            return (e, other) if ok else (None, None)
        if twist:
            self.flags.pop("_twist", None)
        return rng.choices(cands, ws)[0], other

    def price(self, c: Choice) -> int:
        """₴ a choice costs for certain: the biggest money loss among its outcomes when every one of them loses money
        (after the literacy discount). Gambles, gains and free choices cost 0; `credit` is not a price."""
        worst = 0
        for x in c.outs:
            m = x.fx.get("money", 0)
            if not isinstance(m, (int, float)) or m >= 0:
                return 0
            worst = max(worst, -m)
        return round(worst * (1 - self.life.get("fin", 0) / 300))

    def stake(self, c: Choice) -> dict:
        """What a choice puts at risk, read from its worst outcome: a failed check's outcomes (or the default
        failure, both with the extra hit of a natural 1), or the outcomes of a choice that has several. A choice with
        one sure outcome is a price, not a stake — unless that outcome can end or scar the life: level 3 is read
        from every outcome, sure or not. {level: 0..3, icons: [...]} — icons, never numbers («на кону ⛓💸»)."""
        fails = (c.fail or [o("", mood=-6)]) if c.check else []
        got: dict[str, int] = {}
        for x, crit in [(x, True) for x in fails] + [(x, False) for x in c.outs]:
            for k, lv in out_stake(x.fx, crit).items():
                if lv >= 3 or c.check and crit or not c.check and len(c.outs) > 1:
                    got[k] = max(got.get(k, 0), lv)
        order = [k for k in STAKE_ICONS if got.get(k)]
        order.sort(key=lambda k: -got[k])
        return dict(level=max(got.values(), default=0), icons=[STAKE_ICONS[k] for k in order[:3]])

    def can_pay(self, c: Choice) -> bool:
        price = self.price(c)
        return price == 0 or self.money >= price

    def options(self, e: Event, other: "Pet | None" = None) -> list[tuple[int, Choice]]:
        """The choices to show as buttons: those whose requirements hold and that the pet can pay for."""
        out = [(i, c) for i, c in enumerate(e.choices) if self.meets(c.req, other) or (self.jailed and not c.req)]
        if not out and e.choices and self.jailed and e.req.get("jail"):
            out = [(i, c) for i, c in enumerate(e.choices) if self.meets(dict(c.req, jail=True), other)]
        return [(i, c) for i, c in out if self.can_pay(c)]

    def locked(self, e: Event, other: "Pet | None" = None) -> list[tuple[int, int]]:
        """Choices the pet qualifies for but cannot pay yet: (index, ₴ missing). Hosts may show them as locked buttons."""
        open_ = {i for i, _ in self.options(e, other)}
        return [(i, self.price(c) - int(self.money)) for i, c in enumerate(e.choices)
                if i not in open_ and self.meets(c.req, other) and not self.can_pay(c)]

    def _lock_info(self, e: Event, other: "Pet | None" = None) -> list[tuple[int, str, str]]:
        """Choices that only a skill, an item or money separate this pet from: [(index, reason, short)], in event order.
        `reason` is what a locked button says («потрібно 🧠 40 (зараз 31)»), `short` is what the hint needs («🧠 40»).
        A choice whose other requirements (role, cast, flag, age…) fail is not listed: it stays hidden, as before."""
        if self.jailed:
            return []
        open_ = {i for i, _ in self.options(e, other)}
        out = []
        for i, c in enumerate(e.choices):
            if i in open_ or not self.meets({k: v for k, v in c.req.items() if k not in LOCK_REQ}, other):
                continue
            why, short = [], []
            for s, n in c.req.get("skill", {}).items():
                if self.skill(s) < n:
                    why.append(f"потрібно {SKILLS[s]} {n} (зараз {math.floor(self.skill(s))})")
                    short.append(f"{SKILLS[s]} {n}")
            item = c.req.get("has")
            if item and not any(i2 == item or i2.split("@")[0] == item for i2 in self.items):
                why.append(f"потрібна річ: {item_name(item)}")
                short.append(f"річчю «{item_name(item)}»")
            need = c.req.get("money", 0)
            if need and need > self.money:
                why.append(f"потрібно {need} ₴ (є {math.floor(self.money)})")
                short.append(f"{need} ₴ у гаманці")
            elif not self.can_pay(c):
                why.append(f"бракує {self.price(c) - int(self.money)} ₴")
                short.append(f"{self.price(c)} ₴ у гаманці")
            if why:
                out.append((i, "; ".join(why), " і ".join(short)))
        return out

    def locked_why(self, e: Event, other: "Pet | None" = None) -> list[tuple[int, str]]:
        """Locked buttons for an event: [(choice index, reason)], at most LOCK_MAX. A choice shows up here when its
        only failing requirements are `skill`, `has` or `money` (or its price is out of reach); the reason reads
        «потрібно 🧠 40 (зараз 31)», «потрібна річ: 🗡 Шабля» or «бракує 300 ₴». Everything else (role, cast, flag…)
        stays hidden so that no story is spoilt. `locked` is the older, money-only form of this list."""
        return [(i, why) for i, why, _ in self._lock_info(e, other)][:LOCK_MAX]

    def _lock_hint(self, e: Event, other: "Pet | None", rng_key: str) -> str:
        """The soft hint under a result, or "": 1 time in 3 after an event that showed a locked choice, at most once per
        game day (`flags["_lock_hint"]`). It draws from a hash, not from the game's rng, so nothing else shifts."""
        info = self._lock_info(e, other)[:LOCK_MAX]
        if not info or self.flags.get("_lock_hint") == game_day() or random.Random(rng_key).random() >= LOCK_HINT:
            return ""
        self.flags["_lock_hint"] = game_day()
        return f"🔒 З {info[0][2]} тут був би ще один варіант"

    def _chance_terms(self, c: Choice, items: bool = True) -> list[tuple[str, float]]:
        """The pieces of a check, in order: the skill's own pieces, luck, level, difficulty, «у своїй стихії».
        Their sum is the pre-clamp value of `chance` (v); every consumer reads the number from here."""
        skill, diff = c.check
        scale = {0: 0.6, 1: 0.6, 2: 0.8}.get(self.stage, 1.0)   # content difficulty is written for adults
        t = self._skill_terms(skill, items)
        if skill != "luck":
            t.append(("luck", self.skill("luck", items) * 0.15))
        t += [("level", (self.level - 1) * 1.5), ("diff", -diff * scale)]
        if self.in_character(c):
            t.append(("lean", LEAN_BONUS))
        return t

    def chance(self, c: Choice, items: bool = True) -> float | None:
        """Success chance of a choice with a check (None without one): 0.5 + v/50 clamped to 0.2…0.9, where v is
        the sum of `_chance_terms`. `items=False` is what it would be without the worn items."""
        if not c.check:
            return None
        v = _plain_sum(x for _, x in self._chance_terms(c, items))
        return max(0.2, min(0.9, 0.5 + v / 50))

    def chance_parts(self, c: Choice) -> list[tuple[str, int]]:
        """What `chance` added up, as [(label, n)] for a tooltip: base skill, items, temperament, role, health/mood,
        luck, level, «🎭 у своїй стихії», difficulty (negative). The ints are rounded so that they sum to
        round(v) exactly; zero pieces are left out. Empty for a choice without a check."""
        if not c.check:
            return []
        skill = c.check[0]
        names = {"base": f"{SKILLS[skill]} {SKILL_NAMES[skill]}", "temper": "🎭 темперамент", "role": "🌟 роль",
                 "health": "🤒 здоров'я", "mood": "😊 настрій", "items": "🎒 речі", "luck": f"{SKILLS['luck']} удача",
                 "level": "⭐ рівень", "lean": "🎭 у своїй стихії", "diff": "🎯 складність"}
        out, cum, prev = [], 0.0, 0
        for k, x in self._chance_terms(c):
            cum += x
            r = round(cum)
            if r != prev:
                out.append((names[k], r - prev))
            prev = r
        return out

    def _check_info(self, c: Choice) -> dict:
        """The numbers behind a check for the result line: «💪 сила 42 (річ +3) проти складності 30»."""
        skill, diff = c.check
        scale = {0: 0.6, 1: 0.6, 2: 0.8}.get(self.stage, 1.0)
        return dict(skill=skill, value=round(self.skill(skill)), item=self.item_bonus(skill), diff=round(diff * scale),
                    parts=self.chance_parts(c))

    def _helper_item(self, skill: str) -> str:
        """«🗡 Шабля — дуже до речі»: the worn item that gives the most to `skill` (or to luck), or ""."""
        best, n = "", 0
        for sk in (skill, "luck"):
            for it in self.equipped.values():
                v = item_skill(it).get(sk, 0)
                if v > n:
                    best, n = it, v
            if best:
                break
        return f"{item_name(best)} — дуже до речі" if best else ""

    def start(self, e: Event, other: "Pet | None", mode: str = "auto") -> None:
        """mode: auto (scheduler post), manual (🎲 button), invite (date/fight)."""
        self.pending = dict(id=e.id, other=other.pid if other else "", oid=other.owner_id if other else 0,
                            ts=now(), msg=0, mode=mode, votes={}, bets={})

    def auto_choice(self, e: Event, other: "Pet | None", rng: random.Random,
                    votes: dict | None = None) -> tuple[int, str]:
        """Pick a choice like the pet would. Crowd advice wins 65% of the time. Returns (idx, 'crowd'|'self')."""
        opts = self.options(e, other)
        if not opts:
            return 0, "self"
        safe = [(i, c) for i, c in opts if self.stake(c)["level"] < 3]
        if safe:   # left alone, a pet never takes the choice that can end or scar its life: only the owner's tap can
            opts = safe
        allowed = {i for i, _ in opts}
        if votes:
            tally: dict[int, int] = {}
            for v in votes.values():
                if int(v) in allowed:
                    tally[int(v)] = tally.get(int(v), 0) + 1
            if tally and rng.random() < 0.65:
                top = max(tally.values())
                return rng.choice([i for i, n in tally.items() if n == top]), "crowd"
        lean = self.persona.get("lean", "")
        best, best_s = opts[0][0], -1e9
        for i, c in opts:
            s = self.traits.get(c.auto, 0) + (12 if c.auto and c.auto == lean else 0) + rng.random() * 12
            ch_ = self.chance(c)
            if ch_ is not None:
                s += (ch_ - 0.5) * 10
            if s > best_s:
                best, best_s = i, s
        return best, "self"

    def resolve(self, e: Event, idx: int, other: "Pet | None", rng: random.Random) -> Result:
        """Apply a choice: skill check with natural 1/20, weighted outcomes, crits, twist tail, journal."""
        c = e.choices[idx]
        res = Result("", [], label=self.fmt(c.label, other))
        res.hint = self._lock_hint(e, other, f"{self.pid}|{e.id}|{self.events_done}|lock")   # before the choice changes the pet
        title = self.fmt(e.story) if e.story else ""  # «{Холостяк|Холостячка}»: the title is gendered like any text
        if e.story and (not e.followup or self.tale.get("title") != title):
            self.tale = dict(id=e.id, title=title, path=[], vars={}, fx={})  # a story begins
        elif not e.story:
            self.tale = {}
        outs = c.outs
        if c.check:
            res.chance = self.chance(c)
            res.roll = rng.randint(1, 20)
            drawn = 1.0
            if res.roll == 20:
                res.ok, res.crit = True, "win"
            elif res.roll == 1:
                res.ok, res.crit = False, "fail"
            else:
                drawn = rng.random()
                res.ok = drawn < res.chance
            res.check = self._check_info(c)
            if res.ok and not res.crit and drawn >= self.chance(c, items=False):
                res.helped = self._helper_item(c.check[0])   # it would have failed without the worn item
            if not res.ok:
                outs = c.fail or [o("Не вийшло. {name} лише {змарнував|змарнувала} час і нерви.", mood=-6)]
        lean = self.persona.get("lean", "")
        weights = [max(0.0, x.w) * (LEAN_OUT if lean and x.fx.get(lean, 0) > 0 else 1) for x in outs]
        out: Out = rng.choices(outs, weights)[0] if sum(weights) else outs[0]
        res.rare = len(outs) > 1 and out.w / sum(weights) < 0.2
        fx = dict(out.fx)
        if res.crit == "win":
            fx["xp"] = fx.get("xp", 0) + 15
            fx["mood"] = fx.get("mood", 0) + 10
            if fx.get("money", 0) > 0:
                fx["money"] = fx["money"] * 2
        elif res.crit == "fail":
            fx["health"] = fx.get("health", 0) - CRIT_FAIL_HEALTH
            fx["mood"] = fx.get("mood", 0) - 10
        res.text = self.fmt(out.text, other)
        deed = self.flags.get("penance", 0) > 0 and any(fx.get(t, 0) > 0 for t in KIND_TRAITS)
        if e.series:  # one more episode of a serial
            self.series_state(e.series)["ep"] += 1
        y0 = self.years
        inside = self.jailed
        res.time = self.choice_time(e, c)
        if inside:      # the sentence years were charged when it began: a day inside is not years of life
            res.time = min(res.time, JAIL_TIME)
        self.years += res.time
        res.notes = self.apply(fx, other, rng)
        if inside and self.jail_until:   # every decision serves JAIL_STEP hours, the wait for it included
            waited = now() - self.flags.get("_jail_at", now())
            self.jail_until -= max(0.0, JAIL_STEP * hour() - waited)
            self.flags["_jail_at"] = now()
            if self.jail_until <= now():
                self.release()
                res.notes.append("🔓 строк скінчився: на волі")
                self.note("jail", f"🔓 {self.called()} {self.g('відсидів', 'відсиділа')} своє й {self.g('вийшов', 'вийшла')} на волю")
        self.counters["dec_years"] = round(self.counters.get("dec_years", 0) + self.years - y0, 3)
        if self.tale:
            self.tale["path"].append(res.label)
        if self.in_character(c):
            res.notes.insert(0, f"🎭 {self.temper_name()}: у своїй стихії")
        if res.helped:
            res.notes.insert(0, res.helped)
        if self.alive and self.health <= 0:
            if -fx.get("health", 0) >= LETHAL_HIT:  # only a really risky choice kills
                self.die(f"{self.g('не пережив', 'не пережила')} пригоду «{res.label}»", rng, kind="risk")
            else:
                self.health = 1.0
                res.notes.append(f"❤️ ледь {self.g('живий', 'жива')}: ще один ризик — і кінець")
        prev, self.pending = self.pending, {}  # answered: the age checks must not drop it (or its story)
        if self.alive:
            self._age_checks(rng)
        res.twist = bool(fx.get("twist")) or e.id.startswith("twist_")
        self.xp += 4
        self.events_done += 1
        self.lived(e.id)
        if e.once:
            self.flags[f"seen_{e.id}"] = 1
        self.next_ev = now() + rng.uniform(*BUDGET.every) * hour()
        if e.series:
            st = self.series_state(e.series)
            tag = fx["finale"][1] if "finale" in fx else ""
            res.series = dict(id=e.series, title=SERIES.get(e.series, {}).get("title", e.series), ep=st["ep"], finale=tag,
                              ending=self.fmt(SERIES.get(e.series, {}).get("ends", {}).get(tag, "")) if tag else "")
        if self.tale:
            nxt = self.next_step(fx.get("step")) if self.alive and not self.jailed and not self.in_hospital else None
            if nxt:  # the story goes on right away: same place (chat or DM), new message
                self.start(nxt, None, prev.get("mode", "manual"))
                if "at" in prev:
                    self.pending["at"] = prev["at"]
                res.next, res.story = nxt.id, dict(title=self.tale["title"], step=len(self.tale["path"]) + 1)
            else:    # the ending: every decision of the story and what it all added up to
                res.story = dict(title=self.tale["title"], steps=list(self.tale["path"]),
                                 notes=[fx_note(k, v) for k, v in self.tale["fx"].items() if round(v, 1)])
                self.tale = {}
        if self.alive and not res.next and self.years >= TAIL_MIN_YEARS and rng.random() < TWIST_TAIL:
            tails = [t for t in TAILS if len(t) < 4 or self.meets(t[3])]
            tt, tfx = rng.choices(tails, [x[2] for x in tails])[0][:2]
            res.tail = self.fmt(tt)
            res.tail_notes = self.apply(tfx, None, rng)
            if self.alive and self.health <= 0:
                self.health = 1.0  # a random tail never kills
            res.twist = res.twist or bool(tfx.get("twist"))
        if deed and self.alive:
            left = self.flags["penance"] - 1
            if left > 0:
                self.flags["penance"] = left
                res.notes.append(f"🕊 добра справа (ще {left})")
            else:
                self.flags.pop("penance", None)
                self.flags["absolved"] = 1
                res.notes.append("🕊 добрі справи зроблено: ворожка чекає")
                self.note("life", f"🕊 {self.called()} {self.g('зробив', 'зробила')} три добрі справи. Ворожка каже, що тепер можна приходити.")
        res.died = not self.alive
        c = self.counters
        for key, hit in (("ok", res.ok is True), ("fail", res.ok is False), ("twists", res.twist), ("rare", res.rare)):
            if hit:
                c[key] = c.get(key, 0) + 1
        c["money_max"] = max(c.get("money_max", 0), int(self.money))
        kind = "twist" if res.twist else "social" if other else "event"
        line = f"«{res.label}» → {res.text}"
        if other:
            line = f"з {other.called_in('ins', self)}: " + line
            other.note("social", f"{self.called(other)} і {other.called(self)}: {res.text}")
            other.lived(e.id)
            if is_date_event(e):
                self.had_date(other, e.id)
                other.had_date(self, e.id)
        if res.tail:
            line += f" 🌀 {res.tail}"
        self.note(kind, line)
        res.key = key_changes(res.notes + res.tail_notes)
        return res

    def next_step(self, v) -> Event | None:
        """The story step to play next: the first of `step=` whose req holds (story vars); the last is the fallback."""
        ids = [v] if isinstance(v, str) else list(v or [])
        steps = [EVENTS[i] for i in ids if i in EVENTS]
        return next((e for e in steps if self.meets(e.req, None)), steps[-1] if steps else None)

    def series_state(self, sid: str) -> dict:
        """The state of a series this pet lives: {ep: episodes lived, vars: scores, recap: lines, end: ending tag}."""
        return self.series.setdefault(sid, dict(ep=0, vars={}, recap=[], end=""))

    def recap_text(self, sid: str) -> str:
        """«Раніше в серіалі…» for the start of an episode (empty before the first episode)."""
        lines = self.series.get(sid, {}).get("recap", [])[-RECAP_SHOWN:]
        return "📺 Раніше: " + "; ".join(lines) + ".\n\n" if lines else ""

    def _tally(self, k: str, v: float) -> None:
        if self.tale:  # what the whole story changed, shown at its end
            self.tale["fx"][k] = self.tale["fx"].get(k, 0) + v

    def choice_time(self, e: Event, c: Choice) -> float:
        """Years of life this decision costs (never shown to the player)."""
        return parse_years(c.time or e.time or "2w")

    def spend(self, t: str | float, rng: random.Random | None = None) -> float:
        """Hidden life time for actions outside events (casino night, job interview, doctor). Returns years."""
        y = parse_years(t)
        self.years += y
        self.counters["dec_years"] = round(self.counters.get("dec_years", 0) + y, 3)
        if self.alive:
            self._age_checks(rng or random.Random())
        return y

    def button(self, e: Event, idx: int, other: "Pet | None" = None) -> str:
        """Choice label for a button (placeholders filled); 🎭 marks the choice in the pet's character."""
        c = e.choices[idx]
        return ("🎭 " if self.in_character(c) else "") + self.fmt(c.label, other)

    def goal_step(self) -> int:
        """How far the pet got toward its dream: 0..3 (3 = fulfilled or given up)."""
        return int(self.flags.get(f"dr_{self.persona.get('goal', '')}", 0))

    def lived(self, eid: str) -> None:
        self.recent = (self.recent + [eid])[-RECENT:]
        self.seen[eid] = self.seen.get(eid, 0) + 1

    # --- care --------------------------------------------------------------------------------
    def cooldown_left(self, actor: int, action: str, hours: float) -> float:
        last = self.cool.get(f"{actor}:{action}", 0)
        return max(0.0, last + hours * hour() - now())

    def mark_cool(self, actor: int, action: str) -> None:
        t = now()
        self.cool = {k: v for k, v in self.cool.items() if t - v < 2 * DAY / SPEED}
        self.cool[f"{actor}:{action}"] = t


FIELDS = tuple(Pet.__dataclass_fields__)
CAST_REQ = ("cast", "cast_state", "cast_for", "nocast")


# --- creation ----------------------------------------------------------------------------------

def time_label(y: float) -> str:
    """Short Ukrainian duration for buttons: 3 дн. / 2 тиж. / 6 міс. / 4 р."""
    d = y * 365
    if d < 6.5:
        return f"{max(1, round(d))} дн."
    if d < 28:
        return f"{round(d / 7)} тиж."
    if y < 0.96:
        return f"{max(1, round(y * 12))} міс."
    return f"{round(y)} р." if abs(y - round(y)) < 0.05 else f"{y:.1f} р."


_DAYS_YEARS = [(0, 0), (1.5, 12), (4, 18), (20, 60), (30, 82), (60, 120)]


def days_to_years(d: float) -> float:
    """≤ 0.2 pets aged in real days; map them onto the 0.3 year scale (teen 12, adult 18, elder 60)."""
    for (d0, y0), (d1, y1) in zip(_DAYS_YEARS, _DAYS_YEARS[1:]):
        if d <= d1:
            return y0 + (y1 - y0) * max(0.0, d - d0) / (d1 - d0)
    return 120.0


def seed_life(p: Pet) -> dict:
    """Life stats for a pet that lived before they existed, guessed from what it already is."""
    sk, tr, fl = p.skills, p.traits, p.flags
    c = lambda v: round(max(0.0, min(85.0, v)), 1)  # noqa: E731
    return dict(fame=c(sk.get("cha", 10) * 0.5 + tr.get("party", 0) * 0.3 + len(p.achievements) * 2
                       + (25 if p.job == "blogger" else 0)),
                auth=c(tr.get("toxic", 0) * 0.4 + fl.get("jailed_times", 0) * 12 + (20 if fl.get("crime") else 0)),
                blat=c(sk.get("cha", 10) * 0.3 + (30 if p.job == "deputy" else 10 if p.job else 0)),
                fin=c(sk.get("int", 10) * 0.4 + 8 * len(p.edu)),
                attr=c(15 + sk.get("cha", 10) * 0.3 + tr.get("love", 0) * 0.2 + len(p.equipped) * 2))


TAIL_CHANCE = 0.3   # share of pets born with a tail («Великий», «з Троєщини»): a nickname, not a surname for everyone


def make_name(species: str, taken: set[str], rng: random.Random, gender: str = "m") -> str:
    """A name of the pet's gender from the species pool; some pets also get a tail («Велика», «з Троєщини»).
    A name whose short form is not taken yet comes first: the text calls pets by the short form."""
    pool = (NAMES.get(species) or {}).get(gender) or FALLBACK_NAMES[gender]
    col = 1 if gender == "f" else 0
    tails = [t for t in NAME_SUFFIX if t[0]]
    shorts = {short_name(t).casefold() for t in taken}
    first_choice = None
    for _ in range(50):
        n = rng.choice(pool) + (rng.choice(tails)[col] if rng.random() < TAIL_CHANCE else "")
        if n in taken:
            continue
        if short_name(n).casefold() not in shorts:
            return n
        first_choice = first_choice or n
    return first_choice or rng.choice(pool) + f" №{rng.randint(2, 999)}"


def new_pet(chat_id: int, owner_id: int, owner_name: str, species: str, others: list[Pet],
            rng: random.Random, predecessor: Pet | None = None, partner_genes: dict | None = None,
            gender: str | None = None) -> Pet:
    """Fresh egg. With a predecessor: heir genes (hybrid if there was a partner), inheritance, dynasty.
    `gender` is "m" or "f"; left out, it is a coin flip (an heir does not inherit its predecessor's gender)."""
    others_g = [x.genome for x in others if x.genes and x.state != "dead"]
    g = None
    if predecessor:
        a = sprites.Genome.from_dict(predecessor.heir) if predecessor.heir else predecessor.genome
        b = sprites.Genome.from_dict(partner_genes) if partner_genes else a
        try:
            g = sprites.unique_genome(a.species, others_g, rng, min_dist=3.0, parents=(a, b))
        except TypeError:
            g = sprites.breed(a, b, rng, 0.15)
    if g is None:
        if species not in sprites.SPECIES:
            species = rng.choice(sprites.SPECIES)
        g = sprites.unique_genome(species, others_g, rng)
    if gender not in GENDERS:
        gender = rng.choice(GENDERS)
    temper, lean = rng.choice(TEMPERAMENTS)
    p = Pet(chat_id=chat_id, owner_id=owner_id, owner_name=owner_name, genes=g.to_dict(), gender=gender,
            name=make_name(g.species, {x.name for x in others}, rng, gender),
            skills={s: rng.randint(5, 16) for s in SKILLS},
            lifespan=rng.uniform(*LIFESPAN_YEARS),
            life=dict(fame=rng.randint(0, 5), auth=0, blat=rng.randint(0, 5), fin=rng.randint(3, 15),
                      attr=rng.randint(8, 22)),
            persona=dict(temper=temper, lean=lean, goal=(goal := rng.choice(sorted(GOALS))), dream=GOALS[goal],
                         fear=rng.choice(FEARS),
                         quirk=rng.choice(QUIRKS), food=rng.choice(FOODS)))
    p.traits = {lean: 3} if lean else {}
    p.born = p.last_tick = now()
    if predecessor:
        p.gen = predecessor.gen + 1
        p.dynasty = predecessor.dynasty or f"Рід {predecessor.name_in('gen')}"
        p.flags.update({f"seen_{i}": 1 for i, e in EVENTS.items() if e.once == "dynasty" and predecessor.flags.get(f"seen_{i}")})
        p.ancestors = (predecessor.ancestors + [f"{predecessor.name} ({predecessor.cause or 'зник'})"])[-12:]
        p.money = 100 + max(0, predecessor.money) * 0.3
        relic = [i for i in predecessor.items if i != "cane"]
        if relic:
            p.items.append(rng.choice(relic))
        for t, v in predecessor.traits.items():
            p.traits[t] = p.traits.get(t, 0) + v * 0.15
        p.homes = list(dict.fromkeys(predecessor.homes + p.homes))
        p.home = predecessor.home
        if p.gen >= 3:
            p.achievements.append("Династія")
    for k in ("money", *LIFE):
        p.counters[f"tier_{k}"] = p.tier(k)
    p.note("born", f"🥚 Знесено яйце: {p.name}" + (f", покоління {p.gen} ({p.dynasty})" if p.gen > 1 else ""))
    life_hook("heir" if predecessor else "born", p)
    return p


def fix_partners(pets: list[Pet]) -> None:
    """Partnership must be mutual. If X still thinks it's with Y but Y moved on, X learns the truth (💔 + drama)."""
    by_pid = {p.pid: p for p in pets}
    for p in pets:
        if not p.alive or not p.partner:
            continue
        q = by_pid.get(p.partner)
        if q is None:  # partner's owner left / used /forget / the pet was replaced by an heir
            p.status[p.partner] = "ex"
            p.partner = ""
            p.note("love", f"💔 {p.called()} {p.g('лишився', 'лишилася')} без пари: друга половинка зникла без сліду.")
            continue
        if q.state == "dead" or q.partner == p.pid:
            continue  # dead partners are handled by mourn()
        p.partner = ""
        p.status[q.pid] = "ex"
        p.rel[q.pid] = min(p.rel.get(q.pid, 0.0), -50.0)
        p.mood = max(0.0, p.mood - 30)
        p.traits["dark"] = p.traits.get("dark", 0) + 2
        rival = by_pid.get(q.partner)
        p.note("love", f"💔 {p.called(q)} {p.g('дізнався', 'дізналася')}, що {q.called(p)} {q.g('пішов', 'пішла')} до {rival.called_in('gen', p) if rival else 'когось іншого'}. "
                       f"Б'є посуд і слухає Скрябіна.")
        if rival and rival.alive:
            p.rel[rival.pid] = min(p.rel.get(rival.pid, 0.0), -60.0)
            p.status[rival.pid] = "enemy"


def mourn(pets: list[Pet]) -> None:
    """Partners of freshly dead pets become widows; call once per scheduler pass with all chat pets."""
    fix_partners(pets)
    for d in pets:
        if d.state != "dead" or d.flags.get("_mourned"):
            continue
        d.flags["_mourned"] = 1
        for p in pets:
            if not p.alive or p is d:
                continue
            if p.partner == d.pid:
                p.partner = ""
                p.status[d.pid] = "ex"
                p.mood = max(0.0, p.mood - 35)
                p.note("love", f"🖤 {p.called(d)} {p.g('овдовів', 'овдовіла')}: {d.called(p)} {d.g('пішов', 'пішла')} на веселку")
            elif p.status.get(d.pid) in ("friend", "bestie"):
                p.mood = max(0.0, p.mood - 10)
                p.note("social", f"😢 {p.called(d)} сумує за другом {d.called_in('ins', p)}")
            elif p.status.get(d.pid) == "enemy":
                p.mood = min(100.0, p.mood + 10)
                p.note("social", f"😈 {p.called(d)} {p.g('станцював', 'станцювала')} на могилі {d.g('ворога', 'ворогині')} {d.called_in('gen', p)}")


def chat_daily(pets: list[Pet], rng: random.Random) -> list[str]:
    """Once per game day per chat: angels heal friends, vampires bite, zombies infect. Returns notable lines."""
    alive = [p for p in pets if p.alive and p.stage >= 1]
    by_pid = {p.pid: p for p in alive}
    out = []
    for p in alive:
        if p.role == "angel":
            healed = [by_pid[k] for k, s in p.status.items() if s in ("friend", "bestie", "partner") and k in by_pid]
            for f in healed[:5]:
                f._add("health", 15)
                f._add("mood", 5)
                f.note("social", f"😇 Ангел {p.called(f)} {p.g('підлікував', 'підлікувала')} {f.called_in('acc', p)}")
            if healed:
                p.counters["healed"] = p.counters.get("healed", 0) + len(healed)
                if p.counters["healed"] >= 5:
                    p.ach("Ангел-охоронець")
        elif p.role in ("vampire", "zombie") and len(alive) > 1 and rng.random() < 0.15:
            victims = [x for x in alive if x is not p and x.role not in UNDEAD and x.role != "angel"]
            if not victims:
                continue
            v = min(victims, key=lambda x: p.rel.get(x.pid, 0) + rng.random() * 40)
            v._add("health", -12)
            p.set_rel(v, -8)
            if p.role == "vampire":
                p._add("hunger", 40)
            what = p.g("вкусив", "вкусила") if p.role == "vampire" else p.g("погриз", "погризла")
            v.note("social", f"🩸 {p.called(v)} вночі {what} {v.called_in('acc', p)}")
            if rng.random() < 0.15:
                v.set_role(p.role)
                line = f"🌀 {p.called(v)} {what} {v.called_in('acc', p)}, і тепер {v.called(p)} теж {v.role_name()}!"
                v.note("twist", line)
                out.append(line)
    return out


# --- care actions ------------------------------------------------------------------------------

CARE = {
    "play": ("🎾 Пограти", dict(mood=20, hunger=-5, clean=-8, energy=-10, love=0.5), 1.0),
    "wash": ("🧼 Помити", dict(clean=100, mood=-5), 2.0),
    "pat": ("🤗 Погладити", dict(mood=12, love=1), 0.5),
    "heal": ("💊 Лікувати", dict(health=25, mood=-8), 3.0),
    "kick": ("🦶 Копнути", dict(mood=-20, health=-5, toxic=1, dark=0.5), 1.0),
}
CARE_TEXT = {
    "play": ["{name} {ганяв|ганяла} м'ячик і {розбив|розбила} вазу. "
             "{Щасливий|Щаслива}.", "{name} {грав|грала} у хованки й {заснув|заснула} у шафі.",
             "{name} {вивчив|вивчила} новий трюк: вдавати {мертвого|мертву} на команду «податкова».",
             "{name} {носився|носилася} по хаті, як після трьох енергетиків."],
    "wash": ["{name} {пережив|пережила} купання і тепер {ображений|ображена} на весь "
             "світ.", "{Блискучий|Блискуча} {name}! Пахне шампунем «Ромашка».",
             "{name} {вилив|вилила} половину ванни на підлогу. Сусіди знизу вже йдуть."],
    "pat": ["{name} {розтанув|розтанула} від щастя.", "{name} {підставив|підставила} пузо. Довіра 100%.", "{name} {заплющив|заплющила} очі й {муркотів|муркотіла} (як {умів|уміла})."],
    "heal": ["{name} {отримав|отримала} укол і {подивився|подивилася} з "
             "ненавистю.", "Вітамінки з'їдено. {name} відчуває себе {безсмертним|безсмертною}.",
             "{name} {випив|випила} сироп від кашлю і {повеселішав|повеселішала} підозріло сильно."],
    "kick": ["{name} {полетів|полетіла} у кут. {Запам'ятав|Запам'ятала}. "
             "Назавжди.", "{name} тепер боїться ще й тебе, а не лише {fear}.",
             "{name} мовчки дивиться. {Він|Вона} усе запише в щоденник ненависті."],
}


def care(p: Pet, action: str, rng: random.Random, actor: Pet | None = None, by_owner: bool = True,
         actor_name: str = "") -> tuple[str, list[str]]:
    """Owner or anyone else interacts with the pet. Non-owners change the relationship between the two pets."""
    _, fx, _ = CARE[action]
    fx = dict(fx)
    if action == "heal" and by_owner:
        if p.stage >= 3 and p.money < HEAL_PRICE:
            if p.health >= 25 or p.money < DEBT_FLOOR - 1000:
                return f"На лікаря треба {HEAL_PRICE} ₴. Спершу заробити.", []
            fx["credit"] = -HEAL_PRICE  # a dying pet is treated on credit: the doctor does not turn it away
        elif p.stage >= 3:
            fx["money"] = -HEAL_PRICE
        p.spend("1w", rng)
    if action == "wash" and p.species == "cat":
        fx["mood"] = -15
    if action == "wash" and p.species in ("axolotl", "frog"):
        fx["mood"] = 10
    text = p.fmt(rng.choice(CARE_TEXT[action]))
    extra: list[str] = []
    if action == "kick" and p.role == "werewolf" and is_night() and actor:
        actor._add("health", -20)
        text += f" …і {p.g('перевертень', 'перевертниця')} {p.g('вкусив', 'вкусила')} {actor.called_in('acc', p)} у відповідь! 🐺"
    if action == "kick" and p.role == "angel" and actor:
        actor._add("luck", -2)
        text += " Небеса це бачили. 🍀−2 кривдникові."
    if action == "heal" and p.role == "zombie":
        fx["health"] = 35
    notes = p.apply(fx, None, rng)
    p.xp += 1
    if not by_owner:
        who = actor_name or "хтось"
        if actor:
            p.set_rel(actor, -10 if action == "kick" else 3)
            if action == "kick":
                actor._add("toxic", 1)
            extra.append(f"{'💢' if action == 'kick' else '💞'} {p.called(actor)} ↔ {actor.called(p)}")
        p.note("care", f"{CARE[action][0]} від {who}: {text}")
        if action == "kick":
            p.counters["kicked"] = p.counters.get("kicked", 0) + 1
            if p.counters["kicked"] >= 10:
                p.ach("Груша для биття")
    return text, notes + extra


def feed(p: Pet, food: str, rng: random.Random, payer: Pet | None = None) -> tuple[str, list[str]] | str:
    """payer pays (owner's own pet by default). Returns (text, notes) or an error string."""
    name, price, fx = FOOD[food]
    payer = payer or p
    if price and payer.money < price:
        return f"Не вистачає грошей: {name} коштує {price} ₴, а є {int(payer.money)} ₴."
    payer.money -= price
    fx = dict(fx)
    need = ROLE_FOOD.get(food)
    ate = p.g("з'їв", "з'їла")
    text = f"{p.called()} {ate}: {name}."
    if need and p.role != need:
        fx = dict(mood=-15, health=-5, hunger=5)
        text = (f"{p.called()} {p.g('понюхав', 'понюхала')} {name} і {p.g('знепритомнів', 'знепритомніла')} від огиди. "
                f"Це не для {p.g('нього', 'неї')}.")
    elif not need and p.role in ("vampire", "zombie"):
        fx["hunger"] = fx.get("hunger", 0) * 0.5
        text += " Без особливого апетиту — йому б чогось… іншого."
    overeat = p.hunger > 90
    notes = p.apply(fx, None, rng)
    if overeat:
        notes += p.apply(dict(health=-5, glutton=1), None, rng)
        text += f" {p.g('Переїв', 'Переїла')} і лежить як тюлень."
    fav = p.persona.get("food", "")
    if fav and fav.split()[0][:4].lower() in name.lower():
        notes += p.apply(dict(mood=10), None, rng)
        text += " Улюблена їжа! 😍"
    if payer is not p:
        p.set_rel(payer, 4)
        notes.append(f"💞 {p.called(payer)} ↔ {payer.called(p)}")
        p.note("care", f"🍖 {payer.called(p)} {payer.g('пригостив', 'пригостила')} {p.called_in('acc', payer)}: {name}")
    p.xp += 1
    return text, notes


# --- job centre --------------------------------------------------------------------------------

def job_offers(p: Pet) -> list[str]:
    if p.stage < 2 or p.jailed:
        return []
    out = []
    for jid, j in JOBS.items():
        if not j.get("open") or jid == p.job:
            continue
        if p.stage == 2 and j["pay"] > 160:
            continue
        if p.meets(j["req"]):
            out.append(jid)
    return out


def apply_job(p: Pet, jid: str, rng: random.Random) -> tuple[bool, str, list[str]]:
    j = JOBS[jid]
    p.spend("2w", rng)  # CV, interviews, test task
    diff = 15 + max(j["pay"], sum(j.get("pay_range", (0, 0))) // 2) / 20
    c = max(0.1, min(0.95, 0.5 + (p.skill("cha") * 0.6 + p.skill("int") * 0.4 + p.skill("luck") * 0.2 - diff) / 40))
    roll = rng.random()
    if roll < c:
        notes = p.apply({"job": jid}, None, rng)
        return True, rng.choice([f"Співбесіду пройдено! {p.called()} тепер {job_name(jid, p.gender)}.",
                                 f"HR сказала «ви нам підходите». {p.called()} — {job_name(jid, p.gender)}!"]), notes
    p.mood = max(0.0, p.mood - 8)
    return False, rng.choice([f"«Ми вам передзвонимо». Не передзвонять. (шанс був {c:.0%})",
                              f"Відмовили: «у вас замало досвіду в 3 роки». (шанс був {c:.0%})",
                              f"{p.called()} {p.g('запізнився', 'запізнилася')} на співбесіду на годину. (шанс був {c:.0%})"]), ["😊−8"]


# --- shop --------------------------------------------------------------------------------------

def shop_stock(chat_id: int, day: str) -> list[dict]:
    """Daily «Базар»: same stock for the whole chat all day."""
    rng = random.Random(f"bazar:{chat_id}:{day}")
    out = []
    pool = sorted(i for i in PRICES if i in sprites.ITEMS)
    for it in rng.sample(pool, min(8, len(pool))):
        v = rng.randrange(len(sprites.TINTS)) if rng.random() < 0.5 else 0
        mult = 3 if sprites.TINTS[v][1] == "gold" else 1.2 if v else 1
        iid = f"{it}@{v}" if v else it
        out.append(dict(kind="item", id=iid, price=int(PRICES[it] * mult), name=item_name(iid)))
    gen = getattr(sprites, "random_item", None)
    if gen:
        try:
            iid = gen(rng.choice(["head", "face", "neck", "outfit", "held", "aura", "back"]), rng)
            out.append(dict(kind="item", id=iid, price=rng.randint(400, 3000), name="✨ " + item_name(iid)))
        except Exception:
            pass
    homes = sorted(b for b in BACKGROUND_PRICES if BACKGROUND_PRICES[b] > 0 and b in sprites.BACKGROUNDS)
    for bg in rng.sample(homes, min(2, len(homes))):
        out.append(dict(kind="home", id=bg, price=BACKGROUND_PRICES[bg], name=bg_name(bg)))
    out.append(dict(kind="box", id="box", price=MYSTERY_BOX, name="🎁 Кіт у мішку"))
    if rng.random() < 0.35:
        out.append(dict(kind="potion", id="potion", price=POTION, name="🧪 Підозріле зілля"))
    return out


def buy(p: Pet, entry: dict, rng: random.Random) -> tuple[bool, str]:
    price = entry["price"]
    kind = entry["kind"]
    if kind == "home" and entry["id"] in p.homes:
        p.home = entry["id"]
        return True, f"🏠 {p.called()} вже має цей дім — переїхали назад."
    if kind == "item" and entry["id"] in p.items:
        return False, "Це вже є в гардеробі."
    if p.money < price:
        return False, f"Не вистачає {int(price - p.money)} ₴. Йди працюй."
    p.money -= price
    if kind == "item":
        n = p.give(entry["id"])
        p.note("life", f"🛒 {p.called()} {p.g('купив', 'купила')} {n}")
        return True, f"🛍 Куплено й одягнено: {n}"
    if kind == "home":
        p.apply({"home": entry["id"]}, None, rng)
        p.note("life", f"🏠 {p.called()} {p.g('переїхав', 'переїхала')}: {bg_name(entry['id'])}")
        if entry["id"] == "palace":
            p.ach("Межигір'я — моє")
        return True, f"🔑 Новосілля! {p.called()} тепер живе тут: {bg_name(entry['id'])}"
    if kind == "box":
        r = rng.random()
        if r < 0.15:
            p.apply({"mood": -10, "clean": -30}, None, rng)
            return True, "🐈 У мішку був справжній кіт. Він подряпав усіх і втік."
        if r < 0.25:
            p.money += 900
            return True, "💰 У мішку — 900 ₴ і записка «вибач». Хто це був?"
        it = p.random_item(rng.choice(["head", "face", "neck", "outfit", "held", "back", "aura"]), rng)
        return True, f"🎁 У мішку: {p.give(it)}!"
    if kind == "potion":
        r = rng.random()
        if r < 0.55:
            role = rng.choice(sorted(ROLES))
            n = p.set_role(role) or ""
            return True, f"🧪 Буль-буль… {p.called()} {p.g('випив', 'випила')} зілля. {n or 'Нічого не змінилось'}!"
        if r < 0.85:
            got = p.mutate(2, rng)
            return True, "🧪 Зілля подіяло дивно. Мутація: " + ", ".join(got)
        p.apply({"health": -40, "mood": -20}, None, rng)
        return True, "🧪 Це був просто денатурат. 🏥"
    return False, "?"


# --- world events ------------------------------------------------------------------------------
# global: effects on every alive pet the moment it happens (role-specific extras), claim: first N clickers.
# 🎰 one venue per wealth tier: (name, money tier, min stake, max stake, background, jackpot ×)
WITCH = {  # the fortune-teller's services: id -> (name, price); prices are «сума» on the money ladder (docs/ECONOMY.md)
    "role": ("🕯 Зняти роль", 1500),
    "body": ("🪞 Повернути власне тіло", 1200),
}
WITCH_TIME = "1w"


def unkind(p: "Pet") -> bool:
    """A pet the witch will not serve until it has done PENANCE good deeds: more spite than kindness."""
    t = p.traits
    return t.get("toxic", 0) + t.get("dark", 0) - t.get("love", 0) - t.get("patriot", 0) > UNKIND


def witch_services(p: "Pet") -> list[dict]:
    """What the witch can do for this pet right now: [{id, name, price, ok, why}] (`why` says what stops it)."""
    out = []
    if p.stage < 2 or not p.alive:
        return out
    has = {"role": bool(p.role), "body": bool(p.flags.get("_own_body")) and p.flags["_own_body"] != p.genes}
    for sid, (name, price) in WITCH.items():
        if not has[sid]:
            continue
        why = ""
        if p.flags.get("penance", 0) > 0:
            why = f"спершу добрі справи: ще {p.flags['penance']}"
        elif p.money < price:
            why = "бракує грошей"
        out.append(dict(id=sid, name=name, price=price, ok=not why, why=why))
    return out


def witch(p: "Pet", service: str, rng: random.Random) -> tuple[str, list[str]] | str:
    """Visit the witch. Returns (text, notes), or a plain string when she does nothing (and why)."""
    offer = {s["id"]: s for s in witch_services(p)}.get(service)
    if not offer:
        return "Ворожка знизує плечима: «Тут мені нема чого робити»."
    if p.flags.get("penance", 0) > 0:
        return f"Ворожка дивиться крізь {p.called_in('acc')}: «Я ж казала: спершу добрі справи. Ще {p.flags['penance']}»."
    if unkind(p) and not p.flags.get("absolved"):
        p.flags["penance"] = PENANCE
        p.note("life", f"🔮 Ворожка відмовила {p.called_in('dat')}: «Забагато злості. Зроби три добрі справи — тоді приходь».")
        return (f"Ворожка навіть не розкладає карти: «Від тебе тхне злістю, {p.called_in('voc')}. Допоможи трьом — "
                "тоді поговоримо». Нагоди допомогти тепер траплятимуться частіше.")
    if p.money < offer["price"]:
        return f"Ворожка називає ціну: {offer['price']} ₴. У гаманці стільки нема."
    p.spend(WITCH_TIME, rng)
    p.flags.pop("absolved", None)
    notes = p.apply(dict(money=-offer["price"], mystic=1), None, rng)
    if service == "role":
        was = p.role_name()
        notes += p.apply(dict(role=""), None, rng)
        text = f"Свічка, сіль і три слова пошепки. {was} лишається в минулому: {p.called()} знову просто {species_name(p.species, p.gender).lower()}."
    else:
        p.genes = dict(p.flags.pop("_own_body"))
        p.flags.pop("_swap", None)
        notes.append("🪞 власне тіло")
        text = f"Дзеркало тричі обертається проти сонця. У ньому знову знайоме обличчя: {p.called()} у власному тілі."
    p.note("life", f"🔮 Ворожка: {text}")
    return text, notes


CASINO = {
    "underpass": ("🎰 Автомати в переході", 1, 20, 300, "metro", 10),
    "bukovel": ("🎲 Казино в Буковелі", 2, 300, 5000, "bukovel", 20),
    "private": ("🃏 Закритий покер олігархів", 4, 5000, 50000, "casino", 8),
}
CASINO_TIME = {"underpass": "1d", "bukovel": "3d", "private": "1w"}   # hidden, like every action's time


def casino_venues(p: Pet) -> list[str]:
    """Venues open to this pet: adults with money of the venue's tier (or the right «кум» for the private room)."""
    if not p.alive or p.stage < 3 or p.jailed or p.in_hospital:
        return []
    return [k for k, v in CASINO.items() if p.tier("money") >= v[1] or (k == "private" and p.tier("blat") >= 3
                                                                          and p.money >= v[2])]


def casino(p: Pet, venue: str, stake: int, rng: random.Random) -> tuple[str, list[str]] | str:
    """Bet `stake` ₴ at a venue. The house edge is real; luck and fin literacy soften it.
    Returns (text, notes) or an error string."""
    if venue not in casino_venues(p):
        return "Сюди тебе не пустять" if p.alive and p.stage >= 3 else "Казино — тільки для дорослих"
    name, _, lo, hi, _, jackpot = CASINO[venue]
    if not isinstance(stake, int) or isinstance(stake, bool) or not lo <= stake <= min(hi, int(p.money)):
        return f"Ставка від {lo} до {min(hi, max(lo, int(p.money)))} ₴"
    p.counters["casino"] = p.counters.get("casino", 0) + 1
    p.spend(CASINO_TIME[venue], rng)
    p._add("gambler", 1)
    fin = p.life.get("fin", 0)
    roll = rng.random()
    win = 0.40 + p.skill("luck") / 500 + (0.05 if p.role == "demon" else 0)
    fx: dict = {}
    if roll < 0.015:
        fx, text = dict(money=stake * jackpot, mood=30), f"ДЖЕКПОТ! Автомат заспівав, люди аплодують — ×{jackpot}!"
        p.ach("Зірвав джекпот")
    elif roll < 0.015 + win:
        fx, text = dict(money=stake, mood=10), rng.choice([
            "{name} {поставив|поставила} на червоне — і червоне не "
            "підвело.", "Карта прийшла як по замовленню. {Подвоїв|Подвоїла} ставку.",
            "{name} {вийшов|вийшла} у плюс і (неймовірно) вчасно {зупинився|зупинилася}."])
    else:
        lost = int(stake * (1 - fin / 250))  # financially literate pets stop in time
        fx, text = dict(money=-lost, mood=-10), rng.choice([
            "Казино завжди виграє. Сьогодні — теж.", "{name} «майже {відігрався|відігралася}». Тричі.",
            "Дилер співчутливо кивнув і забрав фішки."]) + (" Фінграмотність підказала вчасно встати з-за столу."
                                                          if lost < stake else "")
    special = rng.random()
    if venue == "underpass" and special < 0.06:
        fx.update(jail=12, auth=3)
        text += " А тоді приїхала поліція: автомати виявились нелегальними."
    elif venue == "bukovel" and special < 0.07:
        fx["fame"] = 8
        text += " Хтось зняв це на відео — тепер {name} у трендах."
    elif venue == "private" and special < 0.12:
        fx["blat"] = 10
        text += " За столом сидів заступник міністра. Тепер він «знайомий»."
    raw_money = fx.pop("money")
    p.money += raw_money  # stake rules above already include fin literacy
    notes = [f"{'+' if raw_money > 0 else ''}{raw_money} ₴"]
    notes += p.apply(fx, None, rng)
    p._tiers()
    text = p.fmt(text)
    p.note("casino", f"{name}: {text} ({raw_money:+d} ₴)")
    return text, notes


WORLD = {
    "meteor": dict(title="☄️ Метеорит над чатом!", text="Над районом пролетів метеорит і впав десь за гаражами.",
                   button="🏃 Бігти шукати уламок", n=4, global_fx={},
                   claim=[("{знайшов|знайшла} уламок і {продав|продала} на OLX", dict(money=600), 3),
                          ("{надихався|надихалася} космічного пилу", dict(mutate=1, health=-10), 2),
                          ("{отримав|отримала} уламком по голові", dict(health=-30, int=-2), 1),
                          ("{торкнувся|торкнулася} уламка і {почув|почула} голоси з "
                           "космосу", dict(role="alien", twist=True), 0.25)]),
    "blackout": dict(title="🔌 Відключення світла в усьому районі!", text="Укренерго каже: «ненадовго». Усі пети в темряві.",
                     button="🕯 Запалити свічку", n=5, global_fx=dict(mood=-10), role_fx={"cyborg": dict(health=-15)},
                     mod="blackout",
                     claim=[("{запалив|запалила} свічку і {розповідав|розповідала} "
                             "страшилки", dict(mood=15, mystic=2), 3),
                            ("{підпалив|підпалила} штори", dict(clean=-30, health=-10), 1),
                            ("{знайшов|знайшла} павербанк і {став|стала} {королем|королевою} "
                             "під'їзду", dict(cha=3, money=150), 2)]),
    "fair": dict(title="🎪 Ярмарок на площі!", text="Сорочинський ярмарок приїхав у наш чат: каруселі, мед і ворожка з картами.",
                 button="🎡 Бігти на ярмарок", n=6, global_fx={},
                 claim=[("{виграв|виграла} у тирі", dict(item_slot="held", mood=10), 3), ("{об'ївся|об'їлася} "
                                                                                          "медом", dict(hunger=50, glutton=2), 3),
                        ("ворожка обдурила на 200 ₴", dict(money=-200, mystic=1), 2),
                        ("{купив|купила} кота в мішку — а там гроші", dict(money=500), 1)]),
    "flood": dict(title="🌊 Сусіди зверху затопили весь під'їзд!", text="Вода тече зі стелі. Килим уже не врятувати.",
                  button="🪣 Рятувати майно", n=5, global_fx=dict(clean=-20), mod="rain",
                  claim=[("{врятував|врятувала} телевізор і гідність", dict(str=2, mood=10), 3),
                         ("{стрибнув|стрибнула} у воду і {застудився|застудилася}", dict(health=-15), 2),
                         ("{виставив|виставила} сусідам рахунок", dict(money=400, toxic=1), 2)]),
    "eclipse": dict(title="🌑 Сонячне затемнення!", text="Вдень стало темно. Вампіри вийшли на прогулянку.",
                    button="👀 Подивитися без окулярів", n=5, global_fx={}, role_fx={"vampire": dict(mood=30)}, mod="night",
                    claim=[("{побачив|побачила} щось у темряві", dict(mystic=3, luck=-2), 3),
                           ("тимчасово {осліп|осліпла}, але {подорослішав|подорослішала} "
                            "духовно", dict(int=2, health=-10), 2),
                           ("{зустрів|зустріла} у тіні дуже блідого "
                            "незнайомця…", dict(role="vampire", twist=True), 0.3)]),
    "tax": dict(title="🧾 Податкова перевірка всього району!", text="Кожен, хто має понад 2000 ₴, мусить пояснити звідки.",
                button="🙈 Сховати гроші під матрац", n=6, global_fx={}, rich_fx=dict(money_mult=0.9),
                claim=[("{сховав|сховала} так, що {сам|сама} не "
                        "{знайшов|знайшла}", dict(money=-200), 2), ("{сховав|сховала} ідеально", dict(gambler=1, money=150), 3),
                       ("{спалився|спалилася} і {заплатив|заплатила} штраф", dict(money=-500), 1)]),
    "vaccine": dict(title="🩺 Безкоштовна вакцинація у ветклініці!", text="Перші в черзі отримують щеплення і цукерку.",
                    button="💉 Стати в чергу", n=6, global_fx={},
                    claim=[("{щеплений|щеплена} і "
                            "{щасливий|щаслива}", dict(health=30), 4), ("{вкусив|вкусила} ветеринара", dict(toxic=2, mood=5), 1),
                           ("{отримав|отримала} побічку: третє око", dict(gene={"eyes": "three"}, mystic=2), 0.3)]),
    "drop": dict(title="🪂 Гуманітарка з неба!", text="Над районом розкрився парашут з ящиком. Хто перший — того й тапки.",
                 button="📦 Хапати ящик", n=4, global_fx={},
                 claim=[("{схопив|схопила} консерви", dict(hunger=60), 3), ("{схопив|схопила} щось "
                                                                            "корисне", dict(item_slot="neck"), 2),
                        ("{схопив|схопила} 300 ₴ у "
                         "конверті", dict(money=300), 2), ("{отримав|отримала} ящиком по лобі", dict(health=-20), 1)]),
    "moon": dict(title="🌕 Повня над чатом!", text="Собаки виють, перевертні нервують, а всі решта не можуть заснути.",
                 button="🐺 Вити на місяць", n=5, global_fx=dict(energy=-15), role_fx={"werewolf": dict(str=2, toxic=2)},
                 claim=[("{вив|вила} так гарно, що сусіди заплакали", dict(cha=2, dark=2), 3),
                        ("в кущах щось клацнуло зубами…", dict(role="werewolf", twist=True), 0.3),
                        ("{вив|вила} до хрипоти", dict(mood=-5, party=1), 2)]),
    "ufo": dict(title="🛸 НЛО зависло над районом!", text="Над хрущовками світиться тарілка. Поліція каже, що це дрон.",
                button="👋 Помахати прибульцям", n=4, global_fx={}, role_fx={"alien": dict(mood=40)},
                claim=[("прибульці помахали у відповідь", dict(mood=20, mystic=2), 3),
                       ("{викрадений|викрадена} на 6 годин", dict(hospital=6, int=3), 1),
                       ("{повернувся|повернулася} з тарілки зовсім іншим", dict(role="alien", twist=True), 0.35),
                       ("{отримав|отримала} в обмін на борщ технологію", dict(item="vr", int=2), 1)]),
    "atm": dict(title="💸 Банкомат на розі глючить і видає гроші!", text="Банк обіцяє все повернути «найближчим часом».",
                button="🏧 Бігом до банкомата", n=3, global_fx={},
                claim=[("{забрав|забрала} 500 ₴", dict(money=500, gambler=1), 4),
                       ("{потрапив|потрапила} на камеру, тепер у розшуку", dict(jail=6, money=300), 1)]),
    "concert": dict(title="🎤 Безкоштовний концерт на площі!", text="Грає гурт, назву якого ніхто не запам'ятав, але всі підспівують.",
                    button="🤘 Під сцену!", n=8, global_fx=dict(mood=5),
                    claim=[("{стрибав|стрибала} під сценою до ранку", dict(party=3, mood=20, energy=-20), 4),
                           ("{зловив|зловила} медіатор гітариста", dict(item="guitar", cha=1), 0.5),
                           ("{загубився|загубилася} в натовпі", dict(mood=-10), 1)]),
    "bees": dict(title="🐝 Рій бджіл атакує двір!", text="Пасічник з п'ятого поверху «трохи не встежив».",
                 button="🍯 Відібрати мед", n=4, global_fx=dict(mood=-5),
                 claim=[("{виніс|винесла} цілу банку меду", dict(hunger=40, mood=15, str=1), 2),
                        ("{покусаний|покусана}, але {гордий|горда}", dict(health=-20, str=2), 2),
                        ("{став|стала} {другом|подругою} бджіл", dict(love=2, mystic=1), 1)]),
}


def world_start(key: str, pets: list[Pet], rng: random.Random) -> list[str]:
    """Apply global effects of a world event to all pets. Returns short summary lines."""
    w = WORLD[key]
    lines = []
    for p in pets:
        if not p.alive or p.stage < 1:
            continue
        fx = dict(w.get("global_fx", {}))
        rfx = w.get("role_fx", {}).get(p.role)
        if rfx:
            fx.update(rfx)
            lines.append(f"{p.name} ({p.role_name()})")
        if w.get("rich_fx") and p.money > 2000:
            fx.update(w["rich_fx"])
        if fx:
            p.apply(fx, None, rng)
        if w.get("mod"):
            p.flags["_mod"] = [w["mod"], now() + 4 * hour()]
        p.note("world", f"{w['title']} {w['text']}")
    return lines


def world_claim(p: Pet, key: str, rng: random.Random) -> tuple[str, list[str], bool]:
    w = WORLD[key]
    text, fx, _ = rng.choices(w["claim"], [c[2] for c in w["claim"]])[0]
    text = pick(text, p.gender)
    notes = p.apply(fx, None, rng)
    p.note("twist" if fx.get("twist") else "world", f"{w['title']} {p.called()} {text}")
    return f"{p.called()} {text}", notes, bool(fx.get("twist"))


# --- auto-posting budget / planner -------------------------------------------------------------

@dataclass
class Budget:
    daily: int = 16              # auto posts per chat per day (events + notices + world events)
    gap_min: float = 20          # minutes between auto posts
    decide_hours: float = 3      # owner has this long to answer before the pet decides
    inactive_hours: float = 24   # owner silent this long → "silent life"
    world_per_day: float = 1.0   # expected world events per chat per day
    digest_hour: int = 21        # 📰 Пет-хроніка (Kyiv time)
    quiet: tuple = (0, 8)        # no auto posts during these Kyiv hours
    every: tuple = (5.0, 10.0)   # game hours between life events of one pet
    max_wait: float = 8          # real hours a due pet waits for a post slot before living it silently
    tick_seconds: int = 300


BUDGET = Budget()


def chat_state(d: dict | None) -> dict:
    s = dict(day="", posts=0, last_post=0.0, digest_day="", world=None, last_world=0.0, gday=0)
    s.update(d or {})
    return s


def plan(state: dict, pets: list[Pet], seen: dict[int, float], rng: random.Random, notice_weight: int = 0) -> dict:
    """Decide what this scheduler pass does for one chat. At most ONE auto post per pass.

    Returns dict(action=None|"event"|"notices"|"world", target=Pet|None, expired=[pets], silent=[pets], digest=bool,
    dm=[pets]). `dm` pets get their solo adventure in the owner's DM: outside the group budget and gap, but still
    paced by next_ev and quiet hours.
    """
    t = now()
    k = kyiv(t)
    day = k.strftime("%Y-%m-%d")
    if state["day"] != day:
        state["day"], state["posts"] = day, 0
    b = BUDGET
    quiet = b.quiet[0] <= k.hour < b.quiet[1]
    out = dict(action=None, target=None, expired=[], silent=[], digest=False, dm=[])
    cands = []
    for p in pets:
        if not p.alive or p.stage < 1:
            continue
        if p.pending:
            if t - p.pending.get("ts", t) > b.decide_hours * 3600:
                out["expired"].append(p)
            continue
        if not p.next_ev:
            p.next_ev = t + rng.uniform(*b.every) * hour()
        if p.next_ev > t:
            continue
        inactive = t - seen.get(p.owner_id, 0) > b.inactive_hours * 3600
        if not inactive and p.flags.get("dm") and p.chat_id != p.owner_id:
            if not quiet:
                out["dm"].append(p)  # delivered privately: doesn't use the group's posts/gap
            continue
        (out["silent"] if inactive else cands).append(p)
    can_post = not quiet and state["posts"] < b.daily and t - state["last_post"] >= b.gap_min * 60
    active_ticks = max(1.0, (24 - (b.quiet[1] - b.quiet[0])) * 3600 / b.tick_seconds)
    world = (can_post and not state.get("world") and sum(p.alive for p in pets) >= 3
             and t - state.get("last_world", 0) > 4 * 3600 and rng.random() < b.world_per_day / active_ticks * 3.5)
    if world:
        out["action"] = "world"
    elif can_post and notice_weight >= 3:
        out["action"] = "notices"
    elif can_post and cands:
        def score(p: Pet) -> float:
            waited = (t - p.next_ev) / 3600 + 1
            idle = t - seen.get(p.owner_id, 0)
            act = 2.0 if idle < 3600 else 1.5 if idle < 6 * 3600 else 1.0
            spread = 0.3 ** (p.posted[1] if p.posted[0] == day else 0)
            return waited * act * spread * rng.uniform(0.8, 1.2)
        out["action"], out["target"] = "event", max(cands, key=score)
    for p in cands:
        if p is not out["target"] and (t - p.next_ev) / 3600 > b.max_wait:
            out["silent"].append(p)
    if k.hour >= b.digest_hour and state["digest_day"] != day:
        out["digest"] = True
    if out["action"]:
        state["posts"] += 1
        state["last_post"] = t
        if out["action"] == "world":
            state["last_world"] = t
        if out["target"]:
            tp = out["target"]
            tp.posted = [day, (tp.posted[1] if tp.posted[0] == day else 0) + 1]
    return out


def live_silently(p: Pet, others: list[Pet], rng: random.Random) -> Result | None:
    """An event happens and the pet decides by itself (owner away / no post slot). Journal only."""
    e, other = p.pick_event(others, rng)
    if not e:
        p.next_ev = now() + rng.uniform(*BUDGET.every) * hour()
        return None
    idx, _ = p.auto_choice(e, other, rng)
    return p.resolve(e, idx, other, rng)


# --- presentation (HTML) -----------------------------------------------------------------------

def _esc(s) -> str:
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def bar(v: float) -> str:
    n = int(round(v / 20))
    return "▰" * n + "▱" * (5 - n)


# life summary titles: (test, title) — first match wins; trait titles are the fallback
LIFE_TITLES = [
    (lambda p, c: c.get("scars", 0) >= SCAR_TITLE, "Життя пішло шкереберть, але було {його|її} власним"),
    (lambda p, c: p.flags.get("dream_done"), "{Той, хто здійснив|Та, що здійснила} свою мрію"),
    (lambda p, c: p.role in ("vampire", "demon") and c.get("natural"), "Безсмертне зло, яке таки здолала старість"),
    (lambda p, c: c.get("dodged", 0) >= 2, "{Кіт|Кішка} Шредінгера: {помирав|помирала} частіше, ніж {обідав|обідала}"),
    (lambda p, c: p.flags.get("jailed_times", 0) >= 2, "{Кримінальний авторитет|Кримінальна лідерка} району"),
    (lambda p, c: c.get("money_max", 0) >= 10000, "{Місцевий олігарх|Місцева олігархиня}"),
    (lambda p, c: p.children >= 2, "{Засновник|Засновниця} династії"),
    (lambda p, c: len(p.achievements) >= 7, "Легенда чату"),
    (lambda p, c: sum(s == "ex" for s in p.status.values()) >= 2, "{Серцеїд|Серцеїдка} з розбитим серцем"),
    (lambda p, c: c.get("twists", 0) >= 3, "Магніт для сюжетних поворотів"),
    (lambda p, c: sum(k.startswith("role_") for k in c) >= 2, "{Перепробував|Перепробувала} усі надприродні професії"),
    (lambda p, c: c.get("tier_fame", 0) >= 4, "Зірка Євробачення — і назавжди в серцях фанатів"),
    (lambda p, c: c.get("tier_auth", 0) >= 4, "{Хрещений батько|Хрещена мати} району"),
    (lambda p, c: c.get("tier_blat", 0) >= 4, "Людина, якій усі були винні"),
    (lambda p, c: p.years < 30, "Яскраве, але дуже коротке життя"),
    (lambda p, c: c.get("fail", 0) > c.get("ok", 0) + 3, "Невдаха з великим серцем"),
    (lambda p, c: c.get("natural") and p.partner, "{Прожив|Прожила} довге життя поруч із коханими"),
]
TRAIT_TITLES = {
    "toxic": "{Токсик|Токсичка} із принципами", "gambler": "{Вічний гравець|Вічна гравчиня}: ще одна ставка — і точно "
                                                           "пощастить",
    "dark": "Темна конячка під'їзду", "party": "Душа кожної вечірки", "patriot": "{Патріот|Патріотка} свого району",
    "glutton": "{Гурман|Гурманка} від Бога", "love": "Добра душа, яку любили всі", "mystic": "{Містик, що бачив|Містикиня, що бачила} більше за нас",
}


def plural(n: int, one: str, few: str, many: str) -> str:
    """Ukrainian noun form for a count: 1 пригода, 3 пригоди, 5 пригод, 21 пригода, 12 пригод."""
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return one
    return few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many


def life_summary(p: Pet, names: dict[str, str] | None = None) -> dict:
    """What a life added up to, for the screen after death (also works for living pets).

    Plain text (hosts escape it): title, facts (short lines), story (highlights in order), family, epitaph.
    names: pid -> pet name for the partner.
    """
    names = names or {}
    c = p.counters
    title = next((t for test, t in LIFE_TITLES if test(p, c)), None)
    if not title:
        top = p.top_traits(1)
        title = TRAIT_TITLES[top[0]] if top else "Тихе звичайне життя — і це теж перемога"
    title = pick(title, p.gender)
    ok, fail = c.get("ok", 0), c.get("fail", 0)
    yrs = int(p.years)
    facts = [f"📅 {yrs} {plural(yrs, 'рік', 'роки', 'років')} · {stage_name(p.stage, p.gender)} · рівень {p.level}"
             + (f" · 👑 {p.dynasty}, покоління {p.gen}" if p.gen > 1 and p.dynasty else ""),
             f"🎲 {p.events_done} {plural(p.events_done, 'пригода', 'пригоди', 'пригод')}" + (f" · 🎯 кубик: {ok}✅ {fail}❌" if ok + fail else "")
             + (f" · 🌀 поворотів: {c['twists']}" if c.get("twists") else "")]
    career = [p.job_name() if p.job in JOBS else "", EDUCATION.get(p.edu[-1], "") if p.edu else ""]
    money = f"💰 найбільше {p.g('мав', 'мала')} {c.get('money_max', int(p.money)):,}\u00a0₴".replace(",", "\u00a0")
    facts.append(" · ".join(x for x in career + [money] if x))
    dream = p.dream_text()
    if dream:
        facts.append(f"🌟 {p.g('здійснив', 'здійснила')} мрію: {dream}" if p.flags.get("dream_done") else
                     f"🎯 {p.g('мріяв', 'мріяла')} {dream}" + (f" ({p.g('дійшов', 'дійшла')} до кроку {p.goal_step()} з 3)" if 0 < p.goal_step() < 3 else ""))
    roles = [p.role_name(k[5:]) for k in c if k.startswith("role_") and k[5:] in ROLES]
    if roles or p.flags.get("jailed_times"):
        facts.append(" · ".join(roles + ([f"⛓ відсидок: {p.flags['jailed_times']}"] if p.flags.get("jailed_times") else [])))
    if p.scars():
        facts.append("Рубці: " + " · ".join(SCARS[k]["name"] for k in p.scars()))
    peaks = [p.tier_name(k, c[f"tier_{k}"]) for k in LIFE if c.get(f"tier_{k}", 0) >= 2]
    if peaks:
        facts.append("Досяг: " + " · ".join(peaks))
    if p.achievements:
        facts.append(f"🏆 {len(p.achievements)}: " + ", ".join(p.ach_name(a) for a in p.achievements[-4:]))
    close = [r["name"] for r in p.cast_list() if r["bond"] >= 3]
    if close:
        facts.append("🫂 Рідні люди: " + ", ".join(close[:4]))
    st = list(p.status.values())
    family = [f"💍 {names[p.partner]}" if p.partner in names else "",
              f"🥚 дітей: {p.children}" if p.children else "",
              f"🤝 друзів: {sum(s in ('friend', 'bestie') for s in st)}" if any(s in ("friend", "bestie") for s in st) else "",
              f"⚔️ ворогів: {sum(s in ('rival', 'enemy') for s in st)}" if any(s in ("rival", "enemy") for s in st) else "",
              f"💔 колишніх: {st.count('ex')}" if "ex" in st else ""]
    story, seen = [], set()
    for _, _, x in p.story:  # a repeating line («мав загинути, але вижив» ×3) is told once
        if x[:24] not in seen:
            seen.add(x[:24])
            story.append(x)
    return dict(name=p.name, title=title, cause=p.cause, epitaph=p.epitaph, facts=facts,
                family=" · ".join(x for x in family if x), story=story)


def obituary(p: Pet, names: dict[str, str] | None = None, limit: int = 1000, footer: str = "") -> str:
    """life_summary as a Telegram-HTML caption of at most `limit` chars: highlights are dropped (oldest
    first, the very first kept) until it fits, then facts; nothing is cut through a tag."""
    s = life_summary(p, names)
    cause = s["cause"][:1].upper() + s["cause"][1:]
    head = [f"🪦 <b>{_esc(s['name'])}</b> — <i>{_esc(s['title'])}</i>", f"⚰️ {_esc(cause)}"]
    tail = ([_esc(s["family"])] if s["family"] else []) + ([f"<i>«{_esc(s['epitaph'])}»</i>"] if s["epitaph"] else [])
    facts, story = [_esc(x) for x in s["facts"]], [_esc(x) for x in s["story"]]

    def build() -> str:
        body = head + [""] + facts + ([""] + ["📖 Найяскравіше:"] + [f"• {x}" for x in story] if story else []) + tail
        return "\n".join(body + ([footer] if footer else []))

    while len(build()) > limit and len(story) > 1:
        del story[1]
    while len(build()) > limit and story:
        story.pop()
    while len(build()) > limit and len(facts) > 1:
        facts.pop()
    return build()[:limit]


def perk_text(p: Pet) -> str:
    """«🧠+10 💪−4 · 🔮 у своїй стихії»: what the temperament gives in every adventure."""
    mods = " ".join(f"{SKILLS[s]}{v:+d}".replace("-", "−") for s, v in p.perk().items())
    lean = p.persona.get("lean", "")
    return " · ".join(x for x in (mods, f"{TRAITS[lean].split()[0]} у своїй стихії" if lean else "") if x)


def goal_text(p: Pet) -> str:
    """«🎯 Мрія: побачити море в Одесі ▰▰▱»."""
    n = p.goal_step()
    dream = _esc(p.dream_text())
    if p.flags.get("dream_done"):
        return f"🌟 Мрія збулася: {dream}"
    if n >= 3:
        return f"🎯 Мрія лишилася мрією: {dream}"
    return f"🎯 Мрія: {dream} {'▰' * n}{'▱' * (3 - n)}"


def income_preview(p: Pet) -> dict:
    """What a game day brings the pet, without changing anything (`Pet._daily` uses the same pieces):
    {"job": (lo, hi) | None, "kind": "job" | "pocket" | "pension" | "welfare" | "", "why": str,
     "extra": [(label, n)], "upkeep": n, "tax": n, "net": (lo, hi)}.
    "job" is the base income range (a job's pay range, the allowance, the pension or the pocket money) with tenure,
    «блат», hospital and demon bonuses applied, None when there is none (jailed); "extra" is advertising, «дах» and
    interest; "net" is everything minus the cost of living and the wealth tax. Exact when the job pays a fixed amount
    (lo == hi), otherwise the two ends of the range; a job's own drift can move the extras by a little."""
    lo, why, kind = p._base_income(lambda a, b: a)
    hi = p._base_income(lambda a, b: b)[0]
    extra, (cost, tax) = p._extras(), p._upkeep()
    ex = sum(v for _, v in extra)
    return dict(job=(lo, hi) if kind else None, kind=kind, why=why, extra=extra, upkeep=cost, tax=tax,
                net=(lo + ex - cost - tax, hi + ex - cost - tax))


INCOME_KIND = {"pocket": "кишенькові", "pension": "пенсія", "welfare": "соцдопомога"}


def income_line(p: Pet) -> str:
    """«💼 Касир АТБ · ≈ +420 ₴/день, побут −60 ₴» (or «💶 соцдопомога +65 ₴/день, …») for the card and the UIs."""
    pv = income_preview(p)
    kind = pv["kind"]
    ex = sum(v for _, v in pv["extra"])
    if not kind and not ex:
        return "⛓ без доходу" if p.jailed else ""
    lo, hi = (pv["job"] or (0, 0))
    lo, hi = lo + ex, hi + ex
    amount = (f"{lo:+d}" if lo == hi else f"{lo:+d}…{hi:+d}").replace("-", "−")
    tail = f", побут −{pv['upkeep']} ₴" + (f", податок −{pv['tax']} ₴" if pv["tax"] else "")
    if kind == "job":
        head, _, rest = p.job_name().partition(" ")   # «💼 Касир АТБ», not «💼 🛒 Касир АТБ»
        return f"💼 {rest if rest and not any(x.isalpha() for x in head) else p.job_name()} · ≈ {amount} ₴/день{tail}"
    return f"💶 {INCOME_KIND.get(kind, 'доходи')} {amount} ₴/день{tail}"


def heir_label(p: Pet, adopted: str, pair: str) -> str:
    """The words for a waiting heir: an adopted egg or a couple's one; "" when there is no heir."""
    return "" if not p.heir else adopted if p.flags.get("heir_adopted") else pair


def card(p: Pet, names: dict[str, str]) -> str:
    """Status caption (<1024 chars). names: pid -> pet name for relations."""
    _, tier = p.rarity
    emoji = SPECIES_EMOJI.get(p.species, "🐾")
    if p.state == "egg":
        left = max(0, EGG_HOURS * hour() - (now() - p.born)) / 60
        return (f"🥚 <b>Яйце</b> · {_esc(p.owner_name)}\nЗсередини чути: «{_esc(p.temper_name())}»…\n"
                f"Вилупиться приблизно через {left:.0f} хв. Рідкість: {tier}"
                + (f"\n👑 {_esc(p.dynasty)}, покоління {p.gen}" if p.gen > 1 else ""))
    if p.state == "dead":
        return obituary(p, names, 1020, f"\n🥚 «Нове яйце» — покоління {p.gen + 1}" + (heir_label(p, " (є прийомний спадкоємець!)", " (є спадкоємець від пари!)")))
    lines = [
        f"{emoji} <b>{_esc(p.name)}</b> · {phase_name(p.phase(), p.gender)} · {int(p.years)} р. · рів. {p.level}",
        *([_esc(sw)] if (sw := p.swap_label(names)) else []),
        f"👤 {_esc(p.owner_name)} · {tier}" + (f" · 👑 {_esc(p.dynasty)} ({p.gen})" if p.gen > 1 else ""),
    ]
    if p.role:
        lines.append(f"{p.role_name()} — <i>{p.role_desc()}</i>")
    lines += [
        f"❤️ здоров'я {bar(p.health)} {int(p.health)} · 😊 настрій {bar(p.mood)} {int(p.mood)}",
        f"💰 {int(p.money)} ₴ · {p.tier_name('money')}",
        " ".join(f"{LIFE[k][0]}{LIFE_SHORT[k]} {int(p.life.get(k, 0))}" for k in LIFE)
        + "".join(f" · {p.tier_name(k)}" for k in sorted(LIFE, key=lambda k: -p.life.get(k, 0))[:2] if p.tier(k) >= 1),
        " ".join(f"{SKILLS[s]}{SKILL_NAMES[s]} {int(p.skill(s))}" for s in SKILLS)
        + (" · " + " ".join(f"{TRAITS[t]} {int(p.traits[t])}" for t in p.top_traits()) if p.top_traits() else ""),
    ]
    if income_line(p):
        lines.append(income_line(p))
    work = [EDUCATION.get(p.edu[-1], "") if p.edu else "", bg_name(p.home)]
    lines.append(" · ".join(x for x in work if x))
    pr = p.persona
    lines.append(f"🎭 {_esc(p.temper_name())} ({perk_text(p)}), боїться {_esc(pr.get('fear'))}")
    lines.append(goal_text(p))
    rels = []
    if p.partner:
        rels.append(f"💍 {_esc(names.get(p.partner, '?'))}")
    crush = [names[k] for k, s in p.status.items() if s == "crush" and k in names]
    if crush:
        rels.append(f"😳 {_esc(crush[0])}")
    fr = [names[k] for k, s in p.status.items() if s in ("friend", "bestie") and k in names]
    en = [names[k] for k, s in p.status.items() if s in ("rival", "enemy") and k in names]
    if fr:
        rels.append("🤝 " + ", ".join(_esc(x) for x in fr[:3]) + (f" +{len(fr) - 3}" if len(fr) > 3 else ""))
    if en:
        rels.append("⚔️ " + ", ".join(_esc(x) for x in en[:2]) + (f" +{len(en) - 2}" if len(en) > 2 else ""))
    if p.children or p.heir:
        rels.append(f"🥚 дітей: {p.children}")
    if rels:
        lines.append(" · ".join(rels))
    if p.achievements:
        lines.append(f"🏆 {len(p.achievements)}: " + ", ".join(_esc(p.ach_name(a)) for a in p.achievements[-3:]))
    if p.jailed:
        n = p.jail_left()
        lines.append(f"⛓ За ґратами ще ~{n} {plural(n, 'пригода', 'пригоди', 'пригод')} (≈ {(p.jail_until - now()) / hour():.0f} год.)")
    if p.in_hospital:
        lines.append(f"🏥 У лікарні ще {(p.hospital_until - now()) / hour():.0f} год.")
    if p.pending:
        lines.append("❗ Чекає твого рішення в пригоді!")
    return "\n".join(lines)[:1020]
