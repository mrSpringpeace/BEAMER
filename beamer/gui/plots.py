"""Vykreslovací plátna (matplotlib embedded v Qt)."""
from __future__ import annotations

import math
import numpy as np

import matplotlib
matplotlib.use("QtAgg")
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.path import Path as MplPath
from matplotlib.patches import PathPatch, Circle, Annulus
from matplotlib.ticker import ScalarFormatter
from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen

from ..analysis import curve_points, stress_profile
from ..i18n import tr
from ..result_text import legend_num, num, pos
from ..settings import SETTINGS, local
from .schema_labels import DRAW, SchemaLabels, load_codes

# ── společné zarovnání: schéma nosníku a oddělené VVÚ grafy mají stejně širokou
#    kreslicí oblast (stejné figure-fraction okraje) a stejný x-padding, takže
#    začátek/konec nosníku opticky lícuje se začátkem/koncem výsledných křivek.
ALIGN_LEFT = 0.10     # levý okraj os (zlomek šířky figury) – místo pro popisky y
ALIGN_RIGHT = 0.975   # pravý okraj os
X_PAD = 0.03          # přesah osy x za nosník (zlomek délky L)

# ── barvy řízené motivem (nastaví apply_chart_theme) – strukturální prvky, které
#    musí zůstat čitelné i na tmavém pozadí (nosník, nulové osy, popisky). ──
_INK = "#1a1a1a"       # hlavní „inkoust" (nosník, obrysy)
_INK2 = "#777777"      # sekundární (druhý úsek, jemné čáry)
_ZERO = "#3070c8"      # nulová osa / referenční čára
_PANEL = "#ffffff"     # pozadí grafu


def apply_chart_theme(theme: str = "system"):
    """Aplikuje „inženýrský" vzhled grafů (bez horní/pravé osy, ticky dovnitř,
    major+minor grid). Plocha grafu je ZÁMĚRNĚ vždy světlá (i v tmavém režimu) –
    grafy tak zůstávají přehledné jako inženýrský výkres; ztmavuje se jen chrome
    okolo (panely, tabulky) přes QSS motiv."""
    global _INK, _INK2, _ZERO, _PANEL
    from .theme import chart_rc
    matplotlib.rcParams.update(chart_rc("light"))   # graf vždy světlý
    _INK, _INK2 = "#1a1a1a", "#777777"
    _ZERO = "#3070c8"
    _PANEL = "#ffffff"


HEAD, FOOT = 28, 30      # místo pro nadpis s legendou a pro popisek osy x [pt]


class MplCanvas(FigureCanvasQTAgg):
    def __init__(self, nrows=1, ncols=1, figsize=(5, 4)):
        self.fig = Figure(figsize=figsize, layout="constrained")
        self._stack = None          # (počet grafů, místo nad grafem, mezera) [pt]
        super().__init__(self.fig)

    def stack_axes(self, count, head, gap):
        """Okraje grafů pod sebou v bodech, ne v podílu výšky: nadpis prvního
        grafu a popisek osy se tak vejdou i při malém počtu grafů."""
        self._stack = count, head, gap
        self._fit_stack()

    def _fit_stack(self):
        if self._stack is None or self.fig.get_layout_engine() is not None:
            return
        count, head, gap = self._stack
        height = self.fig.get_figheight() * 72
        axis = max((height - head - FOOT - (count - 1) * gap) / count, 10.0)
        if height > head + FOOT + 10:
            self.fig.subplots_adjust(left=ALIGN_LEFT, right=ALIGN_RIGHT, top=1 - head / height,
                                     bottom=FOOT / height, hspace=gap / axis)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_stack()

    def draw(self):
        for ax in self.fig.axes:
            localize_axis_numbers(ax)
        super().draw()


def localize_axis_numbers(ax):
    """Čísla na osách s tečkou nebo čárkou podle Nastavení."""
    for axis in (ax.xaxis, ax.yaxis):
        formatter = axis.get_major_formatter()
        if isinstance(formatter, ScalarFormatter):
            # jediné místo, kterým u ScalarFormatter prochází popisek i násobitel osy
            formatter.fix_minus = lambda s: local(ScalarFormatter.fix_minus(s))


class BeamAxisCanvas(MplCanvas):
    """Graf s osou x podél nosníku: klik posílá x, zvolené místo ukazuje čára.

    Čára se kreslí až přes hotový obrázek, ne do figury. Proto není v exportech
    a výběr místa nemusí graf překreslovat."""
    clicked = Signal(float, float)       # x [mm], tolerance přichycení [mm]
    SNAP_PX = 8

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.place_x = None              # None = není co vybírat (nespočteno)
        self.mpl_connect("button_press_event", self._on_press)

    def set_place(self, x):
        self.place_x = x
        if x is None:
            self.unsetCursor()
            self.setToolTip("")
        else:
            self.setCursor(Qt.CrossCursor)
            self.setToolTip(tr("Klik ukáže hodnoty v tomto místě na kartách Výsledky a Průřez."))
        self.update()

    def _beam_axes(self):
        return [ax for ax in self.fig.axes if ax.axison and len(ax.get_xticks())]

    def _on_press(self, event):
        if (self.place_x is None or event.button != 1 or event.xdata is None
                or event.inaxes not in self._beam_axes()):
            return
        to_x = event.inaxes.transData.inverted().transform
        reach = self.SNAP_PX * self.device_pixel_ratio
        tolerance = to_x((event.x + reach, event.y))[0] - event.xdata
        self.clicked.emit(float(event.xdata), float(tolerance))

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.place_x is None:
            return
        ratio = self.device_pixel_ratio
        painter = QPainter(self)
        painter.setPen(QPen(QColor(_INK), 1.2, Qt.DashLine))
        for ax in self._beam_axes():
            box = ax.get_window_extent()
            px = ax.transData.transform((self.place_x, 0.0))[0]
            if box.x0 - 1 <= px <= box.x1 + 1:
                painter.drawLine(QPointF(px / ratio, self.height() - box.y1 / ratio),
                                 QPointF(px / ratio, self.height() - box.y0 / ratio))
        painter.end()


def _short(value) -> str:
    """Číslo do popisku schématu: od stovky celé, menší na tři platné číslice."""
    return local(f"{value:.0f}" if abs(value) >= 100 else f"{value:.3g}")


