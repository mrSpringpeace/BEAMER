"""Texty karet Výsledky a Průřez: hodnoty, strany skoku, výběr místa, kopírování."""
from __future__ import annotations

import pytest

from beamer import result_text as rt
from beamer.analysis import (critical_per_part, reserves_along_beam,
                             station_sides, values_at_x_multi)
from beamer.defaults import create_default_state
from beamer.model import ControlPoint, CrossSectionDef, Load
from beamer.settings import SETTINGS
from beamer.solver import solve_beam
from beamer.tests.test_displayed_values import _two_segments


@pytest.fixture(autouse=True)
def _czech_fixed(monkeypatch):
    monkeypatch.setattr(SETTINGS, "language", "cs")
    monkeypatch.setattr(SETTINGS, "number_format", "fixed")
    monkeypatch.setattr(SETTINGS, "decimals", 2)


def _ctx(state):
    result = solve_beam(state)
    reserves = reserves_along_beam(result, state)
    parts = critical_per_part(state, reserves) if result.is_stable else []
    return state, result, reserves, parts


@pytest.fixture(scope="module")
def two():
    """Společný nosník: dva úseky, síla v x=800, rozhraní v x=1200."""
    return _ctx(_two_segments())


def _row(rows, label):
    return next(r for r in rows if r and r[0] == label)


def _overview(ctx, place=("crit",)):
    return rt.overview_rows(*ctx, rt.resolve_place(place, *ctx))


# ── hodnoty na stranách ──
@pytest.mark.parametrize("x, V", [(799.9, 3200.1), (800.1, -1800.1), (800.4, -1800.4)])
def test_values_next_to_force_are_not_averaged_over_jump(two, x, V):
    state, result, _, _ = two
    assert values_at_x_multi(result, state, x)[0]["V"] == pytest.approx(V)
    assert station_sides(result, state, x)[0]["V"] == pytest.approx(V)


def test_force_inside_segment_has_two_sides(two):
    state, result, _, _ = two
    left, right = station_sides(result, state, 800.0)
    assert (left["seg_side"], right["seg_side"]) == ("vlevo", "vpravo")
    assert (left["V"], right["V"]) == pytest.approx((3200.0, -1800.0))
    assert left["seg_index"] == right["seg_index"] == 0
    assert len(station_sides(result, state, 700.0)) == 1


def test_interface_without_force_has_two_sections(two):
    state, result, _, _ = two
    left, right = station_sides(result, state, 1200.0)
    assert [d["seg_index"] for d in (left, right)] == [0, 1]
    assert left["section"].A > right["section"].A


@pytest.mark.parametrize("force", [{}, {"Fy": 1500.0}])
def test_every_reserve_station_agrees_with_its_side(force):
    state, result, reserves, _ = _ctx(_two_segments(**force))
    for r in reserves[::7] + [min(reserves, key=lambda q: q.RF)]:
        rf = min(d["RF"] for d in station_sides(result, state, r.x))
        assert rf == pytest.approx(r.RF, rel=1e-9)


# ── výběr místa ──
def test_default_place_is_lowest_reserve_of_whole_beam(two):
    ctx = two
    place = rt.resolve_place(("crit",), *ctx)
    assert place.d["RF"] == pytest.approx(min(r.RF for r in ctx[2]))
    assert place.d["seg_index"] == 1 and place.x == 1200.0
    assert place.governing


def test_segment_place_keeps_its_own_side_of_interface(two):
    ctx = two
    for i in (0, 1):
        place = rt.resolve_place(("seg", i), *ctx)
        assert place.d["seg_index"] == i
        assert place.d["RF"] == pytest.approx(ctx[3][i]["crit"].RF)


def test_manual_place_picks_worse_side_and_can_be_switched(two):
    ctx = two
    worse = rt.resolve_place(("x", 1200.0, None), *ctx)
    assert worse.d["seg_side"] == "vpravo"
    assert rt.resolve_place(("x", 1200.0, "vlevo"), *ctx).d["seg_side"] == "vlevo"
    # 0,1 mm přesnost: zaokrouhlené pole x najde uzel, který leží mezi desetinami
    assert rt.resolve_place(("x", 1200.04, None), *ctx).x == 1200.0


@pytest.mark.parametrize("place", [("x", 5000.0, None), ("seg", 7), ("cp", 300.0, 0)])
def test_vanished_place_falls_back_to_critical(two, place):
    ctx = two
    assert rt.resolve_place(place, *ctx).key == ("crit",)


