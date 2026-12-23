# DEV-PLAN: Kit the Cat looks better

Written 22 December 2026 against `main` at `91b452b` (0.26.0). Looks only: the pets, their scenes, the life card and the web page on phones. Other hosts of the package are planned elsewhere and are not part of this file.

## 1. In one line
A Ukrainian text life-sim about a pet that lives a whole life, played in a browser, mostly on a phone; every pet is pixel art drawn by code from its genome. We want **an old night-time pixel RPG where the pet is the star of every screen** and the text is easy to read.

## 2. How it looks now
![before](dev-plan/before.jpg) Frames 1 to 7: the browser build at 375×812. Frame 8: a life card with an invented life. Frame 9: seven species, seven cats, seven foxes with items, all in real scenes.

The pets are charming, the 31 hand-redrawn scenes are rich, and the dark RPG panels hold together. The weakest things:

1. **The first screen shows no pet (1).** Species are system emoji, four of seven cells are empty locks, and the lower half is blank. The game's best asset appears only after two taps.
2. **Neighbours are a text list with emoji (5).** Everyone there has a unique face, and the game can draw it.
3. **The adventure is under the picture (3).** Portrait, banner, tabs and a square scene fill the first screen; the story and the choices start below the dock. The same pet in the same room is drawn twice.
4. **Life card letters are hard to read (8).** Lower-case «и» is drawn as «u», «п» as «n», «д» as «g», «г» as «z», and «в» and «б» are italic: «встиг» reads as «всmuz».
5. **Wide scenes mirror the same 48 pixels (8):** pairs of moons facing each other and doubled gravestones along the card. This is the picture people share.
6. **Pet and scene compete (9).** Kitchen, village and wedding are as saturated as the pet; dark fur melts into night scenes; seven species share one round head, so the dog and the horse are recognised last.

**Seen by a new player on 23 December** (add to the tasks that touch the same place):
- The life card is hard to read at phone width: its letters are a few pixels high.
- The «Щоденник» tab touches the right edge of a 375 px screen.

## 3. Look rules
The drawing rules live in `.claude/skills/kit-sprite-artist/SKILL.md` and `src/kit_the_cat/assets/README.md`. Added here:
1. The pet is the brightest or the most contrasting thing in its scene. A scene may be busy at its edges, calm behind the head.
2. One light: from the upper left. Shade goes cooler, never grey. One shade line on pets, as now.
3. Outline `#2b1a26` around pets and things, 1 px. Scenes use darker neighbours of their own colour instead of the outline.
4. Hard pixels only: whole-number zoom, no blur, no smoothing, no gradient on a pet.
5. A species is readable from its silhouette alone; genes change colour and detail, not the species.
6. Movement is 4 frames and small. A big moment gets its own beats, never more particles.
7. Page: one night palette from `:root`, square panels, one bevel. Pixel type only for the logo and headings; everything read is system type of 14 px or more.
8. Forbidden: emoji where a sprite exists, glow on everything, image-model pets, smooth vector shapes next to pixels.

## 4. Tasks
Order = what a stranger notices per hour. The V numbers belong to this file; the roadmap keeps its own.

**V1 · Real pets instead of emoji (M, first).** `web/index.html` (`renderPet`, `renderNb`), `web/bridge.py`.
- Start: each species button shows a drawn pet of that species (fixed genome, one still frame, new bridge function next to `tryon_frames`). Locked species are its dark silhouette with the hint below.
- Neighbours: a 48 px portrait on the left through the existing `pet_frames(owner)`, painted one at a time like `paintThumbs`; name on the first line, the rest on the second.
- *Check:* frames 1 and 5 retaken with no species emoji; the list is usable before the portraits arrive; `scripts/ui_audit.js` is empty at 375 px.

**V2 · The story on the first screen (M).** `web/index.html`.
- On phones the scene is a wide strip, full width, not a square with bands beside it. `Canvas` already takes a width (see `card.banner`).
- While an adventure is open the pet card folds to one line (face, name, two bars); the world banner folds to one line.
- *Check:* at 375×812 the picture, the whole question and at least two choices are visible above the dock; at 375×667 the question is.

