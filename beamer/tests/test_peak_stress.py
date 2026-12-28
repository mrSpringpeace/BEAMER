"""Špičky napětí proti vzorcům a shoda posouzení s diagramem napětí."""
from __future__ import annotations

import math

import pytest

from beamer.analysis import build_influence, max_stresses_fast, reserves_along_beam
from beamer.analysis import assess_reserve_station, stress_profile
from beamer.section import CrossSection, make_circle, make_I, make_rect
from beamer.solver import solve_beam
from beamer.tests.test_displayed_values import _two_segments

H, B, TW, TF = 120.0, 80.0, 5.0, 8.0


def _ring(y1, z1, y2, z2):
    return [(y1, z1), (y2, z1), (y2, z2), (y1, z2)]


def _i_section():
    return CrossSection(pts_xy=make_I(H, B, B, TW, TF, TF)[0])


def _peaks(section, n=50, **forces):
    f = {"N": 0.0, "V": 0.0, "M": 0.0, "Mk": 0.0, **forces}
    return max_stresses_fast(build_influence(section, n=n), f.pop("N"), f.pop("V"),
                             f.pop("M"), f.pop("Mk"), **f)


@pytest.mark.parametrize("z", [59.0, 52.0, 51.0, 13.7, 0.0, -20.0, -53.0])
def test_first_moment_of_i_section_is_exact(z):
    web = H/2 - TF
    if abs(z) >= web:
        expected = B*((H/2)**2 - z*z)/2
    else:
        expected = B*((H/2)**2 - web**2)/2 + TW*(web**2 - z*z)/2
    assert _i_section().Q_at(z) == pytest.approx(expected, rel=1e-9)


def test_first_moments_of_section_with_hole_are_exact():
    box = CrossSection(bodies=[(_ring(0, 0, 60, 100), [_ring(6, 4, 54, 96)])])
    assert box.Q_at(0.0) == pytest.approx((60*50**2 - 48*46**2)/2, rel=1e-9)
    assert box.Q_Vy_at_y(0.0) == pytest.approx((100*30**2 - 92*24**2)/2, rel=1e-9)


@pytest.mark.parametrize("n", [50, 60, 80, 160])
def test_vertical_shear_peak_does_not_depend_on_sampling(n):
    s = _i_section()
    web = H/2 - TF
    q = B*((H/2)**2 - web**2)/2 + TW*web**2/2
    assert _peaks(s, n, V=13364.7)[1] == pytest.approx(13364.7*q/(s.Iy*TW), rel=1e-6)


@pytest.mark.parametrize("n", [50, 160])
def test_horizontal_shear_peak_of_i_section(n):
    # špička leží v pásnicích těsně vedle stojiny, ne v ose
    s = _i_section()
    y = TW/2
    q = 2*TF*((B/2)**2 - y*y)/2
    assert _peaks(s, n, Vy=5000.0)[1] == pytest.approx(5000.0*q/(s.Iz*2*TF), rel=1e-5)


def test_equivalent_stress_at_web_flange_junction():
    s = _i_section()
    web = H/2 - TF
    V, M = 40000.0, 4.0e6
    q = B*((H/2)**2 - web**2)/2
    junction = math.hypot(M*web/s.Iy, math.sqrt(3)*V*q/(s.Iy*TW))
    axis = math.sqrt(3)*V*(q + TW*web**2/2)/(s.Iy*TW)
    assert _peaks(s, V=V, M=M)[2] == pytest.approx(max(junction, axis, M*H/2/s.Iy), rel=1e-5)
    V, M = 25000.0, 7.0e6
    junction = math.hypot(M*web/s.Iy, math.sqrt(3)*V*q/(s.Iy*TW))
    assert junction > M*H/2/s.Iy
    assert _peaks(s, V=V, M=M)[2] == pytest.approx(junction, rel=1e-5)


def test_extreme_fibre_and_simple_shapes():
    rect = CrossSection(pts_xy=make_rect(20.0, 50.0)[0])
    sigma, tau, _ = _peaks(rect, V=1000.0, M=1.0e6)
    assert sigma == pytest.approx(6*1.0e6/(20*50**2), rel=1e-5)
    assert tau == pytest.approx(1.5*1000/(20*50), rel=1e-6)
    circle = CrossSection(slices_for_circle=make_circle(40.0)[2])
    assert _peaks(circle, V=1000.0)[1] == pytest.approx(4/3*1000/circle.A, rel=2e-3)


@pytest.mark.parametrize("Fy", [0.0, 1500.0])
@pytest.mark.parametrize("theory", ["saint-venant", "vlasov"])
@pytest.mark.parametrize("mode", ["conservative", "exact"])
def test_profile_reaches_the_assessed_shear_and_normal_stress(Fy, theory, mode):
    state = _two_segments(Fy=Fy)
    state.torsion_theory, state.tau_mode = theory, mode
    result = solve_beam(state)
    worst = min(reserves_along_beam(result, state), key=lambda r: r.RF)
    d = assess_reserve_station(result, state, worst)
    prof = stress_profile(d["section"], d["N"], d["V"], d["M"], d["Mk"], n=d["samples"],
                          Mz=d["M_z"], Vy=d["V_y"], B=d["B"], T_sv=d["T_sv"], T_w=d["T_w"],
                          warping=theory == "vlasov", tau_exact=mode == "exact")
    assert max(prof.tau) == pytest.approx(d["tau_max"], rel=1e-6)
    assert max(map(abs, prof.sigma)) == pytest.approx(d["sigma_max"], rel=1e-4)
    if Fy == 0.0 or theory == "vlasov" or mode == "exact":
        assert max(prof.mises) == pytest.approx(d["mises_max"], rel=1e-4)


def test_shear_peak_position_ignores_sign_of_torque():
    from beamer.analysis import _assess
    from beamer.defaults import create_default_state
    state = create_default_state()
    s = _i_section()
    got = {_assess(s, state.material(), state, 0.0, 9000.0, 0.0, mk)["tau_z"]
           for mk in (20000.0, -20000.0)}
    assert len(got) == 1


def test_side_with_higher_shear_governs_when_reserve_is_equal():
    # RF řídí krajní vlákno (τ = 0), obě strany síly ho mají stejné až na zaokrouhlení
    from beamer.defaults import create_default_state
    from beamer.model import Load
    from beamer.result_text import governing
    state = create_default_state()
    state.loads = [Load("a", "point_force", "A", "lc_1", x=700.0, Fz=-15000.0),
                   Load("b", "point_force", "B", "lc_1", x=1400.0, Fz=-10000.0)]
    result = solve_beam(state)
    worst = governing(reserves_along_beam(result, state))
    other = worst.other_sides[0]
    assert worst.x == 700.0 and other.RF == pytest.approx(worst.RF, rel=1e-9)
    assert abs(worst.point.V) > 5*abs(other.point.V)
    assert worst.tau_max > other.tau_max
