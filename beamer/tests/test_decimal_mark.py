"""Volba desetinné tečky / čárky: platí všude kromě CSV."""
import json
import os
import re

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication

from beamer import result_text as rt
from beamer import settings
from beamer.settings import SETTINGS, Settings, fmt, local, shown


def _is_number(cell):
    return re.fullmatch(r"-?\d+([.,]\d+)?", cell) is not None


@pytest.fixture(autouse=True)
def comma(monkeypatch):
    monkeypatch.setattr(Settings, "save", lambda self: None)
    for name, value in (("decimal_comma", True), ("language", "cs"), ("decimals", 2),
                        ("number_format", "fixed"), ("results_full", False)):
        monkeypatch.setattr(SETTINGS, name, value)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app, monkeypatch):
    from beamer.analysis import reserves_along_beam
    from beamer.defaults import create_default_state
    from beamer.gui.main_window import MainWindow
    from beamer.solver import solve_beam
    monkeypatch.setattr(MainWindow, "compute", lambda self: None)
    w = MainWindow()
    w.resize(1500, 950)
    state = create_default_state()
    for material in state.materials:
        material.name = "Ocel 1.4301"
    w._load_state(state)
    result = solve_beam(state)
    w._on_compute_done(result, reserves_along_beam(result, state))
    yield w
    w._modified = False
    w.close()


def test_default_is_point(monkeypatch, tmp_path):
    assert Settings().decimal_comma is False
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"decimal_comma": True}), encoding="utf-8")
    monkeypatch.setattr(settings, "_CONFIG_PATH", str(path))
    assert settings._load().decimal_comma is True


def test_numbers_follow_choice_and_fmt_does_not(monkeypatch):
    assert (shown(1234.5), rt.num(-1e-9), rt.pos(12.5)) == ("1234,50", "0,00", "12,5")
    assert fmt(1234.5) == "1234.50"
    monkeypatch.setattr(SETTINGS, "decimal_comma", False)
    assert (shown(1234.5), rt.num(-1e-9), rt.pos(12.5)) == ("1234.50", "0.00", "12.5")


def test_names_with_dot_are_kept():
    text = "Materiál: Ocel 1.4301  Re=1.50 a 21.4301"
    assert local(text, ["Ocel 1.4301"]) == "Materiál: Ocel 1.4301  Re=1,50 a 21,4301"
    assert local("1.4301 21.4301", ["1.4301"]) == "1.4301 21,4301"


@pytest.mark.parametrize("typed", ["12,5", "12.5"])
def test_field_shows_comma_and_accepts_both(app, typed):
    from beamer.gui.spin import NoWheelDoubleSpinBox
    field = NoWheelDoubleSpinBox()
    field.setRange(-1e6, 1e6)
    field.lineEdit().setText(typed)
    field.interpretText()
    assert (field.value(), field.text()) == (12.5, "12,50")


def test_typing_keeps_comma_while_editing(app):
    from PySide6.QtTest import QTest

    from beamer.gui.spin import NoWheelDoubleSpinBox
    field = NoWheelDoubleSpinBox()
    field.setRange(-1e6, 1e6)
    field.selectAll()
    QTest.keyClicks(field.lineEdit(), "-3.2")
    assert field.lineEdit().text() == "-3,2"
    QTest.keyClick(field.lineEdit(), "5")
    field.interpretText()
    assert field.value() == -3.25


def test_cards_and_clipboard_use_comma(window):
    text = window.overview_panel.text
    text.copy_all()
    copied = QApplication.clipboard().text()
    assert ",00\t" in copied
    assert not [c for line in copied.split("\n") for c in line.split("\t")
                if _is_number(c) and "." in c]


def test_protocol_on_card_uses_comma_but_keeps_names(window):
    text = window.overview_panel._protocol
    assert "Ocel 1.4301" in text and "E=" in text
    assert "." not in text.split("  E=")[1].split(" MPa")[0]