def _draw_schema(ax, state, result=None, show_loads=True, show_supports=True,
                 filter_by_combination=True):
    """Schéma nosníku: nosník, číslované podpory, klouby, zatížení (+popisky)
    a – je-li `result` – grafické reakce. `show_loads`/`show_supports` skryjí
    zatížení, resp. podpory a reakce (přehlednost složitých modelů).
    `filter_by_combination`=False vypne filtr dle kombinace (ukáže všechna
    zadaná zatížení v původní velikosti, napříč kombinacemi)."""
    L = state.length
    labels = SchemaLabels(ax, _PANEL)
    _title = tr("Schéma nosníku")
    try:
        _comb = state.active_combination()
    except Exception:
        _comb = None
    if _comb is not None:
        _title += f"   —   ▶ {_comb.name}"
    ax.set_title(_title, fontsize=9, loc="left")

    # Zatížení se kreslí v kontextu ZOBRAZENÉ kombinace: ukáže se jen to, které v
    # ní má nenulový faktor, a velikost (šipky i popisky) je násobená faktorem ×
    # dodatečným součinitelem – schéma tak sedí s reakcemi. Bez kombinace (nebo
    # prázdná) se ukážou zadané hodnoty (násobitel 1).
    _cf = getattr(_comb, "factors", None) if _comb is not None else None
    _use_comb = filter_by_combination and bool(_cf)

    def _lmult(ld):
        if not _use_comb:
            return 1.0
        from ..solver import _load_multiplier
        return _load_multiplier(state, ld, _cf)

    # nosník po úsecích – střídavě „inkoust" / tlumená, ať jdou úseky rozeznat
    segs = getattr(state, "section_segments", None) or []
    seg_colors = (_INK, _INK2)
    if segs:
        for j, seg in enumerate(segs):
            ax.plot([seg.x1, seg.x2], [0, 0], color=seg_colors[j % 2],
                    lw=3, solid_capstyle="butt")
    else:
        ax.plot([0, L], [0, 0], color=_INK, lw=3, solid_capstyle="round")

    from .widgets import SECTION_LABELS
    # dělicí čáry úseků; popis se zkrátí podle toho, co se nad úsek vejde
    for j, seg in enumerate(segs):
        if j > 0:
            ax.axvline(seg.x1, color="#bbb", lw=0.8, ls=":")
        mid = getattr(seg, "material_id", None)
        mat = next((m for m in state.materials if m.id == mid), None)
        name = f"{tr('Úsek')} {j+1}"
        full = " · ".join(t for t in (name, mat.name if mat else "",
                                      tr(SECTION_LABELS.get(seg.sec1.type, ""))) if t)
        labels.add_segment(seg.x1, seg.x2,
                           (full, " · ".join(full.split(" · ")[:2]), name, str(j + 1)), "#777")
    C_LOAD, C_DIST, C_MOM, C_TOR = "#c62828", "#ef6c00", "#6a1b9a", "#00838f"
    C_REAC = "#0a7d4f"

    # reakce po výpočtu patří do popisku podpory
    solved = show_supports and result is not None and getattr(result, "is_stable", False)

    def reaction_text(x):
        rc = next((q for q in result.reactions if abs(q.x - x) < 1e-6), None) if solved else None
        if rc is None:
            return []
        out = [f"{n}={_short(v)} N" for n, v in (("Rz", rc.Rz), ("Rx", rc.Rx)) if abs(v) > 1e-6]
        return out + ([f"M={_short(rc.Ry)} N·mm"] if abs(rc.Ry) > 1e-6 else [])

    # podpory + čísla
    for i, s in enumerate(state.supports if show_supports else []):
        if s.type == "fixed":
            ax.plot([s.x, s.x], [-8, 8], color="#444", lw=4)
            ax.plot(s.x, 0, "s", color="#444", ms=8)
        elif s.type == "pin":
            ax.plot(s.x, 0, "^", color="#1565c0", ms=12)
        elif s.type == "spring":
            # pružina: klikatá čára pod uzlem + patka
            amp = max(L * 0.008, 4.0)
            zs = np.linspace(0, -14, 9)
            xs_z = s.x + np.array([0, 1, -1, 1, -1, 1, -1, 0, 0]) * amp
            ax.plot(xs_z, zs, color="#8e24aa", lw=1.3)
            ax.plot([s.x - amp, s.x + amp], [-15, -15], color="#8e24aa", lw=2)
        else:
            ax.plot(s.x, 0, "o", color="#2e7d32", ms=10)
            ax.plot(s.x, -6, "_", color="#2e7d32", ms=14)
        parts = reaction_text(s.x)
        if abs(getattr(s, "settlement", 0.0)) > 1e-9:   # předepsaný posun
            parts.append(local(f"Δ={s.settlement:.2g} mm"))
        if abs(getattr(s, "gap", 0.0)) > 1e-9:          # vůle (kontakt)
            parts.append(local(f"{tr('vůle')} ±{s.gap:.2g} mm"))
        number = chr(0x2460 + i) if i < 20 else f"({i + 1})"
        labels.add("below", s.x, -4, "  ".join([number, ", ".join(parts)]).rstrip(),
                   C_REAC if solved else "#1565c0", number, bold=True)
    # klouby
    for h in state.hinges:
        ax.plot(h.x, 0, "o", mfc=_PANEL, mec="#c62828", ms=8)

    # kontrolní body (report) – svislá čárkovaná značka + kosočtverec + popisek
    C_CP = "#455a64"
    for k, cp in enumerate(getattr(state, "control_points", None) or []):
        ax.axvline(cp.x, color=C_CP, lw=1.0, ls=(0, (4, 3)), alpha=0.7)
        ax.plot(cp.x, 0, "D", mfc=_PANEL, mec=C_CP, ms=6)
        lbl = cp.name.strip() if (cp.name and cp.name.strip()) else f"K{k+1}"
        labels.add("below", cp.x, 0, lbl, C_CP)

    # měřítko spojitého zatížení: max |q| → pevná amplituda (společné pro všechny)
    dloads = [ld for ld in state.loads if ld.type == "distributed"]
    qmax = max((max(abs(ld.q1), abs(ld.q2), abs(getattr(ld, "qy1", 0.0)),
                    abs(getattr(ld, "qy2", 0.0))) * abs(_lmult(ld))
                for ld in dloads), default=0.0)
    qscale = (16.0 / qmax) if qmax > 1e-12 else 0.0
    alen = max(L * 0.04, 1e-9)   # délka vodorovné šipky momentu [mm]

    # Měřítko šipek sil a reakcí. Délka ∝ √(velikost) – odmocninové stlačení
    # rozsahu: velké reakce neutlumí malé zadané síly, pořadí zůstává.
    AMP_F, FLOOR_F = 15.0, 5.0
    fvals = [abs(ld.Fz) * abs(_lmult(ld)) for ld in state.loads
             if ld.type == "point_force" and abs(ld.Fz) * abs(_lmult(ld)) > 1e-9]
    if result is not None and getattr(result, "is_stable", False):
        fvals += [abs(rc.Rz) for rc in result.reactions if abs(rc.Rz) > 1e-6]
    Fmax = max(fvals, default=1.0) or 1.0

    def flen(val):
        return FLOOR_F + (AMP_F - FLOOR_F) * math.sqrt(min(1.0, abs(val) / Fmax))

    codes = load_codes(state.loads)

    # zatížení – šipka KONČÍ (hrot) v působišti na nosníku; +Fz míří nahoru
    for ld in (state.loads if show_loads else []):
        m = _lmult(ld)
        if _use_comb and abs(m) < 1e-12:
            continue        # zatížení není v zobrazené kombinaci → skrýt
        # škálované hodnoty (faktor kombinace × dodatečný součinitel)
        Fz, Fx = ld.Fz * m, ld.Fx * m
        Fy = getattr(ld, "Fy", 0.0) * m
        q1, q2 = ld.q1 * m, ld.q2 * m
        My, Mx, dT = ld.My * m, ld.Mx * m, ld.dT * m
        Mz = getattr(ld, "Mz", 0.0) * m
        dTg = getattr(ld, "dT_grad", 0.0) * m
        # mimorovinné složky (vodorovná rovina x-y) – boční pohled je neukáže,
        # proto značka ⊗ (do roviny) s hodnotou
        if abs(Fy) > 1e-9:
            ax.plot(ld.x, 9, "o", mfc="none", mec="#00838f", ms=9)
            ax.plot(ld.x, 9, "x", color="#00838f", ms=7)
        qy1 = getattr(ld, "qy1", 0.0) * m
        qy2 = getattr(ld, "qy2", 0.0) * m
        if ld.type == "distributed" and (abs(qy1) > 1e-9 or abs(qy2) > 1e-9):
            # vodorovné spojité zatížení – boční pohled je neukáže, proto pás
            # se značkami ⊗ nad nosníkem
            for k in range(5):
                xi = ld.x1 + (ld.x2 - ld.x1) * k / 4
                ax.plot(xi, 7, "o", mfc="none", mec="#00838f", ms=6)
                ax.plot(xi, 7, "x", color="#00838f", ms=4)

        code = codes.get(id(ld), "")

        if ld.type == "point_force":
            forces = [(n, v) for n, v in (("Fz", Fz), ("Fy", Fy), ("Fx", Fx)) if abs(v) > 1e-9]
            if [n for n, _ in forces] == ["Fz"]:
                text = f"{_short(Fz)} N"
            else:
                text = ", ".join(f"{n}={_short(v)}" for n, v in forces) + " N"
            if forces:
                tip = -flen(Fz) if Fz > 1e-9 else flen(Fz) if Fz < -1e-9 else 2.0
                labels.add("below" if Fz > 1e-9 else "above", ld.x, tip, f"{code}  {text}", C_LOAD, code)
            if abs(Fx) > 1e-9:          # osová síla: vodorovná šipka s hrotem v působišti
                ax.annotate("", xy=(ld.x, 0), xytext=(ld.x - math.copysign(1.5 * alen, Fx), 0),
                            arrowprops=dict(arrowstyle="-|>", color=C_LOAD, lw=1.6))
        if ld.type == "point_force" and abs(Fz) > 1e-9:
            up = Fz > 0
            tail = -flen(Fz) if up else flen(Fz)   # hrot v (x,0), ocas opačně ke směru
            ax.annotate("", xy=(ld.x, 0), xytext=(ld.x, tail),
                        arrowprops=dict(arrowstyle="-|>", color=C_LOAD, lw=1.6))
        elif ld.type == "distributed":
            # lichoběžník: výška ∝ q, +q nahoru. Profil na opačné straně než síla,
            # šipky míří k nosníku. Při změně znaménka profil prochází nosníkem.
            y1 = -qscale * q1
            y2 = -qscale * q2
            x1, x2 = ld.x1, ld.x2
            ax.fill([x1, x2, x2, x1], [y1, y2, 0, 0], color=C_DIST, alpha=0.12)
            ax.plot([x1, x2], [y1, y2], color=C_DIST, lw=1.3)        # šikmá horní hrana
            ax.plot([x1, x1], [0, y1], color=C_DIST, lw=0.9)         # svislé strany
            ax.plot([x2, x2], [0, y2], color=C_DIST, lw=0.9)
            nn = int(min(14, max(2, abs(x2 - x1) / max(L / 24, 1e-9))))
            for k in range(nn + 1):
                t = k / nn
                xi = x1 + (x2 - x1) * t
                yi = y1 + (y2 - y1) * t
                if abs(yi) > 0.6:
                    ax.annotate("", xy=(xi, 0), xytext=(xi, yi),
                                arrowprops=dict(arrowstyle="-|>", color=C_DIST, lw=0.8))
            parts = [f"{_short(q1)} N/mm" if abs(q1 - q2) < 1e-12
                     else f"{_short(q1)}→{_short(q2)} N/mm"] if abs(q1) + abs(q2) > 1e-12 else []
            if abs(qy1) > 1e-9 or abs(qy2) > 1e-9:
                parts.append(f"qy={_short(qy1)} N/mm" if abs(qy1 - qy2) < 1e-12
                             else f"qy={_short(qy1)}→{_short(qy2)} N/mm")
            y_mid = (y1 + y2) / 2
            labels.add("above" if y_mid >= 0 else "below", (x1 + x2) / 2, y_mid,
                       f"{code}  {', '.join(parts)}".rstrip(), C_DIST, code)
        elif ld.type == "self_weight":
            # vlastní tíha: samostatný šrafovaný pás pevné výšky (q je obvykle
            # řádově menší než ostatní spojitá zatížení – v jejich měřítku by zanikla)
            H = 6.0
            x1, x2 = max(0.0, ld.x1), min(L, ld.x2)
            ax.fill([x1, x2, x2, x1], [H, H, 0, 0], facecolor="none",
                    edgecolor=C_DIST, hatch="////", lw=0.0, alpha=0.45)
            ax.plot([x1, x2], [H, H], color=C_DIST, lw=1.0, ls=(0, (4, 2)))
            nn = int(min(10, max(2, abs(x2 - x1) / max(L / 16, 1e-9))))
            for k in range(nn + 1):
                xi = x1 + (x2 - x1) * k / nn
                ax.annotate("", xy=(xi, 0), xytext=(xi, H),
                            arrowprops=dict(arrowstyle="-|>", color=C_DIST, lw=0.7))
            txt = tr("G: vlastní tíha")
            try:
                from ..selfweight import summary
                M, _W = summary(state, ld)
                txt += local(f" {M * m:.3g} kg" if abs(m - 1.0) < 1e-12 else f" {M:.3g} kg ×{m:g}")
            except Exception:
                pass
            labels.add("above", (x1 + x2) / 2, H, txt, C_DIST, "G")
        elif ld.type == "moment":
            # svislá čára + dvě vodorovné šipky (silová dvojice) dle orientace
            H = 15.0
            sgn = 1.0 if My >= 0 else -1.0   # +M = CCW: horní šipka vlevo, dolní vpravo
            ax.plot([ld.x, ld.x], [-H, H], color=C_MOM, lw=1.4)
            ax.annotate("", xy=(ld.x - sgn*alen, H), xytext=(ld.x, H),
                        arrowprops=dict(arrowstyle="-|>", color=C_MOM, lw=1.6))
            ax.annotate("", xy=(ld.x + sgn*alen, -H), xytext=(ld.x, -H),
                        arrowprops=dict(arrowstyle="-|>", color=C_MOM, lw=1.6))
            moments = [(n, v) for n, v in (("My", My), ("Mz", Mz)) if abs(v) > 1e-9]
            text = _short(My) if [n for n, _ in moments] == ["My"] else ", ".join(
                f"{n}={_short(v)}" for n, v in moments)
            labels.add("above", ld.x, H, f"{code}  {text} N·mm", C_MOM, code)
        elif ld.type == "torsion":
            ax.plot(ld.x, 0, "D", color=C_TOR, ms=6)
            labels.add("above", ld.x, 0, f"{code}  Mk={_short(Mx)} N·mm", C_TOR, code)
        elif ld.type == "thermal":
            # teplota: barevný pás těsně nad nosníkem (červená ohřev / modrá chladnutí)
            c_th = "#d84315" if dT >= 0 else "#1565c0"
            ax.fill_between([ld.x1, ld.x2], 2.0, 5.0, color=c_th, alpha=0.35, lw=0)
            lbl = f"ΔT={dT:+.0f} °C"
            if abs(dTg) > 1e-9:
                lbl += f", grad {dTg:+.0f} °C"
            labels.add("above", (ld.x1 + ld.x2) / 2, 5.0, lbl, c_th, "ΔT")

    # deformovaný tvar (po výpočtu) – w(x) škálované na čitelnou amplitudu
    if result is not None and getattr(result, "is_stable", False) and result.points:
        xw = np.array([p.x for p in result.points])
        ww = np.array([p.w for p in result.points])
        wmax = float(np.max(np.abs(ww)))
        if wmax > 1e-12:
            amp = 16.0
            ax.plot(xw, ww / wmax * amp, color="#7b1fa2", lw=1.6, ls="--",
                    label=tr("deformovaný tvar"))
            ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), borderaxespad=0.1,
                      fontsize=7, frameon=False)

    # reakce (po výpočtu) – patří k podporám, skryjí se s nimi
    if solved:
        for rc in result.reactions:
            if abs(rc.Rz) > 1e-6:
                up = rc.Rz > 0
                Lp = flen(rc.Rz)
                tail = -(2 + Lp) if up else (2 + Lp)   # hrot těsně pod/nad osou u podpory
                head = -2 if up else 2
                ax.annotate("", xy=(rc.x, head), xytext=(rc.x, tail),
                            arrowprops=dict(arrowstyle="-|>", color=C_REAC, lw=1.8))
            if abs(rc.Rx) > 1e-6:
                dx = math.copysign(1.5 * alen, rc.Rx)
                ax.annotate("", xy=(rc.x, 0), xytext=(rc.x + dx, 0),
                            arrowprops=dict(arrowstyle="-|>", color=C_REAC, lw=2.0))

    ax.set_ylim(-DRAW, DRAW)
    ax.set_yticks([])
    ax.set_xlim(-X_PAD * L, (1 + X_PAD) * L)
    ax.grid(True, axis="x", alpha=0.3)
    return labels


