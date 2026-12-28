"""Texty karet Výsledky, Průřez, Místa a Kombinace a výběr místa na nosníku (bez Qt).

Řádky jsou seznamy buněk; :func:`to_text` z nich udělá text oddělený tabulátory,
který se dá vložit do Excelu. Hodnoty se tu nepočítají, berou se z `analysis`,
stejně jako v grafech a protokolu.
"""
from __future__ import annotations

from dataclasses import dataclass

from .analysis import (beam_column_check, buckling_check, curve_points,
                       peaks_x, reserves_along_beam, station_sides)
from .i18n import tr
from .settings import fmt, local

CRITICAL = ("crit",)
_ZERO_REL = 1e-6          # menší podíl z největší veličiny skupiny = numerický šum
_FORCES = ("N", "V", "V_y")
_MOMENTS = ("M", "M_z", "Mk")
_LABEL = {"V_y": "Vy", "M_z": "Mz", "T_sv": "Tsv", "T_w": "Tω"}


# ── čísla a text ──────────────────────────────────────────────────────────────
def num(value) -> str:
    """Číslo podle Nastavení (místa, formát), bez záporné nuly."""
    text = fmt(value)
    if text.startswith("-") and not text.strip("-0."):
        text = text[1:]
    return local(text)


def legend_num(value, scale) -> str:
    """Číslo do legendy grafu. Malou hodnotu (pootočení v rad), kterou by místa
    z Nastavení zaokrouhlila na 0.00, vypíše na tři platné číslice. `scale` je
    největší hodnota křivky; co je proti ní zanedbatelné, je numerický šum."""
    text = num(value)
    digits = "".join(c for c in text if c.isdigit()).lstrip("0")
    small = _ZERO_REL * abs(scale) < abs(value) < 1.0
    if small and len(digits) < 2 and "e" not in text:
        return local(f"{value:.3g}")
    return text


def pos(x) -> str:
    """Souřadnice x na 0,1 mm, celá čísla bez desetin."""
    return local(f"{x:.1f}".removesuffix(".0"))


def to_text(rows) -> str:
    """Řádky → text s tabulátory. Oddělovač desetin už mají buňky podle Nastavení."""
    return "\n".join("\t".join(row) for row in rows)


# ── výběr místa ───────────────────────────────────────────────────────────────
@dataclass
class Place:
    """Vybrané místo: `sides` = posouzení po stranách, `active` = zvolená strana."""
    key: tuple                 # ("crit",) | ("seg", i) | ("cp", x, i) | ("x", x, strana)
    x: float
    sides: list
    active: int = 0
    governing: bool = False    # nejnižší RF celého nosníku

    @property
    def d(self) -> dict:
        return self.sides[self.active]


def governing(stations):
    """Řídicí stanice: nejnižší RF, při shodě vyšší σ_red, potom menší x."""
    return min(stations, key=lambda r: (r.RF, -r.mises_max, r.x), default=None)


def _worst_side(sides) -> int:
    rated = [i for i, d in enumerate(sides) if d.get("RF") is not None]
    return min(rated, key=lambda i: (sides[i]["RF"], -sides[i]["mises_max"]), default=0)


def _of_segment(sides, seg_index) -> int:
    """Strana ležící v daném úseku; leží-li v něm obě, ta horší."""
    own = [i for i, d in enumerate(sides) if d["seg_index"] == seg_index]
    return own[_worst_side([sides[i] for i in own])] if own else _worst_side(sides)


def _snap(result, x):
    """Ruční x má přesnost 0,1 mm; uzel, který se na něj zaokrouhlí, má přednost."""
    nodes = [float(e[k]) for e in result.elements for k in ("xs", "xe")]
    near = min(nodes, key=lambda n: abs(n - x), default=x)
    return near if abs(near - x) <= 0.05 + 1e-9 else x


