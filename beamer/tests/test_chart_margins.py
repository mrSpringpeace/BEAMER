"""Nadpisy a popisky grafů se vejdou do obrázku při jakémkoli počtu grafů a výšce."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication

from beamer.analysis import reserves_along_beam
from beamer.gui import plots
from beamer.model import Load
from beamer.settings import SETTINGS
from beamer.solver import solve_beam
from beamer.tests.test_displayed_values import _two_segments


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def beams():
    simple = _two_segments()
    simple.loads = [Load("q", "distributed", "", simple.loads[0].load_case_id, x1=0.0, x2=simple.length, q1=-1.0, q2=-1.0)]
    rich = _two_segments(Fy=1500.0, Fx=700.0)
    out = {}
    for name, state in (("simple", simple), ("rich", rich)):
        result = solve_beam(state)
        out[name] = state, result, reserves_along_beam(result, state)
    return out


def _check(canvas):
    canvas.draw()
    renderer = canvas.get_renderer()
    figure = canvas.fig.bbox
    axes = [ax for ax in canvas.fig.axes if ax.axison]
    assert axes
    above = None
    for ax in axes:
        title = next(t for t in (ax._left_title, ax.title) if t.get_text())
        texts = [title, *[t for t in ax.texts if t.get_text()]]
        for text in texts:
            box = text.get_window_extent(renderer)
            assert box.y1 <= figure.y1 and box.y0 >= figure.y0, text.get_text()
            if above is not None:
                assert box.y1 <= above, f"{text.get_text()} zasahuje do grafu nad ním"
        above = ax.get_window_extent(renderer).y0
    label = axes[-1].xaxis.label.get_window_extent(renderer)
    assert axes[-1].get_xlabel() and label.y0 >= figure.y0


@pytest.mark.parametrize("height", [0, 1400])
@pytest.mark.parametrize("deform", [True, False])
@pytest.mark.parametrize("beam", ["simple", "rich"])
@pytest.mark.parametrize("kind", ["forces", "stress"])
def test_titles_and_labels_fit(app, beams, monkeypatch, kind, beam, deform, height):
    monkeypatch.setattr(SETTINGS, "vvu_combined", False)
    monkeypatch.setattr(SETTINGS, "vvu_show_deform", deform)
    state, result, reserves = beams[beam]
    if kind == "forces":
        canvas = plots.BeamDiagramCanvas()
        canvas.plot(state, result)
    else:
        canvas = plots.StressAlongCanvas()
        canvas.plot(reserves)
    canvas.resize(700, max(height, canvas.minimumHeight()))
    canvas.show()
    app.processEvents()
    _check(canvas)
    canvas.close()
