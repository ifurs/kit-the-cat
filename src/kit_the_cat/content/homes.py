"""Where the pet lives matters: a story about the stairwell, the lift or the ОСББ is for a pet in an apartment block.
`guard` adds `nohome=AWAY` to every root event whose text speaks of one (follow-ups and story steps stay free: they
continue what has begun), unless the event already says where it happens (`nohome` in its req).
"""
import re

AWAY = ["mountains", "farm", "sea", "village", "meadow", "space", "palace", "dacha"]   # no stairwell there
BLOCK = re.compile(r"під'їзд|ліфт|перфоратор|ОСББ|сусід(?:и|а|ка)? зверху|сходов|домофон|хрущовк", re.I)


def in_block(e) -> bool:
    return bool(BLOCK.search(e.text))


def guard(events) -> None:
    for e in events:
        if not e.followup and "nohome" not in e.req and in_block(e):
            e.req["nohome"] = AWAY
