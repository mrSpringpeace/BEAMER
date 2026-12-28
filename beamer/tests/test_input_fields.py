"""Číselná pole: desetinná tečka, jednotka u popisku místo v poli."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import QLocale
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDoubleSpinBox, QLabel

from beamer.defaults import create_default_state
from beamer.gui.spin import NoWheelDoubleSpinBox, UnitForm, with_unit
from beamer.model import (CrossSectionDef, Hinge, Load, SectionSegment,
                          Support)
from beamer.settings import SETTINGS


@pytest.fixture(scope="module", autouse=True)
def app():
    application = QApplication.instance() or QApplication([])
    before = QLocale()
    QLocale.setDefault(QLocale(QLocale.Czech, QLocale.Czechia))
    yield application
    QLocale.setDefault(before)


def _field(value=0.0):
    sp = NoWheelDoubleSpinBox()
    sp.setRange(-1e9, 1e9)
    sp.setDecimals(2)
    sp.setValue(value)
    return sp


def test_field_shows_point_without_thousands_separator_in_czech_windows():
    assert _field(1234567.5).text() == "1234567.50"


@pytest.mark.parametrize("typed, value", [("12.5", 12.5), ("12,5", 12.5), ("-0,25", -0.25)])
def test_both_point_and_comma_can_be_typed(typed, value):
    sp = _field()
    sp.selectAll()
    QTest.keyClicks(sp, typed)
    sp.interpretText()
    assert sp.value() == pytest.approx(value)
    assert "," not in sp.text()


def test_unit_goes_before_colon_and_only_once():
    assert with_unit("x:", "mm") == "x [mm]:"
    assert with_unit("úhel od svislé [°]:", "°") == "úhel od svislé [°]:"
    assert with_unit("ν:", "") == "ν:"


def test_form_adds_unit_of_field_to_label():
    form = UnitForm()
    sp = _field()
    sp.unit = "N"
    form.addRow("Fx:", sp)
    assert form.labelForField(sp).text() == "Fx [N]:"


@pytest.fixture
def panel(monkeypatch):
    from beamer.gui.widgets import InputPanel
    monkeypatch.setattr(SETTINGS, "language", "cs")
    st = create_default_state()
    sec = CrossSectionDef("rectangle", {"b": 20.0, "h": 40.0})
    st.length = 1000.0
    st.section_segments = [SectionSegment(0.0, 1000.0, sec, None,
                                          material_id=st.selected_material_id)]
    st.supports = [Support("a", 0, "roller", 0), Support("b", 500, "spring", 0),
                   Support("c", 1000, "pin", 0)]
    st.hinges = [Hinge("h", 300)]
    st.loads = [Load(f"l{i}", tp, tp, "lc_1")
                for i, tp in enumerate(("point_force", "distributed", "moment", "torsion",
                                        "self_weight", "thermal"))]
    return InputPanel(st)


def test_no_field_of_left_panel_has_unit_inside(panel):
    fields = panel.findChildren(QDoubleSpinBox)
    assert len(fields) > 40
    assert [f.text() for f in fields if f.suffix() or "," in f.text()] == []


def test_every_unit_of_left_panel_is_in_some_label(panel):
    labels = " ".join(w.text() for w in panel.findChildren(QLabel))
    for unit in ("MPa", "g/cm³", "10⁻⁶/°C", "mm", "N", "N/mm", "N·mm", "kg", "kg/m", "°", "°C"):
        assert f"[{unit}]" in labels, unit


@pytest.mark.skipif(not os.path.exists("C:/Windows/Fonts/segoeui.ttf"),
                    reason="šířky platí pro písmo Windows")
def test_every_card_fits_default_panel_width(panel):
    from PySide6.QtGui import QFont, QFontDatabase
    from beamer.gui.widgets import CollapsibleBox
    for name in ("segoeui", "segoeuib", "seguisym"):
        QFontDatabase.addApplicationFont(f"C:/Windows/Fonts/{name}.ttf")
    panel.setStyleSheet("")
    panel.setFont(QFont("Segoe UI", 9))
    panel.resize(320, 900)
    panel.show()
    for box in panel.findChildren(CollapsibleBox):
        box.toggle.setChecked(True)
    too_wide = {}
    for i in range(panel.stack.count()):
        panel.rail.setCurrentRow(i)
        QApplication.processEvents()
        bar = panel.stack.currentWidget().horizontalScrollBar()
        if bar.maximum():
            too_wide[i] = bar.maximum()
    assert too_wide == {}