def snap_points(state, result, reserves) -> list:
    """Místa, ke kterým se přichytí klik do grafu: podpory, klouby, zatížení,
    kontrolní body, hranice úseků, extrémy a kritický řez."""
    from .sections_along import normalized_segments
    xs = [float(o.x) for o in (*state.supports, *state.hinges, *state.control_points)]
    for load in state.loads:
        ends = ("x1", "x2") if load.type in ("distributed", "thermal") else ("x",)
        xs += [float(getattr(load, a)) for a in ends]
    for seg in normalized_segments(state):
        xs += [float(seg.x1), float(seg.x2)]
    points = curve_points(result)
    scales = _scales(points)
    limits = [(a, max(1e-6, _ZERO_REL * scales[a])) for a, _ in _quantities(state)]
    for attr, limit in [*limits, ("w", 1e-9), ("v", 1e-9)]:
        values = [getattr(p, attr) for p in points]
        for best in (max(values), min(values)):
            if abs(best) > limit:
                xs.append(points[values.index(best)].x)
    crit = governing(reserves)
    if crit is not None:
        xs.append(crit.x)
    length = float(result.points[-1].x)
    return sorted({x for x in xs if 0.0 <= x <= length})


def pick_x(x, tolerance, points, length) -> float:
    """Místo pro klik v x: nejbližší význačný bod do `tolerance`, jinak x
    zaokrouhlené podle toho, jak přesně se dá v daném měřítku trefit."""
    x = max(0.0, min(length, x))
    near = min(points, key=lambda p: abs(p - x), default=None)
    if near is not None and abs(near - x) <= tolerance:
        return near
    return min(length, round(x, 0 if tolerance >= 1.0 else 1))


def resolve_place(key, state, result, reserves, parts) -> Place | None:
    """Najde vybrané místo ve výsledku. Místo, které už neexistuje, nahradí
    kritickým řezem. None = není z čeho vybírat (nespočteno, nestabilní)."""
    if result is None or not result.is_stable or not result.points:
        return None
    kind = key[0]
    length = float(result.points[-1].x)
    if kind == "seg" and 0 <= key[1] < len(parts):
        part = parts[key[1]]
        x = part["crit"].x if part["crit"] else (part["x1"] + part["x2"]) / 2.0
        sides = station_sides(result, state, x)
        active = _of_segment(sides, part["idx"])
    elif kind == "cp" and any(abs(float(c.x) - key[1]) < 1e-9 for c in state.control_points):
        x = key[1]
        sides = station_sides(result, state, x)
        active = _worst_side(sides) if key[2] is None else _of_segment(sides, key[2])
    elif kind == "x" and 0.0 <= key[1] <= length + 0.05:
        x = _snap(result, key[1])
        sides = station_sides(result, state, x)
        active = next((i for i, d in enumerate(sides) if d["seg_side"] == key[2]),
                      _worst_side(sides))
    else:
        key = CRITICAL
        crit = governing(reserves)
        x = crit.x if crit else length / 2.0
        sides = station_sides(result, state, x)
        active = _worst_side(sides)
    place = Place(key, sides[0]["x"], sides, active)
    crit = governing(reserves)
    place.governing = bool(
        crit and abs(crit.x - place.x) <= 1e-6 and active == _worst_side(sides))
    return place


# ── společné kusy ─────────────────────────────────────────────────────────────
def _vlasov(state) -> bool:
    return getattr(state, "torsion_theory", "saint-venant") == "vlasov"


def _quantities(state):
    """[(atribut, jednotka)] v pořadí, v jakém se vypisují."""
    q = [("M", "N·mm"), ("V", "N"), ("N", "N"), ("V_y", "N"), ("M_z", "N·mm"), ("Mk", "N·mm")]
    if _vlasov(state):
        q += [("T_sv", "N·mm"), ("T_w", "N·mm"), ("B", "N·mm²")]
    return q


def _scales(points):
    def top(attrs):
        return max((abs(getattr(p, a, 0.0)) for p in points for a in attrs), default=0.0)
    forces, moments = top(_FORCES), top(_MOMENTS)
    scale = dict.fromkeys(_FORCES, forces)
    scale.update(dict.fromkeys((*_MOMENTS, "T_sv", "T_w"), moments))
    scale["B"] = top(("B",))
    return scale