def test_control_point_uses_chosen_segment():
    state = _two_segments()
    state.control_points = [ControlPoint("k", 1200.0, "spoj")]
    ctx = _ctx(state)
    for i in (0, 1):
        assert rt.resolve_place(("cp", 1200.0, i), *ctx).d["seg_index"] == i


def test_tie_prefers_higher_stress_then_smaller_x():
    class R:
        def __init__(self, x, rf, s):
            self.x, self.RF, self.mises_max, self.tau_max = x, rf, s, 0.0
    a, b, c = R(5, 1.0, 10), R(9, 1.0, 20), R(7, 1.0, 20)
    assert rt.governing([a, b, c]) is c


# ── přehled ──
def test_overview_reactions_and_extremes(two):
    rows = _overview(two)
    i = next(k for k, r in enumerate(rows) if r and r[0] == "REAKCE")
    assert rows[i] == ["REAKCE", "x [mm]", "Rz [N]"]
    assert rows[i + 1][1:] == ["0", "4000.00"]
    assert rows[i + 2][1:] == ["2000", "3000.00"]
    assert _row(rows, "V max") == ["V max", "4000.00", "N", "0"]
    assert _row(rows, "V min") == ["V min", "-3000.00", "N", "2000"]
    assert _row(rows, "M max") == ["M max", "2880000.00", "N·mm", "800"]
    assert "N" in _row(rows, "nulové:")[1]


def test_overview_place_shows_both_sides_only_at_jump(two):
    rows = _overview(two, ("x", 800.0, None))
    k = next(i for i, r in enumerate(rows) if r and r[0] == "V MÍSTĚ x")
    assert rows[k][1:] == ["800", "mm"] and rows[k + 1] == ["", "vlevo", "vpravo"]
    assert _row(rows[k:], "V") == ["V", "3200.00", "-1800.00", "N"]
    rows = _overview(two, ("x", 700.0, None))
    k = next(i for i, r in enumerate(rows) if r and r[0] == "V MÍSTĚ x")
    assert _row(rows[k:], "V") == ["V", "3300.00", "N"]


def test_overview_minimum_matches_reserve_scan(two):
    ctx = two
    rows = rt.overview_rows(*ctx, rt.resolve_place(("x", 100.0, None), *ctx))
    k = next(i for i, r in enumerate(rows) if r and r[0] == "CELÝ NOSNÍK")
    assert _row(rows[k:], "RF min")[1] == f"{min(r.RF for r in ctx[2]):.2f}"
    assert _row(rows[k:], "σ_red max")[1] == f"{max(r.mises_max for r in ctx[2]):.2f}"


def test_biaxial_forces_are_listed_not_hidden():
    rows = _overview(_ctx(_two_segments(Fy=1500.0)))
    assert "Ry [N]" in _row(rows, "REAKCE")
    assert float(_row(rows, "Mz min")[1]) < 0


def test_compressed_beam_keeps_buckling_reserve_in_overview(two):
    state = _two_segments()
    state.supports[1].type = "roller"
    state.loads.append(Load("n", "point_force", "N", "lc_1", x=2000.0, Fx=-20000.0))
    rows = _overview(_ctx(state))
    assert float(_row(rows, "RF vzpěr")[1]) > 0
    assert float(_row(rows, "RF tlak + ohyb")[1]) > 0
    assert not any(r and r[0] == "RF vzpěr" for r in _overview(two))


def test_unstable_beam_shows_reason_and_no_numbers():
    state = create_default_state()
    state.supports = []
    ctx = _ctx(state)
    place = rt.resolve_place(("crit",), *ctx)
    text = rt.to_text(rt.overview_rows(*ctx, place))
    assert place is None
    assert "Nestabilní" in text and "RF" not in text


def test_unavailable_assessment_gives_reason_instead_of_reserve():
    state = _two_segments()
    state.section_segments[1].sec1 = CrossSectionDef(
        "direct", {"A": 800.0, "Iy": 8e5, "Iz": 2e5, "IT": 5e3})
    ctx = _ctx(state)
    place = rt.resolve_place(("seg", 1), *ctx)
    assert place.d["seg_index"] == 1 and place.d["RF"] is None
    text = rt.to_text(rt.section_rows(state, place))
    assert "Posouzení není dostupné" in text and "RF" not in text.replace("a RF", "")
    status = rt.reserve_status(place)
    assert not status.ok and "vyhovuje" not in status.text
    # RF min platí jen pro posouzené úseky a přehled to musí říct
    whole = rt.to_text(rt.overview_rows(*ctx, place))
    assert "úsek 2: Posouzení není dostupné" in whole