def _draw_schema_axo(ax, state, result=None, show_loads=True, show_supports=True,
                     filter_by_combination=True):
    """Axonometrické (kabinetní) schéma – ukazuje OBĚ ohybové roviny naráz:
    svislé zatížení Fz/q v rovině x‑z, vodorovné Fy a moment Mz do hloubky (osa
    y), krut kolem osy prutu a – po výpočtu – 3D deformovaný tvar (w svisle + v
    do hloubky). Osa y je vykreslena šikmo a zkráceně, měřítko je rovné
    (set_aspect equal), takže projekce působí prostorově."""
    L = state.length or 1.0
    XN = 100.0
    ang = math.radians(28.0)
    FD = 0.62                                  # zkrácení hloubky (kabinet)
    CA, SA = math.cos(ang) * FD, math.sin(ang) * FD

    def P(xn, y, z):
        return (xn + y * CA, z + y * SA)

    def xof(x):
        return x / L * XN

    def seg2(p, q):                            # úsečka mezi dvěma 3D body
        (u1, v1), (u2, v2) = P(*p), P(*q)
        return [u1, u2], [v1, v2]

    def arrow(ax, p_from, p_to, color, lw=1.6):
        (u1, v1), (u2, v2) = P(*p_from), P(*p_to)
        ax.annotate("", xy=(u2, v2), xytext=(u1, v1),
                    arrowprops=dict(arrowstyle="-|>", color=color, lw=lw))

    try:
        _comb = state.active_combination()
    except Exception:
        _comb = None
    _title = tr("Axonometrie") + (f"   —   ▶ {_comb.name}" if _comb is not None else "")
    ax.set_title(_title, fontsize=9, loc="left")
    _cf = getattr(_comb, "factors", None) if _comb is not None else None
    _use_comb = filter_by_combination and bool(_cf)

    def _lmult(ld):
        if not _use_comb:
            return 1.0
        from ..solver import _load_multiplier
        return _load_multiplier(state, ld, _cf)

    C_LOAD, C_DIST, C_MOM, C_TOR = "#c62828", "#ef6c00", "#6a1b9a", "#00838f"
    C_DEP, C_REAC = "#00838f", "#0a7d4f"       # C_DEP = hloubková (osa y) rovina

    # jemná hloubková „podlaha" pod nosníkem – naznačí rovinu x‑y
    yf = 20.0
    ax.fill(*(lambda xs, vs: (xs, vs))(
        [P(0, 0, 0)[0], P(XN, 0, 0)[0], P(XN, yf, 0)[0], P(0, yf, 0)[0]],
        [P(0, 0, 0)[1], P(XN, 0, 0)[1], P(XN, yf, 0)[1], P(0, yf, 0)[1]]),
        color="#90a4ae", alpha=0.06, lw=0)
    for yy in (0.0, yf):                        # obrys podlahy
        ax.plot(*seg2((0, yy, 0), (XN, yy, 0)), color="#b0bec5", lw=0.6, ls=":")

    # nosník po úsecích
    segs = getattr(state, "section_segments", None) or []
    if segs:
        for j, seg in enumerate(segs):
            ax.plot(*seg2((xof(seg.x1), 0, 0), (xof(seg.x2), 0, 0)),
                    color=(_INK, _INK2)[j % 2], lw=3, solid_capstyle="butt")
    else:
        ax.plot(*seg2((0, 0, 0), (XN, 0, 0)), color=_INK, lw=3)

    # podpory (číslované) – značka v projekci + krátká hloubková patka
    for i, s in enumerate(state.supports if show_supports else []):
        xn = xof(s.x)
        u0, v0 = P(xn, 0, 0)
        if s.type == "fixed":
            ax.plot(*seg2((xn, -6, -8), (xn, -6, 8)), color="#444", lw=4)
        elif s.type == "pin":
            ax.plot(u0, v0, "^", color="#1565c0", ms=11)
        elif s.type == "spring":
            ax.plot(u0, v0, "D", color="#8e24aa", ms=9)
        else:                                   # roller
            ax.plot(u0, v0, "o", color="#2e7d32", ms=9)
        ax.plot(*seg2((xn, 0, 0), (xn, 6, 0)), color="#90a4ae", lw=0.8)   # hloubková patka
        ax.annotate(str(i + 1), xy=(u0, v0), textcoords="offset points",
                    xytext=(-8, -8), ha="center", va="center", fontsize=8,
                    fontweight="bold", color="#1565c0",
                    bbox=dict(boxstyle="circle,pad=0.2", fc=_PANEL, ec="#1565c0", lw=1.2))
    for h in state.hinges:                       # klouby
        u0, v0 = P(xof(h.x), 0, 0)
        ax.plot(u0, v0, "o", mfc=_PANEL, mec="#c62828", ms=7)

    # měřítko šipek: max přes svislé i vodorovné síly a reakce
    def _fv(ld):
        m = abs(_lmult(ld))
        return [abs(getattr(ld, k, 0.0)) * m for k in ("Fz", "Fy")]
    fvals = [v for ld in state.loads if ld.type == "point_force" for v in _fv(ld) if v > 1e-9]
    if result is not None and getattr(result, "is_stable", False):
        fvals += [abs(getattr(rc, "Rz", 0.0)) for rc in result.reactions]
        fvals += [abs(getattr(rc, "Ry_force", 0.0)) for rc in result.reactions]
    Fmax = max([v for v in fvals if v > 1e-9], default=1.0) or 1.0
    AMP_F, FLOOR_F = 20.0, 6.0

    def flen(val):
        return FLOOR_F + (AMP_F - FLOOR_F) * math.sqrt(min(1.0, abs(val) / Fmax))

    dloads = [ld for ld in state.loads if ld.type == "distributed"]
    qmax = max((max(abs(ld.q1), abs(ld.q2), abs(getattr(ld, "qy1", 0.0)),
                    abs(getattr(ld, "qy2", 0.0))) * abs(_lmult(ld))
                for ld in dloads), default=0.0)
    qscale = (16.0 / qmax) if qmax > 1e-12 else 0.0
    cnt = {"F": 0, "q": 0, "M": 0, "T": 0}

    for ld in (state.loads if show_loads else []):
        m = _lmult(ld)
        if _use_comb and abs(m) < 1e-12:
            continue
        xn = xof(ld.x)
        Fz, Fx, Fy = ld.Fz * m, ld.Fx * m, getattr(ld, "Fy", 0.0) * m
        My, Mx = ld.My * m, ld.Mx * m
        Mz, dT = getattr(ld, "Mz", 0.0) * m, ld.dT * m

        if ld.type == "point_force" and (abs(Fz) > 1e-9 or abs(Fx) > 1e-9 or abs(Fy) > 1e-9):
            cnt["F"] += 1; code = f"F{cnt['F']}"
            # konvence (jako boční pohled): hrot v působišti (x,0,0), ocas proti
            # směru síly → +Fz míří nahoru, +Fy do +y
            if abs(Fz) > 1e-9:                   # svislá složka (rovina x‑z)
                zl = -math.copysign(flen(Fz), Fz)
                arrow(ax, (xn, 0, zl), (xn, 0, 0), C_LOAD)
                u, v = P(xn, 0, zl)
                ax.text(u, v + (-2 if Fz > 0 else 2), f"{code}\n{Fz:.0f} N", ha="center",
                        va="top" if Fz > 0 else "bottom", fontsize=6.5, color=C_LOAD)
            if abs(Fy) > 1e-9:                   # vodorovná složka (do hloubky, osa y)
                yl = -math.copysign(flen(Fy), Fy)
                arrow(ax, (xn, yl, 0), (xn, 0, 0), C_DEP)
                u, v = P(xn, yl, 0)
                ax.text(u, v, f" Fy={Fy:.0f} N", ha="left", va="center",
                        fontsize=6.5, color=C_DEP)
            if abs(Fx) > 1e-9:                   # osová složka (podél prutu)
                dx = -flen(Fx) if Fx > 0 else flen(Fx)
                arrow(ax, (xn + dx, 0, 0), (xn, 0, 0), C_LOAD)
        elif ld.type == "distributed":
            cnt["q"] += 1; code = f"q{cnt['q']}"
            x1, x2 = xof(ld.x1), xof(ld.x2)
            q1, q2 = ld.q1 * m, ld.q2 * m
            z1, z2 = -qscale * q1, -qscale * q2   # +q míří nahoru (profil pod osou)
            ax.plot(*seg2((x1, 0, z1), (x2, 0, z2)), color=C_DIST, lw=1.3)
            nn = int(min(12, max(2, abs(x2 - x1) / 8)))
            for k in range(nn + 1):
                t = k / nn
                xi, zi = x1 + (x2 - x1) * t, z1 + (z2 - z1) * t
                if abs(zi) > 0.6:
                    arrow(ax, (xi, 0, zi), (xi, 0, 0), C_DIST, lw=0.8)
            u, v = P(x1, 0, z1)
            ax.text(u, v + 2, local(f"{code}: {ld.q1:.1f}/{ld.q2:.1f} N/mm"), ha="center",
                    va="bottom", fontsize=6.5, color=C_DIST)
        elif ld.type == "self_weight":
            # vlastní tíha – přerušovaná linie pevné výšky se šipkami dolů
            H = 6.0
            x1, x2 = xof(max(0.0, ld.x1)), xof(min(state.length, ld.x2))
            ax.plot(*seg2((x1, 0, H), (x2, 0, H)), color=C_DIST, lw=1.0,
                    ls=(0, (4, 2)))
            nn = int(min(10, max(2, abs(x2 - x1) / 10)))
            for k in range(nn + 1):
                xi = x1 + (x2 - x1) * k / nn
                arrow(ax, (xi, 0, H), (xi, 0, 0), C_DIST, lw=0.7)
            u, v = P((x1 + x2) / 2, 0, H)
            ax.text(u, v + 2, tr("G: vlastní tíha"), ha="center", va="bottom",
                    fontsize=6.5, color=C_DIST)
            # vodorovná složka qy – do hloubky (osa y), stejný profil i konvence
            qy1, qy2 = getattr(ld, "qy1", 0.0) * m, getattr(ld, "qy2", 0.0) * m
            if abs(qy1) > 1e-12 or abs(qy2) > 1e-12:
                y1, y2 = -qscale * qy1, -qscale * qy2
                ax.plot(*seg2((x1, y1, 0), (x2, y2, 0)), color=C_DEP, lw=1.3)
                for k in range(nn + 1):
                    t = k / nn
                    xi, yi = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
                    if abs(yi) > 0.6:
                        arrow(ax, (xi, yi, 0), (xi, 0, 0), C_DEP, lw=0.8)
                u, v = P(x1, y1, 0)
                ax.text(u, v, local(f" qy: {ld.qy1:.1f}/{ld.qy2:.1f} N/mm"), ha="left",
                        va="center", fontsize=6.5, color=C_DEP)
        elif ld.type == "moment":
            cnt["M"] += 1; code = f"M{cnt['M']}"
            H, aL = 14.0, XN * 0.045
            if abs(My) > 1e-9:                   # ohyb v rovině x‑z (dvojice svisle)
                sgn = 1.0 if My >= 0 else -1.0
                ax.plot(*seg2((xn, 0, -H), (xn, 0, H)), color=C_MOM, lw=1.4)
                arrow(ax, (xn, 0, H), (xn - sgn * aL, 0, H), C_MOM)
                arrow(ax, (xn, 0, -H), (xn + sgn * aL, 0, -H), C_MOM)
                u, v = P(xn, 0, H)
                ax.text(u, v + 3, f"{code} {My:.0f}", ha="center", fontsize=6.5, color=C_MOM)
            if abs(Mz) > 1e-9:                   # ohyb v rovině x‑y (dvojice do hloubky)
                sgn = 1.0 if Mz >= 0 else -1.0
                ax.plot(*seg2((xn, -H, 0), (xn, H, 0)), color=C_DEP, lw=1.4)
                arrow(ax, (xn, H, 0), (xn - sgn * aL, H, 0), C_DEP)
                arrow(ax, (xn, -H, 0), (xn + sgn * aL, -H, 0), C_DEP)
                u, v = P(xn, H, 0)
                ax.text(u, v, f" Mz={Mz:.0f}", ha="left", fontsize=6.5, color=C_DEP)
        elif ld.type == "torsion":
            cnt["T"] += 1; code = f"T{cnt['T']}"
            r = 9.0                              # kroužek v rovině y‑z kolem osy prutu
            ph = np.linspace(0.4, 2 * math.pi - 0.1, 40)
            us, vs = zip(*[P(xn, r * math.cos(t), r * math.sin(t)) for t in ph])
            ax.plot(us, vs, color=C_TOR, lw=1.4)
            arrow(ax, (xn, r * math.cos(ph[-3]), r * math.sin(ph[-3])),
                  (xn, r * math.cos(ph[-1]), r * math.sin(ph[-1])), C_TOR, lw=1.4)
            u, v = P(xn, 0, r)
            ax.text(u, v + 3, f"{code} Mk={Mx:.0f}", ha="center", fontsize=6.5, color=C_TOR)
        elif ld.type == "thermal":
            x1, x2 = xof(ld.x1), xof(ld.x2)
            c_th = "#d84315" if dT >= 0 else "#1565c0"
            ax.plot(*seg2((x1, 0, 3), (x2, 0, 3)), color=c_th, lw=4, alpha=0.5,
                    solid_capstyle="butt")
            u, v = P((x1 + x2) / 2, 0, 3)
            ax.text(u, v + 2, f"ΔT={dT:+.0f} °C", ha="center", fontsize=6.5, color=c_th)

    # 3D deformovaný tvar (w svisle + v do hloubky), společné měřítko → poměr rovin
    if result is not None and getattr(result, "is_stable", False) and result.points:
        xs = np.array([xof(p.x) for p in result.points])
        ww = np.array([p.w for p in result.points])
        vv = np.array([getattr(p, "v", 0.0) for p in result.points])
        dmax = float(max(np.max(np.abs(ww)), np.max(np.abs(vv)), 1e-12))
        if dmax > 1e-9:
            sc = 16.0 / dmax
            pts = [P(xs[k], vv[k] * sc, ww[k] * sc) for k in range(len(xs))]
            us, vs = zip(*pts)
            ax.plot(us, vs, color="#7b1fa2", lw=1.6, ls="--", label=tr("deformovaný tvar"))
            ax.legend(loc="upper right", fontsize=7, framealpha=0.85)

    # reakce (svislá Rz + vodorovná Ry)
    if show_supports and result is not None and getattr(result, "is_stable", False):
        for rc in result.reactions:
            xn = xof(rc.x)
            if abs(getattr(rc, "Rz", 0.0)) > 1e-6:
                zl = flen(rc.Rz) if rc.Rz > 0 else -flen(rc.Rz)
                sgn = 1 if rc.Rz > 0 else -1
                arrow(ax, (xn, 0, -sgn * (2 + abs(zl))), (xn, 0, -sgn * 2), C_REAC, lw=1.8)
                u, v = P(xn, 0, -sgn * (2 + abs(zl)))
                ax.text(u, v + (-2 if rc.Rz > 0 else 2), f"Rz={rc.Rz:.0f}", ha="center",
                        va="top" if rc.Rz > 0 else "bottom", fontsize=6.5,
                        color=C_REAC, fontweight="bold")
            ry = getattr(rc, "Ry_force", 0.0)
            if abs(ry) > 1e-6:
                sgn = 1 if ry > 0 else -1
                arrow(ax, (xn, -sgn * (2 + flen(ry)), 0), (xn, -sgn * 2, 0), C_REAC, lw=1.8)
                u, v = P(xn, -sgn * (2 + flen(ry)), 0)
                ax.text(u, v, f" Ry={ry:.0f}", ha="left", va="center", fontsize=6.5,
                        color=C_REAC, fontweight="bold")

    # osový trojhran (x podél, y do hloubky, z svisle)
    ox, oz = -XN * 0.02, -30.0
    tl = 10.0
    for (dy, dz, dxn, lbl, col) in ((0, tl, 0, "z", "#444"), (tl, 0, 0, "y", C_DEP),
                                    (0, 0, tl, "x", "#444")):
        arrow(ax, (ox, 0, oz), (ox + dxn, dy, oz + dz), col, lw=1.2)
        u, v = P(ox + dxn, dy, oz + dz)
        ax.text(u, v, " " + lbl, fontsize=7, color=col, va="center")

    ax.set_aspect("equal", adjustable="datalim")
    ax.axis("off")
    ax.margins(0.06)


