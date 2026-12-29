"""Karty Výsledky a Průřez ve skutečném okně: výběr místa, zneplatnění, schránka."""
from __future__ import annotations

import copy
import os

import pytest

from beamer.analysis import reserves_along_beam
from beamer.model import ControlPoint
from beamer.report import build_report
from beamer.settings import SETTINGS, Settings
from beamer.solver import solve_beam
from beamer.tests.test_displayed_values import _two_segments


@pytest.fixture(scope="module")
def solved():
    out = {}
    for name, force in (("planar", {}), ("biaxial", {"Fy": 1500.0})):
        state = _two_segments(**force)
        state.control_points = [ControlPoint("k", 1200.0, "spoj")]
        result = solve_beam(state)
        out[name] = (state, result, reserves_along_beam(result, state))
    return out


@pytest.fixture(scope="module")
def shared_window():
    pytest.importorskip("PySide6")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from beamer.gui.main_window import MainWindow
    patch = pytest.MonkeyPatch()
    patch.setattr(Settings, "save", lambda self: None)
    for name, value in (("language", "cs"), ("number_format", "fixed"), ("decimals", 2),
                        ("results_full", False), ("section_props", False)):
        patch.setattr(SETTINGS, name, value)
    patch.setattr(MainWindow, "compute", lambda self: None)
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    yield window
    window._modified = False
    window._confirm_discard = lambda: True
    window.close()
    window.deleteLater()
    app.processEvents()
    patch.undo()


@pytest.fixture
def show(shared_window, solved):
    def _show(name="planar"):
        state, result, reserves = solved[name]
        w = shared_window
        w.overview_panel.btn_overview.setChecked(True)
        w._load_state(copy.deepcopy(state))
        w._on_compute_done(result, reserves)
        return w
    return _show


def _texts(w):
    return w.overview_panel.text.toPlainText(), w.section_panel.text.toPlainText()


def _choose(w, key):
    cb = w.section_panel.place_cb
    i = next(i for i in range(cb.count()) if tuple(cb.itemData(i)) == key)
    cb.setCurrentIndex(i)
    cb.activated.emit(i)


@pytest.mark.parametrize("name", ["planar", "biaxial"])
def test_section_card_opens_on_governing_section_of_whole_beam(show, name):
    w = show(name)
    worst = min(w.reserves, key=lambda r: r.RF)
    assert w.section_panel.rf_value.text() == f"RF {worst.RF:.2f}"
    assert "nejhorší místo nosníku" in w.section_panel.rf_text.text()


@pytest.mark.parametrize("name", ["planar", "biaxial"])
@pytest.mark.parametrize("index", [0, 1])
def test_segment_choice_shows_same_reserve_as_plot(show, name, index):
    w = show(name)
    _choose(w, ("seg", index))
    assert w.section_panel.rf_value.text() == f"RF {w._parts_crit[index]['crit'].RF:.2f}"


def test_control_point_choice_uses_its_segment(show):
    w = show()
    _choose(w, ("cp", 1200.0, 0))
    assert w.section_panel._place.d["seg_side"] == "vlevo"
    _choose(w, ("cp", 1200.0, 1))
    assert w.section_panel._place.d["seg_side"] == "vpravo"
    assert w.section_panel._place.d["section"].A == pytest.approx(810.0)


def test_both_cards_share_one_place(show):
    w = show()
    w.overview_panel.picker.x_spin.setValue(800.0)
    assert w.section_panel.picker.x_spin.value() == 800.0
    assert "x = 800 mm" in w.section_panel.rf_text.text()
    assert w.section_panel.place_cb.currentText().startswith("Zadané místo")
    w.section_panel.picker.sides["vpravo"].click()
    assert w.section_panel._place.d["V"] == pytest.approx(-1800.0)
    assert w.overview_panel.picker.sides["vpravo"].isChecked()
    w.overview_panel.btn_section.click()
    assert w.center_tabs.currentWidget() is w._section_tab


def test_full_protocol_is_unchanged_report(show):
    w = show()
    w.overview_panel.btn_full.click()
    expected = build_report(w.state, w.result, w.reserves)
    assert w.overview_panel.text.toPlainText().endswith(expected[200:])


