"""Jobs, education, shop prices, food and the daily cost of living. Owned by the engine side."""

# id: name, daily pay (₴), requirements (engine.meets), daily trait/skill drift, uniform items, workplace background.
# open=True → can be applied for at the 💼 job centre (others come only from storylines).
JOBS = {
    "atb": dict(name="🛒 Касир АТБ", name_f="🛒 Касирка "
                                           "АТБ", pay=120, req={}, drift={"fin": 0.1, "toxic": 0.5, "cha": 0.3}, items=["apron@1"], bg="kitchen",
                open=True),
    "courier": dict(name="🛵 Кур'єр на самокаті", name_f="🛵 Кур'єрка на "
                                                        "самокаті", pay=150, req={"skill": {"str": 15}}, drift={"attr": 0.1, "str": 0.6, "party": 0.2},
                    items=["backpack@3"], bg="kyiv", open=True),
    "taxi": dict(name="🚕 Таксист «Ялинка FM»", name_f="🚕 Таксистка «Ялинка FM»", pay=170, req={},
                 drift={"blat": 0.2, "toxic": 0.4, "cha": 0.4}, items=["cap"], bg="kyiv", open=True,
                 titles={"taxi_classic": ("🚕 Таксист «Класика FM»", "🚕 Таксистка «Класика FM»")}),
    "cook": dict(name="🌯 Кухар у шаурмичній", name_f="🌯 Кухарка у "
                                                     "шаурмичній", pay=150, req={}, drift={"glutton": 0.6, "str": 0.2}, items=["chef", "apron"],
                 bg="kitchen", open=True),
    "farmer": dict(name="🚜 Фермер", name_f="🚜 Фермерка", pay=170, req={"skill": {"str": 25}}, drift={"patriot": 0.4, "str": 0.5},
                   items=["cowboy@3"], bg="farm", open=True),
    "it": dict(name="💻 Айтішник", name_f="💻 Айтішниця", pay=380, req={"edu": ["kpi", "courses"], "skill": {"int": 30}}, drift={"fin": 0.4, "int": 0.6, "party": -0.2, "mood": -1},
               items=["hoodie", "laptop", "nerd"], bg="office", open=True),
    "blogger": dict(name="📸 Блогер", name_f="📸 Блогерка", pay=0, req={"skill": {"cha": 35}}, drift={"fame": 1.2, "attr": 0.3, "cha": 0.6, "toxic": 0.3},
                    items=["phone", "sunglasses@8"], bg="club", pay_range=(-50, 700), open=True),
    "dj": dict(name="🎧 Діджей", name_f="🎧 Діджейка", pay=240, req={"trait": {"party": 15}}, drift={"fame": 0.5, "party": 0.8, "health": -1},
               items=["headphones", "sunglasses"], bg="club", open=True),
    "witch": dict(name="🔮 Потомствена ворожка", pay=200, req={"trait": {"mystic": 15}}, drift={"fame": 0.3, "mystic": 0.8, "cha": 0.2},
                  items=["wizard@7", "cards"], bg="mystic", pay_range=(50, 450), open=True),
    "doctor": dict(name="🩺 Лікар", name_f="🩺 Лікарка", pay=340, req={"edu": "med"}, drift={"blat": 0.3, "int": 0.3, "love": 0.3, "mood": -1},
                   items=["coat", "mask"], bg="hospital", open=True),
    "volunteer": dict(name="🇺🇦 Волонтер", name_f="🇺🇦 Волонтерка", pay=60, req={"trait": {"patriot": 15}}, drift={"blat": 0.4, "fame": 0.2, "patriot": 1, "cha": 0.5, "love": 0.3},
                      items=["vyshyvanka", "scarf"], bg="field", open=True),
    "deputy": dict(name="🏛 Депутат", name_f="🏛 Депутатка", pay=350, req={"flag": "politics"}, drift={"blat": 1.2, "auth": 0.2, "toxic": 0.6, "gambler": 0.3},
                   items=["suit", "tie@6"], bg="palace", pay_range=(200, 1200)),
    "bandit": dict(name="🕶 Бандит", name_f="🕶 Бандитка", pay=400, req={"flag": "crime"}, drift={"auth": 1.2, "toxic": 0.6, "dark": 0.5, "str": 0.3},
                   items=["tracksuit", "chain"], bg="kyiv", risk=("jail", 0.08)),
    "poker": dict(name="🃏 Професійний покерист", name_f="🃏 Професійна "
                                                        "покеристка", pay=0, req={"skill": {"luck": 40}}, drift={"fin": 0.2, "gambler": 1},
                  items=["cards", "monocle"], bg="casino", pay_range=(-400, 900), open=True),
    "prophet": dict(name="🕯 Пророк секти", name_f="🕯 Пророчиця "
                                                  "секти", pay=450, req={"flag": "cult"}, drift={"fame": 0.6, "auth": 0.3, "mystic": 0.8, "dark": 0.4},
                    items=["robe", "wand"], bg="mystic"),
    "astronaut": dict(name="👨‍🚀 Космонавт", name_f="👨‍🚀 Космонавтка", pay=600, req={"flag": "space"}, drift={"fame": 1.0, "int": 0.4, "luck": 0.2},
                      items=["spacesuit", "jetpack"], bg="space"),
    "military": dict(name="🪖 Захисник", name_f="🪖 Захисниця", pay=300, req={"flag": "army"}, drift={"patriot": 1, "str": 0.6, "dark": 0.2},
                     items=["helmet", "bronik"], bg="bunker"),
    # skilled jobs: a diploma opens them (the university choice, ПТУ, courses)
    "welder": dict(name="🔧 Зварювальник", name_f="🔧 Зварювальниця", pay=230, req={"edu": "ptu"}, drift={"str": 0.5, "blat": 0.1},
                   items=["helmet"], bg="kyiv", open=True),
    "teacher": dict(name="📚 Учитель", name_f="📚 Учителька", pay=200, req={"edu": ["kpi", "mohyla"]}, drift={"love": 0.4, "int": 0.3, "auth": 0.1},
                    items=["book", "nerd"], bg="school", open=True),
    "engineer": dict(name="🏗 Інженер", name_f="🏗 Інженерка", pay=320, req={"edu": "kpi"}, drift={"int": 0.4, "fin": 0.2},
                     items=["helmet", "nerd"], bg="office", open=True),
    "lawyer": dict(name="⚖️ Юрист", name_f="⚖️ Юристка", pay=330, req={"edu": "mohyla"}, drift={"blat": 0.4, "cha": 0.4, "toxic": 0.2},
                   items=["suit", "tie"], bg="court", open=True),
    # the pet's own small business: opened by an event (content/school.py biz_idea), income as it comes
    "business": dict(name="🏪 Власна справа", pay=0, req={"flag": "biz"}, drift={"fin": 0.5, "cha": 0.3},
                     items=["apron"], bg="kitchen", pay_range=(-100, 700)),
    # role jobs
    "night_guard": dict(name="🌙 Нічний сторож на кладовищі", name_f="🌙 Нічна охоронниця на "
                                                                    "кладовищі", pay=260, req={"role": "any"}, drift={"dark": 0.8},
                        items=["cape@10"], bg="cemetery", open=True),
    "exorcist": dict(name="✝️ Екзорцист за викликом", name_f="✝️ Екзорцистка за "
                                                             "викликом", pay=320, req={"trait": {"mystic": 30}}, drift={"fame": 0.3, "mystic": 0.6, "str": 0.2},
                     items=["book", "robe@1"], bg="mystic", pay_range=(100, 600), open=True),
}