def _extremes(x, arr):
    """((x, max), (x, min)); na vodorovném úseku jeho začátek."""
    slack = 1e-9 * float(np.nanmax(np.abs(arr)))
    top, low = float(np.nanmax(arr)), float(np.nanmin(arr))
    i, j = int(np.argmax(arr >= top - slack)), int(np.argmax(arr <= low + slack))
    return (float(x[i]), top), (float(x[j]), low)


def _extremes_text(x, arr) -> str:
    (xa, a), (xb, b) = _extremes(x, arr)
    top = max(abs(a), abs(b))
    return (f"▲ max {legend_num(a, top)} (x = {pos(xa)})    "
            f"▼ min {legend_num(b, top)} (x = {pos(xb)})")


def _mark_extremes(ax, x, arr, color):
    """Značky ▲▼ v místě maxima a minima; hodnoty patří do legendy, ne na křivku."""
    for (xv, yv), marker in zip(_extremes(x, arr), "^v"):
        ax.plot(xv, yv, marker, color=color, ms=5, clip_on=False, zorder=5)


def _title_with_extremes(ax, title, x, arr, color):
    """Nad grafem název a pod ním legenda s extrémy."""
    ax.set_title(title, fontsize=8, loc="left", pad=13)
    ax.annotate(_extremes_text(x, arr), xy=(0, 1), xycoords="axes fraction",
                xytext=(0, 3), textcoords="offset points", fontsize=7, color=color)
    ax.yaxis.set_offset_position("right")       # násobitel osy (1e6) mimo legendu
    _mark_extremes(ax, x, arr, color)