def _is_zero(values, scale) -> bool:
    return max(abs(v) for v in values) <= max(1e-6, _ZERO_REL * scale)


def _criterion(name) -> str:
    return {"yield": "Re", "ultimate": "Rm",
            "local_buckling": tr("lokální boulení"),
            "crippling": "crippling"}.get(name, name)


def _unavailable(d) -> list:
    return [tr("⚠ Posouzení není dostupné"), tr(d.get("assessment_note") or "")]


@dataclass
class Status:
    ok: bool
    available: bool
    text: str


def reserve_status(place) -> Status:
    """Věta do zvýrazněného pruhu nad průřezem."""
    d = place.d
    where = f"{tr('úsek')} {d['seg_index'] + 1}, x = {pos(place.x)} mm"
    if d["seg_side"]:
        where += f" {tr(d['seg_side'])}"
    if d.get("RF") is None:
        return Status(False, False, f"{tr('Posouzení není dostupné')} · {where}")
    ok = d["RF"] >= 1.0
    text = (f"{tr('řez vyhovuje') if ok else tr('řez nevyhovuje')} · "
            f"{tr('rozhoduje')} {_criterion(d['critical'])} · {where}")
    if place.governing:
        text += f" · {tr('nejhorší místo nosníku')}"
    return Status(ok, True, text)


# ── karta Výsledky: přehled ───────────────────────────────────────────────────
def _reaction_rows(state, result):
    columns = [("Rz [N]", "Rz", _FORCES), ("Rx [N]", "Rx", _FORCES), ("Ry [N]", "Ry_force", _FORCES),
               ("My [N·mm]", "Ry", _MOMENTS), ("Mz [N·mm]", "Rz_moment", _MOMENTS),
               ("Mx [N·mm]", "Rx_torsion", _MOMENTS)]
    if _vlasov(state):
        columns.append(("B [N·mm²]", "B_warping", ("B",)))
    scales = _scales(result.points)
    attr_of = {"N": "Rx", "V": "Rz", "V_y": "Ry_force", "M": "Ry", "M_z": "Rz_moment",
               "Mk": "Rx_torsion", "B": "B_warping"}

    def visible(attr, group):
        values = [getattr(r, attr, 0.0) for r in result.reactions] or [0.0]
        scale = max([scales[g] for g in group]
                    + [abs(getattr(r, attr_of[g], 0.0)) for r in result.reactions for g in group])
        return not _is_zero(values, scale)

    shown = [c for c in columns if c[1] == "Rz" or visible(c[1], c[2])]
    rows = [[tr("REAKCE"), "x [mm]"] + [c[0] for c in shown]]
    for i, r in enumerate(result.reactions, 1):
        rows.append([f"{tr('Podpora')} {i}", pos(r.x)]
                    + [num(getattr(r, c[1], 0.0)) for c in shown])
    return rows


def _extreme_rows(state, result):
    points = curve_points(result)
    scales = _scales(points)
    rows = [[tr("EXTRÉMY"), tr("hodnota"), tr("jednotka"), "x [mm]"]]
    zero = []

    def add(label, attr, unit, limit):
        values = [getattr(p, attr, 0.0) for p in points]
        if max(abs(v) for v in values) <= limit:
            zero.append(label)
            return
        tol = 1e-9 * max(abs(v) for v in values)
        for name, best in (("max", max(values)), ("min", min(values))):
            x = next(p.x for p, v in zip(points, values) if abs(v - best) <= tol)
            rows.append([f"{label} {name}", num(best), unit, pos(x)])

    for attr, unit in _quantities(state):
        add(_LABEL.get(attr, attr), attr, unit, max(1e-6, _ZERO_REL * scales[attr]))
    if _vlasov(state):
        add("θ'", "warping_rate", "1/mm", 1e-15)
    for label, attr in ((tr("w (průhyb)"), "w"), (tr("v (vodorovně)"), "v"), (tr("u (osově)"), "u")):
        add(label, attr, "mm", 1e-9)
    if zero:
        rows.append([tr("nulové:"), ", ".join(zero)])
    return rows