EDUCATION = {
    "school": "🏫 Атестат (з трійками)",
    "ptu": "🔧 Диплом ПТУ",
    "kpi": "🎓 Диплом КПІ",
    "mohyla": "📜 Диплом Могилянки",
    "med": "⚕️ Медичний",
    "courses": "💾 Курси «Айті за 2 тижні»",
    "hogwarts": "🧙 Заочна школа магії",
}

# shop prices; items not listed here can only be found in events
PRICES = {
    "cap": 150, "beanie": 120, "partyhat": 80, "flower": 60, "bow": 90, "cowboy": 300, "chef": 200, "headphones": 450,
    "helmet": 700, "foil": 40, "oseledets": 250, "vinok": 280, "wizard": 600,
    "sunglasses": 200, "nerd": 180, "monocle": 900, "mustache": 220, "clown": 100, "mask": 30, "vr": 1500,
    "chain": 1200, "bib": 50, "bowtie": 250, "tie": 300, "scarf": 220, "bell": 90, "korali": 500,
    "vyshyvanka": 800, "suit": 1500, "hoodie": 400, "tracksuit": 350, "apron": 120, "coat": 600,
    "cape": 700, "backpack": 300,
    "coffee": 60, "mic": 500, "phone": 900, "bottle": 80, "book": 120, "flowers": 150, "guitar": 1100, "balloon": 40,
    "cane": 150, "laptop": 2500, "sausage": 90, "cards": 70, "sabre": 1800,
    "notes": 300, "sparkles": 2000, "hearts": 600,
}
# a small skill bonus (+2…+5) of an item while it is worn; the engine caps the sum at +8 per skill (ITEM_SKILL_CAP).
# Generated (`gen:`) items give +1 to a skill picked from their seed (engine.item_skill).
ITEM_SKILL = {
    "sabre": {"str": 4}, "bronik": {"str": 3}, "helmet": {"str": 2}, "tracksuit": {"str": 2}, "horns": {"str": 3},
    "scar": {"str": 2}, "eyepatch": {"str": 2},
    "book": {"int": 3}, "nerd": {"int": 3}, "monocle": {"int": 4}, "laptop": {"int": 4}, "wizard": {"int": 3},
    "crown": {"cha": 5}, "sunglasses": {"cha": 3}, "guitar": {"cha": 3}, "mic": {"cha": 3}, "suit": {"cha": 4},
    "vyshyvanka": {"cha": 2}, "bowtie": {"cha": 2}, "flowers": {"cha": 2}, "hearts": {"cha": 3}, "medal": {"cha": 2},
    "cards": {"luck": 3}, "moneybag": {"luck": 3}, "wand": {"luck": 3}, "korali": {"luck": 2}, "bell": {"luck": 2},
    "flower": {"luck": 2}, "sparkles": {"luck": 3}, "halo": {"luck": 4},
}
ITEM_SKILL_CAP = 8