# ── průřez ──
def test_section_text_has_loads_stress_and_reserve(two):
    ctx = two
    place = rt.resolve_place(("crit",), *ctx)
    rows = rt.section_rows(ctx[0], place)
    assert _row(rows, "M") == ["M", "2080000.00", "N·mm"]
    assert _row(rows, "σ_red max")[1:] == [f"{place.d['mises_max']:.2f}", "MPa"]
    assert _row(rows, "RF Re")[1] == f"{place.d['RF_yield']:.2f}"
    assert _row(rows, "RF Rm")[1] == f"{place.d['RF_ultimate']:.2f}"
    props = rt.property_rows(place.d["section"])
    assert _row(props, "Iy") == ["Iy", f"{place.d['section'].Iy:.2f}", "mm⁴"]


def test_status_says_when_section_fails():
    state = _two_segments()
    state.loads[-1].Fz = -80000.0
    ctx = _ctx(state)
    status = rt.reserve_status(rt.resolve_place(("crit",), *ctx))
    assert not status.ok and "nevyhovuje" in status.text


# ── text pro Excel ──
def test_text_uses_tabs_plain_minus_and_decimal_point():
    rows = [["V", "-1234567.50", "N"], [], ["RF", "∞"]]
    assert rt.to_text(rows) == "V\t-1234567.50\tN\n\nRF\t∞"


def test_legend_numbers_never_round_small_values_to_zero(monkeypatch):
    monkeypatch.setattr(SETTINGS, "decimal_comma", False)
    assert rt.legend_num(0.0010214, 0.0010214) == "0.00102"
    assert rt.legend_num(-0.0113, 0.0113) == "-0.0113"
    assert rt.legend_num(-0.634, 0.634) == "-0.63"           # platí místa z Nastavení
    assert rt.legend_num(1049.07, 1049.07) == "1049.07"
    assert rt.legend_num(1e-12, 1000.0) == "0.00"            # numerický šum
    assert rt.legend_num(0.0, 0.0) == "0.00"
    monkeypatch.setattr(SETTINGS, "decimal_comma", True)
    assert rt.legend_num(0.0010214, 0.0010214) == "0,00102"
    monkeypatch.setattr(SETTINGS, "number_format", "scientific")
    assert rt.legend_num(0.0010214, 0.0010214) == "1,02e-03"


def test_numbers_have_no_negative_zero_and_respect_format(monkeypatch):
    assert rt.num(-1e-9) == "0.00"
    assert rt.num(-1234567.5) == "-1234567.50"
    monkeypatch.setattr(SETTINGS, "number_format", "scientific")
    assert rt.num(-1234.0) == "-1.23e+03"


def test_influence_is_computed_once_per_section_and_sampling(two, monkeypatch):
    from beamer import analysis
    calls = []
    original = analysis.build_influence
    monkeypatch.setattr(analysis, "build_influence",
                        lambda section, n=60: calls.append(n) or original(section, n=n))
    state, result, _, _ = two
    section = result.resolver.at(300.0)
    section.__dict__.pop("_influence", None)
    first = station_sides(result, state, 300.0)[0]
    again = station_sides(result, state, 300.0)[0]
    assert len(calls) == 1 and first["RF"] == again["RF"]


def test_force_on_interface_gives_each_side_its_own_shear():
    state, result, _, _ = _ctx(_two_segments(load_x=1200.0))
    left, right = station_sides(result, state, 1200.0)
    assert right["V"] == pytest.approx(-3200.0) and left["V"] == pytest.approx(1800.0)
    assert right["section"].A == pytest.approx(810.0)


# ── klik do grafu ──
def test_click_snaps_to_characteristic_places(two):
    state, result, reserves, _ = two
    points = rt.snap_points(state, result, reserves)
    for x in (0.0, 800.0, 1200.0, 2000.0):          # podpory, síla, rozhraní
        assert rt.pick_x(x + 5.0, 8.0, points, 2000.0) == pytest.approx(x, abs=1e-9)
    w_min = min(result.points, key=lambda p: p.w).x
    assert rt.pick_x(w_min + 3.0, 8.0, points, 2000.0) == pytest.approx(w_min)


def test_click_elsewhere_is_rounded_and_kept_on_beam(two):
    points = rt.snap_points(*two[:3])
    assert rt.pick_x(503.37, 4.0, points, 2000.0) == 503.0
    assert rt.pick_x(503.37, 0.2, points, 2000.0) == pytest.approx(503.4)
    assert rt.pick_x(-40.0, 4.0, points, 2000.0) == 0.0
    assert rt.pick_x(2050.0, 4.0, points, 2000.0) == 2000.0


def test_click_prefers_nearest_place():
    assert rt.pick_x(104.0, 8.0, [100.0, 106.0], 200.0) == 106.0