**V3 · Life card letters (S).** Extend `REDRAWN` in `scripts/bake_font.py` with printed forms of «в г д и й п б» and look at «л ц ш щ ж» beside them. Two of the letters, «т» and «я», are already done this way. `redraw()` places six rows above the baseline, so «д» needs descender support. The script needs `spleen-6x12.bdf` from the Spleen project (BSD-2), which is not in the repo. *Check:* render every letter plus «Щедрий пиріг, вдягнений дядько» at the card's zoom; extend `test_t_and_ya_are_drawn_the_printed_way`; `tests/test_card.py` passes.

**V4 · Life card as a poster (M, after V3).** `card.py`, `assets/backgrounds/cemetery.png`.
- Taller picture (about 72 logical px instead of 48), one moon, graves at uneven distances; the pet beside the stone, not under it.
- Name and title close to the picture, the age as one large number, facts in two columns when short, family as small portraits only if the summary already carries the looks.
- *Check:* cards of a short, an average and a very long life side by side; still valid PNG from the standard library alone; readable when shown 360 px wide.

**V5 · Pet and scene apart (M).** `sprites.draw()` already reads the pixels under the pet for one role's glow (`sprites.py:1871`): use the same place for a 1 px rim that is lighter than a dark pet on a dark scene, and nothing on others. Calm the area behind the head in the loudest scenes: kitchen, village, wedding, atb. *Check:* a sheet of a black, a white and an orange pet on all 31 scenes plus `~night`; in a grey copy the head outline is visible everywhere.

**V6 · Species you know from the shadow (L).** Longer muzzle and hanging ears for the dog, longer head and neck for the horse, wing and tail shape for the bird. Change `GEOM` and the head shape per species, not per gene, so existing pets stay themselves. *Check:* seven black silhouettes that five people out of five name; `preview.py --smoke`; `scripts/uniqueness.py` still has 0 look-alikes.

**V7 · Page polish on phones (S).** The «Щоденник» tab touches the right edge of the screen; the toast covers the logo, the menu and the pet's name for seconds; `▸`, `▶` and `▾` are three arrow styles. Put the toast in a reserved line above the dock. *Check:* `ui_audit.js` empty at 320, 375 and 1280 px; frames 3 and 4 retaken with a toast.

**V8 · Three moments with beats (L).** Hatching, end of a chapter, end of a life. Write the beats first (what is seen at 0, 0.3, 1 and 2 s, and what stays), then 6 to 8 frames each on the same 48-pixel canvas. Skippable by a tap; a still picture with reduced motion. *Check:* one sheet per moment; no moment holds the player longer than 2 s.

**Parallel:** V3 and V4 (`card.py`) can run beside V1, V2 and V7 (`web/`). V5 and V6 share `sprites.py`: one after the other. V8 last.

## 5. Clean up first
- **Two pages kept in step by hand:** 740 of 761 longer lines of `sandbox/static/index.html` are the same as in `web/index.html`. Every page task must be done twice. Before V2, move the shared CSS to one file that `scripts/build_web.py` inlines and the sandbox serves.
- **Scenes are PNG files now, and the guide does not say so.** All 31 files in `assets/backgrounds/` are redrawn, so the `bg_*` functions in `sprites_bg.py` no longer reach the screen. The sprite skill still tells you to write a `bg_` function. Correct the skill in V5; edit the PNGs.
- **Wide scenes** are only mirrored tiles (`art.fill`). A frame may be wider than 48, so draw wide versions of the scenes used wide, starting with the cemetery.
- `docs/screens/` was last retaken on 28 November and shows an older page. Retake it with `scripts/readme_screens.js` after V2.