def test_input_change_removes_old_values_everywhere(show):
    w = show()
    w.state.loads[-1].Fz = -9000.0
    w._on_input_changed()
    for toggle in (w._on_vvu_combined, w._on_vvu_deform):
        toggle(True)
        toggle(False)
    w.overview_panel.btn_full.click()
    w.overview_panel.btn_overview.click()
    w._on_display_settings()
    overview, section = _texts(w)
    assert overview.strip() == section.strip() == "(stiskněte Spočítat)"
    assert w.section_panel.rf_value.text() == "RF —"
    assert not w.overview_panel.btn_copy.isEnabled()
    assert not w.section_panel.picker.isEnabled()
    for canvas in (w.beam_canvas, w.margin_canvas, w.stress_along_canvas,
                   w.section_panel.stress_canvas):
        assert not any(ax.lines for ax in canvas.fig.axes)
    assert w.places_panel.table.rowCount() == 0
    assert not w.places_panel.btn_copy.isEnabled()


def test_manual_place_survives_recalculation_and_new_project_resets_it(show, solved):
    w = show()
    w.overview_panel.picker.x_spin.setValue(500.0)
    w._on_input_changed()
    w._on_compute_done(*solved["planar"][1:])
    assert w.section_panel._place.x == 500.0
    assert show().section_panel._place.key == ("crit",)


def test_unstable_beam_shows_reason_not_zero(show):
    w = show()
    w.state.supports.clear()
    w._on_input_changed()
    result = solve_beam(w.state)
    w._on_compute_done(result, [])
    overview, section = _texts(w)
    assert "Nestabilní" in overview and "Nestabilní" in section
    assert w.section_panel.rf_value.text() == "RF —"


def test_clipboard_gets_plain_text_with_decimal_point(show):
    from PySide6.QtWidgets import QApplication

    text = show().overview_panel.text
    text.selectAll()
    data = text.createMimeDataFromSelection()
    assert data.hasText() and not data.hasHtml()
    assert "V max\t4000.00\tN\t0" in data.text().split("\n")
    text.copy_all()
    assert QApplication.clipboard().text() == data.text()
    assert "\u2029" not in data.text()


@pytest.mark.parametrize("name", ["planar", "biaxial"])
def test_stress_chart_legend_contains_every_value_of_text(show, name):
    w = show(name)
    rows = {r.split("\t")[0]: r.split("\t") for r in
            w.section_panel.text.toPlainText().split("\n") if "\t" in r}
    axes = w.section_panel.stress_canvas.fig.axes
    for ax, label in zip(axes, ("σ max", "τ max", "σ_red max")):
        numbers = ax.get_title(loc="left").replace("-", "").split()
        assert rows[label][1] in numbers
    # posouzení σ_red při ohybu ve dvou rovinách je horní mez nad průběhem
    assert ("posouzení" in axes[2].get_title(loc="left")) == (name == "biaxial")


def test_rounding_noise_is_drawn_as_zero_stress(show):
    from beamer.section import CrossSection, make_I
    canvas = show().section_panel.stress_canvas
    section = CrossSection(pts_xy=make_I(120.0, 80.0, 80.0, 5.0, 8.0, 8.0)[0])
    canvas.plot(section, 0.0, -4e-9, 5e5, 0.0, assessed=(6.68, 7.6e-12, 6.68))
    sigma, tau, _ = canvas.fig.axes
    assert max(abs(sigma.lines[1].get_xdata())) > 1.0
    assert not any(tau.lines[1].get_xdata())
    assert "posouzení" not in tau.get_title(loc="left")
    assert "V=0 N" in canvas.fig._suptitle.get_text()


def test_ampersand_in_english_tab_title_is_visible(show, monkeypatch):
    w = show()
    monkeypatch.setattr(SETTINGS, "language", "en")
    w._retranslate()
    try:
        # samotné & by Qt vzal jako klávesovou zkratku a nezobrazil
        assert w.center_tabs.tabText(3) == "Cross-section && stress"
    finally:
        monkeypatch.undo()
        w._retranslate()


# ── karta Místa ──
def _cells(table, row):
    return [table.item(row, c).text() for c in range(table.columnCount())]


def _find(table, x, side=""):
    return next(r for r in range(table.rowCount()) if _cells(table, r)[:2] == [x, side])


def test_click_on_place_row_moves_all_cards(show):
    w = show()
    table = w.places_panel.table
    row = _find(table, "800", "vpravo")
    table.selectRow(row)
    table.cellClicked.emit(row, 0)
    assert w.section_panel._place.x == 800.0
    assert w.section_panel._place.d["V"] == pytest.approx(-1800.0)
    assert w.overview_panel.picker.sides["vpravo"].isChecked()


