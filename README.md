# 🐾 Kit the Cat

[![ci](https://github.com/ifurs/kit-the-cat/actions/workflows/ci.yml/badge.svg)](https://github.com/ifurs/kit-the-cat/actions/workflows/ci.yml)
[![версія](https://img.shields.io/github/v/tag/ifurs/kit-the-cat?label=%D0%B2%D0%B5%D1%80%D1%81%D1%96%D1%8F)](CHANGELOG.md)
[![MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Ціле життя пета за кілька вечорів.** Із яйця вилуплюється кошеня, порося чи аксолотль із власним характером і
мрією. Далі дитсадок, АТБ, маршрутка, ЦНАП, перше кохання, робота в шаурмичній, сусіди, пенсія. Кожне рішення
забирає трохи життя й колись повертається наслідком. Наприкінці лишається картка життя і спадкоємець.

Гра виросла з українського Telegram-бота «Кошеня» і тепер живе окремо: чистий Python без обов'язкових залежностей,
працює в браузері без сервера.

### ▶ [Грати в браузері](https://ifurs.github.io/kit-the-cat/)

Нічого не треба встановлювати; збереження лишається у твоєму браузері, сторінку можна додати на екран телефона.

<p align="center">
  <img src="docs/screens/adventure.png" width="260" alt="Пригода: ситуація та варіанти рішень">
  <img src="docs/screens/neighbours.png" width="260" alt="Сусіди: друзі, вороги, пари">
  <img src="docs/screens/journal.png" width="260" alt="Щоденник: квести, серіали й історія життя">
</p>

## Що всередині

<img src="docs/sprites/sample.gif" width="150" align="right" alt="Пет, намальований кодом">

- **Понад 1000 пригод і 3500 рішень** українською, з гумором про знайоме: відключення, ОСББ, Нова пошта, бабусин
  борщ. Є серіали з «📺 Раніше…», квести постійних персонажів (баба Галя, касирка Оксана, лікар Остап) і наслідки,
  що наздоганяють через роки.
- **Життя з віхами**: дитинство, школа, вступ, робота, пара й діти, пенсія і тиха фінальна сцена. Мрія на три кроки,
  яку можна здійснити або проґавити.
- **7 видів і процедурний піксель-арт**: геном на ≈10⁶⁷ комбінацій, у чаті немає двійників; речі, ролі й вік видно
  на спрайті. Діти успадковують гени обох батьків.
- **Стать і відмінки**: пет — хлопчик або дівчинка, тексти узгоджуються в роді, а ім'я відмінюється в усіх семи
  відмінках («до Мурчика Великого», «з Цукеркою Неймовірною»).
- **Сусіди**: дружба, ворожнеча, побачення, весілля, колишні. **8 надприродних ролей** (вампір, перевертень,
  квантовий кіт…), у кожної своя ціна.
- **Гроші й статус**: роботи, казино, житло, популярність, авторитет, блат, фінграмотність.
- **Арена**: бої з пасивками видів, спецприйомами рис та ультами ролей, турніри, рейтинг Elo.
- **Картка життя**: усе прожите одним PNG, який не соромно переслати.

<p align="center">
  <img src="docs/sprites/group_zoo7.png" width="560" alt="Сім видів петів"><br>
  <img src="docs/screens/life-card.png" width="300" alt="Картка життя">
</p>

Докладно про механіку: [docs/PET.md](docs/PET.md) · галерея спрайтів: [docs/sprites/](docs/sprites/) ·
ідеї: [docs/ideas/PET_IDEAS.md](docs/ideas/PET_IDEAS.md)

Хочеш дописати пригоду? [Як писати](docs/CONTENT_GUIDE.md) · [довідник DSL](docs/DSL.md) ·
[внесок](CONTRIBUTING.md) · [зміни](CHANGELOG.md)

## Як модуль

```bash
uv add "kit-the-cat[images] @ git+https://github.com/ifurs/kit-the-cat" --tag v0.25.0
```

Саме `--tag`: у `[tool.uv.sources]` з'явиться `tag = "v0.25.0"`, і Dependabot (екосистема `uv`) зможе сам оновлювати
версію; `@v0.25.0` в адресі він не оновлює. Нові версії випускає CI ([docs/RELEASING.md](docs/RELEASING.md)).

```python
import random
from kit_the_cat import card, engine as E, sprites

rng = random.Random()
pet = E.new_pet(chat_id=-100, owner_id=42, owner_name="Оля", species="axolotl", others=[], rng=rng)
pet.tick()                                   # минає час: вік у роках, побут, зарплата, смерть
e, other = pet.pick_event([pet], rng)        # пригода
res = pet.resolve(e, 0, other, rng)          # рішення власника → текст, ефекти, твісти
gif = sprites.render_gif(pet.look())         # потребує extra `images` (Pillow)
card = card.render_life_card(pet.look(), E.life_summary(pet, {}))  # PNG: усе життя на одній картці (без Pillow)
doc = pet.to_dict()                          # збереження — справа хоста (JSON-документ)
```

Контракт контенту: `kit_the_cat/content/dsl.py` (ефекти й вимоги, які рушій гарантовано підтримує). Інтеграція у свій застосунок: [docs/INTEGRATION.md](docs/INTEGRATION.md), будова: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Пісочниця

```bash
uv run kit-the-cat                         # http://127.0.0.1:8777, збереження в play.json (extra `sandbox`)
uv run python scripts/build_web.py            # build/web/: гра в браузері (Pyodide), статичний сайт
uv run python scripts/deploy_pages.py --dry-run  # build/site/: те, що CI публікує на GitHub Pages під час релізу
```

## Розробка

```bash
uv sync
uv run pytest -q
uv run python -m kit_the_cat.content.validate
uv run python scripts/gallery.py              # спрайт-галереї в docs/sprites/
node scripts/readme_screens.js                # скріншоти для цього README в docs/screens/ (потрібен Playwright)
uv run python scripts/uniqueness.py           # 200 петів в одному чаті: 0 двійників
uv run python scripts/content_stats.py --gaps # де контенту замало
uv run python scripts/content_gate.py         # усі перевірки контенту, зокрема українська мова (ua_lint)
uv run python scripts/balance.py              # симуляція району петів і цілі балансу
uv run python scripts/preview.py --items cap  # аркуш спрайтів для малювання
```

## Ліцензія

[MIT](LICENSE): гру можна вільно використовувати, змінювати й поширювати, зокрема в комерційних проєктах, якщо зберегти текст ліцензії. Надається «як є», без жодних гарантій; підтримку не гарантую — питання й побажання можуть лишитися без відповіді.

Сторонні компоненти браузерної збірки: [Pyodide](https://github.com/pyodide/pyodide) (MPL-2.0), завантажується з npm при збірці. Шрифт [Pixelify Sans](https://github.com/eifetx/Pixelify-Sans) (SIL OFL 1.1, [web/fonts/OFL-PixelifySans.txt](web/fonts/OFL-PixelifySans.txt)) вбудовано у сторінку.
