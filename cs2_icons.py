"""Картинки и цвет редкости предметов CS2 по названию с маркета.

Раньше бот брал их из поиска по маркету Steam, но Steam убрал эту
страницу, и карточки выходили с пустыми местами вместо скинов. Теперь
источник — открытый каталог ByMykel/CSGO-API (тот же, что у «скина дня»),
а если предмета в каталоге нет — страница самого предмета на маркете.
"""
import html
import re
import urllib.parse
import urllib.request

import rust_digest_bot as bot

API = ("https://raw.githubusercontent.com/ByMykel/CSGO-API/main/"
       "public/api/en/{}.json")
LISTING = "https://steamcommunity.com/market/listings/730/{}"
WEAR = re.compile(r"\s*\((Factory New|Minimal Wear|Field-Tested|Well-Worn|"
                  r"Battle-Scarred)\)$")
# Префикс названия -> раздел каталога
PREFIXES = (("Sticker | ", "stickers"), ("Sticker Slab | ", "stickers"),
            ("Music Kit | ", "music_kits"),
            ("StatTrak™ Music Kit | ", "music_kits"),
            ("Charm | ", "keychains"), ("Souvenir Charm | ", "keychains"),
            ("Patch | ", "patches"), ("Sealed Graffiti | ", "graffiti"))
# Где искать всё остальное, по порядку
COMMON = ("skins", "crates", "agents", "keys", "collectibles")

_raw = {}
_names = {}
_found = {}


def raw(kind):
    """Раздел каталога целиком; качается один раз за запуск."""
    if kind not in _raw:
        _raw[kind] = bot.http_get_json(API.format(kind), timeout=60)
    return _raw[kind]


def names(kind):
    """Название -> запись каталога. При сбое — пусто, но бот не падает."""
    if kind not in _names:
        table = {}
        try:
            for e in raw(kind):
                if e.get("name") and e.get("image"):
                    table.setdefault(e["name"], e)
        except Exception as e:
            print("Каталог картинок недоступен:", kind, e)
        _names[kind] = table
    return _names[kind]


def variants(name):
    """Название как на маркете и как в каталоге (без износа и StatTrak)."""
    base = WEAR.sub("", name)
    plain = re.sub(r"^(★ )?(StatTrak™ |Souvenir )", r"\1", base)
    out = []
    for v in (name, base, plain):
        if v not in out:
            out.append(v)
    return out


def from_catalog(name):
    kinds = [k for p, k in PREFIXES if name.startswith(p)] or COMMON
    for kind in kinds:
        table = names(kind)
        for v in variants(name):
            e = table.get(v)
            if e:
                color = ((e.get("rarity") or {}).get("color") or "")
                return {"icon": e["image"], "color": color.lstrip("#")}
    return {}


def from_listing(name):
    """Запасной путь: страница предмета на маркете Steam."""
    try:
        req = urllib.request.Request(
            LISTING.format(urllib.parse.quote(name)),
            headers={"User-Agent": bot.UA, "Accept-Language": "en"})
        with urllib.request.urlopen(req, timeout=30) as r:
            page = r.read().decode("utf-8", "replace")
    except Exception as e:
        print("Нет страницы предмета:", name, e)
        return {}
    m = re.search(r'property="og:image"\s+content="([^"]+)"', page)
    if not m or "/economy/image/" not in m.group(1):
        return {}
    icon = html.unescape(m.group(1)).rstrip("/")
    if not re.search(r"/\d+fx\d+f$", icon):
        icon += "/360fx360f"
    c = re.search(r'name_color\\?"\s*:\s*\\?"([0-9A-Fa-f]{6})', page)
    return {"icon": icon, "color": c.group(1) if c else ""}


def lookup(name):
    """{"icon": ссылка на картинку, "color": цвет редкости} или {}."""
    if name not in _found:
        _found[name] = from_catalog(name) or from_listing(name)
        if not _found[name]:
            print("Нет картинки для предмета:", name)
    return _found[name]