def _place_rows(state, result, place):
    rows = [[tr("V MÍSTĚ x"), pos(place.x), "mm"]]
    sides = place.sides
    if len(sides) == 2:
        rows.append(["", tr("vlevo"), tr("vpravo")])
    scales = _scales(result.points)
    zero = []
    for attr, unit in _quantities(state):
        label = _LABEL.get(attr, attr)
        values = [d[attr] for d in sides]
        if attr not in ("M", "V") and _is_zero(values, scales[attr]):
            zero.append(label)
            continue
        rows.append([label, *(num(v) for v in values), unit])
    for label, attr, factor, unit in (
            (tr("w (průhyb)"), "w", 1.0, "mm"), (tr("v (vodorovně)"), "v", 1.0, "mm"),
            (tr("u (osově)"), "u", 1.0, "mm"), (tr("φ (pootočení)"), "phi", 57.29577951308232, "°"),
            (tr("θ (zkroucení)"), "theta", 57.29577951308232, "°")):
        if attr in ("w", "phi") or abs(sides[0][attr]) > 1e-9:
            rows.append([label, *(num(d[attr] * factor) for d in sides), unit])
    if _vlasov(state):
        top = max(abs(p.warping_rate) for p in result.points)
        if top > 1e-12:
            rows.append([tr("θ' (deplanace)"),
                         *(legend_num(d["warping_rate"], top) for d in sides), "1/mm"])
    rows.append([tr("úsek"), *(str(d["seg_index"] + 1) for d in sides)])
    if any(d.get("RF") is None for d in sides):
        rows += [_unavailable(d) for d in sides if d.get("RF") is None]
    if any(d.get("RF") is not None for d in sides):
        rows.append(["σ_red", *(num(d["mises_max"]) if d.get("RF") is not None else "—"
                                for d in sides), "MPa"])
        rows.append(["RF", *(num(d["RF"]) if d.get("RF") is not None else "—" for d in sides)])
    if zero:
        rows.append([tr("nulové:"), ", ".join(zero)])
    return rows


def _compression_checks(state, result) -> list:
    """[(popisek, posouzení)] vzpěru a tlaku s ohybem; netlačený nosník žádné nemá."""
    out = []
    for label, check in ((tr("RF vzpěr"), buckling_check), (tr("RF tlak + ohyb"), beam_column_check)):
        try:
            res = check(state, result)
        except Exception:
            res = None
        if res is not None:
            out.append((label, res))
    return out


def _whole_beam_rows(state, result, reserves, parts):
    rows = [[tr("CELÝ NOSNÍK"), tr("hodnota"), "", "x [mm]"]]
    crit = governing(reserves)
    if crit is not None:
        rows.append(["RF min", num(crit.RF), _criterion(crit.critical), pos(crit.x)])
        for label, attr in (("σ max", "sigma_max"), ("τ max", "tau_max"), ("σ_red max", "mises_max")):
            top = max(reserves, key=lambda r: getattr(r, attr))
            rows.append([label, num(getattr(top, attr)), "MPa", pos(top.x)])
    # tlačený nosník: RF průřezu sám nestačí, vzpěr může být horší
    for label, res in _compression_checks(state, result):
        rows.append([label, num(res.rf_min), res.crit_label])
    rated = {p["idx"] for p in parts if p["crit"]}
    from .sections_along import normalized_segments
    for i in range(len(normalized_segments(state))):
        if i not in rated:
            rows.append([f"⚠ {tr('úsek')} {i + 1}: {tr('Posouzení není dostupné')}"])
    return rows


def overview_rows(state, result, reserves, parts, place) -> list:
    """Přehled na kartě Výsledky: reakce, extrémy, zvolené místo, celý nosník."""
    if result is None:
        return [[tr("(stiskněte Spočítat)")]]
    if place is None:
        return [["⚠ " + tr(result.error_message or "Výsledek není k dispozici.")]]
    return [*_reaction_rows(state, result), [],
            *_extreme_rows(state, result), [],
            *_place_rows(state, result, place), [],
            *_whole_beam_rows(state, result, reserves, parts)]