def test_chosen_place_is_marked_in_table(show):
    w = show()
    table = w.places_panel.table
    w._pick_x(800.0, "vlevo")
    assert {i.row() for i in table.selectedIndexes()} == {_find(table, "800", "vlevo")}
    w._pick_x(333.0, None)
    assert not table.selectedIndexes()


def test_places_can_be_sorted_by_reserve_and_copied(show):
    from PySide6.QtWidgets import QApplication
    w = show()
    panel = w.places_panel
    panel.btn_by_rf.click()
    worst = min(w.reserves, key=lambda r: r.RF)
    assert f"{worst.RF:.2f}" in {_cells(panel.table, r)[2] for r in (0, 1)}
    panel.btn_copy.click()
    lines = QApplication.clipboard().text().split("\n")
    assert lines[0].split("\t")[:3] == ["x [mm]", "strana", "RF"]
    assert lines[1].split("\t") == _cells(panel.table, 0)
    panel.btn_by_x.click()
    assert _cells(panel.table, 0)[0] == "0"


# ── karta Kombinace ──
@pytest.fixture
def combined(shared_window):
    from beamer.tests.test_places import _with_combinations
    w = shared_window
    state = _with_combinations()
    state.selected_active_combination_id = "k1"
    result = solve_beam(state)
    w.right_tabs.setCurrentIndex(0)
    w._load_state(state)
    w._on_compute_done(result, reserves_along_beam(result, state))
    yield w
    w.right_tabs.setCurrentIndex(0)
    _finish(w)


def _finish(w):
    from PySide6.QtWidgets import QApplication
    if w._combo_worker is not None:
        w._combo_worker.wait()
    QApplication.processEvents()


def _combo_tab(w):
    return w.right_tabs.indexOf(w.combinations_panel)


def test_combination_tab_is_offered_only_with_more_combinations(show, combined):
    assert combined.right_tabs.isTabVisible(_combo_tab(combined))
    w = show()
    assert not w.right_tabs.isTabVisible(_combo_tab(w))


def test_combinations_are_computed_when_tab_is_opened(combined):
    w = combined
    assert w._combo_worker is None and w.combinations_panel.table.rowCount() == 0
    w.right_tabs.setCurrentIndex(_combo_tab(w))
    _finish(w)
    table = w.combinations_panel.table
    assert [_cells(table, r)[0] for r in range(table.rowCount())] == ["Provoz", "Náraz"]
    assert _cells(table, 0)[1] == f"{min(r.RF for r in w.reserves):.2f}"
    assert {i.row() for i in table.selectedIndexes()} == {0}


def test_click_on_combination_shows_it_and_keeps_table(combined):
    w = combined
    w.right_tabs.setCurrentIndex(_combo_tab(w))
    _finish(w)
    w._pick_x(100.0, None)
    w.combinations_panel.table.cellClicked.emit(1, 0)
    assert w.state.selected_active_combination_id == "k2"
    assert w.combinations_panel.table.rowCount() == 2
    result = solve_beam(w.state)
    w._on_compute_done(result, reserves_along_beam(result, w.state))
    assert w._combo_worker is None                      # nic se nepočítá znovu
    assert w.section_panel._place.key == ("crit",)
    assert {i.row() for i in w.combinations_panel.table.selectedIndexes()} == {1}


def test_input_change_discards_combinations_even_while_computing(combined):
    w = combined
    w.right_tabs.setCurrentIndex(_combo_tab(w))
    w._on_input_changed()                               # výpočet kombinací ještě běží
    _finish(w)
    assert w.combinations_panel.table.rowCount() == 0
    result = solve_beam(w.state)
    w._on_compute_done(result, reserves_along_beam(result, w.state))
    _finish(w)
    assert w.combinations_panel.table.rowCount() == 2
    w.rf_basis_cb.setCurrentIndex(w.rf_basis_cb.findData("ultimate"))
    _finish(w)
    _finish(w)
    assert _cells(w.combinations_panel.table, 0)[1] == f"{min(r.RF for r in w.reserves):.2f}"


def test_section_properties_are_optional(show):
    w = show()
    assert "Iy\t" not in _texts(w)[1]
    w.section_panel.props_cb.setChecked(True)
    assert "Iy\t" in _texts(w)[1]
    w.section_panel.props_cb.setChecked(False)


# ── klikání do grafů ──
def _on_screen(canvas):
    """Zobrazí okno i kartu s grafem, aby měl skutečnou velikost."""
    from PySide6.QtWidgets import QApplication, QTabWidget
    window = canvas.window()
    window.showNormal()
    window.setGeometry(0, 0, 1500, 950)
    parent = canvas.parentWidget()
    while parent is not None:
        if isinstance(parent, QTabWidget):
            page = next(i for i in range(parent.count())
                        if parent.widget(i).isAncestorOf(canvas))
            parent.setCurrentIndex(page)
        parent = parent.parentWidget()
    for _ in range(3):
        QApplication.processEvents()
    canvas.draw()


