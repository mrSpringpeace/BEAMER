"""Špičky průběhů a tabulky na kartách Místa a Kombinace."""
from __future__ import annotations

import pytest

from beamer import result_text as rt
from beamer.analysis import curve_points, peaks_x, reserves_along_beam
from beamer.defaults import create_default_state
from beamer.model import ControlPoint, Load, LoadCase, LoadCombination
from beamer.settings import SETTINGS
from beamer.solver import solve_beam
from beamer.tests.test_displayed_values import _two_segments


@pytest.fixture(autouse=True)
def _czech_fixed(monkeypatch):
    monkeypatch.setattr(SETTINGS, "language", "cs")
    monkeypatch.setattr(SETTINGS, "number_format", "fixed")
    monkeypatch.setattr(SETTINGS, "decimals", 2)
    monkeypatch.setattr(SETTINGS, "decimal_comma", False)


def _force_and_torque():
    state = create_default_state()
    state.loads += [Load("f", "point_force", "F", "lc_1", x=700.0, Fz=-5000.0),
                    Load("t", "torsion", "T", "lc_1", x=1500.0, Mx=80000.0)]
    return state


# ── špičky ──
def test_only_real_peaks_are_reported():
    """Zlom sklonu (krut v x = 1500) ani šum na konstantním Mk nejsou špičky."""
    result = solve_beam(_force_and_torque())
    assert peaks_x(result, "M") == pytest.approx([700.0])
    assert peaks_x(result, "V") == pytest.approx([0.0, 2000.0])
    assert len(peaks_x(result, "Mk")) == 1
    assert peaks_x(result, "N") == []


def test_peaks_keep_support_and_field_moment():
    """Převislý konec: moment nad podporou i v poli, sestupně podle velikosti."""
    state = create_default_state()
    state.supports[1].x = 1500.0
    result = solve_beam(state)
    peaks = peaks_x(result, "M")
    assert len(peaks) == 2
    values = [max(abs(p.M) for p in curve_points(result) if abs(p.x - x) < 1e-6) for x in peaks]
    assert values == sorted(values, reverse=True)
    assert 1500.0 in peaks


def test_peak_of_smooth_curve_is_at_its_summit():
    """Vrchol paraboly je v x = 1000, ne o bod vedle; stejné místo píše i graf."""
    result = solve_beam(create_default_state())
    assert peaks_x(result, "M") == pytest.approx([1000.0])


def test_equal_peaks_are_both_kept():
    state = create_default_state()
    state.loads = [Load(f"f{x}", "point_force", "F", "lc_1", x=x, Fz=f)
                   for x, f in ((500.0, -1000.0), (1500.0, 1000.0))]
    assert sorted(peaks_x(solve_beam(state), "M")) == pytest.approx([500.0, 1500.0])


# ── tabulka míst ──
def _table(state):
    result = solve_beam(state)
    reserves = reserves_along_beam(result, state)
    return result, reserves, rt.place_table(state, result, reserves)


def test_place_table_lists_each_place_with_reason():
    state = _two_segments()
    state.control_points = [ControlPoint("k", 500.0, "spoj")]
    _, reserves, table = _table(state)
    why = {r.cells[0]: r.cells[3] for r in table.rows}
    assert "podpora 1" in why["0"]
    assert "největší M" in why["800"]
    assert why["500"] == "spoj"
    assert "rozhraní úseků" in why["1200"]
    assert all(len(r.cells) == len(table.header) for r in table.rows)
    assert min(r.rf for r in table.rows) == pytest.approx(rt.governing(reserves).RF)


def test_place_table_shows_both_sides_of_jump_only_where_they_differ():
    _, _, table = _table(_two_segments())
    sides = [(r.cells[1], r.cells[5]) for r in table.rows if r.cells[0] == "800"]
    assert sides == [("vlevo", "3200.00"), ("vpravo", "-1800.00")]
    assert [r.cells[1] for r in table.rows if r.cells[0] == "0"] == [""]


def test_lowest_reserve_is_named_only_on_its_side():
    _, reserves, table = _table(_two_segments())
    named = [r.rf for r in table.rows if "nejnižší RF" in r.cells[3]]
    assert named and all(rf == pytest.approx(rt.governing(reserves).RF) for rf in named)