## 6. Limits
- Core stays standard library only; Pillow is optional. `Look`, `render_gif`, `render_png`, `render_group`, `frame_canvases` keep their signatures: other hosts call them. A visible change to the pets goes into `CHANGELOG.md` under Unreleased.
- **Existing pets keep their identity:** same species, colours, marks and items from the same genome. `tests/test_old_saves.py` passes.
- Canvas 48×48, 4 frames, 380 ms, deterministic (no unseeded randomness).
- Measured today: 23 to 105 ms to draw a pet's four frames in desktop Python (the browser is slower), GIF 22 KB, page 2.4 MB plus a 13 MB Python runtime. Budget: at most 10 % slower per pet, page under 2.6 MB, and no new download at start.
- Offline play, installed page and both save slots keep working (`scripts/web_store_check.js`).
- Ukrainian only on screen, no russisms, no Russian. Text contrast at least 4.5:1, targets 44 px on phones.
- Art is drawn by code or by hand in a pixel editor. No image-model output. New fonts or art need a source and licence line; the repo is MIT, the card font BSD-2, the logo font OFL.
- **This repo is public.** No private names, paths, accounts or screenshots of real players in files, commits or pull requests.

## 7. Run and check
Linux or WSL2, Python 3.12, `uv`, Node with Playwright.
```bash
uv sync --locked
uv run python scripts/preview.py --bg kitchen --stages 1,2,3,4 -o /tmp/p.png   # look while drawing
uv run python scripts/art.py export --check                 # 5 s
uv run python scripts/preview.py --smoke                    # about 1 min
uv run pytest -q tests/test_art.py tests/test_card.py       # 20 s
uv run python scripts/build_web.py                          # once downloads the runtime; writes build/web/preview.html
python3 -m http.server 8000 -d build/web                    # open http://localhost:8000/preview.html
```
Run for this plan: `art.py`, `preview.py --smoke`, the two test files and `build_web.py`, all fine. Before merging, run everything CI runs: the block "Check" in `CLAUDE.md`.

**Same screenshots:** open `preview.html` in Playwright at 375×812, scale 2; wait until `#loader` is hidden; in the page call `await act("create", "cat")`, `await act("hatch")`, `await act("npcs", 4)`, then alternate `act("adventure")` and `act("choose", null)`; switch tabs with `#tabs button[data-t="nb"]` (`adv`, `arena`, `log`). Pets: `scripts/preview.py`. Card: `card.render_life_card(look, summary)`.

Nothing here needs special permissions. Only the owner can merge, release and change what is on the public page.

## 8. Working rules for the PC session
- `git fetch`, start from `origin/main`, one branch `pc/looks-<task>` per task, small commits, push the branch when the task is done. Never force-push.
- Several other branches are active. Before starting, see which of them touch `web/index.html` or `sprites*.py`; if one does, say so and take a task that does not collide.
- After changing drawing code run `art.py export` and `scripts/gallery.py`, and commit the refreshed sheets.
- Update the table below and `docs/CHECKPOINTS.md`. Merging, version bumps, tags and the Pages deploy need the owner's word.

## 9. Prompt to paste
Before you paste this, set the session's permission mode to **Auto**.

> Read `docs/DEV-PLAN.md` and `CLAUDE.md`. Do task V1 on a new branch `pc/looks-V1` from `origin/main`: drawn pets instead of emoji on the start screen and in the neighbours list, in both page files. Take the screenshots from section 7 before and after and put them on one sheet for me. Run the full check from `CLAUDE.md`, update the status table and the checkpoints, add a line to the changelog, commit and push the branch. Don't merge and don't release. The repo is public: nothing private in files or commits.

## 10. Status
| ID | State | Commit | Notes |
|---|---|---|---|
| V1 | done | | 23.12.2026; 40×40 portraits at 2×, shadows for locked species, still 48 px faces in the list |
| V2 | todo | | after the shared CSS clean-up |
| V3 | todo | | |
| V4 | todo | | after V3 |
| V5 | todo | | |
| V6 | todo | | after V5 |
| V7 | todo | | |
| V8 | todo | | last |