# ── karty Místa a Kombinace ───────────────────────────────────────────────────
@dataclass
class TableRow:
    """Řádek tabulky; `key` = co řádek vybírá, `rf` = číslo pro řazení a zvýraznění."""
    key: tuple
    cells: list
    rf: float | None = None


@dataclass
class Table:
    header: list
    rows: list


def _reasons(state, result, reserves, acting) -> dict:
    """{x: [důvody]} důležitých míst nosníku. Místa do 0,05 mm od sebe splynou."""
    from .sections_along import normalized_segments
    places: dict = {}

    def add(x, reason):
        x = float(x)
        near = next((p for p in places if abs(p - x) <= 0.05), x)
        reasons = places.setdefault(near, [])
        if reason not in reasons:
            reasons.append(reason)

    crit = governing(reserves)
    if crit is not None:
        add(crit.x, tr("nejnižší RF"))
    for attr in acting:
        label = _LABEL.get(attr, attr)
        # u hlavních veličin i další špičky, u ostatních stačí největší
        for i, x in enumerate(peaks_x(result, attr)[:3 if attr in ("M", "V", "Mk") else 1]):
            add(x, f"{tr('největší')} {label}" if i == 0 else tr("%d. špička %s") % (i + 1, label))
    for i, support in enumerate(state.supports):
        add(support.x, f"{tr('podpora')} {i + 1}")
    for i, point in enumerate(state.control_points):
        add(point.x, (point.name or "").strip() or f"K{i + 1}")
    for segment in normalized_segments(state)[1:]:
        add(segment.x1, tr("rozhraní úseků"))
    length = float(result.points[-1].x)
    return {x: places[x] for x in sorted(places) if -0.05 <= x <= length + 0.05}


def place_table(state, result, reserves) -> Table:
    """Důležitá místa nosníku podle x. Kde se strany liší, má místo dva řádky."""
    if result is None or not result.is_stable or not result.points:
        return Table([], [])
    scales = _scales(result.points)
    points = curve_points(result)
    acting = [(a, unit) for a, unit in _quantities(state) if a not in ("T_sv", "T_w")
              and (a in ("M", "V") or not _is_zero([getattr(p, a) for p in points], scales[a]))]
    header = ["x [mm]", tr("strana"), "RF", tr("proč"),
              *(f"{_LABEL.get(a, a)} [{unit}]" for a, unit in acting)]
    rows = []
    peaked = [a for a, _ in acting if not _is_zero([getattr(p, a) for p in points], scales[a])]
    for x, reasons in _reasons(state, result, reserves, peaked).items():
        sides = station_sides(result, state, x)
        shown_rf = [num(d["RF"]) if d.get("RF") is not None else "—" for d in sides]
        if len(sides) == 2 and shown_rf[0] == shown_rf[1] and all(
                abs(sides[0][a] - sides[1][a]) <= 1e-4 * scales[a] for a, _ in acting):
            sides = [{**sides[0], "seg_side": None}]
        worst = _worst_side(sides)
        for i, d in enumerate(sides):
            side = d["seg_side"]
            # nejnižší RF patří jen straně, na které opravdu je
            named = [r for r in reasons if r != tr("nejnižší RF") or shown_rf[i] == shown_rf[worst]]
            rows.append(TableRow(
                ("x", x, side),
                [pos(x), tr(side) if side else "", shown_rf[i], ", ".join(named),
                 *(num(d[a]) for a, _ in acting)], d.get("RF")))
    return Table(header, rows)


def sorted_by_reserve(rows) -> list:
    """Místa od nejnižšího RF; strany téhož místa zůstanou u sebe."""
    lowest: dict = {}
    for row in rows:
        rf = float("inf") if row.rf is None else row.rf
        lowest[row.key[1]] = min(rf, lowest.get(row.key[1], rf))
    return sorted(rows, key=lambda row: (lowest[row.key[1]], row.key[1]))