def test_place_table_key_selects_the_same_place():
    state = _two_segments()
    result, reserves, table = _table(state)
    for row in table.rows:
        place = rt.resolve_place(row.key, state, result, reserves, [])
        assert rt.pos(place.x) == row.cells[0]
        assert rt.num(place.d["V"]) == row.cells[5]


def test_place_table_has_columns_only_for_acting_forces():
    _, _, planar = _table(_two_segments())
    assert planar.header[4:] == ["M [N·mm]", "V [N]"]
    _, _, torque = _table(_force_and_torque())
    assert "Mk [N·mm]" in torque.header
    _, _, biaxial = _table(_two_segments(Fy=1500.0))
    assert {"Vy [N]", "Mz [N·mm]"} <= set(biaxial.header)


def test_place_table_sorted_by_reserve_keeps_sides_together():
    _, _, table = _table(_two_segments())
    rows = rt.sorted_by_reserve(table.rows)
    assert rows[0].rf == min(r.rf for r in table.rows) or rows[1].rf == min(r.rf for r in table.rows)
    xs = [r.key[1] for r in rows]
    assert all(xs.count(x) == 1 or abs(xs.index(x) - (len(xs) - 1 - xs[::-1].index(x))) == 1
               for x in xs)


def test_place_table_without_result_is_empty():
    state = create_default_state()
    state.supports.clear()
    assert rt.place_table(state, None, []).rows == []
    assert rt.place_table(state, solve_beam(state), []).rows == []


def test_warping_rate_is_listed_for_vlasov():
    state = _force_and_torque()
    state.torsion_theory = "vlasov"
    result = solve_beam(state)
    reserves = reserves_along_beam(result, state)
    place = rt.resolve_place(("x", 1000.0, None), state, result, reserves, [])
    row = next(r for r in rt.overview_rows(state, result, reserves, [], place)
               if r and r[0] == "θ' (deplanace)")
    assert row[-1] == "1/mm" and float(row[1]) == pytest.approx(place.d["warping_rate"], rel=0.01)


# ── kombinace ──
def _with_combinations():
    state = _two_segments()
    state.load_cases = [LoadCase("lc_1", "A"), LoadCase("lc_2", "B")]
    state.loads.append(Load("extra", "point_force", "F", "lc_2", x=400.0, Fz=-2000.0))
    state.load_combinations = [LoadCombination("k1", "Provoz", {"lc_1": 1.0, "lc_2": 0.0}),
                               LoadCombination("k2", "Náraz", {"lc_1": 1.5, "lc_2": 1.0})]
    return state


def test_combination_table_matches_each_combination_shown_alone():
    state = _with_combinations()
    summaries = [rt.summarize_combination(state, c) for c in state.load_combinations]
    table = rt.combination_table(summaries)
    for comb, row in zip(state.load_combinations, table.rows):
        state.selected_active_combination_id = comb.id
        result = solve_beam(state)
        worst = rt.governing(reserves_along_beam(result, state))
        points = curve_points(result)
        assert row.key == (comb.id,)
        assert row.rf == pytest.approx(worst.RF)
        assert row.cells[:4] == [comb.name, rt.num(worst.RF), rt.pos(worst.x), "Re"]
        assert row.cells[4] == rt.num(max(p.M for p in points))
        assert row.cells[6] == rt.num(max(abs(p.V) for p in points))
    assert table.rows[1].rf < table.rows[0].rf


def test_combination_table_shows_buckling_only_for_compressed_beam():
    state = _with_combinations()
    assert not any("vzpěr" in h for h in rt.combination_table(
        [rt.summarize_combination(state, c) for c in state.load_combinations]).header)
    state.loads.append(Load("n", "point_force", "N", "lc_2", x=2000.0, Fx=-20000.0))
    table = rt.combination_table([rt.summarize_combination(state, c)
                                  for c in state.load_combinations])
    column = next(i for i, h in enumerate(table.header) if "vzpěr" in h)
    assert table.rows[0].cells[column] == "—"
    assert float(table.rows[1].cells[column]) > 0


def test_unstable_combination_has_no_numbers():
    state = _with_combinations()
    state.supports.clear()
    row = rt.combination_table([rt.summarize_combination(state, state.load_combinations[0])]).rows[0]
    assert row.rf is None and "Nestabilní" in row.cells[-1]
    assert not any(c.replace(".", "").isdigit() for c in row.cells[1:-1])
