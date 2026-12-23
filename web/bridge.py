"""Browser bridge: what the page's JavaScript calls inside Pyodide.

Same game as `kit-the-cat`: the sandbox API (kit_the_cat.sandbox.api) over an in-memory database that the page
saves to the viewer's browser. Images are returned as raw RGB frames; the page draws them on <canvas>.
"""
import json
from collections import OrderedDict

from kit_the_cat import card
from kit_the_cat import engine as E
from kit_the_cat import sprites
from kit_the_cat.sandbox import api
from kit_the_cat.sandbox.game import NPC_BASE, SANDBOX, Sandbox
from kit_the_cat.storage import MemoryStore

DB = MemoryStore()
DYN = Sandbox(DB, locks=True)   # the player's own game: kept for the whole visit (its paused duels, news, clock)
SB = DYN                        # the game being played now: DYN, or the life of the day while it is open
DAYS: dict[str, Sandbox] = {}   # the life of the day kept in memory, so a detour never loses it (even unsaved)
_cache: OrderedDict = OrderedDict()
DYNASTY, DAY = "dynasty", "day"  # the mode a save is tagged with (an older page's save has none)
MAX_SAVE = 5 * 1024 * 1024


def _is_day(store: MemoryStore) -> bool:
    """A store of the life of the day (its pet carries flags.daily), never a dynasty."""
    return any(isinstance(d, dict) and isinstance(d.get("flags"), dict) and d["flags"].get("daily")
               for d in store.pets.values())


def _parse(text) -> tuple[MemoryStore, str] | None:
    """A save checked on a scratch store (untrusted: a host snapshot, the browser's storage, a file; parsed as JSON,
    never run): the format, the shapes, that every pet loads. Returns the store and its mode tag ("" for an older
    page's save), or None when this game cannot load it."""
    if not isinstance(text, str) or not text:
        return None
    try:
        d = json.loads(text)
    except ValueError:
        return None
    probe = MemoryStore()
    if not isinstance(d, dict) or not probe.load(text):
        return None
    shapes = ((probe.pets, dict), (probe.logs, list), (probe.graves, list), (probe.chats, dict), (probe.next_id, int))
    if not all(isinstance(v, t) for v, t in shapes) or not all(isinstance(x, dict) for x in probe.pets.values()):
        return None
    try:
        for x in probe.pets.values():
            E.Pet.from_dict(x)
    except Exception:
        return None
    mode = d.get("mode")
    return probe, mode if mode in (DYNASTY, DAY) else ""


def _tag(store: MemoryStore, mode: str) -> str:
    """The store's save tagged with its mode, so a later boot never has to guess which game it holds."""
    return '{"mode":"%s",%s' % (mode, store.dump()[1:])


def _owner(owner: int) -> int:
    """The player who acts now. The life of the day has one: the owner of its pet (an older page let player 2 or 3
    take it), else player 1."""
    if SB.daily:
        return next((d["owner_id"] for d in SB.db.pets.values()
                     if isinstance(d.get("owner_id"), int) and d["owner_id"] < NPC_BASE), 1)
    return owner if owner in (1, 2, 3) else 1


async def boot(saved: str = "", fallback: str = "") -> bool:
    """Start the dynasty from `saved` (the host's snapshot), else from `fallback` (the browser's save). A broken
    save, or a save of the life of the day, is skipped. An older page's snapshot has no mode tag, and before the egg
    of the day its day has no pet to tell it by: such an empty untagged save gives way to a dynasty with pets."""
    global SB, DYN
    got = [g for g in map(_parse, (saved, fallback)) if g and g[1] != DAY and not _is_day(g[0])]
    pick = next((s for s, m in got if m == DYNASTY or s.pets), got[0][0] if got else None)
    if pick is not None:
        DB.pets, DB.logs, DB.graves, DB.chats, DB.next_id = pick.pets, pick.logs, pick.graves, pick.chats, pick.next_id
    DYN = SB = Sandbox(DB, locks=True)
    await SB.init()
    _cache.clear()
    return pick is not None


async def call(kind: str, owner: int, body: str = "{}") -> str:
    """kind: state | lists | tour | do. Returns JSON (same shapes as the HTTP sandbox). The life of the day has one
    player (`_owner`), whoever is picked in the switcher."""
    owner = _owner(owner)
    if kind == "state":
        out = await SB.view(owner)
    elif kind == "lists":
        out = await api.lists(SB, owner)
    elif kind == "tour":
        out = await SB.tour_view(owner)
    elif kind == "do":
        try:
            out = await api.dispatch(SB, owner, json.loads(body or "{}"))
        except api.UnknownAction as e:
            out = dict(message=f"Невідома дія: {e}")
    else:
        out = dict(error=kind)
    return json.dumps(out, ensure_ascii=False)


def dump() -> str:
    """The save of the game being played now (the dynasty, or the life of the day while it is open)."""
    return _tag(SB.db, DAY if SB.daily else DYNASTY)


def dump_dynasty() -> str:
    """The dynasty's save whatever is open (the host snapshot and the save file are always the dynasty)."""
    return _tag(DB, DYNASTY)


def day_date() -> str:
    """The date of the life of the day kept in memory (open or not), "" when there is none."""
    return next(iter(DAYS), "")


def dump_day() -> str:
    """The save of the life of the day kept in memory, open or not ("" when there is none): the host snapshot keeps
    it even after the player went back to the dynasty."""
    sb = next(iter(DAYS.values()), None)
    return _tag(sb.db, DAY) if sb else ""