def _click(canvas, x, axis=0):
    """Skutečný klik myší v místě x [mm] v dané ose grafu."""
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    _on_screen(canvas)
    ax = canvas.fig.axes[axis]
    px, _ = ax.transData.transform((x, 0.0))
    _, py = ax.transAxes.transform((0.0, 0.5))
    ratio = canvas.device_pixel_ratio
    QTest.mouseClick(canvas, Qt.LeftButton, Qt.NoModifier,
                     QPoint(round(px / ratio), round(canvas.height() - py / ratio)))


def _place_canvases(w):
    return [w.schema_canvas, w.beam_canvas, w.stress_along_canvas, w.margin_canvas,
            w.section_panel.strip]


@pytest.mark.parametrize("index", range(5))
def test_click_in_any_chart_selects_place_on_both_cards(show, index):
    w = show()
    _on_screen(_place_canvases(w)[index])
    tabs = w.center_tabs.currentIndex(), w.right_tabs.currentIndex()
    _click(_place_canvases(w)[index], 803.0)
    assert w.section_panel._place.x == 800.0
    # na skoku horší strana: vlevo od síly je větší V, tedy nižší RF
    sides = w.section_panel._place.sides
    assert w.section_panel._place.d["RF"] == pytest.approx(min(d["RF"] for d in sides), rel=1e-8)
    assert w.overview_panel.picker.x_spin.value() == 800.0
    assert all(c.place_x == 800.0 for c in _place_canvases(w))
    # klik nepřepíná kartu
    assert (w.center_tabs.currentIndex(), w.right_tabs.currentIndex()) == tabs


def test_click_works_in_combined_chart(show):
    w = show()
    w._on_vvu_combined(True)
    try:
        _click(w.beam_canvas, 500.0, axis=-1)
        to_x = w.beam_canvas.fig.axes[-1].transData.inverted().transform
        pixel = to_x((1, 0))[0] - to_x((0, 0))[0]           # přesněji než na bod kliknout nejde
        assert w.section_panel._place.x == pytest.approx(500.0, abs=pixel + 0.5)
    finally:
        w._on_vvu_combined(False)


def test_axonometry_ignores_clicks_and_shows_no_line(show):
    w = show()
    w.schema_axo_cb.setChecked(True)
    try:
        assert w.schema_canvas.place_x is None
        _click(w.schema_canvas, 800.0)
        assert w.section_panel._place.key == ("crit",)
    finally:
        w.schema_axo_cb.setChecked(False)
    assert w.schema_canvas.place_x == w.section_panel._place.x


def test_outdated_result_cannot_be_clicked(show):
    w = show()
    w._on_input_changed()
    assert all(c.place_x is None for c in _place_canvases(w))
    _click(w.schema_canvas, 500.0)
    assert w.section_panel._place is None and w._place_key == ("crit",)


def test_place_line_never_reaches_exported_pictures(show):
    import io
    w = show()

    def picture(canvas):
        buf = io.BytesIO()
        canvas.fig.savefig(buf, format="png", dpi=60)
        return buf.getvalue()
    before = [picture(c) for c in _place_canvases(w)[:4]]
    w._pick_x(500.0, None)
    assert [picture(c) for c in _place_canvases(w)[:4]] == before


def test_place_line_is_painted_at_chosen_x(show):
    w = show()
    canvas = w.schema_canvas
    _on_screen(canvas)
    canvas.set_place(None)
    clean = canvas.grab().toImage()
    canvas.set_place(500.0)
    marked = canvas.grab().toImage()
    changed = {x for x in range(clean.width()) for y in range(clean.height())
               if clean.pixel(x, y) != marked.pixel(x, y)}
    px = canvas.fig.axes[0].transData.transform((500.0, 0.0))[0]
    assert min(changed) <= round(px) + 1 and min(changed) >= round(px) - 2


def test_strip_leaves_gap_for_segment_without_assessment(show):
    import numpy as np
    w = show()
    parts = [dict(p) for p in w._parts_crit]
    parts[0]["crit"] = None
    w.section_panel.strip.plot([r for r in w.reserves if r.x > 1200.0], parts)
    y = w.section_panel.strip.fig.axes[0].lines[0].get_ydata()
    assert np.isnan(y[0])