def draw_buckling_mode(ax, state, be):
    """Tvar vybočení (fáze 2): nedeformovaná osa + první vlastní tvar (normovaný),
    značky podpor, popisek λ_cr a μ_eff. `be` = BucklingEigenResult."""
    L = state.length
    x = np.asarray(be.x_mode)
    w = np.asarray(be.w_mode)
    amp = L * 0.06                       # čitelná amplituda tvaru
    ax.plot([0, L], [0, 0], color="#bbb", lw=1.5, ls="--")     # nedeformovaná osa
    ax.plot(x, w * amp, color="#c62828", lw=2.0)               # vlastní tvar
    for s in state.supports:
        mk, col = {"fixed": ("s", "#444"), "pin": ("^", "#1565c0"),
                   "roller": ("o", "#2e7d32"), "spring": ("D", "#8e24aa")}.get(
                       s.type, ("^", "#1565c0"))
        ax.plot(s.x, 0, mk, color=col, ms=9)
    ax.set_title(tr("Tvar vybočení") +
                 local(f"   (λ_cr = {be.lam_cr:.3g},  μ_eff = {be.mu_eff:.3g})"),
                 fontsize=9, loc="left")
    ax.set_yticks([]); ax.set_xlabel("x [mm]", fontsize=8)
    ax.set_xlim(-X_PAD * L, (1 + X_PAD) * L)
    ax.grid(True, axis="x", alpha=0.3)


class BucklingCanvas(BeamAxisCanvas):
    """Plátno tvaru vybočení (vzpěr fáze 2). `be`=None → informační hláška."""

    def __init__(self):
        super().__init__(figsize=(6, 3.0))

    def plot(self, state, be):
        self.fig.clear()
        ax = self.fig.add_subplot(111)
        if be is None:
            ax.text(0.5, 0.5,
                    tr("Bez tlakové osové síly – vzpěr se neřeší.\n"
                       "(Nutný tlačený prut; pak stiskni „Spočítat vzpěr“.)"),
                    ha="center", va="center", fontsize=10, color="#888",
                    transform=ax.transAxes)
            ax.set_xticks([]); ax.set_yticks([])
        else:
            draw_buckling_mode(ax, state, be)
        self.draw()


class SchemaCanvas(BeamAxisCanvas):
    """Samostatné plátno se schématem nosníku (vstup + reakce)."""
    height_wanted = Signal(int)          # výška, do které se vejdou plné popisky [px]

    def __init__(self):
        super().__init__(figsize=(6, 2.4))
        self._labels = None
        self._wanted = 0
        self.mpl_connect("resize_event", lambda _event: self._arrange())

    def _arrange(self):
        """Popisky a okraje podle velikosti okna; plátno si řekne o potřebnou výšku."""
        if self._labels is None:
            return
        height = 72.0 * self.fig.get_figheight()        # [pt]
        top, bottom = 18.0, 30.0                        # titulek, popis osy x
        if height < top + bottom + 20.0:
            return
        self.fig.subplots_adjust(left=ALIGN_LEFT, right=ALIGN_RIGHT,
                                 top=1.0 - top / height, bottom=bottom / height)
        needed = self._labels.arrange(self.fig, self.get_renderer(), height - top - bottom)
        logical = self.fig.dpi / 72.0 / self.device_pixel_ratio
        wanted = math.ceil((needed + top + bottom) * logical)
        if wanted != self._wanted:
            self._wanted = wanted
            self.height_wanted.emit(wanted)

    def plot(self, state, result=None, show_loads=True, show_supports=True,
             filter_by_combination=True, axo=False):
        self.fig.clear()
        # pevné okraje (shodné s VVÚ grafy) → nosník lícuje s křivkami;
        # None odebere layout engine (umožní subplots_adjust)
        self.fig.set_layout_engine(None)
        self._labels = None
        ax = self.fig.add_subplot(111)
        if axo:
            _draw_schema_axo(ax, state, result, show_loads=show_loads,
                             show_supports=show_supports,
                             filter_by_combination=filter_by_combination)
            self.fig.subplots_adjust(left=0.02, right=0.98, top=0.86, bottom=0.04)
        else:
            labels = _draw_schema(ax, state, result, show_loads=show_loads,
                         show_supports=show_supports,
                         filter_by_combination=filter_by_combination)
            ax.set_xlabel("x [mm]", fontsize=8)
            # Svislé rozmístění je schematické (délky šipek a deformace
            # jsou normalizované), proto označ pouze směr bez jednotky [mm].
            ax.set_ylabel("z", fontsize=8)
            self._labels = labels
            self._arrange()
        self.draw()


