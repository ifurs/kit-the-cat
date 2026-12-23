"""The browser build as an installable, offline app (GitHub Pages only) and the save file backup (both hosts)."""
import asyncio
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "web")]
import build_web  # noqa: E402


def test_cache_name_follows_the_build():
    a, b = build_web.stamp_sw("<p>one</p>"), build_web.stamp_sw("<p>two</p>")
    name = lambda sw: re.search(r'const CACHE = "(kit-[0-9a-f]{12})"', sw).group(1)  # noqa: E731
    assert name(a) != name(b) and name(a) == name(build_web.stamp_sw("<p>one</p>"))
    pre = json.loads(re.search(r"const PRECACHE = (\[.*?\]);", a).group(1))
    assert pre == ["./", "index.html", *build_web.STATIC, *(f"pyodide/{f}" for f in build_web.RUNTIME)]
    assert "__CACHE__" not in a and "__PRECACHE__" not in a


def test_static_pwa_files_exist_and_match_the_manifest():
    for f in build_web.STATIC:
        assert (build_web.WEB / f).is_file(), f
    man = json.loads((build_web.WEB / "manifest.webmanifest").read_text())
    assert man["lang"] == "uk" and man["display"] == "standalone" and man["start_url"] == "./"
    icons = {i["src"] for i in man["icons"]}
    assert icons <= set(build_web.STATIC) and any(i.get("purpose") == "maskable" for i in man["icons"])


def test_only_the_pages_wrapper_links_the_manifest():
    page = (ROOT / "web" / "index.html").read_text()
    assert 'rel="manifest"' not in page, "the Artifact page must not link a manifest"
    assert 'rel="manifest"' in build_web.standalone("x", pwa=True)
    assert 'rel="manifest"' not in build_web.standalone("x")
    guard = re.search(r'const PWA = "serviceWorker" in navigator && !window\.claude', page)
    assert guard, "service worker registration must be guarded against the Artifact host"
    assert page.count('serviceWorker.register(') == 1 and "skipWaiting" not in page


def test_deploy_precaches_only_files_the_site_has():
    if not all((build_web.CACHE / f).exists() for f in build_web.RUNTIME):
        pytest.skip("Pyodide runtime not downloaded (uv run python scripts/build_web.py)")
    import deploy_pages
    deploy_pages.assemble()
    site = deploy_pages.SITE_DIR
    sw = (site / "sw.js").read_text()
    for f in json.loads(re.search(r"const PRECACHE = (\[.*?\]);", sw).group(1)):
        assert f == "./" or (site / f).is_file(), f
    page = (site / "index.html").read_text()
    assert 'rel="manifest"' in page
    code = json.loads(re.search(r'id="py-sources">(.*?)</script>', page).group(1))["@src"]
    assert code in sw and "bridge.py" in json.loads((site / code).read_text())
    assert len(page) < 300_000, "the Pages page stays small: the worker of 0.21–0.22 hangs on a big one"


def test_a_stuck_worker_never_blocks_the_update():
    """The worker of 0.21–0.22 can hold a request forever, and then skipWaiting never takes effect."""
    page = (ROOT / "web" / "index.html").read_text()
    assert page.count("unregister()") == 2 and "await freshen();" in page


def test_save_file_restore_rejects_garbage_and_keeps_the_game():
    import bridge

    async def go():
        await bridge.boot("")
        await bridge.call("do", 1, json.dumps({"action": "npcs", "x": 2}))
        good = bridge.dump()
        assert json.loads(good)["pets"]
        for bad in ("", "nope", "{}", '{"v": 2}', json.dumps({"v": 1, "pets": [], "logs": [], "graves": [],
                                                                "chats": {}, "next_id": 1}),
                    json.dumps({"v": 1, "pets": {"x": {"oops": 1}}, "logs": [], "graves": [], "chats": {},
                                "next_id": 1}), "x" * (bridge.MAX_SAVE + 1)):
            assert not await bridge.restore(bad)
            assert bridge.dump() == good, "a broken file leaves the current game untouched"
        await bridge.boot("")
        empty = json.dumps({"v": 1, "pets": {}, "logs": [], "graves": [], "chats": {}, "next_id": 1})
        assert await bridge.restore(empty) and not json.loads(bridge.dump())["pets"]
        assert await bridge.restore(good) and bridge.dump() == good
        assert json.loads(await bridge.call("state", 1))
    asyncio.run(go())


def test_worker_never_waits_for_the_cache_before_giving_the_page():
    """`await cache.put(x, res.clone())` before returning `res` hangs Chrome on a big page: an endless load after a deploy."""
    sw = (build_web.WEB / "sw.js").read_text()
    assert "await cache.put" not in sw and "e.waitUntil(cache.put(" in sw


def test_music_is_code_not_files_and_off_by_default():
    """The chiptune is played by the browser: no audio file to download, nothing sounds until the player asks."""
    for page in (ROOT / "web" / "index.html", ROOT / "src" / "kit_the_cat" / "sandbox" / "static" / "index.html"):
        html = page.read_text(encoding="utf-8")
        assert 'id="music"' in html and 'store.get("ks-music") === "1"' in html, page
        assert "<audio" not in html and ".mp3" not in html and ".ogg" not in html, page


PAGES = (ROOT / "web" / "index.html", ROOT / "src" / "kit_the_cat" / "sandbox" / "static" / "index.html")


def test_what_a_player_shares_leads_to_the_game():
    """The text of the day and the life card used to go out without an address, so a friend could not find the game."""
    assert 'S.daily.share + "\\n" + LINK' in PAGES[0].read_text(encoding="utf-8")
    for page in PAGES:
        html = page.read_text(encoding="utf-8")
        assert 'Kit the Cat\\n" + LINK' in html and "url: LINK" in html and "url: location.href" not in html, page


def test_a_result_names_each_effect_once_and_in_words():
    """Runs the page's own functions: icons already named in the headline are left out below it, the rest gets words."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    for page in PAGES:
        html = page.read_text(encoding="utf-8")
        code = html[html.index("const ICONS = {"):html.index("function resultHtml(r)")]
        call = 'restOf(["💪+2", "🤬+2", "🌙+1", "🕶+2", "💰 +50 ₴"], ["💪 сила +2", "🤬 токсичність +2"])'
        out = subprocess.run([node, "-e", f"{code}\nconsole.log({call}); console.log(restOf(['💪+2'], ['💪 сила +2']) === '')"],
                             capture_output=True, text=True, check=True).stdout.splitlines()
        assert out == ["🌙 тусовки +1 · 🕶 авторитет +2 · 💰 +50 ₴", "true"], page