def test_axis_labels_follow_choice(app, monkeypatch):
    from beamer.gui.plots import MplCanvas
    canvas = MplCanvas()
    ax = canvas.fig.add_subplot(111)
    ax.plot([0, 1], [0, 1])

    def labels():
        canvas.draw()
        return "".join(t.get_text() for t in ax.get_yticklabels())
    assert "," in labels() and "." not in labels()
    monkeypatch.setattr(SETTINGS, "decimal_comma", False)
    assert "." in labels() and "," not in labels()


def test_switch_updates_open_window(window, monkeypatch):
    from beamer.gui.spin import NoWheelDoubleSpinBox
    revision = window._input_revision
    monkeypatch.setattr(SETTINGS, "decimal_comma", False)
    window._on_display_settings()
    # pole přestavěných karet se mažou až v další smyčce událostí
    QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    fields = window.findChildren(NoWheelDoubleSpinBox)
    assert fields
    assert [f.text() for f in fields if "," in f.text()] == []
    assert "," not in window.overview_panel.text.toPlainText().split("\n")[1]
    assert window.result is not None and window._input_revision == revision


def _export(window, monkeypatch, path, method):
    from beamer.gui import main_window as mw
    monkeypatch.setattr(mw.QFileDialog, "getSaveFileName", lambda *a, **k: (str(path), ""))
    monkeypatch.setattr(window, "_results_are_current", lambda: True)
    getattr(window, method)()


@pytest.mark.parametrize("use_comma", [True, False])
def test_saved_text_report_follows_choice(window, monkeypatch, tmp_path, use_comma):
    monkeypatch.setattr(SETTINGS, "decimal_comma", use_comma)
    _export(window, monkeypatch, tmp_path / "p.txt", "export_report")
    text = (tmp_path / "p.txt").read_text(encoding="utf-8")
    assert "Ocel 1.4301" in text
    assert bool(re.search(r"\d,\d\d MPa", text)) is use_comma
    assert bool(re.search(r"\d\.\d\d MPa", text)) is not use_comma


@pytest.mark.parametrize("use_comma", [True, False])
def test_saved_docx_follows_choice_and_keeps_pictures(window, monkeypatch, tmp_path, use_comma):
    docx = pytest.importorskip("docx")
    monkeypatch.setattr(SETTINGS, "decimal_comma", use_comma)
    window._current_file = "nosnik 1.2.beam"
    _export(window, monkeypatch, tmp_path / "p.docx", "export_report_docx")
    doc = docx.Document(str(tmp_path / "p.docx"))
    cells = [c.text for t in doc.tables for row in t.rows for c in row.cells]
    text = "\n".join([p.text for p in doc.paragraphs] + cells)
    assert "nosnik 1.2.beam" in text and "Ocel 1.4301" in text
    text = text.replace("nosnik 1.2.beam", "").replace("Ocel 1.4301", "")
    assert bool(re.search(r"\d,\d", text)) is use_comma
    assert bool(re.search(r"\d\.\d", text)) is not use_comma
    assert len(doc.inline_shapes) >= 3


def test_combination_table_copy_uses_comma_and_csv_point(window, monkeypatch, tmp_path):
    from beamer.gui import loadcase_dialog as ld
    dialog = ld.LoadCaseBuilderDialog(window.state, window)
    dialog._rebuild_table()
    monkeypatch.setattr(ld.QMessageBox, "information", lambda *a, **k: None)
    dialog._copy_clipboard()
    row = QApplication.clipboard().text().split("\n")[1].split("\t")
    assert any("," in c for c in row) and not [c for c in row if _is_number(c) and "." in c]
    path = tmp_path / "lc.csv"
    monkeypatch.setattr(ld.QFileDialog, "getSaveFileName", lambda *a, **k: (str(path), ""))
    dialog._export_csv()
    assert ".00" in path.read_text(encoding="utf-8-sig")


def test_settings_dialog_offers_choice(app):
    from beamer.gui.settings_dialog import SettingsDialog
    dialog = SettingsDialog()
    changes = []
    dialog.display_changed.connect(lambda: changes.append(SETTINGS.decimal_comma))
    assert dialog.mark_cb.currentData() is True
    dialog.mark_cb.setCurrentIndex(0)
    assert changes == [False]
