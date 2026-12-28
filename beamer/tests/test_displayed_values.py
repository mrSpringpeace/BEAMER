"""Zobrazené hodnoty musí odpovídat správné straně skoku a rozhraní úseků."""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from beamer.analysis import (
    assess_reserve_station, beam_column_check, buckling_check,
    critical_per_part, curve_points, envelope_over_combinations, load_case_summary, reserves_along_beam,
    values_at_x_multi,
)
from beamer.defaults import create_default_state
from beamer.model import (
    CrossSectionDef, Load, Property, SectionSegment,
)
from beamer.report import build_report
from beamer.solver import solve_beam

STRONG = {"h": 120, "tw": 5, "bf1": 80, "tf1": 8, "bf2": 80, "tf2": 8}
WEAK = {"h": 80, "tw": 3, "bf1": 60, "tf1": 5, "bf2": 60, "tf2": 5}


def _two_segments(load_x=800.0, **force):
    """Prostý nosník 2 m, rozhraní x=1200, q=−1 N/mm a síla −5 kN."""
    state = create_default_state()
    state.section_segments = [
        SectionSegment(0, 1200, CrossSectionDef("i_section", dict(STRONG)),
                       material_id="mat_al2024"),
        SectionSegment(1200, 2000, CrossSectionDef("i_section", dict(WEAK)),
                       material_id="mat_al2024"),
    ]
    state.loads.append(
        Load("p", "point_force", "P", "lc_1", x=load_x, Fz=-5000.0, **force))
    return state


def _overhang():
    """Převislý konec 0–500, q=−10: V vpravo od podpory = 13333,33 − 5000."""
    state = create_default_state()
    state.supports[0].x = 500.0
    state.loads[0].q1 = state.loads[0].q2 = -10.0
    return state


def _solve(state):
    result = solve_beam(state)
    assert result.is_stable
    return result, reserves_along_beam(result, state)


V_RIGHT_OF_SUPPORT = 10.0 * 2000 * 1000 / 1500 - 5000.0


def test_curve_contains_both_sides_of_shear_jump():
    result, _ = _solve(_overhang())
    curve = curve_points(result)
    assert max(p.V for p in curve) == pytest.approx(V_RIGHT_OF_SUPPORT, rel=1e-9)
    at_support = [p.V for p in curve if p.x == pytest.approx(500.0)]
    assert at_support == pytest.approx([-5000.0, V_RIGHT_OF_SUPPORT])


def test_curve_adds_nothing_without_jump():
    result, _ = _solve(create_default_state())
    assert curve_points(result) == result.points


def test_report_and_case_table_show_true_shear_maximum():
    state = _overhang()
    result, reserves = _solve(state)
    v_line = next(line for line in build_report(state, result, reserves).splitlines()
                  if line.startswith("  V : "))
    assert float(re.findall(r"-?\d+\.\d+", v_line)[1]) == pytest.approx(
        V_RIGHT_OF_SUPPORT, abs=0.01)
    columns, _ = load_case_summary(state, {"lc_1": 1.0})
    assert dict(columns)["V max [N]"] == pytest.approx(V_RIGHT_OF_SUPPORT)


def test_envelope_contains_both_sides_of_shear_jump():
    env = envelope_over_combinations(_overhang())
    assert max(env.V_max) == pytest.approx(V_RIGHT_OF_SUPPORT)
    assert len(env.xv) == len(env.V_max) == len(env.N_min)


def test_each_segment_gets_reserve_from_its_own_side_of_interface():
    state = _two_segments()
    _, reserves = _solve(state)
    strong, weak = (part["crit"] for part in critical_per_part(state, reserves))
    # silný úsek: M(800) = 2,88 kN·m; slabý: M(1200) = 2,08 kN·m
    assert strong.x == pytest.approx(800.0)
    assert strong.RF == pytest.approx(345 / (2.88e6 * 60 / 4489600), rel=1e-3)
    assert weak.x == pytest.approx(1200.0)
    assert weak.RF == pytest.approx(345 / (2.08e6 * 40 / 930750), rel=1e-3)


def test_public_reserve_stations_stay_unique_and_governing():
    _, reserves = _solve(_two_segments())
    xs = [r.x for r in reserves]
    assert xs == sorted(set(xs))
    for item in reserves:
        assert all(item.RF <= other.RF for other in item.other_sides)


def test_interface_values_use_forces_of_their_own_side():
    state = _two_segments(load_x=1200.0)
    result, _ = _solve(state)
    left, right = values_at_x_multi(result, state, 1200.0)
    assert (left["seg_side"], right["seg_side"]) == ("vlevo", "vpravo")
    assert left["V"] == pytest.approx(1800.0)
    assert right["V"] == pytest.approx(-3200.0)