@dataclass
class CombinationSummary:
    """Nejhorší místo a extrémy jedné kombinace (čísla, bez formátování)."""
    id: str
    name: str
    problem: str = ""
    crit: object = None
    M_max: float = 0.0
    M_min: float = 0.0
    V_abs: float = 0.0
    w_abs: float = 0.0
    compression: float | None = None     # nižší z RF vzpěru a RF tlaku s ohybem


def summarize_combination(state, combination) -> CombinationSummary:
    """Spočte jednu kombinaci. Trvá jako celý výpočet, volat mimo hlavní vlákno."""
    from .solver import solve_beam
    out = CombinationSummary(combination.id, combination.name)
    result = solve_beam(state, factors=combination.factors)
    if not result.is_stable or not result.points:
        out.problem = result.error_message or "Výsledek není k dispozici."
        return out
    points = curve_points(result)
    moments = [p.M for p in points]
    out.crit = governing(reserves_along_beam(result, state))
    out.M_max, out.M_min = max(moments), min(moments)
    out.V_abs = max(abs(p.V) for p in points)
    out.w_abs = max(abs(p.w) for p in points)
    out.compression = min((res.rf_min for _, res in _compression_checks(state, result)),
                          default=None)
    return out


def combination_table(summaries) -> Table:
    """Jeden řádek na kombinaci. Sloupec vzpěru jen když je některá tlačená."""
    compressed = any(s.compression is not None for s in summaries)
    header = [tr("Kombinace"), "RF min", "x [mm]", tr("rozhoduje"),
              *([tr("RF vzpěr")] if compressed else []),
              "M max [N·mm]", "M min [N·mm]", "|V| max [N]", "|w| max [mm]"]
    rows = []
    for s in summaries:
        if s.problem:
            rows.append(TableRow((s.id,), [s.name, *[""] * (len(header) - 2), "⚠ " + tr(s.problem)]))
            continue
        crit = s.crit
        rated = (["—", "", tr("Posouzení není dostupné")] if crit is None else
                 [num(crit.RF), pos(crit.x), _criterion(crit.critical)])
        buckling = [] if not compressed else ["—" if s.compression is None else num(s.compression)]
        rows.append(TableRow((s.id,), [s.name, *rated, *buckling, num(s.M_max), num(s.M_min),
                                       num(s.V_abs), num(s.w_abs)],
                             None if crit is None else crit.RF))
    return Table(header, rows)