class BeamDiagramCanvas(BeamAxisCanvas):
    """VVÚ (N, V, M, Mk) + deformace (w, φ). Režim `combined` = jeden graf
    s více osami; `show_deform` přidá/skryje průhyb a pootočení (i jejich osy)."""

    def __init__(self):
        super().__init__(figsize=(6, 11))
        self.combined = SETTINGS.vvu_combined
        self.show_deform = getattr(SETTINGS, "vvu_show_deform", True)

    def plot(self, state, result):
        self.fig.clear()
        if not result or not result.is_stable or not result.points:
            self.fig.set_layout_engine("constrained")
            ax = self.fig.add_subplot(111)
            ax.text(0.5, 0.5, result.error_message if result else tr("Bez výsledku"),
                    ha="center", va="center", color="crimson", wrap=True)
            ax.axis("off")
            self.draw()
            return
        pts = curve_points(result)       # skoky s oběma břehy
        x = np.array([p.x for p in pts])
        d = dict(N=np.array([p.N for p in pts]), V=np.array([p.V for p in pts]),
                 M=np.array([p.M for p in pts]), Mk=np.array([p.Mk for p in pts]),
                 w=np.array([p.w for p in pts]), phi=np.array([p.phi for p in pts]),
                 V_y=np.array([getattr(p, "V_y", 0.0) for p in pts]),
                 M_z=np.array([getattr(p, "M_z", 0.0) for p in pts]),
                 v=np.array([getattr(p, "v", 0.0) for p in pts]),
                 u=np.array([getattr(p, "u", 0.0) for p in pts]),
                 theta=np.array([getattr(p, "theta", 0.0) for p in pts]),
                 warping_rate=np.array([getattr(p, "warping_rate", 0.0) for p in pts]),
                 B=np.array([getattr(p, "B", 0.0) for p in pts]),
                 T_sv=np.array([getattr(p, "T_sv", 0.0) for p in pts]),
                 T_w=np.array([getattr(p, "T_w", 0.0) for p in pts]))
        if self.combined:
            self.fig.set_layout_engine("constrained")
            self._plot_combined(x, d)
        else:
            self.fig.set_layout_engine(None)
            self._plot_separate(x, d)
        self.draw()

    @staticmethod
    def _nonzero(arr):
        return float(np.nanmax(np.abs(arr))) > 1e-9

    def _plot_separate(self, x, d):
        candidates = [
            (tr("N – osová síla [N]"), "N [N]", d["N"], "#1565c0"),
            (tr("V_z – posouvající síla svislá [N]"), "V_z [N]", d["V"], "#2e7d32"),
            (tr("V_y – posouvající síla vodorovná [N]"), "V_y [N]", d["V_y"], "#66bb6a"),
            (tr("M_y – ohybový moment (svislá rovina) [N·mm]"), "M_y [N·mm]", d["M"], "#c62828"),
            (tr("M_z – ohybový moment (vodorovná rovina) [N·mm]"), "M_z [N·mm]", d["M_z"], "#ef5350"),
            (tr("Mk – kroutící moment [N·mm]"), "Mk [N·mm]", d["Mk"], "#6a1b9a"),
            (tr("Tsv – Saint-Venantův moment [N·mm]"), "Tsv [N·mm]", d["T_sv"], "#8e24aa"),
            (tr("Tω – warpingový moment [N·mm]"), "Tω [N·mm]", d["T_w"], "#ab47bc"),
            (tr("B – bimoment [N·mm²]"), "B [N·mm²]", d["B"], "#4527a0"),
        ]
        if self.show_deform:
            candidates += [
                (tr("w – průhyb svislý [mm]"), "w [mm]", d["w"], "#00838f"),
                (tr("v – průhyb vodorovný [mm]"), "v [mm]", d["v"], "#26c6da"),
                (tr("u – osový posun (prodloužení) [mm]"), "u [mm]", d["u"], "#5d4037"),
                (tr("φ – pootočení [rad]"), "φ [rad]", d["phi"], "#ef6c00"),
                (tr("θ – torzní pootočení [rad]"), "θ [rad]", d["theta"], "#f9a825"),
                (tr("θ' – deplanace [1/mm]"), "θ' [1/mm]", d["warping_rate"], "#7b1fa2"),
            ]
        # nulové veličiny (např. N, Mk bez příslušného zatížení) se nezobrazují
        specs = [s for s in candidates if self._nonzero(s[2])]
        if not specs:
            ax = self.fig.add_subplot(111)
            ax.text(0.5, 0.5, tr("Všechny veličiny jsou nulové"),
                    ha="center", va="center", color="#888")
            ax.axis("off")
            self.setMinimumHeight(150)
            return
        self.setMinimumHeight(150 * len(specs))
        axes = self.fig.subplots(len(specs), 1, sharex=True)
        if len(specs) == 1:
            axes = [axes]
        xL = float(x[-1]) if len(x) else 1.0
        for ax, (title, ylabel, arr, color) in zip(axes, specs):
            ax.axhline(0, color="#999", lw=0.8)
            ax.plot(x, arr, color=color, lw=1.4)
            ax.fill_between(x, arr, 0, color=color, alpha=0.15)
            _title_with_extremes(ax, title, x, arr, color)
            ax.set_ylabel(ylabel, fontsize=8)
            ax.grid(True, alpha=0.3)
            ax.tick_params(labelsize=7)
            amin = min(float(np.nanmin(arr)), 0.0)
            amax = max(float(np.nanmax(arr)), 0.0)
            span = (amax - amin) or 1.0
            ax.set_ylim(amin - 0.08 * span, amax + 0.08 * span)
        # shodné okraje + x-rozsah jako schéma → svislé lícování nosníku a křivek
        axes[-1].set_xlim(-X_PAD * xL, (1 + X_PAD) * xL)
        axes[-1].set_xlabel("x [mm]", fontsize=8)
        self.stack_axes(len(specs), HEAD, HEAD + 6)

    def _plot_combined(self, x, d):
        """Jeden graf VVÚ s více osami seskupenými dle jednotek;
        nulové veličiny (i jejich osy) se vynechávají."""
        self.setMinimumHeight(460)
        ax = self.fig.add_subplot(111)
        C_N, C_V = "#1565c0", "#2e7d32"
        C_M, C_Mk = "#c62828", "#6a1b9a"
        C_B = "#4527a0"
        C_w, C_p = "#00838f", "#ef6c00"

        ax.axhline(0, color="#999", lw=0.8)
        ax.grid(True, alpha=0.3)
        ax.tick_params(labelsize=7)
        ax.set_xlabel("x [mm]", fontsize=8)
        lines = []

        # síly na hlavní ose
        if self._nonzero(d["N"]):
            lines += ax.plot(x, d["N"], color=C_N, lw=1.4, label="N [N]")
        if self._nonzero(d["V"]):
            lines += ax.plot(x, d["V"], color=C_V, lw=1.4, label="V [N]")
        ax.set_ylabel(tr("Síly [N]"), fontsize=8, color=C_N)

        off = 52
        # momenty
        if self._nonzero(d["M"]) or self._nonzero(d["Mk"]):
            ax_m = ax.twinx()
            if self._nonzero(d["M"]):
                lines += ax_m.plot(x, d["M"], color=C_M, lw=1.4, label="M [N·mm]")
            if self._nonzero(d["Mk"]):
                lines += ax_m.plot(x, d["Mk"], color=C_Mk, lw=1.4, ls="--", label="Mk [N·mm]")
            ax_m.set_ylabel(tr("Momenty [N·mm]"), fontsize=8, color=C_M)
            ax_m.tick_params(axis="y", labelsize=7, labelcolor=C_M)

        if self._nonzero(d["B"]):
            ax_b = ax.twinx()
            ax_b.spines["right"].set_position(("outward", off)); off += 64
            lines += ax_b.plot(x, d["B"], color=C_B, lw=1.2, ls="-.",
                               label="B [N·mm²]")
            ax_b.set_ylabel(tr("Bimoment [N·mm²]"), fontsize=8, color=C_B)
            ax_b.tick_params(axis="y", labelsize=7, labelcolor=C_B)

        if self.show_deform:
            if self._nonzero(d["w"]):
                ax_w = ax.twinx()
                ax_w.spines["right"].set_position(("outward", off)); off += 58
                lines += ax_w.plot(x, d["w"], color=C_w, lw=1.2, ls=":", label="w [mm]")
                ax_w.set_ylabel(tr("Průhyb w [mm]"), fontsize=8, color=C_w)
                ax_w.tick_params(axis="y", labelsize=7, labelcolor=C_w)
            if self._nonzero(d["phi"]):
                ax_p = ax.twinx()
                ax_p.spines["right"].set_position(("outward", off)); off += 64
                lines += ax_p.plot(x, d["phi"], color=C_p, lw=1.2, ls=":", label="φ [rad]")
                ax_p.set_ylabel(tr("Pootočení φ [rad]"), fontsize=8, color=C_p)
                ax_p.tick_params(axis="y", labelsize=7, labelcolor=C_p)
            if self._nonzero(d["theta"]):
                ax_t = ax.twinx()
                ax_t.spines["right"].set_position(("outward", off)); off += 58
                lines += ax_t.plot(x, d["theta"], color="#f9a825", lw=1.2,
                                   ls=":", label="θ [rad]")
                ax_t.set_ylabel(tr("Torze θ [rad]"), fontsize=8, color="#f9a825")
                ax_t.tick_params(axis="y", labelsize=7, labelcolor="#f9a825")

        if lines:
            for ln in lines:
                _mark_extremes(ln.axes, x, ln.get_ydata(), ln.get_color())
            self.fig.legend(lines, [f"{ln.get_label()}   {_extremes_text(x, ln.get_ydata())}"
                                    for ln in lines],
                            fontsize=7, loc="outside lower left", frameon=False)
        ax.set_title(tr("Vnitřní účinky"), fontsize=9, loc="left")


class StressAlongCanvas(BeamAxisCanvas):
    """Napětí podél nosníku (obálka): σ_red (redukované von Mises) nahoře a pod
    ním složky, které do něj vstupují – σ (normálové) a τ (smykové). Hodnoty
    jsou maximum přes průřez v každé stanici (u složeného průřezu max přes
    materiály). Data z reserves_along_beam."""

    def __init__(self):
        super().__init__(figsize=(6, 8))

    def plot(self, reserves):
        self.fig.clear()
        if not reserves:
            self.fig.set_layout_engine("constrained")
            ax = self.fig.add_subplot(111)
            ax.text(0.5, 0.5, tr("Bez výsledku – stiskněte Spočítat"),
                    ha="center", va="center", color="#888")
            ax.axis("off")
            self.draw()
            return
        self.fig.set_layout_engine(None)
        x = np.array([r.x for r in reserves])
        specs = [
            (tr("σ_red – redukované napětí (von Mises) [MPa]"), "σ_red [MPa]",
             np.array([r.mises_max for r in reserves]), "#c62828"),
            (tr("σ – normálové napětí [MPa]"), "σ [MPa]",
             np.array([r.sigma_max for r in reserves]), "#1565c0"),
            (tr("τ – smykové napětí [MPa]"), "τ [MPa]",
             np.array([r.tau_max for r in reserves]), "#2e7d32"),
        ]
        self.setMinimumHeight(150 * len(specs))
        axes = self.fig.subplots(len(specs), 1, sharex=True)
        if len(specs) == 1:
            axes = [axes]
        xL = float(x[-1]) if len(x) else 1.0
        for ax, (title, ylabel, arr, color) in zip(axes, specs):
            ax.axhline(0, color="#999", lw=0.8)
            ax.plot(x, arr, color=color, lw=1.4)
            ax.fill_between(x, arr, 0, color=color, alpha=0.15)
            _title_with_extremes(ax, title, x, arr, color)
            ax.set_ylabel(ylabel, fontsize=8)
            ax.grid(True, alpha=0.3)
            ax.tick_params(labelsize=7)
            amax = max(float(np.nanmax(arr)), 0.0)
            span = amax or 1.0
            ax.set_ylim(-0.05 * span, amax + 0.08 * span)   # napětí ≥ 0 (obálka)
        axes[-1].set_xlim(-X_PAD * xL, (1 + X_PAD) * xL)
        axes[-1].set_xlabel("x [mm]", fontsize=8)
        self.stack_axes(len(specs), HEAD, HEAD + 6)
        self.draw()