@pytest.mark.parametrize("state", [
    _two_segments(), _two_segments(Fy=1500.0), _two_segments(load_x=1200.0),
], ids=["planar", "biaxial", "load-at-interface"])
def test_station_assessment_equals_governing_reserve(state):
    result, reserves = _solve(state)
    for part in critical_per_part(state, reserves):
        station = assess_reserve_station(result, state, part["crit"])
        assert station["RF"] == pytest.approx(part["crit"].RF, rel=1e-9)
        assert station["mises_max"] == pytest.approx(part["crit"].mises_max, rel=1e-9)


def test_station_assessment_includes_temperature_for_composite():
    state = create_default_state()
    state.sections = [CrossSectionDef("rectangle", {"b": 20, "h": 20}, id=i)
                      for i in ("s1", "s2")]
    state.properties = [Property("pid", 1, composite_parts=[
        {"section_id": "s1", "material_id": "mat_al2024", "dy": 0, "dz": 10, "angle": 0},
        {"section_id": "s2", "material_id": "mat_4130", "dy": 0, "dz": -10, "angle": 0},
    ])]
    state.section_segments[0].property_id = "pid"
    state.loads.append(Load("t", "thermal", "T", "lc_1", x1=0, x2=2000, dT=60.0))
    result, reserves = _solve(state)
    crit = min(reserves, key=lambda r: r.RF)
    assert assess_reserve_station(result, state, crit)["RF"] == pytest.approx(crit.RF)


def _compressed_first_segment():
    """Osová síla −4 kN působí na rozhraní: tlačený je jen první úsek."""
    state = _two_segments()
    state.loads.append(
        Load("a", "point_force", "N", "lc_1", x=1200.0, Fx=-4000.0))
    return state


@pytest.mark.parametrize("use_envelope", [False, True])
def test_buckling_ignores_axial_force_of_neighbouring_segment(use_envelope):
    state = _compressed_first_segment()
    result, _ = _solve(state)
    env = envelope_over_combinations(state) if use_envelope else None
    rows = buckling_check(state, result, env=env).rows
    assert [(row["seg"], round(row["N"])) for row in rows] == [(0, -4000)]


def test_beam_column_ignores_axial_force_of_neighbouring_segment():
    state = _compressed_first_segment()
    result, _ = _solve(state)
    rows = beam_column_check(state, result).rows
    assert [(row["seg"], round(row["N"])) for row in rows] == [(0, -4000)]


def test_reserves_in_gap_between_segments_belong_to_no_segment():
    state = _two_segments()
    state.section_segments[1].x1 = 1400.0
    _, reserves = _solve(state)
    for part in critical_per_part(state, reserves):
        assert part["x1"] - 1e-6 <= part["crit"].x <= part["x2"] + 1e-6


def _render(state, selection):
    """Spustí skutečné vykreslení karty Průřez a vrátí předané posouzení."""
    pytest.importorskip("PySide6")
    from beamer.gui.main_window import MainWindow

    shown = {}
    result, reserves = _solve(state)
    window = SimpleNamespace(
        state=state, result=result, reserves=reserves,
        _parts_crit=critical_per_part(state, reserves),
        part_sel=SimpleNamespace(currentData=lambda: selection),
        section_canvas=SimpleNamespace(plot=lambda sec: shown.update(section=sec)),
        stress_canvas=SimpleNamespace(
            plot=lambda sec, N, V, M, Mk, **kw: shown.update(V=V, M=M, **kw)),
        results_panel=SimpleNamespace(
            set_section=lambda sec, title, assess: shown.update(assess=assess)),
    )
    MainWindow._render_selected_part(window)
    return shown, window._parts_crit


@pytest.mark.parametrize("force", [{}, {"Fy": 1500.0}], ids=["planar", "biaxial"])
@pytest.mark.parametrize("index", [0, 1])
def test_section_tab_shows_same_reserve_as_reserve_plot(index, force):
    shown, parts = _render(_two_segments(**force), ("seg", index))
    assert shown["assess"]["RF"] == pytest.approx(parts[index]["crit"].RF)


def test_section_tab_control_point_uses_chosen_side():
    shown, _ = _render(_two_segments(load_x=1200.0), ("cp", 1200.0, 1))
    assert shown["V"] == pytest.approx(-3200.0)
    assert shown["section"].A == pytest.approx(810.0)
