"""Popisky schématu se nepřekrývají ani u složitého nosníku; extrémy jsou v legendě."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication

from beamer.defaults import create_default_state
from beamer.gui.plots import BeamDiagramCanvas, MarginCanvas, SchemaCanvas
from beamer.gui.schema_labels import load_codes, place_rows
from beamer.model import (ControlPoint, CrossSectionDef, Hinge, Load, SectionSegment,
                          Support)
from beamer.settings import SETTINGS
from beamer.solver import solve_beam

I_SECTION = {"h": 120, "tw": 5, "bf1": 80, "tf1": 8, "bf2": 80, "tf2": 8}


@pytest.fixture(scope="module", autouse=True)
def app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    for name, value in (("language", "cs"), ("number_format", "fixed"), ("decimals", 2),
                        ("vvu_show_deform", True)):
        monkeypatch.setattr(SETTINGS, name, value)


@pytest.fixture(scope="module")
def crowded():
    """Šest úseků, čtyři podpory a patnáct zatížení, většina kolem x = 900 a 2450."""
    st = create_default_state()
    edges = [0, 600, 900, 1700, 2400, 2600, 3600]
    st.section_segments = [
        SectionSegment(a, b, CrossSectionDef("i_section", dict(I_SECTION)),
                       material_id="mat_al2024") for a, b in zip(edges, edges[1:])]
    st.length = 3600.0
    st.supports = [Support("a", 0, "pin", 0), Support("b", 900, "roller", 0),
                   Support("c", 1000, "roller", 0), Support("d", 3000, "roller", 0)]
    st.hinges = [Hinge("h", 1700)]
    st.control_points = [ControlPoint("k1", 850.0, "závěs křídla"), ControlPoint("k2", 950.0, "vzpěra")]
    st.loads = [Load("q1", "distributed", "", "lc_1", x2=2400, q1=-2, q2=-1.2),
                Load("q2", "distributed", "", "lc_1", x1=1200, x2=3600, q1=-0.5, q2=-3)]
    st.loads += [Load(f"f{x}", "point_force", "", "lc_1", x=x, Fz=f, Fy=fy)
                 for x, f, fy in ((300, -1500, 0), (350, -820, 300), (400, 900, 0),
                                  (860, -4000, -250), (930, -2500, 0), (1300, -60, 0),
                                  (2400, -3500, 0), (2450, -3300, 120), (3600, -700, 0))]
    st.loads += [Load("m1", "moment", "", "lc_1", x=880, My=250000),
                 Load("m2", "moment", "", "lc_1", x=2500, My=-125000),
                 Load("t", "torsion", "", "lc_1", x=2550, Mx=80000),
                 Load("dt", "thermal", "", "lc_1", x1=1700, x2=2600, dT=35)]
    return st, solve_beam(st)


def _overlaps(canvas):
    renderer = canvas.get_renderer()
    boxes = [(t.get_text(), t.get_window_extent(renderer)) for t in canvas.fig.axes[0].texts
             if t.get_text()]
    return [(a, b) for i, (a, p) in enumerate(boxes) for b, q in boxes[i + 1:]
            if min(p.x1, q.x1) - max(p.x0, q.x0) > 1 and min(p.y1, q.y1) - max(p.y0, q.y0) > 1]


@pytest.mark.parametrize("size", [(1100, 420), (700, 300), (700, 210), (440, 220)])
def test_schema_labels_never_overlap(crowded, size):
    canvas = SchemaCanvas()
    canvas.resize(*size)
    canvas.show()
    canvas.plot(*crowded)
    assert _overlaps(canvas) == []
    canvas.resize(size[0] - 60, size[1])        # po změně okna se rozmístí znovu
    QApplication.processEvents()
    assert _overlaps(canvas) == []


def test_schema_shows_full_values_when_there_is_room_and_codes_when_not(crowded):
    canvas = SchemaCanvas()
    canvas.show()
    wanted = []
    canvas.height_wanted.connect(wanted.append)
    canvas.resize(700, 170)
    canvas.plot(*crowded)
    texts = [t.get_text() for t in canvas.fig.axes[0].texts]
    assert "F1" in texts and "F1  -1500 N" not in texts
    canvas.resize(700, wanted[-1])
    QApplication.processEvents()
    texts = [t.get_text() for t in canvas.fig.axes[0].texts]
    assert "F1  -1500 N" in texts and "F2  Fz=-820, Fy=300 N" in texts


def test_labels_stay_at_their_place_when_alone():
    assert place_rows([10.0, 50.0], [8.0, 8.0], 0.0, 100.0, 1.0, 5.0) == [(0, 10.0), (0, 50.0)]


def test_close_labels_use_second_row_instead_of_long_shift():
    spots = place_rows([50.0, 52.0], [20.0, 20.0], 0.0, 100.0, 1.0, 5.0)
    assert [row for row, _ in spots] == [0, 1]


def test_load_list_uses_codes_of_schema(crowded):
    from beamer.gui.widgets import InputPanel
    state = crowded[0]
    codes = load_codes(state.loads)
    assert [codes.get(id(ld)) for ld in state.loads[:4]] == ["q1", "q2", "F1", "F2"]
    assert InputPanel(state)._load_title(state.loads[2]).startswith("F1 · ")


@pytest.mark.parametrize("combined", [False, True])
def test_extremes_are_in_legend_not_on_curve(crowded, combined):
    _, result = crowded
    canvas = BeamDiagramCanvas()
    canvas.combined = combined
    canvas.plot(*crowded)
    if combined:
        texts = [t.get_text() for t in canvas.fig.legends[0].get_texts()]
    else:
        texts = [t.get_text() for ax in canvas.fig.axes for t in ax.texts]
        assert all(t.xycoords == "axes fraction" for ax in canvas.fig.axes for t in ax.texts)
    top = max(result.points, key=lambda p: p.M)
    assert any(f"▲ max {top.M:.2f} (x = {top.x:.0f})" in t for t in texts)


def test_minimum_reserve_is_in_legend():
    from beamer.analysis import reserves_along_beam
    state = create_default_state()
    reserves = reserves_along_beam(solve_beam(state), state)
    canvas = MarginCanvas()
    canvas.plot(reserves)
    lowest = min(r.RF_yield for r in reserves)
    assert any(f"▼ min {lowest:.2f}" in t.get_text() for t in canvas.fig.legends[0].get_texts())