BACKGROUND_PRICES = {   # a home in the shop; a place to live costs at least a used car (THING_PRICES["house"]), dumps are cheap
    "khrushchovka": 0, "meadow": 0, "ruins": 100, "toxic": 300, "cemetery": 666, "field": 700,
    "kitchen": 3000, "love": 3000, "farm": 3000, "club": 3500, "bunker": 3500, "office": 4000, "mystic": 4000,
    "mountains": 5000, "kyiv": 6000, "sea": 7000, "casino": 10000, "space": 30000, "palace": 40000,
}
# daily upkeep of a home ("комуналка"), ₴; homes not listed cost 1% of the price
HOME_UPKEEP = {"khrushchovka": 15, "meadow": 0, "ruins": 0, "palace": 400, "space": 250}

FOOD = {
    # id: name, price, effects
    "crust": ("🍞 Хліб з водою", 0, dict(hunger=20, mood=-4)),
    "mivina": ("🍜 Мівіна", 10, dict(hunger=25, health=-3, mood=3)),
    "salo": ("🥓 Сало", 30, dict(hunger=35, mood=5, glutton=1, patriot=0.5)),
    "varenyky": ("🥟 Вареники", 35, dict(hunger=35, mood=10, love=0.5, glutton=0.5)),
    "borsch": ("🍲 Борщ", 40, dict(hunger=40, health=5, patriot=1)),
    "beer": ("🍺 Пиво", 45, dict(hunger=10, mood=20, health=-6, party=1.5)),
    "salad": ("🥗 Салатик", 50, dict(hunger=25, health=8, mood=-5)),
    "shrooms": ("🍄 Дивні гриби", 60, dict(hunger=5, mood=15, health=-8, mystic=2)),
    "shawarma": ("🌯 Шаурма", 70, dict(hunger=50, mood=8, health=-2, glutton=1)),
    "cake": ("🎂 Київський торт", 120, dict(hunger=45, mood=25, health=-4, glutton=2, love=0.5)),
    "blood": ("🩸 Донорська кров", 90, dict(hunger=60, mood=10, dark=1)),     # vampires only
    "brains": ("🧠 Мізки з ринку", 80, dict(hunger=60, int=1, dark=1)),       # zombies only
}
ROLE_FOOD = {"blood": "vampire", "brains": "zombie"}

POCKET = 60          # ₴/day for babies and teens ("бабуся передала")
PENSION = 90         # ₴/day for unemployed elders
WELFARE = 65         # ₴/day for unemployed adults: covers the cost of living (35) and slowly pays a small debt off
WEALTH_TAX = (3000, 0.02)   # above 3000 ₴ — 2%/day goes to «податкова»
MYSTERY_BOX = 300
POTION = 3500

# --- the money model (docs/ECONOMY.md; scripts/money_lint.py checks the content against it) -------------------------
DAY_WAGE = 150       # ₴: a day of ordinary work (cook, courier). Every sum in the game is read against it
# What a sum of money is, by size. An event text and its number must be on the same step.
MONEY_STEPS = [
    (100, "дрібниця"),       # a bus fare, a snack, a tip, a small fine: under a day of work
    (400, "витрата"),        # a broken vase, a present, a ticket, a doctor: 1–3 days of work
    (1500, "сума"),          # a month's rent, a phone, a bonus, a tournament prize: up to 10 days
    (5000, "велика сума"),   # a used car, a renovation, a year of study, a quest's reward: up to a month
    (20000, "статки"),       # a flat, a business, an inheritance: the end of a long story or a rare twist
    (50000, "джекпот"),      # once in a hundred lives: only as a rare outcome (w ≤ 0.1) or a chain's finale
]
MONEY_MAX = 50000            # no single effect is larger
KID_MONEY = 300              # the largest sum in a small kid's event (stage 1)
TEEN_MONEY = 1500            # …and in a teenager's
ROOT_GAIN = 5000             # an ordinary event (not a twist, not the end of a chain) never surely gives this much or more
ROOT_PRICE = 5000            # …and never asks a price above this
# What things cost when a text names them (₴, min–max): a house is never cheaper than a motorcycle.
THING_PRICES = {
    "vase": (100, 400), "fine": (100, 2000), "bribe": (300, 3000), "moto": (2000, 5000), "car": (3000, 8000),
    "house": (3000, 40000),
}
