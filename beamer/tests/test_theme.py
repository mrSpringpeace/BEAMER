"""Vzhled: tři styly, čitelnost textu, výchozí šedý a převod starého nastavení."""
import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication

from beamer import settings
from beamer.gui import theme

THEMES = ("grey", "light", "dark")


@pytest.fixture(scope="module", autouse=True)
def app():
    application = QApplication.instance() or QApplication([])
    yield application
    application.setStyleSheet("")
    application.setPalette(application.style().standardPalette())


def _luminance(color):
    parts = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a, b):
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("name", THEMES)
def test_text_is_readable_on_every_surface(name):
    t = theme.tokens(name)
    pairs = [(ink, surface) for ink in ("text", "text2", "muted")
             for surface in ("shell", "s0", "s1", "s2")]
    pairs += [("accent_fg", "accent_bg"), ("on_accent", "accent"), ("ok_fg", "ok_bg"),
              ("danger_fg", "danger_bg"), ("danger_fg", "s0"), ("attn_fg", "attn_bg")]
    assert [(a, b) for a, b in pairs if _contrast(t[a], t[b]) < 4.5] == []


def test_themes_differ_and_unknown_name_is_grey():
    assert len({theme.build_qss(name) for name in THEMES}) == 3
    assert theme.tokens("neznámý") == theme.tokens("grey")


def test_system_theme_does_not_stick_to_applied_dark(app):
    before = theme.resolve("system")
    theme.apply_theme(app, "dark")
    assert theme.resolve("system") == before


@pytest.mark.parametrize("saved, expected", [
    ({}, "grey"), ({"theme": "system"}, "grey"),
    ({"theme": "light"}, "light"), ({"theme": "dark"}, "dark"),
    ({"theme": "system", "theme_rev": 1}, "system")])
def test_default_is_grey_and_chosen_theme_is_kept(tmp_path, monkeypatch, saved, expected):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(saved), encoding="utf-8")
    monkeypatch.setattr(settings, "_CONFIG_PATH", str(path))
    assert settings._load().theme == expected


def test_chosen_system_theme_survives_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "_CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "_CONFIG_PATH", str(tmp_path / "settings.json"))
    chosen = settings._load()
    chosen.theme = "system"
    chosen.save()
    assert settings._load().theme == "system"


def test_settings_offer_all_themes_and_apply_them(app, monkeypatch):
    from beamer.gui.settings_dialog import SettingsDialog
    monkeypatch.setattr(settings.Settings, "save", lambda self: None)
    monkeypatch.setattr(settings.SETTINGS, "theme", "grey")
    applied = []
    monkeypatch.setattr(theme, "apply_theme", lambda _app, name: applied.append(name))
    dialog = SettingsDialog()
    combo = dialog.theme_cb
    assert [combo.itemData(i) for i in range(combo.count())] == ["grey", "light", "dark", "system"]
    combo.setCurrentIndex(2)
    assert applied == ["dark"] and settings.SETTINGS.theme == "dark"


def test_card_icons_follow_theme(app, monkeypatch):
    from beamer.defaults import create_default_state
    from beamer.gui.widgets import InputPanel
    monkeypatch.setattr(settings.SETTINGS, "theme", "light")
    panel = InputPanel(create_default_state())

    def picture():
        return panel.rail._btns[1].icon().pixmap(24, 24).toImage()
    light = picture()
    monkeypatch.setattr(settings.SETTINGS, "theme", "dark")
    panel.recolor_icons()
    assert picture() != light
