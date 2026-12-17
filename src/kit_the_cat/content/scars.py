"""Scars: lasting marks a risky decision leaves on a life (contract: `scar="debt"` in content/dsl.py).

A scar is a flag (`flags["scar_<id>"]` = the age it was got at), so content reads it with `req=dict(flag="scar_debt")`
and heals it with `unflag="scar_debt"`. When a pet gets one, the engine applies its one-off `fx`, writes the line into
the life story and schedules the scar's own follow-up (`fu`, `after` years later): the old decision comes back
(«Пам'ятаєш, як…»). The engine caps them: at most one scar per life phase and `engine.SCAR_MAX` per life, so a bot pet
left alone is never buried under them, and `engine.Pet.auto_choice` never takes a choice that can leave one.
"""

# id: name (with its icon) for notes and the life card, the one-off effect, the follow-up that brings it back
SCARS = {
    "debt": dict(name="📉 Зіпсована кредитна історія", fx=dict(fin=-6, mood=-8), fu="fu_scar_debt", after="3y"),
    "trust": dict(name="💔 Підірвана довіра", fx=dict(mood=-10, love=-1), fu="fu_scar_trust", after="4y"),
    "scandal": dict(name="🗞 Скандальна слава", fx=dict(fame=4, auth=-6), fu="fu_scar_scandal", after="3y"),
    "back": dict(name="🩹 Травмована спина", fx=dict(health=-12, lifespan=-1), fu="fu_scar_back", after="5y"),
    "burnout": dict(name="🕯 Вигорання", fx=dict(mood=-15, energy=-20), fu="fu_scar_burnout", after="2y"),
    "bridges": dict(name="🔥 Спалені мости", fx=dict(blat=-8, mood=-4), fu="fu_scar_bridges", after="4y"),
}