# ── karta Průřez ──────────────────────────────────────────────────────────────
def section_rows(state, place) -> list:
    """Zatížení řezu, napětí a RF ve zvoleném místě a na zvolené straně."""
    d = place.d
    rows = [[tr("ZATÍŽENÍ ŘEZU")]]
    scale = {}
    for group in (_FORCES, (*_MOMENTS, "T_sv", "T_w"), ("B",)):
        scale.update(dict.fromkeys(group, max(abs(d[a]) for a in group)))
    zero = []
    for attr, unit in _quantities(state):
        label = _LABEL.get(attr, attr)
        if attr not in ("M", "V") and _is_zero([d[attr]], scale[attr]):
            zero.append(label)
        else:
            rows.append([label, num(d[attr]), unit])
    if zero:
        rows.append([tr("nulové:"), ", ".join(zero)])
    rows.append([])
    if d.get("RF") is None:
        return rows + [_unavailable(d)]

    materials = d.get("materials") or []
    rows.append([tr("NAPĚTÍ")])
    if materials:
        rows.append([tr("materiál"), "σ max [MPa]", "τ max [MPa]", "σ_red max [MPa]"])
        for m in materials:
            rows.append([m["material"], num(m.get("sigma_max", 0)), num(m.get("tau_max", 0)),
                         num(m.get("mises_max", m.get("sigma_max", 0)))])
        if d.get("b1_fallback"):
            rows.append([tr("  ⚠ FEM pole selhalo – jen normálové σ (τ=0)!").strip()])
            if d.get("fallback_reason"):
                rows.append([tr("  Důvod").strip(), str(d["fallback_reason"])])
    else:
        rows.append([tr("materiál"), getattr(d["material"], "name", "?")])
        for label, attr, at in (("σ max", "sigma_max", "sigma_z"), ("τ max", "tau_max", "tau_z")):
            where = [] if d.get(at) is None else ["z [mm]", num(d[at])]
            rows.append([label, num(d[attr]), "MPa", *where])
        rows.append(["σ_red max", num(d["mises_max"]), "MPa"])
    if d.get("sigma_red_combined"):
        rows.append([tr("  σ_red = konzervativní σ⊕τ (špičky sečteny)").strip()])
    elif (d.get("sigma_z") is not None and d.get("tau_z") is not None
          and abs(d["sigma_z"] - d["tau_z"]) > 1e-6):
        rows.append([tr("  σ a τ jsou špičky v různých vláknech").strip()])

    rows += [[], [tr("REZERVNÍ FAKTOR")]]
    if materials:
        rows.append([tr("materiál"), "RF Re", "RF Rm"])
        rows += [[m["material"], num(m.get("RF_yield", 0)), num(m.get("RF_ultimate", 0))]
                 for m in materials]
    else:
        rows += [["RF Re", num(d["RF_yield"])], ["RF Rm", num(d["RF_ultimate"])]]
    if d.get("RF_local_buckling") is not None:
        rows.append([tr("RF lokální boulení"), num(d["RF_local_buckling"]),
                     tr(d.get("critical_wall", ""))])
    if d.get("RF_crippling") is not None:
        rows.append(["RF crippling", num(d["RF_crippling"])])
    rows.append([tr("RF řídicí"), num(d["RF"]), _criterion(d["critical"])])
    if d.get("local_stability_note"):
        rows.append([tr("Lokální stabilita"), tr(d["local_stability_note"])])
    return rows


def property_rows(section) -> list:
    """Charakteristiky průřezu, každá hodnota na vlastním řádku."""
    rows = [[tr("CHARAKTERISTIKY PRŮŘEZU")]]
    if section is None or not getattr(section, "valid", False):
        return rows + [[tr("neplatný průřez")]]

    def val(attr, default=0.0):
        return num(getattr(section, attr, default))
    return rows + [
        [tr("těžiště yT"), val("cx_raw"), "mm"],
        [tr("těžiště zT"), val("cz_raw"), "mm"],
        ["A", val("A"), "mm²"],
        ["Iy", val("Iy"), "mm⁴"],
        ["Iz", val("Iz"), "mm⁴"],
        ["Iyz", val("Iyz"), "mm⁴"],
        ["I1", val("I1"), "mm⁴"],
        ["I2", val("I2"), "mm⁴"],
        ["α", val("alpha"), "°"],
        ["IT", val("IT"), "mm⁴"],
        ["Iω", val("Iw"), "mm⁶"],
        [tr("metoda IT/Iω"),
         tr("FEM (přesné)") if getattr(section, "fem_used", False) else tr("scanline")],
        ["Wy_top", val("Wy_top"), "mm³"],
        ["Wy_bot", val("Wy_bot"), "mm³"],
        ["Wb,y = Iy/iy", val("Wb_y"), "mm³"],
        ["Wb,z = Iz/iz", val("Wb_z"), "mm³"],
        ["Wt = IT/it", val("Wb_t"), "mm³"],
        ["Wel,y", val("Wel_y"), "mm³"],
        ["Wpl,y", val("Wpl_y"), "mm³"],
        ["α_pl,y", val("alpha_pl", 1.0)],
        ["iy", val("iy"), "mm"],
        ["iz", val("iz"), "mm"],
        [tr("střed smyku z_SC"), val("z_SC"), "mm"],
        [tr("κ (Timoshenko)"), val("kappa")],
        ["A_sz", val("Asz"), "mm²"],
    ]
