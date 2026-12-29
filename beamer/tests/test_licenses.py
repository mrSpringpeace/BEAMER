"""Licence knihoven: soubor existuje, verze sedí a okno O programu ho nabízí."""
import os
import re
from pathlib import Path

import pytest

import beamer

LICENSES = Path(beamer.licenses_path())
LOCK = LICENSES.with_name("requirements-lock.txt")
DEVELOPMENT_ONLY = {"pytest", "ruff", "mypy"}


def test_pinned_versions_match_the_license_file():
    listed = LICENSES.read_text(encoding="utf-8").split("=" * 78)[0].lower()
    pins = re.findall(r"^([\w.-]+)==([\w.]+)", LOCK.read_text(encoding="utf-8"), re.M)
    assert pins
    for name, version in pins:
        if name.lower() in DEVELOPMENT_ONLY:
            continue
        lines = [line for line in listed.splitlines() if line.startswith(name.lower())]
        assert any(version in line for line in lines), f"{name} {version}"


def test_lgpl_and_gpl_texts_are_included():
    text = LICENSES.read_text(encoding="utf-8")
    assert "GNU LESSER GENERAL PUBLIC LICENSE\n                       Version 3" in text
    assert "GNU GENERAL PUBLIC LICENSE\n                       Version 3" in text
    assert "Version 2.1, February 1999" in text


def test_about_window_links_the_license_file(monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets")
    from PySide6.QtCore import QUrl

    from beamer.gui.main_window import MainWindow

    app = widgets.QApplication.instance() or widgets.QApplication([])
    shown = []
    monkeypatch.setattr(
        widgets.QDialog,
        "exec",
        lambda dialog: shown.extend(label.text() for label in dialog.findChildren(widgets.QLabel)),
    )
    window = MainWindow()
    window.open_about()
    assert any(QUrl.fromLocalFile(str(LICENSES)).toString() in text for text in shown)
    window.close()
    app.processEvents()