async def daily(date: str, saved: str = "", enter: bool = True) -> bool:
    """Open the life of the day for `date` ("YYYY-MM-DD", the Kyiv date): its own store (the page keeps it under its
    own key), so the dynasty is not touched. The day stays in memory for the visit: coming back to it the same day
    continues it even when the browser could not keep the save. `enter=False` only puts it in memory (a reload after
    the player went back to the dynasty): the game being played stays. Returns True if a life of that day was
    restored."""
    global SB
    sb = DAYS.get(date)
    restored = sb is not None
    if sb is None:
        got = _parse(saved)
        restored = bool(got) and got[1] != DYNASTY and (not got[0].pets or _is_day(got[0]))
        DAYS.clear()            # one day at a time
        sb = DAYS[date] = Sandbox(got[0] if restored else MemoryStore(), daily=date)
        await sb.init()
    if enter:
        SB = sb
        _cache.clear()
    SB.use_clock()
    return restored


async def dynasty() -> None:
    """Back from the life of the day to the player's own game: the same sandbox, so a paused duel and the news wait
    there, and its clock comes back with it."""
    global SB
    DYN.use_clock()
    SB = DYN
    _cache.clear()


def mode() -> str:
    """"" for the dynasty, the date while the life of the day is open."""
    return SB.daily


async def restore(text: str) -> bool:
    """Replace the dynasty with a save file. The file is checked on a scratch store first (`_parse`; a life of the
    day is refused) and played once there. On any failure the current game is left as it is. On success the page is
    back in the dynasty (mode() is ""); a life of the day that was open stays as it was."""
    global SB, DYN
    got = _parse(text) if isinstance(text, str) and len(text) <= MAX_SAVE else None
    if not got or got[1] == DAY or _is_day(got[0]):
        return False
    try:
        sb = Sandbox(got[0])
        await sb.init()
        await sb.view(1)
    except Exception:
        return False
    finally:
        SB.use_clock()          # the probe set its own clock
    DB.load(text)
    DYN = SB = Sandbox(DB, locks=True)
    await SB.init()
    _cache.clear()
    return True


# --- pixels ------------------------------------------------------------------------------------

def _rgb(cv) -> bytes:
    w, h = cv.w, cv.h
    data = bytearray(w * h * 3)
    for (x, y), c in cv.px.items():
        if 0 <= x < w and 0 <= y < h:
            i = (y * w + x) * 3
            data[i], data[i + 1], data[i + 2] = c[0], c[1], c[2]
    return bytes(data)


def _pack(canvases, labels=None) -> dict:
    return dict(w=canvases[0].w, h=canvases[0].h, frames=[_rgb(cv) for cv in canvases], labels=labels or [])


def _cached(key: str, make):
    if key in _cache:
        _cache.move_to_end(key)
        return _cache[key]
    v = make()
    _cache[key] = v
    if len(_cache) > 48:
        _cache.popitem(last=False)
    return v


async def pet_frames(owner: int, n: int = 4):
    """`n=1`: a still portrait (the neighbours list), four times cheaper than the animation."""
    p = await SB.pet(owner, tick=False)
    if not p:
        return None
    look = p.look()
    return _cached(f"p{n}" + repr(look), lambda: _pack(sprites.frame_canvases(look, n)))


async def species_frames(species: str, locked: bool = False):
    """One still picture of a species for the start screen; a locked one is its shadow."""
    cv = SB.species_canvas(species, locked)
    return _cached(f"s{species}{locked}", lambda: _pack([cv])) if cv else None


async def card_png(owner: int):
    """The life card as PNG bytes (the page turns them into a picture to look at and save)."""
    pets = await SB.pets(tick=False)
    owner = _owner(owner)
    p = next((x for x in pets if x.owner_id == owner and x.state != "egg"), None)
    if not p:
        return None
    return card.render_life_card(p.look(), E.life_summary(p, {x.pid: x.name for x in pets}))


async def event_frames(owner: int, mood: str = ""):
    got = await SB.scene(owner, mood)
    if not got:
        return None
    looks, bg, between = got
    if between is None:
        return _cached("e" + repr(looks[0]), lambda: _pack(sprites.frame_canvases(looks[0], 4)))
    return _group(looks, bg, 2, between)


async def tryon_frames(owner: int, item: str = "", bg: str = ""):
    """One still picture: the pet in an item, or in a place (the wardrobe, the bazaar, homes)."""
    look = await SB.tryon(owner, item, bg)
    return _cached("t" + repr(look), lambda: _pack(sprites.frame_canvases(look, 1))) if look else None


async def fight_frames(a: int, b: int):
    pets = {p.owner_id: p for p in await SB.pets(tick=False)}
    if a not in pets or b not in pets:
        return None
    return _group([pets[a].look("club"), pets[b].look("club")], "club", 2, "fight")


async def zoo_frames():
    pets = [p for p in await SB.pets(tick=False) if p.state != "dead"][:12]
    if not pets:
        return None
    return _group([p.look() for p in pets], "meadow", 4, "", [p.name[:14] for p in pets])


def _group(looks, bg: str, per_row: int, between: str, names=None):
    def make():
        canvases, anchors = sprites._group_canvases(looks, bg, per_row, between, 4)
        labels = []
        if names:
            for (x, _top, _cy, r, _c), name in zip(anchors, names):
                labels.append([name, x, r * sprites.ROW_STEP + sprites.N - 2])
        return _pack(canvases, labels)
    return _cached("g" + repr((looks, bg, per_row, between, names)), make)


def sandbox_chat() -> int:
    return SANDBOX