class EnvelopeCanvas(MplCanvas):
    """Obálka přes všechny kombinace: nahoře min RF(x) (řídicí, s linkou RF=1),
    pod tím pásy VVÚ (M a V min–max). Data z analysis.EnvelopeResult."""

    def __init__(self):
        super().__init__(figsize=(6, 8))

    def plot(self, env):
        self.fig.clear()
        if env is None:
            self.fig.set_layout_engine("constrained")
            ax = self.fig.add_subplot(111)
            ax.text(0.5, 0.5, tr("Žádné kombinace k obálce"),
                    ha="center", va="center", color="#888")
            ax.axis("off")
            self.draw()
            return
        self.fig.set_layout_engine(None)
        xs = np.array(env.xs)
        xv = np.array(env.xv)
        # pásma VVÚ: svislá rovina vždy, vodorovná (biaxiál) jen když je nenulová
        bands = [(tr("M – ohybový moment [N·mm] (obálka)"), "M [N·mm]",
                  np.array(env.M_min), np.array(env.M_max), "#c62828"),
                 (tr("V – posouvající síla [N] (obálka)"), "V [N]",
                  np.array(env.V_min), np.array(env.V_max), "#2e7d32")]
        for title, ylabel, lo_a, hi_a, col in (
                (tr("M_z – ohybový moment vodorovný [N·mm] (obálka)"), "M_z [N·mm]",
                 env.Mz_min, env.Mz_max, "#ef5350"),
                (tr("V_y – posouvající síla vodorovná [N] (obálka)"), "V_y [N]",
                 env.Vy_min, env.Vy_max, "#66bb6a")):
            if lo_a is None or hi_a is None:
                continue
            lo_arr, hi_arr = np.array(lo_a), np.array(hi_a)
            if max(float(np.nanmax(np.abs(lo_arr))),
                   float(np.nanmax(np.abs(hi_arr)))) > 1e-9:
                bands.append((title, ylabel, lo_arr, hi_arr, col))
        axes = self.fig.subplots(1 + len(bands), 1)
        self.setMinimumHeight(190 * (1 + len(bands)))
        xL = float(xv[-1]) if len(xv) else 1.0

        # 1) min RF podél nosníku
        ax = axes[0]
        rf = np.array(env.rf_min)
        ax.plot(xs, rf, color="#c62828", lw=1.6)
        ax.axhline(1.0, color="#c62828", lw=1.0, ls="--", alpha=0.7)
        ax.fill_between(xs, rf, 1.0, where=(rf < 1.0), color="#c62828", alpha=0.25)
        i = int(np.argmin(rf))
        ax.plot(xs[i], rf[i], "o", color="#c62828", ms=6)
        ax.annotate(local(f"RF_min={rf[i]:.2f}") + f" @ x={xs[i]:.0f}\n{tr('řídí')}: {env.crit_combo}",
                    (xs[i], rf[i]), textcoords="offset points", xytext=(6, 8),
                    fontsize=7, color="#c62828")
        title = tr("min RF podél nosníku (obálka přes %d kombinací)") % env.n_combos
        if getattr(env, "failed_combos", None):
            title += " · " + tr("NEÚPLNÁ")
        ax.set_title(title, fontsize=8, loc="left")
        ax.set_ylabel("RF [-]", fontsize=8)
        top = max(float(np.nanmax(rf)) * 1.1, 1.3)
        ax.set_ylim(0, top)

        # 2) M obálka (pás min–max), 3) V obálka
        for ax, (title, ylabel, lo, hi, color) in zip(axes[1:], bands):
            ax.axhline(0, color="#999", lw=0.8)
            ax.fill_between(xv, lo, hi, color=color, alpha=0.20)
            ax.plot(xv, lo, color=color, lw=1.0)
            ax.plot(xv, hi, color=color, lw=1.0)
            ax.set_title(title, fontsize=8, loc="left")
            ax.set_ylabel(ylabel, fontsize=8)
            lo_v = min(float(np.nanmin(lo)), 0.0)
            hi_v = max(float(np.nanmax(hi)), 0.0)
            span = (hi_v - lo_v) or 1.0
            ax.set_ylim(lo_v - 0.12 * span, hi_v + 0.18 * span)

        for ax in axes:
            ax.grid(True, alpha=0.3)
            ax.tick_params(labelsize=7)
            ax.set_xlim(-X_PAD * xL, (1 + X_PAD) * xL)
        axes[-1].set_xlabel("x [mm]", fontsize=8)
        self.stack_axes(len(axes), 20, 36)      # čísla na ose x má každý graf
        self.draw()


class SectionCanvas(MplCanvas):
    """Náhled tvaru průřezu s těžištěm, hlavními osami a středem smyku.
    Pro kompozit zobrazuje VŠECHNA tělesa s reálně vyřezanými dírami."""

    def __init__(self):
        super().__init__(figsize=(4, 4))

    @staticmethod
    def _signed_area(poly):
        s = 0.0
        n = len(poly)
        for i in range(n):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % n]
            s += x1 * y2 - x2 * y1
        return s / 2.0

    @classmethod
    def _add_body_patch(cls, ax, outer, holes,
                        facecolor="#b4cdeb", edgecolor="#30568f", lw=1.4, alpha=0.9):
        """Vykreslí jedno těleso (vnější obrys + díry) jako jeden PathPatch
        s vyřezanými dírami (non-zero winding s opačnou orientací děr)."""
        if not outer or len(outer) < 3:
            return
        verts = []
        codes = []

        def _add_poly(poly, reverse=False):
            pts = list(reversed(poly)) if reverse else list(poly)
            for i, (x, y) in enumerate(pts):
                codes.append(MplPath.MOVETO if i == 0 else MplPath.LINETO)
                verts.append((x, y))
            # CLOSEPOLY vrchol musí být znovu prvním bodem cesty
            codes.append(MplPath.CLOSEPOLY)
            verts.append(pts[0])

        # vnější obrys: vždy CCW (kladný signed area)
        outer_ccw = cls._signed_area(outer) > 0
        _add_poly(outer, reverse=not outer_ccw)
        # díry: opačná orientace než outer ⇒ CW (záporný signed area)
        for h in holes:
            if len(h) < 3:
                continue
            h_ccw = cls._signed_area(h) > 0
            _add_poly(h, reverse=h_ccw)   # CCW → reverse na CW
        path = MplPath(verts, codes)
        patch = PathPatch(path, facecolor=facecolor, edgecolor=edgecolor,
                          lw=lw, alpha=alpha)
        ax.add_patch(patch)

    def plot(self, section, raw_frame=False):
        """`raw_frame=True` vykreslí geometrii v ZADÁVANÉ soustavě (počátek 0,0 =
        osový kříž tam, kam míří zadané souřadnice), těžiště vyznačí zvlášť.
        Vhodné pro editor (konstrukční tvar, polygon), kde jinak zadaná poloha
        nesedí s obrázkem centrovaným na těžiště. Výchozí False = centrováno na
        těžiště (jako dřív)."""
        self.fig.clear()
        ax = self.fig.add_subplot(111)
        ax.set_aspect("equal")
        if section is None or not section.valid:
            ax.text(0.5, 0.5, tr("Neplatný průřez"), ha="center", va="center")
            ax.axis("off")
            self.draw()
            return

        # posun geometrie zpět do zadávané soustavy (centroidální coords +
        # těžiště v zadání); pro raw_frame=False je nulový (beze změny)
        ox = float(getattr(section, "cx_raw", 0.0)) if raw_frame else 0.0
        oz = float(getattr(section, "cz_raw", 0.0)) if raw_frame else 0.0

        def _sh(poly):
            return [(x + ox, y + oz) for x, y in poly]

        all_ys = []
        all_zs = []

        if getattr(section, "bodies_c", None):
            # kompozit: vykresli každé tělo jako celek s vyřezanými dírami
            for outer, holes in section.bodies_c:
                self._add_body_patch(ax, _sh(outer), [_sh(h) for h in holes])
                for q in _sh(outer):
                    all_ys.append(q[0]); all_zs.append(q[1])
                for h in holes:
                    for q in _sh(h):
                        all_ys.append(q[0]); all_zs.append(q[1])
        elif section.pts:
            pc = _sh(section._pts_c)
            self._add_body_patch(ax, pc, [])
            all_ys = [p[0] for p in pc]
            all_zs = [p[1] for p in pc]
        elif section._sl_circ:
            # kruh / trubka: vykresli plný kruh nebo mezikruží jako patch
            # s plochou i obrysovou čárou (střed = těžiště, tj. počátek)
            r_out = getattr(section, "_circle_r_out", None)
            r_in = getattr(section, "_circle_r_in", 0.0) or 0.0
            if r_out is None:
                # fallback: odvoď vnější poloměr z vrstev
                r_out = max(max(abs(yl), abs(yr))
                            for _, _, yl, yr in section._sl_circ) * 1e3
            if r_in > 1e-9:
                patch = Annulus((ox, oz), r_out, width=r_out - r_in,
                                facecolor="#b4cdeb", edgecolor="#30568f",
                                lw=1.4, alpha=0.9)
            else:
                patch = Circle((ox, oz), r_out,
                               facecolor="#b4cdeb", edgecolor="#30568f",
                               lw=1.4, alpha=0.9)
            ax.add_patch(patch)
            all_ys.extend([ox - r_out, ox + r_out])
            all_zs.extend([oz - r_out, oz + r_out])

        # limity tak, aby celý kompozit byl vidět včetně rezervy
        if all_ys and all_zs:
            pad = 0.06 * max(max(all_ys)-min(all_ys), max(all_zs)-min(all_zs), 1.0)
            ax.set_xlim(min(all_ys)-pad, max(all_ys)+pad)
            ax.set_ylim(min(all_zs)-pad, max(all_zs)+pad)

        # těžiště (v zadávané soustavě posunuté na svou skutečnou polohu)
        ax.plot(ox, oz, "+", color="#c62828", ms=14, mew=2,
                label=tr("těžiště") if raw_frame else None)
        # osy: v raw_frame je počátek (0,0) = zadávaný osový kříž
        ax.axhline(0, color="#3070c8", lw=0.8, alpha=0.6)
        ax.axvline(0, color="#3070c8", lw=0.8, alpha=0.6)
        if raw_frame:
            ax.legend(loc="best", fontsize=7, framealpha=0.7)
        # střed smyku
        if abs(section.z_SC) > 1e-6 or abs(section.y_SC) > 1e-6:
            ax.plot(section.y_SC + ox, section.z_SC + oz, "x", color="#2e7d32",
                    ms=10, mew=2, label=tr("střed smyku"))
        # indikátor kompozitu (kolik těles je vyhodnoceno)
        if getattr(section, "bodies_c", None) and len(section.bodies_c) > 1:
            ax.set_title(tr("Průřez (kompozit, %d těles)") % len(section.bodies_c),
                         fontsize=9)
        else:
            ax.set_title(tr("Průřez"), fontsize=9)
        ax.set_xlabel("y [mm]", fontsize=8)
        ax.set_ylabel("z [mm]", fontsize=8)
        ax.grid(True, alpha=0.3)
        ax.tick_params(labelsize=7)
        self.draw()


