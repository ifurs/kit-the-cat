"""Money lint: every sum in the content follows the money model (docs/ECONOMY.md, content/economy.py).

    uv run python scripts/money_lint.py            # the list of sums that break the model
    uv run python scripts/money_lint.py --strict   # exit 1 if there are any (CI, content_gate)
    uv run python scripts/money_lint.py --table    # how the sums of the content are spread over the steps

Rules:
  kid      a small kid's event moves at most KID_MONEY, a teenager's at most TEEN_MONEY
  max      no effect is above MONEY_MAX
  gain     an ordinary event never surely gives ROOT_GAIN or more: such money is a rare outcome (w ≤ 0.1), a hard check,
           a plot twist, or the end of a chain (a follow-up, or an event that needs a flag / a series score / a tier)
  jackpot  above the «статки» step only as a rare outcome (w ≤ 0.1) or in a chain
  price    an ordinary event never asks more than ROOT_PRICE for a choice
  thing    a named thing costs what it costs everywhere (THING_PRICES): a vase, a fine, a car, a house
  home     an outcome that buys a home (home= with a price) costs at least half of its shop price
Exceptions live in ALLOW with the reason, after a look.
"""
import argparse
import re
from collections import Counter

from kit_the_cat import engine as E
from kit_the_cat.content import economy as M

ALLOW = {  # event id: why this sum is fine
    "pol_envelope": "the politics chain (needs the deputy's job, itself behind a flag): corruption money is the point",
    "job_deputy_tender": "the same: a deputy's kickback",
    "pol_president": "the top of the politics chain",
    "space_mars": "the end of the space chain (an astronaut's job is behind a flag)",
    "cult_prophet": "the end of the cult chain (a prophet's job is behind a flag)",
    "poker_final": "the final of the poker chain: all-in is a real gamble",
    "adult_apartment": "a realtor's offers are rent: the first payment, not a purchase",
    "adult_mortgage": "a mortgage deposit, not the whole price",
    "st_mortgage": "a mortgage deposit",
    "dr_flat_3": "«Скинутися з родиною»: the family pays the rest",
}
BUY = r"(?:куп|придб|заплат)\w*"
THINGS = [  # (thing, the label says it is bought/paid, the words)
    ("vase", r"ваз[уаи]\b"), ("fine", r"штраф"), ("bribe", r"хабар"), ("moto", r"мотоцикл"),
    ("car", r"авто\b|автівк|машин[уа]\b|тесл"), ("house", r"квартир|хат[уа]\b|будин"),
]
CHAIN_REQ = ("flag", "ss", "finale", "sv", "tier", "life", "cast_for")


def age_cap(e) -> int:
    """The largest sum an event of this age may move (0 = no cap)."""
    s, y, ph = e.req.get("stage"), e.req.get("years"), e.req.get("phase")
    hi = s[1] if isinstance(s, (tuple, list)) else None
    if e.followup:
        return 0        # a follow-up comes years later: the kid has grown up
    if hi == 1 or ph == "kid" or (y and y[1] <= 12):
        return M.KID_MONEY
    if hi == 2 or ph == "teen" or (y and y[1] <= 18.5):
        return M.TEEN_MONEY
    return 0


def in_chain(e) -> bool:
    return bool(e.followup or e.series or e.story or any(k in e.req for k in CHAIN_REQ))


def check() -> list[str]:
    out = []
    for e in E.EVENTS.values():
        if e.id in ALLOW:
            continue
        cap, chain, twist = age_cap(e), in_chain(e), E.is_twist_event(e)
        for c in e.choices:
            outs = c.outs + c.fail
            sums = [o.fx.get("money", 0) for o in c.outs]
            priced = all(isinstance(m, (int, float)) and m < 0 for m in sums)
            for o in outs:
                m = o.fx.get("money", 0)
                if not isinstance(m, (int, float)) or isinstance(m, bool) or not m:
                    continue
                where = f"{e.id} / «{c.label[:34]}» {m:+}"
                rare = o.w <= 0.1 or bool(c.check and c.check[1] >= 40 and o in c.outs)
                if abs(m) > M.MONEY_MAX:
                    out.append(f"max      {where}: above {M.MONEY_MAX}")
                if cap and abs(m) > cap:
                    out.append(f"kid      {where}: this age moves at most {cap}")
                if m >= M.ROOT_GAIN and not (chain or twist or rare):
                    out.append(f"gain     {where}: a sure {M.ROOT_GAIN}+ in an ordinary event")
                if m > M.MONEY_STEPS[-2][0] and not (chain or o.w <= 0.1):
                    out.append(f"jackpot  {where}: only as a rare outcome or in a chain")
                if priced and -m > M.ROOT_PRICE and not chain:
                    out.append(f"price    {where}: an ordinary event asks at most {M.ROOT_PRICE}")
                if m < 0 and priced:
                    for thing, words in THINGS:
                        bought = re.search(words, c.label, re.I) and (thing in ("fine", "bribe", "vase") or re.search(BUY, c.label, re.I))
                        lo, hi = M.THING_PRICES[thing]
                        if bought and not lo <= -m <= hi:
                            out.append(f"thing    {where}: a {thing} costs {lo}–{hi}")
                home = o.fx.get("home")
                if home and m < 0 and -m < M.BACKGROUND_PRICES.get(home, 0) / 2 and re.search(BUY + r"|назавжди", c.label, re.I):
                    out.append(f"home     {where}: «{home}» costs {M.BACKGROUND_PRICES[home]} in the shop")
    return sorted(out)


def table() -> str:
    gains, losses = Counter(), Counter()
    for e in E.EVENTS.values():
        for c in e.choices:
            for o in c.outs + c.fail:
                m = o.fx.get("money", 0)
                if isinstance(m, (int, float)) and m:
                    step = next((name for top, name in M.MONEY_STEPS if abs(m) <= top), "понад усе")
                    (gains if m > 0 else losses)[step] += 1
    rows = [f"{name:14} до {top:>6} ₴ ({top / M.DAY_WAGE:5.1f} дн.)   доходів {gains[name]:4}   витрат {losses[name]:4}"
            for top, name in M.MONEY_STEPS]
    return "\n".join(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--table", action="store_true")
    a = ap.parse_args()
    if a.table:
        print(table())
        return
    bad = check()
    print("\n".join(bad))
    print(f"# money lint: {len(bad)} problems")
    if a.strict and bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
