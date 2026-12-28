"""Uživatelské nastavení (jazyk, formát čísel, zobrazení VVÚ) + perzistence.

Nastavení se ukládá do ~/.beamer/settings.json a je dostupné přes globální
singleton SETTINGS. Formátování čísel přes fmt().
"""
from __future__ import annotations

import json
import math
import os
import re
from dataclasses import dataclass, asdict, field

_CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".beamer")
_CONFIG_PATH = os.path.join(_CONFIG_DIR, "settings.json")


@dataclass
class Settings:
    language: str = "en"            # "cs" | "en"
    number_format: str = "fixed"    # "fixed" | "scientific"
    decimals: int = 2               # počet desetinných míst
    decimal_comma: bool = False     # čárka v programu a ve schránce; soubory mají vždy tečku
    vvu_combined: bool = False      # VVÚ v jednom grafu
    vvu_show_deform: bool = True    # ve sloučeném VVÚ zobrazit průhyb a pootočení
    schema_show_loads: bool = True      # zobrazit zatížení ve schématu
    schema_show_supports: bool = True   # zobrazit podpory a reakce ve schématu
    schema_all_loads: bool = False      # ve schématu ukázat zatížení napříč kombinacemi (bez filtru)
    schema_axo: bool = False            # axonometrické (prostorové) schéma místo bočního pohledu
    shared_library_dir: str = ""    # složka sdílené knihovny (materiály/profily); "" = vypnuto
    last_dir: str = ""              # naposledy použitý adresář v dialozích otevřít/uložit
    theme: str = "grey"             # vzhled: "grey" | "light" | "dark" | "system"
    theme_rev: int = 1              # 1 = výchozí je šedý; dřív to bylo "system"
    ui_scale: float = 1.0           # měřítko rozhraní NAD měřítkem Windows (QT_SCALE_FACTOR, po restartu)
    results_full: bool = False      # karta Výsledky: celý protokol místo přehledu
    section_props: bool = False     # karta Průřez: i charakteristiky průřezu
    recent_files: list = field(default_factory=list)  # naposledy otevřené projekty (nejnovější první)
    panel_expanded: dict = field(default_factory=dict)  # stav rozbalení sekcí levého panelu {klíč: bool}

    def save(self):
        try:
            os.makedirs(_CONFIG_DIR, exist_ok=True)
            with open(_CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(asdict(self), f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def add_recent(self, path: str, limit: int = 8):
        """Zařadí soubor na začátek seznamu naposledy otevřených (bez duplicit)."""
        if not path:
            return
        path = os.path.abspath(path)
        lst = [p for p in (self.recent_files or []) if os.path.abspath(p) != path]
        lst.insert(0, path)
        self.recent_files = lst[:limit]
        self.save()


def _load() -> Settings:
    try:
        with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
            d = json.load(f)
        s = Settings()
        for k in ("language", "number_format", "decimals", "decimal_comma", "vvu_combined",
                  "vvu_show_deform", "schema_show_loads", "schema_show_supports",
                  "schema_all_loads", "schema_axo", "shared_library_dir", "last_dir",
                  "theme", "theme_rev", "ui_scale", "results_full", "section_props", "recent_files", "panel_expanded"):
            if k in d:
                setattr(s, k, d[k])
        # do v1.45 se ukládalo výchozí "system", i když si ho nikdo nevybral
        if "theme_rev" not in d and s.theme == "system":
            s.theme = "grey"
        return s
    except Exception:
        return Settings()


SETTINGS = _load()


def fmt(x, sig_for_g=4) -> str:
    """Naformátuje číslo dle aktuálního nastavení (fixed / scientific)."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return str(x)
    if math.isnan(v):
        return "—"
    if math.isinf(v):
        return "∞" if v > 0 else "−∞"
    d = max(0, int(SETTINGS.decimals))
    if SETTINGS.number_format == "scientific":
        return f"{v:.{d}e}"
    return f"{v:.{d}f}"


_POINT = re.compile(r"(?<=\d)\.(?=\d)")


def local(text: str, names=()) -> str:
    """Text s čísly pro obrazovku a schránku: desetinná čárka, je-li zvolená
    v Nastavení. `names` jsou názvy, které se nemění (ocel „1.4301")."""
    if not SETTINGS.decimal_comma:
        return text
    keep = sorted({n for n in names if _POINT.search(n or "")}, key=len, reverse=True)
    if not keep:
        return _POINT.sub(",", text)
    pattern = r"(?<![\d.])(" + "|".join(map(re.escape, keep)) + r")(?!\d)"
    return "".join(part if i % 2 else _POINT.sub(",", part)
                   for i, part in enumerate(re.split(pattern, text)))


def shown(x) -> str:
    """Číslo podle Nastavení pro obrazovku a schránku. Do souborů patří `fmt`."""
    return local(fmt(x))