class StressCanvas(MplCanvas):
    """Diagram napětí po výšce průřezu (σ, τ, von Mises)."""

    def __init__(self):
        super().__init__(figsize=(5, 4))

    def clear_plot(self, text):
        """Místo průběhů jen důvod, proč chybí (žádné nulové napětí)."""
        self.fig.clear()
        ax = self.fig.add_subplot(111)
        ax.text(0.5, 0.5, text, ha="center", va="center", wrap=True)
        ax.axis("off")
        self.draw()

    def plot(self, section, N, V, M, Mk, Vy=0.0, Mz=0.0,
             B=0.0, T_sv=None, T_w=0.0, warping=False, tau_exact=False, samples=160,
             assessed=None):
        """`samples` = hustota bodů po výšce, stejná jako v posouzení.
        `assessed` = (σ, τ, σ_red) z posouzení: kde je posouzení konzervativní a
        průběh jeho hodnoty nedosáhne, vyznačí se čárkovaně i v popisku."""
        self.fig.clear()
        if section is None or not section.valid:
            ax = self.fig.add_subplot(111)
            ax.text(0.5, 0.5, tr("Bez průřezu"), ha="center", va="center")
            ax.axis("off")
            self.draw()
            return

        prof = stress_profile(
            section, N, V, M, Mk, n=samples, Vy=Vy, Mz=Mz,
            B=B, T_sv=T_sv, T_w=T_w, warping=warping, tau_exact=tau_exact,
        )
        z = np.array(prof.z)
        sigma = np.array(prof.sigma)
        tau = np.array(prof.tau)
        mises = np.array(prof.mises)

        # zaokrouhlovací šum (V ≈ 1e-9 N uprostřed nosníku) není průběh napětí
        noise = 1e-6*max((np.nanmax(np.abs(a), initial=0.0) for a in (sigma, tau, mises)))
        sigma, tau, mises = (a if np.nanmax(np.abs(a), initial=0.0) > noise
                             else np.where(np.isnan(a), a, 0.0) for a in (sigma, tau, mises))

        axes = self.fig.subplots(1, 3, sharey=True)
        data = [("σ [MPa]", sigma, "#1565c0"),
                ("τ [MPa]", tau, "#2e7d32"),
                ("σ_red [MPa]", mises, "#c62828")]
        for ax, (title, arr, color), limit in zip(axes, data, assessed or (None,)*3):
            ax.axvline(0, color="#999", lw=0.8)
            ax.plot(arr, z, color=color, lw=1.5)
            ax.fill_betweenx(z, arr, 0, color=color, alpha=0.15)
            ax.set_xlabel(title, fontsize=8)
            ax.grid(True, alpha=0.3)
            ax.tick_params(labelsize=7)
            fin = arr[np.isfinite(arr)]
            if fin.size:
                legend = f"max {num(float(fin.max()))}\nmin {num(float(fin.min()))}"
                peak = float(fin[np.argmax(np.abs(fin))])
                if limit is not None and abs(limit - abs(peak)) > max(noise, 1e-3*limit):
                    ax.axvline(math.copysign(limit, peak), color=color, lw=1.0, ls="--")
                    legend += f"\n{tr('posouzení')} {num(limit)}"
                ax.set_title(legend, fontsize=7, loc="left", color=color)
        axes[0].set_ylabel(tr("z [mm od těžiště]"), fontsize=8)
        self.fig.suptitle(f"{tr('Napjatost')}  (M={round(M) + 0} N·mm, V={round(V) + 0} N)", fontsize=9)
        self.draw()


class RFStripCanvas(BeamAxisCanvas):
    """Nízký pruh s řídicím RF podél nosníku nad kresbou průřezu."""

    def __init__(self):
        super().__init__(figsize=(6, 1.1))
        self.setFixedHeight(96)

    def plot(self, reserves, parts):
        self.fig.clear()
        ax = self.fig.add_subplot(111)
        # obě strany rozhraní; úsek bez posouzení přeruší čáru (NaN)
        stations = sorted((r for g in reserves for r in (g, *g.other_sides)),
                          key=lambda r: r.x if r.x_eval is None else r.x_eval)
        lowest = min((r.RF for r in stations), default=math.inf)
        if not math.isfinite(lowest):
            ax.text(0.5, 0.5, tr("Bez dat"), ha="center", va="center", color="#888")
            ax.axis("off")
            self.draw()
            return
        # u podpor RF roste nade všechny meze → osa je oříznutá, křivka z ní vyjede
        cap = max(1.5, 4.0 * lowest)
        line = [(r.x, min(r.RF, 100.0 * cap)) for r in stations]
        line += [((p["x1"] + p["x2"]) / 2.0, math.nan) for p in parts if not p["crit"]]
        line.sort(key=lambda t: t[0])
        length = max(p["x2"] for p in parts)
        ax.plot(*zip(*line), color="#1565c0", lw=1.4)
        ax.axhline(1.0, color="#c62828", lw=0.9, ls="--")
        worst = min(stations, key=lambda r: r.RF)
        ax.plot(worst.x, worst.RF, "o", color="#1565c0", ms=5)
        ax.set_xlim(-X_PAD * length, (1 + X_PAD) * length)
        ax.set_ylim(0, cap * 1.08)
        ax.set_ylabel("RF", fontsize=8)
        ax.set_xlabel("x [mm]", fontsize=7)
        ax.tick_params(labelsize=7)
        ax.grid(True, alpha=0.3)
        self.draw()


class MarginCanvas(BeamAxisCanvas):
    """Průběh materiálových i lokálně-stabilitních RF podél nosníku."""

    def __init__(self):
        super().__init__(figsize=(6, 3))

    def plot(self, margins):
        self.fig.clear()
        ax = self.fig.add_subplot(111)
        if not margins:
            ax.text(0.5, 0.5, tr("Bez dat"), ha="center", va="center")
            ax.axis("off")
            self.draw()
            return
        x = np.array([m.x for m in margins])

        def clean(vals):
            return np.array([
                v if v is not None and math.isfinite(v) else np.nan for v in vals
            ])

        ry = clean([m.RF_yield for m in margins])
        ru = clean([m.RF_ultimate for m in margins])
        rl = clean([m.RF_local_buckling for m in margins])
        rc = clean([m.RF_crippling for m in margins])
        curves = [
            (ry, "#1565c0", "RF_yield"),
            (ru, "#2e7d32", "RF_ultimate"),
            (rl, "#ef6c00", "RF_local"),
            (rc, "#6a1b9a", "RF_crippling"),
        ]
        for arr, color, label in curves:
            if not np.all(np.isnan(arr)):
                j = int(np.nanargmin(arr))
                ax.plot(x, arr, color=color, lw=1.6,
                        label=f"{label}   ▼ min {num(arr[j])} (x = {pos(x[j])})")
                ax.plot(x[j], arr[j], "v", color=color, ms=6)
        ax.axhline(1.0, color="#c62828", lw=1.0, ls="--", label="RF = 1")

        # červené podbarvení podle skutečně řídicího RF včetně lokální stability
        rf_min = clean([m.RF for m in margins])
        ax.fill_between(x, rf_min, 1.0, where=(rf_min < 1.0), color="#c62828", alpha=0.3)

        # adaptivní strop osy: RF u podpor/konců vystřeluje (σ→0 → RF→∞).
        # Strop volíme z PERCENTILU řídicí křivky (ne z poměru k minimu), takže
        # je robustní i když jsou minima i maxima velká. Spodek vždy 0.
        finite = rf_min[np.isfinite(rf_min)]
        clipped = False
        if finite.size:
            rfmin = float(np.min(finite))
            p90 = float(np.percentile(finite, 90))   # typický „vysoký" řídicí RF
            cap = max(1.5, 1.25 * rfmin, 1.15 * p90)
            true_top = float(np.nanmax(np.where(np.isfinite(rf_min), rf_min, 0.0)))
            if true_top > cap * 1.15:
                ax.set_ylim(0, cap * 1.12)           # +12 % headroom na popisky
                clipped = True
        if not clipped:
            ax.set_ylim(bottom=0)
        ax.set_xlabel("x [mm]", fontsize=8)
        ax.set_ylabel("RF [-]", fontsize=8)
        title = tr("Rezervní faktor podél nosníku")
        if clipped:
            title += tr("  (osa oříznuta)")
        ax.set_title(title, fontsize=9)
        ax.grid(True, alpha=0.3)
        ax.tick_params(labelsize=7)
        self.fig.legend(fontsize=7, loc="outside lower left", frameon=False)
        self.draw()
