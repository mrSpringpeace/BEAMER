"""Vstupní a výsledkové panely."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel,
    QPushButton, QScrollArea, QFrame,
    QTableWidget, QTableWidgetItem, QHeaderView, QSizePolicy, QLineEdit,
    QCheckBox, QToolButton, QMessageBox, QStackedWidget,
)
from PySide6.QtCore import Qt as _Qt, QSize


class CollapsibleBox(QWidget):
    """Sbalitelný panel – hlavička (QToolButton se šipkou) + skrývatelný obsah.

    Pokud je zadán `persist_key`, stav rozbalení se ukládá do SETTINGS a obnoví
    se napříč projekty i restarty."""
    def __init__(self, title="", expanded=False, persist_key=None):
        super().__init__()
        self._persist_key = persist_key
        if persist_key is not None:
            from ..settings import SETTINGS
            expanded = bool(SETTINGS.panel_expanded.get(persist_key, expanded))
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.toggle = QToolButton()
        self.toggle.setObjectName("collapsibleHeader")   # stylováno v theme.py (QSS)
        self.toggle.setText(title)
        self.toggle.setCheckable(True)
        self.toggle.setChecked(expanded)
        self.toggle.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        # dlouhý titulek (hlavně v EN) nesmí roztáhnout úzký panel – ořízne se,
        # celý je v tooltipu
        self.toggle.setMinimumWidth(1)
        self.toggle.setToolTip(title)
        self.toggle.setToolButtonStyle(_Qt.ToolButtonTextBesideIcon)
        self.toggle.setArrowType(_Qt.DownArrow if expanded else _Qt.RightArrow)
        self.toggle.toggled.connect(self._on_toggle)
        v.addWidget(self.toggle)
        # POZOR: content musí mít rodiče (self) DŘÍV, než se zavolá setVisible –
        # jinak je to parentless widget a setVisible(True) z něj na okamžik udělá
        # samostatné top-level okno (problikávající „malá okýnka" při každé
        # přestavbě panelu, např. po načtení projektu).
        self.content = QWidget(self)
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(10, 2, 2, 6)
        v.addWidget(self.content)
        self.content.setVisible(expanded)

    def _on_toggle(self, on):
        self.content.setVisible(on)
        self.toggle.setArrowType(_Qt.DownArrow if on else _Qt.RightArrow)
        if self._persist_key is not None:
            from ..settings import SETTINGS
            SETTINGS.panel_expanded[self._persist_key] = bool(on)
            SETTINGS.save()

    def setTitle(self, t):
        self.toggle.setText(t)
        self.toggle.setToolTip(t)

from ..model import (
    Material, Support, Hinge, ControlPoint, Load, CrossSectionDef, SectionSegment, Property, new_id,
)
from ..i18n import tr
from ..settings import fmt, SETTINGS
from .spin import NoWheelDoubleSpinBox, NoWheelComboBox

# parametry pro každý typ průřezu: (klíč, popisek, výchozí)
SECTION_PARAMS = {
    "rectangle": [("b", "šířka b", 100), ("h", "výška h", 200)],
    "box": [("B", "šířka B", 100), ("H", "výška H", 200), ("tw", "tl. stěny tw", 6)],
    "circle": [("D", "průměr D", 100)],
    "tube": [("Do", "vnější ⌀ Do", 100), ("t", "tloušťka t", 5)],
    "i_section": [("h", "výška h", 200), ("tw", "stojina tw", 6),
                  ("bf1", "horní pásnice bf1", 100), ("tf1", "tl. tf1", 10),
                  ("bf2", "dolní pásnice bf2", 100), ("tf2", "tl. tf2", 10),
                  ("r", "zaoblení koutů r", 6)],
    "t_section": [("h", "výška h", 200), ("b", "pásnice b", 120),
                  ("tw", "stojina tw", 8), ("tf", "pásnice tf", 12),
                  ("r", "zaoblení koutů r", 8)],
    "l_section": [("h", "výška h", 100), ("b", "šířka b", 100), ("t", "tloušťka t", 10),
                  ("r", "zaoblení koutů r", 10)],
    "c_section": [("h", "výška h", 200), ("b", "šířka b", 80), ("t", "tloušťka t", 8),
                  ("r", "zaoblení koutů r", 8)],
    "direct": [("A", "plocha A [mm²]", 1000.0),
               ("Iy", "moment setrvačnosti Iy [mm⁴]", 1.0e6),
               ("Iz", "moment setrvačnosti Iz [mm⁴]", 1.0e6),
               ("IT", "torzní konstanta IT [mm⁴]", 1.0e6)],
}
SECTION_LABELS = {
    "rectangle": "Obdélník", "box": "Dutý obdélník (RHS)", "circle": "Kruh",
    "tube": "Trubka (CHS)", "i_section": "I-profil", "t_section": "T-profil",
    "l_section": "L-profil", "c_section": "U/C-profil",
    "polygon": "Vlastní (polygon)", "direct": "Přímé zadání (A, Iy, Iz, IT)",
    "construction": "Konstrukční tvar (boolean)",
}

# výchozí polygon při přepnutí na vlastní průřez (obdélník 100×200)
DEFAULT_POLYGON = [
    {"y": -50, "z": -100}, {"y": 50, "z": -100},
    {"y": 50, "z": 100}, {"y": -50, "z": 100},
]


def _fit_table(table):
    """Nastaví výšku tabulky tak, aby byly vidět VŠECHNY řádky (bez scrollu)."""
    h = table.horizontalHeader().height() + 2 * table.frameWidth()
    for r in range(table.rowCount()):
        h += table.rowHeight(r)
    if table.rowCount() == 0:
        h += 4
    table.setMinimumHeight(h)
    table.setMaximumHeight(h)


G_STD = 9.80665      # normální tíhové zrychlení [m/s²] – zadání zatížení hmotností


def _alive(w) -> bool:
    """False, pokud byl Qt objekt widgetu už smazán (deleteLater)."""
    try:
        w.objectName()
        return True
    except RuntimeError:
        return False


def _spin(val, mn=-1e9, mx=1e9, step=1.0, dec=3, suffix=""):
    sp = NoWheelDoubleSpinBox()
    sp.setRange(mn, mx)
    sp.setDecimals(dec)
    sp.setSingleStep(step)
    sp.setValue(val)
    if suffix:
        sp.setSuffix(suffix)
    sp.setMaximumWidth(140)
    return sp


# ── „živá" knihovna materiálů v combech ─────────────────────────────
# Comba materiálu (PID, úsek, skladba kompozitu) nabízejí kromě materiálů
# projektu i celou uživatelskou/sdílenou knihovnu. Volba knihovní položky ji
# ZKOPÍRUJE do projektu (projektový soubor zůstává soběstačný – pozdější úprava
# knihovny staré projekty nemění); dedup podle názvu a hodnot brání množení.

_MAT_VALUE_FIELDS = ("E", "G", "nu", "rho", "Re", "Rm", "alpha", "Fcy", "Fsu")


def _same_material(a, b) -> bool:
    if (a.name or "").strip() != (b.name or "").strip():
        return False
    for f in _MAT_VALUE_FIELDS:
        va, vb = getattr(a, f, None), getattr(b, f, None)
        if va is None or vb is None:
            if va is not vb:
                return False
        elif abs(float(va) - float(vb)) > 1e-9 * max(1.0, abs(float(va))):
            return False
    return True


class CardRail(QFrame):
    """Svislá ikonová lišta karet: sloupec vycentrovaných přepínacích tlačítek
    se skupinovými oddělovači. Řádek = index stránky (oddělovače se nepočítají),
    API kopíruje QListWidget (currentRow/setCurrentRow/count/currentRowChanged)."""
    currentRowChanged = Signal(int)

    BTN = 40          # strana tlačítka (logické px – škáluje se s DPI)
    ICON = 24

    def __init__(self, parent=None):
        super().__init__(parent)
        from PySide6.QtWidgets import QButtonGroup
        self.setObjectName("card_rail")
        self.setFixedWidth(self.BTN + 12)
        self._v = QVBoxLayout(self)
        self._v.setContentsMargins(6, 8, 6, 8)
        self._v.setSpacing(4)
        self._v.addStretch(1)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._group.idClicked.connect(self._on_clicked)
        self._btns = []

    def _insert(self, w):
        self._v.insertWidget(self._v.count() - 1, w, 0, _Qt.AlignHCenter)

    def add_card(self, icon, tooltip):
        b = QToolButton()
        b.setObjectName("railBtn")
        b.setCheckable(True)
        b.setIcon(icon)
        b.setIconSize(QSize(self.ICON, self.ICON))
        b.setFixedSize(self.BTN, self.BTN)
        b.setToolTip(tooltip)
        b.setAccessibleName(tooltip)
        b.setFocusPolicy(_Qt.NoFocus)
        self._group.addButton(b, len(self._btns))
        self._btns.append(b)
        self._insert(b)

    def add_separator(self):
        line = QFrame()
        line.setObjectName("railSep")
        line.setFixedSize(self.BTN - 16, 1)
        holder = QWidget()
        hl = QVBoxLayout(holder)
        hl.setContentsMargins(0, 5, 0, 5)
        hl.addWidget(line, 0, _Qt.AlignHCenter)
        self._insert(holder)

    def count(self):
        return len(self._btns)

    def currentRow(self):
        return self._group.checkedId()

    def setCurrentRow(self, row):
        if 0 <= row < len(self._btns) and row != self.currentRow():
            self._btns[row].setChecked(True)
            self.currentRowChanged.emit(row)

    def _on_clicked(self, row):
        self.currentRowChanged.emit(row)


def fill_material_combo(combo, state, current_id=None):
    """Naplní combo materiály projektu + knihovny (skupiny s neaktivními
    nadpisy). userData: str = id projektového materiálu, ("lib", Material) =
    knihovní položka. Nastaví index na `current_id`."""
    from .. import library
    combo.blockSignals(True)
    combo.clear()

    def _header(text):
        combo.addItem(text)
        it = combo.model().item(combo.count() - 1)
        it.setFlags(Qt.NoItemFlags)

    _header("— " + tr("Projekt") + " —")
    for m in state.materials:
        combo.addItem(m.name, m.id)
    for src, mats in library.load_materials_grouped():
        # knihovní položky, které už v projektu jsou, nenabízet dvakrát
        fresh = [m for m in mats
                 if not any(_same_material(m, pm) for pm in state.materials)]
        if not fresh:
            continue
        _header("— " + (tr("Sdílená") if src == "shared" else tr("Uživatelská"))
                + " " + tr("knihovna") + " —")
        for m in fresh:
            combo.addItem(m.name, ("lib", m))
    idx = combo.findData(current_id)
    combo.setCurrentIndex(idx if idx >= 0 else 1 if combo.count() > 1 else 0)
    combo.blockSignals(False)


def resolve_material_choice(state, data):
    """Převede volbu z comba na id projektového materiálu. Knihovní položku
    zkopíruje do projektu (nebo najde existující kopii). Vrací (id, created)."""
    if not isinstance(data, tuple):
        return data, False
    _, lm = data
    for pm in state.materials:
        if _same_material(lm, pm):
            return pm.id, False
    m = Material(new_id("mat"), lm.name, lm.E, lm.G, lm.nu, lm.rho,
                 lm.Re, lm.Rm, is_custom=True,
                 alpha=getattr(lm, "alpha", 12e-6),
                 Fcy=getattr(lm, "Fcy", None), Fsu=getattr(lm, "Fsu", None),
                 source=getattr(lm, "source", ""),
                 allowables_basis=getattr(lm, "allowables_basis", ""))
    state.materials.append(m)
    return m.id, True


# ── „živá" knihovna profilů ve výběru průřezu ───────────────────────
# Stejný vzor jako materiály: výběr průřezu (PID, úseky, skladba kompozitu)
# nabízí kromě průřezů projektu i knihovnu profilů; volba knihovního profilu
# ho ZKOPÍRUJE do projektových průřezů (soběstačný soubor) s dedupem.

_HDR = "\x00hdr"    # userData nadpisu skupiny (nesmí kolidovat s None=inline)


def _sdef_signature(sdef):
    """Porovnávací otisk definice průřezu (bez id/name – ty kopie mění)."""
    import dataclasses
    d = dataclasses.asdict(sdef)
    d.pop("id", None)
    d.pop("name", None)
    return d


def _same_profile(name, sdef, proj_sec) -> bool:
    return ((proj_sec.name or "") == (name or "")
            and _sdef_signature(sdef) == _sdef_signature(proj_sec))


def fill_section_combo(combo, state, current_id=None, include_inline=True):
    """Naplní combo výběru průřezu: (inline) + průřezy projektu + knihovna
    profilů (skupiny). userData: None = inline, str = id projektového průřezu,
    ("plib", name, sdef) = knihovní profil, _HDR = nadpis (neaktivní)."""
    from .. import library
    combo.blockSignals(True)
    combo.clear()

    def _header(text):
        combo.addItem(text, _HDR)
        combo.model().item(combo.count() - 1).setFlags(Qt.NoItemFlags)

    if include_inline:
        combo.addItem(tr("(vlastní – inline)"), None)
    for s in state.sections:
        combo.addItem(f"{s.name or tr('Průřez')} "
                      f"({tr(SECTION_LABELS.get(s.type, s.type))})", s.id)
    for src, profs in library.load_profiles_grouped():
        fresh = [(n, sd) for n, sd in profs
                 if not any(_same_profile(n, sd, ps) for ps in state.sections)]
        if not fresh:
            continue
        _header("— " + (tr("Sdílená") if src == "shared" else tr("Uživatelská"))
                + " " + tr("knihovna") + " —")
        for n, sd in fresh:
            combo.addItem(f"{n}  ({tr(SECTION_LABELS.get(sd.type, sd.type))})",
                          ("plib", n, sd))
    idx = combo.findData(current_id)
    combo.setCurrentIndex(idx if idx >= 0 else 0)
    combo.blockSignals(False)


def resolve_section_choice(state, data):
    """Volba z comba → id projektového průřezu (None = inline). Knihovní profil
    zkopíruje do projektu (nebo najde existující kopii). Vrací (id, created).
    Nadpis skupiny vrací (_HDR, False) – volající ignoruje."""
    if not isinstance(data, tuple):
        return data, False
    import copy as _c
    _, name, sdef = data
    for ps in state.sections:
        if _same_profile(name, sdef, ps):
            return ps.id, False
    sec = _c.deepcopy(sdef)
    sec.id = new_id("sec")
    sec.name = name
    state.sections.append(sec)
    return sec.id, True


class InputPanel(QWidget):
    """Levý panel se vstupy: tenká ikonová lišta vlevo přepíná karty vstupu
    (QStackedWidget). Při změně emituje `changed`; změna kontrolních bodů
    (nevyžaduje přepočet) emituje `control_changed`."""
    changed = Signal()
    control_changed = Signal()

    # karty: (klíč ikony, popisek, [build metody skupin])
    def _cards(self):
        return [
            ("model", tr("Nosník"), [self._build_general]),
            ("material", tr("Materiály"), [self._build_material]),
            ("section", tr("Průřezy"), [self._build_section_library]),
            ("pid", tr("Vlastnosti (PID)"), [self._build_properties]),
            ("segs", tr("Úseky nosníku"), [self._build_section]),
            ("supports", tr("Podpory a klouby"), [self._build_supports, self._build_hinges]),
            ("loads", tr("Zatížení"), [self._build_loads]),
            ("eval", tr("Kontrolní body a součinitel"),
             [self._build_control_points, self._build_factors]),
        ]

    def __init__(self, state):
        super().__init__()
        self.state = state
        self._outer = QHBoxLayout(self)
        self._outer.setContentsMargins(0, 0, 0, 0)
        self._outer.setSpacing(0)
        self._host = None
        self._build()

    def _build(self):
        from .icons import card_icon
        from .theme import tokens
        host = QWidget()
        root = QHBoxLayout(host)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.rail = CardRail()
        self.stack = QStackedWidget()
        # lišta v posuvné oblasti bez posuvníku: na nízké logické obrazovce
        # (velké měřítko Windows) nevynucuje výšku okna, roluje se kolečkem
        rail_scroll = QScrollArea()
        rail_scroll.setObjectName("card_rail_scroll")
        rail_scroll.setWidget(self.rail)
        rail_scroll.setWidgetResizable(True)
        rail_scroll.setFrameShape(QFrame.NoFrame)
        rail_scroll.setHorizontalScrollBarPolicy(_Qt.ScrollBarAlwaysOff)
        rail_scroll.setVerticalScrollBarPolicy(_Qt.ScrollBarAlwaysOff)
        rail_scroll.setFixedWidth(self.rail.width())
        root.addWidget(rail_scroll)
        root.addWidget(self.stack, 1)

        ink = tokens(SETTINGS.theme)["text2"]
        accent = tokens(SETTINGS.theme)["accent_fg"]
        for key, label, builders in self._cards():
            if key in self._RAIL_SEPARATOR_BEFORE:
                self.rail.add_separator()
            page = QScrollArea()
            page.setWidgetResizable(True)
            page.setFrameShape(QFrame.NoFrame)
            inner = QWidget()
            self.layout = QVBoxLayout(inner)     # skupiny se přidávají sem
            self.layout.setSpacing(8)
            page.setWidget(inner)
            for b in builders:
                b()
            self.layout.addStretch(1)
            self.stack.addWidget(page)
            self.rail.add_card(card_icon(key, ink, CardRail.ICON, accent), label)

        self.rail.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.rail.setCurrentRow(0)
        self._outer.addWidget(host)
        self._host = host

    # Karty lišty jsou seskupené: nosník | materiál–průřez–PID | úseky–podpory–
    # zatížení | vyhodnocení.
    _RAIL_SEPARATOR_BEFORE = ("material", "segs", "eval")

    def _emit(self, *_):
        self.changed.emit()
        # hmotnost vlastní tíhy závisí na průřezu/materiálu kdekoli v panelu
        for lbl, fn in getattr(self, "_sw_infos", []):
            if _alive(lbl):
                fn()

    def _group(self, title, expanded=True, persist_key=None):
        """Prostá skupina s tučným nadpisem (nahrazuje sbalitelný box u top-level
        skupin – přepínání teď dělá ikonová lišta). Stejné API: `.content_layout`."""
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 6)
        v.setSpacing(4)
        lbl = QLabel(title)
        lbl.setObjectName("groupTitle")
        v.addWidget(lbl)
        inner = QWidget()
        w.content_layout = QVBoxLayout(inner)
        w.content_layout.setContentsMargins(2, 0, 0, 0)
        v.addWidget(inner)
        return w

    @staticmethod
    def _hsep():
        """Tenká vodorovná čára: odděluje seznam položek od tlačítek „+ Přidat…“."""
        line = QFrame()
        line.setObjectName("panelSep")
        line.setFixedHeight(1)
        return line

    # ── obecné ──
    def _build_general(self):
        box = self._group(tr("Nosník"), expanded=True, persist_key="general")
        f = QFormLayout()
        box.content_layout.addLayout(f)
        # celková délka L se odvozuje z délek úseků – v menu se nezobrazuje
        self.theory_cb = NoWheelComboBox()
        self.theory_cb.addItem("Euler–Bernoulli", "euler-bernoulli")
        self.theory_cb.addItem("Timoshenko", "timoshenko")
        idx = self.theory_cb.findData(self.state.theory)
        self.theory_cb.setCurrentIndex(max(0, idx))
        self.theory_cb.currentIndexChanged.connect(self._on_theory)
        f.addRow(tr("Teorie ohybu:"), self.theory_cb)
        self.torsion_theory_cb = NoWheelComboBox()
        self.torsion_theory_cb.addItem("Saint-Venant", "saint-venant")
        self.torsion_theory_cb.addItem("Vlasov (warping)", "vlasov")
        self.torsion_theory_cb.setToolTip(tr(
            "Saint-Venant zachovává dosavadní model GJ. Vlasov přidává deplanaci, "
            "bimoment a warpingové napětí; vyžaduje přesný FEM průřezu."))
        idx = self.torsion_theory_cb.findData(
            getattr(self.state, "torsion_theory", "saint-venant"))
        self.torsion_theory_cb.setCurrentIndex(max(0, idx))
        self.torsion_theory_cb.currentIndexChanged.connect(self._on_torsion_theory)
        f.addRow(tr("Teorie torze:"), self.torsion_theory_cb)
        self.layout.addWidget(box)

    def _update_len_label(self):
        if hasattr(self, "len_lbl"):
            self.len_lbl.setText(f"{self.state.length:.1f} mm")

    def _on_length(self, v):
        self.state.length = v
        self._emit()

    def _on_theory(self, _):
        self.state.theory = self.theory_cb.currentData()
        self._emit()

    def _on_torsion_theory(self, _):
        self.state.torsion_theory = self.torsion_theory_cb.currentData()
        self._emit()

    # ── materiál ──
    def _build_material(self):
        box = self._group(tr("Materiály (knihovna)"), expanded=True, persist_key="material")
        v = box.content_layout
        row = QHBoxLayout()
        self.mat_cb = NoWheelComboBox()
        self._reload_mat_combo()
        self.mat_cb.currentIndexChanged.connect(self._on_material)
        row.addWidget(self.mat_cb, 1)
        addb = QPushButton(tr("+ Vlastní"))
        addb.setMaximumWidth(90)
        addb.clicked.connect(self._add_custom_material)
        row.addWidget(addb)
        v.addLayout(row)

        librow = QHBoxLayout()
        save_lib = QPushButton(tr("💾 Do knihovny ▾"))
        save_lib.clicked.connect(self._material_save_menu)
        librow.addWidget(save_lib)
        from_lib = QPushButton(tr("📂 Z knihovny"))
        from_lib.clicked.connect(self._material_from_lib)
        librow.addWidget(from_lib)
        manage = QPushButton(tr("🗂 Knihovna…"))
        manage.setToolTip(tr("Správa knihovny materiálů: nový, duplikovat, "
                             "upravit, smazat, pořadí"))
        manage.clicked.connect(self._open_material_library)
        librow.addWidget(manage)
        v.addLayout(librow)

        # editovatelný formulář – vždy předvyplněný hodnotami zvoleného materiálu
        self.mat_edit_host = QWidget()
        self.mat_edit_form = QFormLayout(self.mat_edit_host)
        self.mat_edit_form.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.mat_edit_host)

        self.layout.addWidget(box)
        self._refresh_material_view()

    def _reload_mat_combo(self):
        # stejná „živá" nabídka jako u úseků/PID: projekt + uživatelská/sdílená
        # knihovna; volba knihovní položky ji zkopíruje do projektu
        fill_material_combo(self.mat_cb, self.state, self.state.selected_material_id)

    def _on_material(self, _):
        mid, created = resolve_material_choice(self.state, self.mat_cb.currentData())
        if mid is None:
            return
        self.state.selected_material_id = mid
        self._emit()
        if created:                     # kopie z knihovny → obnov comba všude
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, self._after_material_import)
        else:
            self._refresh_material_view()

    def _add_custom_material(self):
        m = Material(new_id("mat"), tr("Vlastní materiál"),
                     E=70000, G=27000, nu=0.3, rho=2.8, Re=300, Rm=400, is_custom=True)
        self.state.materials.append(m)
        self.state.selected_material_id = m.id
        self._after_material_import()   # obnoví i PID karty a úseky
        self._emit()

    def _refresh_material_view(self):
        """Vždy zobrazí editovatelný formulář předvyplněný hodnotami zvoleného
        materiálu – uživatel může vyjít z knihovního a jen upravit hodnoty.
        Úprava knihovního materiálu mění jen kopii v projektu."""
        m = self.state.material()
        while self.mat_edit_form.rowCount():
            self.mat_edit_form.removeRow(0)
        name = QLineEdit(m.name)
        name.textChanged.connect(lambda s, mm=m: (setattr(mm, "name", s), self._mat_renamed()))
        self.mat_edit_form.addRow(tr("Název:"), name)
        for attr, label, suf, dec in [
            ("E", "E", " MPa", 0), ("G", "G", " MPa", 0), ("nu", "ν", "", 3),
            ("Re", "Re (mez kluzu)", " MPa", 0), ("Rm", "Rm (pevnost)", " MPa", 0),
            ("rho", "ρ", " g/cm³", 3),
        ]:
            sp = _spin(getattr(m, attr), 0, 1e6, 1.0, dec, suf)
            sp.valueChanged.connect(
                lambda val, a=attr, mm=m: (setattr(mm, a, val),
                                           setattr(mm, "is_custom", True), self._emit()))
            self.mat_edit_form.addRow(tr(label) + ":", sp)
        # součinitel teplotní roztažnosti α [1/°C] (μstrain/°C ×1e-6)
        asp = _spin(getattr(m, "alpha", 12e-6) * 1e6, 0, 1e3, 0.5, 2, " ×10⁻⁶/°C")
        asp.valueChanged.connect(
            lambda val, mm=m: (setattr(mm, "alpha", val * 1e-6),
                               setattr(mm, "is_custom", True), self._emit()))
        self.mat_edit_form.addRow(tr("α (roztažnost):"), asp)
        if len(self.state.materials) > 1:
            db = QPushButton(tr("Smazat tento materiál"))
            db.clicked.connect(lambda _, mm=m: self._del_material(mm))
            self.mat_edit_form.addRow(db)

    def _mat_renamed(self):
        idx = self.mat_cb.currentIndex()
        m = self.state.material()
        m.is_custom = True
        if idx >= 0:
            self.mat_cb.setItemText(idx, m.name)
        self._emit()

    def _material_save_menu(self):
        from .. import library
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self)
        a_user = menu.addAction(tr("Uložit do uživatelské knihovny"))
        a_user.triggered.connect(self._save_material_to_lib)
        a_pub = menu.addAction(tr("Publikovat do sdílené knihovny…"))
        a_pub.setEnabled(library.shared_dir_configured())
        a_pub.triggered.connect(self._publish_material)
        menu.exec(self.cursor().pos())

    def _save_material_to_lib(self):
        from .. import library
        from PySide6.QtWidgets import QMessageBox
        m = self.state.material()
        library.save_material(m)
        QMessageBox.information(self, tr("Knihovna"),
                                tr("Materiál uložen do uživatelské knihovny: ") + m.name)

    def _publish_material(self):
        from .. import library
        from PySide6.QtWidgets import QMessageBox
        if not library.shared_dir_configured():
            QMessageBox.information(self, tr("Sdílená knihovna"),
                tr("Nejprve nastavte složku sdílené knihovny v Nastavení."))
            return
        m = self.state.material()
        if QMessageBox.question(
                self, tr("Publikovat do sdílené"),
                tr("Publikovat materiál „%s“ do SDÍLENÉ knihovny pro všechny uživatele?") % m.name,
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        if QMessageBox.warning(
                self, tr("Potvrdit publikaci"),
                tr("Sdílená knihovna je společná pro celý tým. Opravdu zapsat?"),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        if library.publish_material(m):
            QMessageBox.information(self, tr("Sdílená knihovna"),
                                    tr("Materiál publikován do sdílené knihovny: ") + m.name)
        else:
            QMessageBox.critical(self, tr("Sdílená knihovna"),
                                 tr("Publikace selhala (zkontrolujte cestu a práva)."))

    def _open_material_library(self):
        from .material_library_dialog import MaterialLibraryDialog
        dlg = MaterialLibraryDialog(self.state, self)
        dlg.exec()
        # živá knihovna: comba (PID, úseky) nabízejí knihovnu → obnovit hned
        self._after_material_import()

    def _material_from_lib(self):
        from .. import library
        from PySide6.QtWidgets import QMenu
        groups = library.load_materials_grouped()
        menu = QMenu(self)
        any_item = False
        for src, mats in groups:
            if not mats:
                continue
            menu.addSection(tr("Sdílená") if src == "shared" else tr("Uživatelská"))
            for m in mats:
                any_item = True
                act = menu.addAction(m.name)
                act.triggered.connect(lambda _=False, mm=m: self._add_lib_material(mm))
        if not any_item:
            menu.addAction(tr("(knihovna je prázdná)")).setEnabled(False)
        menu.exec(self.cursor().pos())

    def _add_lib_material(self, mat):
        # stejná cesta jako živá comba: kopie do projektu vč. α/Fcy/Fsu + dedup
        mid, _ = resolve_material_choice(self.state, ("lib", mat))
        self.state.selected_material_id = mid
        self._after_material_import()
        self._emit()

    def _del_material(self, m):
        if len(self.state.materials) <= 1:
            return
        self.state.materials.remove(m)
        self.state.selected_material_id = self.state.materials[0].id
        self._after_material_import()
        self._emit()

    def _clear_layout(self, lay):
        while lay.count():
            it = lay.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()
            elif it.layout():
                self._clear_layout(it.layout())

    # ── knihovna pojmenovaných průřezů ──
    def _build_section_library(self):
        box = self._group(tr("Průřezy (knihovna)"), expanded=False, persist_key="sections")
        v = box.content_layout
        hint = QLabel(tr("Pojmenované průřezy k opakovanému použití. Úsek i PID "
                         "je vybírají; úprava se propíše všude."))
        hint.setWordWrap(True)
        hint.setObjectName("hint")
        v.addWidget(hint)
        self.seclib_host = QWidget()
        self.seclib_layout = QVBoxLayout(self.seclib_host)
        self.seclib_layout.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.seclib_host)
        v.addWidget(self._hsep())
        brow = QHBoxLayout()
        addb = QPushButton(tr("+ Přidat průřez"))
        addb.clicked.connect(self._add_library_section)
        brow.addWidget(addb)
        manage = QPushButton(tr("🗂 Knihovna…"))
        manage.setToolTip(tr("Správa knihovny profilů: nový, duplikovat, "
                             "upravit, smazat, pořadí"))
        manage.clicked.connect(self._open_profile_library)
        brow.addWidget(manage)
        v.addLayout(brow)
        self.layout.addWidget(box)
        self._refresh_section_library()

    def _refresh_section_library(self):
        if not hasattr(self, "seclib_layout"):
            return
        self._clear_layout(self.seclib_layout)
        if not self.state.sections:
            empty = QLabel(tr("(zatím prázdné – přidej průřez, nebo použij → knihovna u úseku)"))
            empty.setObjectName("hint")
            self.seclib_layout.addWidget(empty)
        for s in self.state.sections:
            self.seclib_layout.addWidget(self._library_section_row(s))

    def _library_section_row(self, s):
        # dvouřádkově: název přes celou šířku (nemění se s délkou názvu typu),
        # pod ním typ definice a akce
        w = QWidget()
        col = QVBoxLayout(w)
        col.setContentsMargins(0, 0, 0, 6)
        col.setSpacing(3)
        nm = QLineEdit(s.name)
        nm.setPlaceholderText(tr("název průřezu"))
        nm.textChanged.connect(lambda t, sec=s: (setattr(sec, "name", t),
                                                 self._on_library_renamed()))
        col.addWidget(nm)
        h = QHBoxLayout()
        h.setContentsMargins(0, 0, 0, 0)
        col.addLayout(h)
        tlbl = QLabel(tr(SECTION_LABELS.get(s.type, s.type)))
        tlbl.setObjectName("hint")
        h.addWidget(tlbl, 1)
        edit = QPushButton(tr("Upravit…"))
        edit.clicked.connect(lambda _, sec=s: self._edit_library_section(sec))
        h.addWidget(edit)
        dup = QPushButton(tr("Duplikovat"))
        dup.clicked.connect(lambda _, sec=s: self._dup_library_section(sec))
        h.addWidget(dup)
        dele = QPushButton("✕")
        dele.setMaximumWidth(28)
        dele.clicked.connect(lambda _, sec=s: self._del_library_section(sec))
        h.addWidget(dele)
        return w

    def _open_profile_library(self):
        from .profile_library_dialog import ProfileLibraryDialog
        dlg = ProfileLibraryDialog(self.state, self)
        dlg.exec()
        # živá knihovna: výběry průřezů nabízejí knihovnu → obnovit hned
        self._after_section_import()

    def _add_library_section(self):
        n = len(self.state.sections) + 1
        sec = CrossSectionDef(type="rectangle", params={"b": 100.0, "h": 200.0},
                              id=new_id("sec"), name=tr("Průřez") + f" {n}")
        self.state.sections.append(sec)
        self._refresh_section_library()
        self._edit_library_section(sec)      # rovnou otevři editor
        self._emit()

    def _dup_library_section(self, sec):
        import copy as _c
        dup = _c.deepcopy(sec)
        dup.id = new_id("sec")
        dup.name = (sec.name or tr("Průřez")) + " " + tr("(kopie)")
        i = self.state.sections.index(sec)
        self.state.sections.insert(i + 1, dup)
        self._refresh_section_library()
        self._emit()

    def _edit_library_section(self, sec):
        from .section_dialog import SectionEditorDialog
        dlg = SectionEditorDialog.for_def(sec, self)
        dlg.changed.connect(self._emit)
        dlg.exec()
        self._refresh_section_library()
        self._refresh_properties()
        self._refresh_parts()
        self._emit()

    def _del_library_section(self, sec):
        if self._section_in_use(sec.id):
            QMessageBox.warning(self, tr("Nelze smazat"),
                                tr("Tento průřez používá některý úsek nebo PID."))
            return
        self.state.sections.remove(sec)
        self._refresh_section_library()
        self._emit()

    def _section_in_use(self, sid):
        for seg in self.state.section_segments:
            if getattr(seg, "sec1_id", None) == sid or getattr(seg, "sec2_id", None) == sid:
                return True
        for p in self.state.properties:
            if getattr(p, "sec1_id", None) == sid or getattr(p, "sec2_id", None) == sid:
                return True
        return False

    def _on_library_renamed(self):
        self._refresh_parts()
        self._refresh_properties()
        self._emit()

    # ── sdílený výběr průřezu (knihovna + vlastní inline) ──
    def _section_picker(self, obj, which, after):
        """Widget: rozbalovátko (vlastní inline / knihovna) + Upravit + → knihovna.
        `obj` má atributy `which` (zapečený def) a `which`+'_id' (odkaz). `after`
        se zavolá po změně (typicky _refresh_parts / _refresh_properties)."""
        id_attr = which + "_id"
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        cb = NoWheelComboBox()
        fill_section_combo(cb, self.state, getattr(obj, id_attr, None))
        cb.currentIndexChanged.connect(
            lambda _, c=cb: self._on_section_choice(obj, id_attr, c, after))
        h.addWidget(cb, 1)
        edit = QPushButton(tr("Upravit…"))
        edit.clicked.connect(lambda: self._edit_effective_section(obj, which, after))
        h.addWidget(edit)
        if getattr(obj, id_attr, None) is None:
            promote = QPushButton(tr("→ knihovna"))
            promote.setToolTip(tr("Přidat tento průřez do knihovny a odkázat na něj"))
            promote.clicked.connect(lambda: self._promote_section(obj, which, after))
            h.addWidget(promote)
        return w

    def _edit_effective_section(self, obj, which, after):
        from .section_dialog import SectionEditorDialog
        from ..sections_along import section_by_id
        sid = getattr(obj, which + "_id", None)
        target = section_by_id(self.state, sid) if sid else getattr(obj, which)
        if target is None:
            return
        dlg = SectionEditorDialog.for_def(target, self)
        dlg.changed.connect(self._emit)
        dlg.exec()
        self._refresh_section_library()
        after()
        self._emit()

    def _on_section_choice(self, obj, id_attr, combo, after):
        data = combo.currentData()
        if data == _HDR:
            return                      # klik na nadpis skupiny
        sid, created = resolve_section_choice(self.state, data)
        setattr(obj, id_attr, sid)
        after()
        self._emit()
        if created:                     # kopie z knihovny → obnov výběry všude
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, self._after_section_import)

    def _after_section_import(self):
        """Po zkopírování knihovního profilu do projektu obnoví všechna místa
        s výběrem průřezu (karta Průřezy, PID karty, úseky)."""
        self._refresh_section_library()
        self._refresh_properties()
        self._refresh_parts()

    def _promote_section(self, obj, which, after):
        import copy as _c
        emb = getattr(obj, which)
        if emb is None:
            return
        sec = _c.deepcopy(emb)
        sec.id = new_id("sec")
        if not sec.name:
            sec.name = tr("Průřez") + f" {len(self.state.sections) + 1}"
        self.state.sections.append(sec)
        setattr(obj, which + "_id", sec.id)
        self._refresh_section_library()
        after()
        self._emit()

    # ── vlastnosti pod číslem (PID) ──
    def _build_properties(self):
        box = self._group(tr("Vlastnosti (PID)"), expanded=False, persist_key="properties")
        v = box.content_layout
        hint = QLabel(tr("Pojmenované {materiál + průřez} pod číslem; úsek si pak "
                         "jen vybere PID. Změna PID se propíše do všech úseků."))
        hint.setWordWrap(True)
        hint.setObjectName("hint")
        v.addWidget(hint)
        self.props_host = QWidget()
        self.props_layout = QVBoxLayout(self.props_host)
        self.props_layout.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.props_host)
        v.addWidget(self._hsep())
        addb = QPushButton(tr("+ Přidat PID"))
        addb.clicked.connect(self._add_property)
        v.addWidget(addb)
        self.layout.addWidget(box)
        self._refresh_properties()

    def _dup_del_row(self, dup_text, dup_fn, del_text, del_fn):
        """Řádek tlačítek [Duplikovat | Smazat] pod obsahem sbalitelné položky."""
        row = QHBoxLayout()
        du = QPushButton(dup_text)
        du.clicked.connect(lambda _: dup_fn())
        row.addWidget(du)
        de = QPushButton(del_text)
        de.clicked.connect(lambda _: del_fn())
        row.addWidget(de)
        return row

    def _refresh_properties(self):
        self._clear_layout(self.props_layout)
        for p in self.state.properties:
            self.props_layout.addWidget(self._property_box(p))
        self._expand_obj = None      # jednorázový příznak „rozbal novou položku"

    def _property_box(self, p):
        box = CollapsibleBox(f"PID {p.pid}: {p.name or '—'}",
                             expanded=(len(self.state.properties) <= 2
                                       or p is getattr(self, "_expand_obj", None)))
        cl = box.content_layout
        fn = QFormLayout()
        cl.addLayout(fn)
        nm = QLineEdit(p.name)
        nm.setPlaceholderText(tr("název vlastnosti"))
        nm.textChanged.connect(lambda s, pp=p, b=box: (setattr(pp, "name", s),
                               b.setTitle(f"PID {pp.pid}: {pp.name or '—'}"),
                               self._refresh_parts(), self._emit()))
        fn.addRow(tr("Název:"), nm)
        rot = _spin(getattr(p, "rotation", 0.0), -360, 360, 5, 1, " °")
        rot.valueChanged.connect(lambda v, pp=p: (setattr(pp, "rotation", v),
                                                  self._refresh_parts(), self._emit()))
        fn.addRow(tr("Natočení:"), rot)

        comp_cb = QCheckBox(tr("Složené z profilů (skladba)"))
        comp_cb.setChecked(p.is_composite)
        comp_cb.toggled.connect(lambda on, pp=p: self._toggle_prop_composite(pp, on))
        cl.addWidget(comp_cb)

        if p.is_composite:
            n = len(p.composite_parts or [])
            info = QLabel(tr("Skladba: %d profil(ů) z knihovny. Materiál a polohu "
                             "zadáš v okně skladby.") % n)
            info.setObjectName("hint"); info.setWordWrap(True)
            cl.addWidget(info)
            eb = QPushButton(tr("Upravit skladbu…"))
            eb.clicked.connect(lambda _, pp=p: self._edit_composite(pp))
            cl.addWidget(eb)
        else:
            f = QFormLayout()
            cl.addLayout(f)
            mcb = NoWheelComboBox()
            fill_material_combo(mcb, self.state, p.material_id)
            mcb.currentIndexChanged.connect(
                lambda _, pp=p, c=mcb: self._on_prop_material(pp, c))
            f.addRow(tr("Materiál:"), mcb)
            f.addRow(tr("Průřez:"), self._section_picker(p, "sec1", self._refresh_properties))
            taper = QCheckBox(tr("Náběh (tapered) → průřez B"))
            taper.setChecked(p.tapered)
            taper.toggled.connect(lambda on, pp=p: self._toggle_prop_taper(pp, on))
            cl.addWidget(taper)
            if p.tapered:
                cl.addWidget(QLabel(tr("Průřez B (konec náběhu):")))
                cl.addWidget(self._section_picker(p, "sec2", self._refresh_properties))

        cl.addLayout(self._dup_del_row(
            tr("Duplikovat PID"), lambda: self._dup_property(p),
            tr("Smazat PID"), lambda: self._del_property(p)))
        return box

    def _toggle_prop_composite(self, p, on):
        p.composite_parts = [] if on else None
        self._refresh_properties()
        self._refresh_parts()
        self._emit()
        if on:
            # rovnou otevři okno skladby (odloženě – ať doběhne přestavba boxů)
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, lambda: self._edit_composite(p))

    def _edit_composite(self, p):
        from .composite_dialog import CompositeEditorDialog
        dlg = CompositeEditorDialog(self.state, p, self)
        dlg.exec()
        # skladba mohla zkopírovat materiály/profily z knihovny do projektu →
        # obnovit i panel Materiál (combo) a seznam projektových průřezů
        self._refresh_section_library()
        self._after_material_import()
        self._emit()

    def _add_property(self):
        import copy as _c
        next_pid = (max((p.pid for p in self.state.properties), default=0) + 1)
        base = self.state.section_segments[0] if self.state.section_segments else None
        sec = _c.deepcopy(base.sec1) if base else CrossSectionDef()
        p = Property(new_id("prop"), next_pid, tr("Vlastnost") + f" {next_pid}",
                     material_id=self.state.selected_material_id, sec1=sec)
        self.state.properties.append(p)
        self._expand_obj = p
        self._refresh_properties()
        self._refresh_parts()
        self._emit()

    def _dup_property(self, p):
        import copy as _c
        next_pid = (max((q.pid for q in self.state.properties), default=0) + 1)
        dup = _c.deepcopy(p)
        dup.id = new_id("prop")
        dup.pid = next_pid
        dup.name = (p.name or tr("Vlastnost")) + " " + tr("(kopie)")
        i = self.state.properties.index(p)
        self.state.properties.insert(i + 1, dup)
        self._expand_obj = dup
        self._refresh_properties()
        self._refresh_parts()
        self._emit()

    def _del_property(self, p):
        # úseky odkazující na mazaný PID přepni na inline
        for seg in self.state.section_segments:
            if getattr(seg, "property_id", None) == p.id:
                seg.property_id = None
        self.state.properties.remove(p)
        self._refresh_properties()
        self._refresh_parts()
        self._emit()

    def _toggle_prop_taper(self, p, on):
        import copy as _c
        from ..sections_along import _resolve_secref
        if on and p.sec2 is None and not getattr(p, "sec2_id", None):
            base = _resolve_secref(self.state, getattr(p, "sec1_id", None), p.sec1)
            p.sec2 = _c.deepcopy(base)
            p.sec2.id = None
            p.sec2.name = ""
        elif not on:
            p.sec2 = None
            p.sec2_id = None
        self._refresh_properties()
        self._refresh_parts()
        self._emit()

    def _edit_prop_section(self, p, which):
        from .section_dialog import SectionEditorDialog
        dlg = SectionEditorDialog.for_def(getattr(p, which), self)
        dlg.changed.connect(self._emit)
        dlg.exec()
        self._refresh_properties()
        self._refresh_parts()
        self._emit()

    # ── úseky nosníku (každý: délka + materiál + průřez) ──
    def _build_section(self):
        from .. import defaults
        defaults.ensure_parts(self.state)
        box = self._group(tr("Úseky nosníku"), expanded=True, persist_key="section")
        v = box.content_layout
        info = QLabel(tr("Každý úsek má délku, materiál a průřez (vč. náběhu)."))
        info.setWordWrap(True)
        info.setObjectName("hint")
        v.addWidget(info)
        self.parts_host = QWidget()
        self.parts_layout = QVBoxLayout(self.parts_host)
        self.parts_layout.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.parts_host)
        v.addWidget(self._hsep())
        addb = QPushButton(tr("+ Přidat úsek"))
        addb.clicked.connect(self._add_part)
        v.addWidget(addb)
        self.layout.addWidget(box)
        self._refresh_parts()

    def _part_title(self, i, seg):
        from ..sections_along import eff_defs, material_for_segment
        sec1, _ = eff_defs(self.state, seg)
        mat = material_for_segment(self.state, seg)
        tp = tr(SECTION_LABELS.get(sec1.type, sec1.type))
        tag = ""
        pid = getattr(seg, "property_id", None)
        if pid:
            p = next((pp for pp in self.state.properties if pp.id == pid), None)
            if p:
                tag = f" · PID{p.pid}"
        return f"{tr('Úsek')} {i+1}:  L={seg.length:.0f} mm · {mat.name} · {tp}{tag}"

    def _refresh_parts(self):
        self._clear_layout(self.parts_layout)
        self._part_boxes = []
        for i, seg in enumerate(self.state.section_segments):
            box = self._part_box(i, seg)
            self._part_boxes.append(box)
            self.parts_layout.addWidget(box)
        self._update_len_label()
        self._expand_obj = None

    def _part_box(self, i, seg):
        box = CollapsibleBox(self._part_title(i, seg),
                             expanded=(len(self.state.section_segments) <= 2
                                       or seg is getattr(self, "_expand_obj", None)))
        cl = box.content_layout
        f = QFormLayout()
        cl.addLayout(f)
        # délka
        lsp = _spin(seg.length, 0.01, 1e6, 50, 1, " mm")
        lsp.valueChanged.connect(lambda val, s=seg, b=box: self._set_part_length(s, val, b))
        f.addRow(tr("Délka:"), lsp)
        # součinitel vzpěrné délky μ (L_vzpěr = μ·L); posouzení vzpěru fáze 1
        musp = _spin(getattr(seg, "buckling_mu", 1.0), 0.1, 10.0, 0.1, 2)
        musp.setToolTip(tr("Součinitel vzpěrné délky μ: kloub-kloub 1.0, "
                           "vetknutí-volný 2.0, vetknutí-kloub 0.7, vetknutí-vetknutí 0.5"))
        musp.valueChanged.connect(lambda val, s=seg: (setattr(s, "buckling_mu", val), self._emit()))
        f.addRow(tr("Vzpěr μ:"), musp)
        # 0 = konzervativní dlouhá deska. Délka úseku není automaticky příčná
        # podpora stěny; konečný poměr stran se smí použít jen po explicitním zadání.
        alb = getattr(seg, "local_buckling_length", None)
        asp = _spin(float(alb or 0.0), 0.0, 1e6, 10.0, 1, " mm")
        asp.setSpecialValueText(tr("dlouhá deska"))
        asp.setToolTip(tr("Rozteč příčných podpor stěny pro lokální boulení; "
                          "0 = konzervativní dlouhá deska."))
        asp.valueChanged.connect(
            lambda val, s=seg: (
                setattr(s, "local_buckling_length", val if val > 0.0 else None),
                self._emit(),
            )
        )
        f.addRow(tr("Pole boulení a:"), asp)
        # PID volba: (inline) nebo některá vlastnost
        pidcb = NoWheelComboBox()
        pidcb.addItem(tr("(inline – vlastní)"), None)
        for p in self.state.properties:
            pidcb.addItem(f"PID {p.pid}: {p.name}", p.id)
        pidcb.setCurrentIndex(max(0, pidcb.findData(getattr(seg, "property_id", None))))
        pidcb.currentIndexChanged.connect(lambda _, s=seg, c=pidcb, b=box, idx=i:
                                          self._on_part_pid(s, c.currentData(), b, idx))
        f.addRow(tr("PID:"), pidcb)

        if getattr(seg, "property_id", None):
            # řízeno PID – inline ovládání skryto
            note = QLabel(tr("Materiál i průřez řídí zvolený PID (uprav v sekci Vlastnosti)."))
            note.setWordWrap(True); note.setObjectName("hint")
            cl.addWidget(note)
        else:
            # inline materiál
            mcb = NoWheelComboBox()
            fill_material_combo(mcb, self.state, seg.material_id)
            mcb.currentIndexChanged.connect(lambda _, s=seg, c=mcb, b=box, idx=i:
                                            self._on_part_material(s, c, b, idx))
            f.addRow(tr("Materiál:"), mcb)
            f.addRow(tr("Průřez:"), self._section_picker(seg, "sec1", self._refresh_parts))
            prow = QHBoxLayout()
            for txt, fn in ((tr("💾 Uložit profil ▾"), self._profile_save_menu),
                            (tr("📂 Z knihovny"), self._profile_from_lib),
                            (tr("⤓ Import"), self._import_profile),
                            (tr("⤒ Export"), self._export_profile)):
                b = QPushButton(txt)
                b.clicked.connect(lambda _, s=seg, fn=fn: fn(s))
                prow.addWidget(b)
            cl.addLayout(prow)
            taper = QCheckBox(tr("Náběh (tapered) → průřez B"))
            taper.setChecked(seg.tapered)
            taper.toggled.connect(lambda on, s=seg: self._toggle_taper(s, on))
            cl.addWidget(taper)
            if seg.tapered:
                cl.addWidget(QLabel(tr("Průřez B (konec náběhu):")))
                cl.addWidget(self._section_picker(seg, "sec2", self._refresh_parts))
        # duplikovat / smazat úsek
        if len(self.state.section_segments) > 1:
            cl.addLayout(self._dup_del_row(
                tr("Duplikovat úsek"), lambda: self._dup_part(seg),
                tr("Smazat úsek"), lambda: self._del_part(seg)))
        else:
            du = QPushButton(tr("Duplikovat úsek"))
            du.clicked.connect(lambda _, s=seg: self._dup_part(s))
            cl.addWidget(du)
        return box

    def _set_part_length(self, seg, new_len, box):
        parts = self.state.section_segments
        lengths = [p.length for p in parts]
        lengths[parts.index(seg)] = max(new_len, 0.01)
        x = 0.0
        for p, Lp in zip(parts, lengths):
            p.x1 = x
            p.x2 = x + Lp
            x += Lp
        self.state.length = x
        box.setTitle(self._part_title(parts.index(seg), seg))
        self._update_len_label()
        self._emit()

    def _on_prop_material(self, p, combo):
        mid, created = resolve_material_choice(self.state, combo.currentData())
        if mid is None:
            return                      # klik na nadpis skupiny
        p.material_id = mid
        self._emit()
        if created:                     # nová kopie z knihovny → obnov comba všude
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, self._after_material_import)

    def _on_part_material(self, seg, combo, box, idx):
        mid, created = resolve_material_choice(self.state, combo.currentData())
        if mid is None:
            return
        seg.material_id = mid
        seg.E = None        # zvolený materiál řídí E/G (zruší přímý E override z .nos)
        box.setTitle(self._part_title(idx, seg))
        self._emit()
        if created:
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, self._after_material_import)

    def _after_material_import(self):
        """Po zkopírování knihovního materiálu do projektu obnoví všechna místa,
        která nabízejí materiály (panel Materiál, PID karty, úseky)."""
        self._reload_mat_combo()
        self._refresh_material_view()
        self._refresh_properties()
        self._refresh_parts()

    def _on_part_pid(self, seg, pid, box, idx):
        seg.property_id = pid
        if pid:
            seg.E = None    # PID řídí materiál/E
        self._refresh_parts()    # přebuduj řádek (skryje/odkryje inline ovládání)
        self._emit()

    def _add_part(self):
        import copy as _c
        parts = self.state.section_segments
        base = parts[-1] if parts else None
        sec = _c.deepcopy(base.sec1) if base else _c.deepcopy(self.state.cross_section)
        mid = base.material_id if base else self.state.selected_material_id
        x1 = parts[-1].x2 if parts else 0.0
        new_seg = SectionSegment(x1, x1 + 1000.0, sec, None, material_id=mid)
        parts.append(new_seg)
        # přepočet celkové délky
        self.state.length = parts[-1].x2
        self._expand_obj = new_seg
        self._refresh_parts()
        self._emit()

    def _dup_part(self, seg):
        import copy as _c
        parts = self.state.section_segments
        dup = _c.deepcopy(seg)
        i = parts.index(seg)
        parts.insert(i + 1, dup)
        # přepočet x1/x2 celého řetězce – délky zachytit PŘED mutací (length je
        # property x2−x1, čtení po přepsání x1 by dalo špatnou hodnotu)
        lengths = [p.length for p in parts]
        x = 0.0
        for p, Lp in zip(parts, lengths):
            p.x1 = x
            p.x2 = x + Lp
            x += Lp
        self.state.length = x
        self._expand_obj = dup
        self._refresh_parts()
        self._emit()

    def _del_part(self, seg):
        parts = self.state.section_segments
        parts.remove(seg)
        x = 0.0
        for p in parts:
            Lp = p.length
            p.x1 = x
            p.x2 = x + Lp
            x += Lp
        self.state.length = x if parts else self.state.length
        self._refresh_parts()
        self._emit()

    def _toggle_taper(self, seg, on):
        import copy as _c
        from ..sections_along import _resolve_secref
        if on and seg.sec2 is None and not getattr(seg, "sec2_id", None):
            base = _resolve_secref(self.state, getattr(seg, "sec1_id", None), seg.sec1)
            seg.sec2 = _c.deepcopy(base)
            seg.sec2.id = None
            seg.sec2.name = ""
        if not on:
            seg.sec2 = None
            seg.sec2_id = None
        self._refresh_parts()
        self._emit()

    def _edit_seg_section(self, seg, which):
        from .section_dialog import SectionEditorDialog
        dlg = SectionEditorDialog.for_def(getattr(seg, which), self)
        dlg.changed.connect(self._emit)
        dlg.exec()
        self._refresh_parts()
        self._emit()

    # ── profily: knihovna + import/export (pro daný úsek) ──
    def _apply_profile(self, seg, sdef):
        import copy as _c
        seg.sec1 = _c.deepcopy(sdef)
        seg.sec1_id = None        # načtený profil = inline (zruš případný odkaz do knihovny)
        self._refresh_parts()
        self._emit()

    def _profile_save_menu(self, seg):
        from .. import library
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self)
        a_user = menu.addAction(tr("Uložit do uživatelské knihovny"))
        a_user.triggered.connect(lambda: self._save_profile(seg))
        a_pub = menu.addAction(tr("Publikovat do sdílené knihovny…"))
        a_pub.setEnabled(library.shared_dir_configured())
        a_pub.triggered.connect(lambda: self._publish_profile(seg))
        menu.exec(self.cursor().pos())

    def _save_profile(self, seg):
        from .. import library
        from PySide6.QtWidgets import QInputDialog, QMessageBox
        name, ok = QInputDialog.getText(self, tr("Uložit profil"), tr("Název profilu:"))
        if ok and name.strip():
            library.save_profile(name.strip(), seg.sec1)
            QMessageBox.information(self, tr("Knihovna"),
                                   tr("Profil uložen do uživatelské knihovny: ") + name.strip())

    def _publish_profile(self, seg):
        from .. import library
        from PySide6.QtWidgets import QInputDialog, QMessageBox
        if not library.shared_dir_configured():
            QMessageBox.information(self, tr("Sdílená knihovna"),
                tr("Nejprve nastavte složku sdílené knihovny v Nastavení."))
            return
        name, ok = QInputDialog.getText(self, tr("Publikovat profil"), tr("Název profilu:"))
        name = name.strip() if ok else ""
        if not name:
            return
        if QMessageBox.question(
                self, tr("Publikovat do sdílené"),
                tr("Publikovat profil „%s“ do SDÍLENÉ knihovny pro všechny uživatele?") % name,
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        if QMessageBox.warning(
                self, tr("Potvrdit publikaci"),
                tr("Sdílená knihovna je společná pro celý tým. Opravdu zapsat?"),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        if library.publish_profile(name, seg.sec1):
            QMessageBox.information(self, tr("Sdílená knihovna"),
                                   tr("Profil publikován do sdílené knihovny: ") + name)
        else:
            QMessageBox.critical(self, tr("Sdílená knihovna"),
                                 tr("Publikace selhala (zkontrolujte cestu a práva)."))

    def _profile_from_lib(self, seg):
        from .. import library
        from PySide6.QtWidgets import QMenu
        groups = library.load_profiles_grouped()
        menu = QMenu(self)
        any_item = False
        for src, profs in groups:
            if not profs:
                continue
            menu.addSection(tr("Sdílená") if src == "shared" else tr("Uživatelská"))
            for name, sdef in profs:
                any_item = True
                act = menu.addAction(f"{name}  ({tr(SECTION_LABELS.get(sdef.type, sdef.type))})")
                act.triggered.connect(lambda _=False, s=sdef, sg=seg: self._apply_profile(sg, s))
        if not any_item:
            menu.addAction(tr("(knihovna je prázdná)")).setEnabled(False)
        menu.exec(self.cursor().pos())

    def _import_profile(self, seg):
        from .. import library
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        path, _f = QFileDialog.getOpenFileName(self, tr("Import profilu"), "",
                                               "BEAMER profil (*.json)")
        if not path:
            return
        try:
            name, sdef = library.import_profile(path)
            self._apply_profile(seg, sdef)
        except Exception as e:
            QMessageBox.critical(self, tr("Chyba"), tr("Nelze importovat: ") + str(e))

    def _export_profile(self, seg):
        from .. import library
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        path, _f = QFileDialog.getSaveFileName(self, tr("Export profilu"), "profil.json",
                                               "BEAMER profil (*.json)")
        if not path:
            return
        from ..sections_along import _resolve_secref
        eff = _resolve_secref(self.state, getattr(seg, "sec1_id", None), seg.sec1)
        try:
            library.export_profile(eff, eff.type, path)
        except Exception as e:
            QMessageBox.critical(self, tr("Chyba"), tr("Nelze exportovat: ") + str(e))

    # ── podpory ──
    def _build_supports(self):
        box = self._group(tr("Podpory"), expanded=True, persist_key="supports")
        v = box.content_layout
        self.sup_host = QWidget()
        self.sup_layout = QVBoxLayout(self.sup_host)
        self.sup_layout.setContentsMargins(0, 0, 0, 0)
        self.sup_layout.setSpacing(4)
        v.addWidget(self.sup_host)
        btn = QPushButton(tr("+ Přidat podporu"))
        btn.clicked.connect(self._add_support)
        v.addWidget(btn)
        self.layout.addWidget(box)
        self._refresh_supports()

    def _refresh_supports(self):
        self._clear_layout(self.sup_layout)
        for i, sup in enumerate(self.state.supports):
            self.sup_layout.addWidget(self._support_row(i, sup))

    def _support_row(self, i, sup):
        """Jedna podpora na DVĚ řádky (aby se vešly všechny ovládací prvky):
        1) číslo, poloha x, typ; 2) úhel (rolna) / tuhost (pružina) / svislá
        vazba (tuhé) + smazat."""
        fr = QFrame()
        fr.setObjectName("supportRow")
        fr.setStyleSheet("#supportRow{border:1px solid palette(mid);border-radius:4px;}")
        outer = QVBoxLayout(fr)
        outer.setContentsMargins(6, 4, 6, 4)
        outer.setSpacing(3)

        r1 = QHBoxLayout(); r1.setSpacing(4)
        num = QLabel(f"{i + 1}."); num.setStyleSheet("font-weight:bold;")
        r1.addWidget(num)
        r1.addWidget(QLabel(tr("x:")))
        xsp = _spin(sup.x, 0, 1e6, 50, 1, " mm")
        xsp.valueChanged.connect(lambda val, s=sup: (setattr(s, "x", val), self._emit()))
        r1.addWidget(xsp, 1)
        r1.addWidget(QLabel(tr("typ:")))
        cb = NoWheelComboBox()
        for tp, lbl in [("pin", "kloub"), ("roller", "rolna"),
                        ("fixed", "vetknutí"), ("spring", "pružina")]:
            cb.addItem(tr(lbl), tp)
        cb.setCurrentIndex(cb.findData(sup.type))
        cb.currentIndexChanged.connect(
            lambda _, s=sup, c=cb: (setattr(s, "type", c.currentData()),
                                    self._refresh_supports(), self._emit()))
        r1.addWidget(cb, 1)
        outer.addLayout(r1)

        r2 = QHBoxLayout(); r2.setSpacing(4)
        if sup.type == "roller":
            r2.addWidget(QLabel(tr("úhel:")))
            asp = _spin(sup.angle, -180, 180, 5, 0, " °")
            asp.valueChanged.connect(lambda val, s=sup: (setattr(s, "angle", val), self._emit()))
            r2.addWidget(asp)
        if sup.type == "spring":
            r2.addWidget(QLabel(tr("tuhost:")))
            ksp = _spin(getattr(sup, "spring_z", 0.0), 0, 1e12, 100, 1, " N/mm")
            ksp.setToolTip(tr("Tuhost svislé pružiny k_z [N/mm] – měkčí = menší reakce"))
            ksp.valueChanged.connect(lambda val, s=sup: (setattr(s, "spring_z", val), self._emit()))
            r2.addWidget(ksp, 1)
        else:
            r2.addWidget(QLabel(tr("vazba:")))
            r2.addWidget(self._vertical_bond_cell(sup), 1)
        db = QPushButton("✕"); db.setMaximumWidth(30)
        db.setToolTip(tr("Smazat podporu"))
        db.clicked.connect(lambda _, s=sup: self._del_support(s))
        r2.addWidget(db)
        outer.addLayout(r2)

        r3 = QHBoxLayout(); r3.setSpacing(8)
        r3.addWidget(QLabel(tr("3D vazby:")))
        defaults = {
            "restrain_y": True,
            "restrain_rz": sup.type == "fixed",
            "restrain_torsion": sup.type in ("fixed", "pin"),
            "restrain_warping": sup.type == "fixed",
        }
        for attr, label in (("restrain_y", "y"), ("restrain_rz", "Rz"),
                            ("restrain_torsion", "torze"),
                            ("restrain_warping", "deplanace")):
            chk = QCheckBox(tr(label))
            current = getattr(sup, attr, None)
            chk.setChecked(defaults[attr] if current is None else bool(current))
            chk.toggled.connect(
                lambda on, s=sup, a=attr: (setattr(s, a, bool(on)), self._emit())
            )
            r3.addWidget(chk)
        if sup.type == "spring":
            r3.addWidget(QLabel("k_y:"))
            ky = _spin(getattr(sup, "spring_y", 0.0), 0, 1e12, 100, 1, " N/mm")
            ky.valueChanged.connect(
                lambda val, s=sup: (setattr(s, "spring_y", val), self._emit())
            )
            r3.addWidget(ky, 1)
        r3.addStretch(1)
        outer.addLayout(r3)
        return fr

    def _vertical_bond_cell(self, sup):
        """Buňka svislé vazby tuhé podpory: combo {tuhá / vůle / posun} + hodnota
        [mm]. Vůle (gap) = volný pohyb ±g, pak dosedne (kontakt). Posun
        (settlement) = vnucený pokles. Vzájemně se vylučují."""
        cont = QWidget()
        hb = QHBoxLayout(cont)
        hb.setContentsMargins(0, 0, 0, 0); hb.setSpacing(2)
        mode = NoWheelComboBox()
        mode.setMaximumWidth(66)
        for key, lbl in (("rigid", "tuhá"), ("gap", "vůle"), ("settle", "posun")):
            mode.addItem(tr(lbl), key)
        cur = ("gap" if float(getattr(sup, "gap", 0) or 0) > 1e-12
               else "settle" if abs(float(getattr(sup, "settlement", 0) or 0)) > 1e-12
               else "rigid")
        mode.setCurrentIndex(max(0, mode.findData(cur)))
        init = (getattr(sup, "gap", 0.0) if cur == "gap"
                else getattr(sup, "settlement", 0.0))
        val = _spin(init, -1e6, 1e6, 1, 3, " mm")
        val.setEnabled(cur != "rigid")
        if cur == "gap":
            val.setMinimum(0.0)
        mode.setToolTip(tr("tuhá = drží na místě; vůle = volný pohyb ±hodnota, pak "
                           "dosedne (kontakt); posun = vnucený pokles [mm]"))

        def _apply(s=sup, m=mode, v=val):
            key = m.currentData()
            s.gap = v.value() if key == "gap" else 0.0
            s.settlement = v.value() if key == "settle" else 0.0
            self._emit()

        def _on_mode(_i, m=mode, v=val, ap=_apply):
            key = m.currentData()
            v.setEnabled(key != "rigid")
            v.setMinimum(0.0 if key == "gap" else -1e6)
            ap()
        mode.currentIndexChanged.connect(_on_mode)
        val.valueChanged.connect(lambda _v, ap=_apply: ap())
        hb.addWidget(mode); hb.addWidget(val, 1)
        return cont

    def _add_support(self):
        self.state.supports.append(Support(new_id("sup"), 0, "pin", 0))
        self._refresh_supports()
        self._emit()

    def _del_support(self, sup):
        self.state.supports.remove(sup)
        self._refresh_supports()
        self._emit()

    # ── klouby ──
    def _build_hinges(self):
        box = self._group(tr("Klouby"), expanded=False, persist_key="hinges")
        v = box.content_layout
        self.hinge_table = QTableWidget(0, 2)
        self.hinge_table.setHorizontalHeaderLabels(["x [mm]", ""])
        self.hinge_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.hinge_table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.hinge_table.verticalHeader().setVisible(False)
        v.addWidget(self.hinge_table)
        btn = QPushButton(tr("+ Přidat kloub"))
        btn.clicked.connect(self._add_hinge)
        v.addWidget(btn)
        self.layout.addWidget(box)
        self._refresh_hinges()

    def _refresh_hinges(self):
        self.hinge_table.setRowCount(0)
        for h in self.state.hinges:
            r = self.hinge_table.rowCount()
            self.hinge_table.insertRow(r)
            xsp = _spin(h.x, 0, 1e6, 50, 1)
            xsp.valueChanged.connect(lambda val, hh=h: (setattr(hh, "x", val), self._emit()))
            self.hinge_table.setCellWidget(r, 0, xsp)
            db = QPushButton("✕")
            db.setMaximumWidth(30)
            db.clicked.connect(lambda _, hh=h: self._del_hinge(hh))
            self.hinge_table.setCellWidget(r, 1, db)
        _fit_table(self.hinge_table)

    def _add_hinge(self):
        self.state.hinges.append(Hinge(new_id("hinge"), self.state.length/2))
        self._refresh_hinges()
        self._emit()

    def _del_hinge(self, h):
        self.state.hinges.remove(h)
        self._refresh_hinges()
        self._emit()

    # ── kontrolní body (report, neovlivní výpočet) ──
    def _build_control_points(self):
        box = self._group(tr("Kontrolní body"), expanded=False, persist_key="control_points")
        v = box.content_layout
        hint = QLabel(tr("Volitelné řezy, ve kterých se vypíšou výsledky "
                         "(karta Výsledky + export). Nemění výpočet."))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        v.addWidget(hint)
        self.cp_table = QTableWidget(0, 3)
        self.cp_table.setHorizontalHeaderLabels(["x [mm]", tr("název"), ""])
        self.cp_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.cp_table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.cp_table.verticalHeader().setVisible(False)
        v.addWidget(self.cp_table)
        btn = QPushButton(tr("+ Přidat bod"))
        btn.clicked.connect(self._add_control_point)
        v.addWidget(btn)
        self.layout.addWidget(box)
        self._refresh_control_points()

    def _refresh_control_points(self):
        self.cp_table.setRowCount(0)
        for cp in self.state.control_points:
            r = self.cp_table.rowCount()
            self.cp_table.insertRow(r)
            xsp = _spin(cp.x, 0, 1e6, 50, 1)
            xsp.valueChanged.connect(
                lambda val, c=cp: (setattr(c, "x", val), self._emit_control()))
            self.cp_table.setCellWidget(r, 0, xsp)
            nm = QLineEdit(cp.name)
            nm.setPlaceholderText(tr("(volitelné)"))
            nm.textChanged.connect(
                lambda s, c=cp: (setattr(c, "name", s), self._emit_control()))
            self.cp_table.setCellWidget(r, 1, nm)
            db = QPushButton("✕")
            db.setMaximumWidth(30)
            db.clicked.connect(lambda _, c=cp: self._del_control_point(c))
            self.cp_table.setCellWidget(r, 2, db)
        _fit_table(self.cp_table)

    def _emit_control(self, *_):
        """Změna kontrolních bodů – nevyžaduje přepočet, jen překreslení
        výsledků/schématu."""
        self.control_changed.emit()

    def _add_control_point(self):
        self.state.control_points.append(
            ControlPoint(new_id("cp"), self.state.length / 2))
        self._refresh_control_points()
        self._emit_control()

    def _del_control_point(self, cp):
        self.state.control_points.remove(cp)
        self._refresh_control_points()
        self._emit_control()

    # ── zatížení ──
    def _build_loads(self):
        box = self._group(tr("Zatížení"), expanded=True, persist_key="loads")
        v = box.content_layout
        self.loads_host = QWidget()
        self.loads_layout = QVBoxLayout(self.loads_host)
        self.loads_layout.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.loads_host)
        self.loads_sep = self._hsep()
        v.addWidget(self.loads_sep)
        from .flow_layout import FlowLayout
        row = FlowLayout(h_spacing=6, v_spacing=6)   # v úzkém panelu se zalomí
        for tp, lbl in [("point_force", "+ Síla"), ("point_mass", "+ Hmotnost"),
                        ("distributed", "+ Spojité"), ("self_weight", "+ Vlastní tíha"),
                        ("moment", "+ Moment"), ("torsion", "+ Krut"),
                        ("thermal", "+ Teplota")]:
            b = QPushButton(tr(lbl))
            if tp == "point_mass":
                b.setToolTip(tr("Bodové břemeno zadané hmotností (Fz = −m·g)"))
            elif tp == "self_weight":
                b.setToolTip(tr("Vlastní tíha nosníku: q = −ρ·A·g po úsecích, "
                                "z hustoty materiálu a plochy průřezu"))
            b.clicked.connect(lambda _, t=tp: self._add_load(t))
            row.addWidget(b)
        v.addLayout(row)
        gen = QPushButton(tr("↦ Generovat spojité ze síly…"))
        gen.clicked.connect(lambda: self._open_loadgen(None))
        v.addWidget(gen)
        curv = QPushButton(tr("↹ Spojité z křivky (text x,q)…"))
        curv.clicked.connect(self._load_curve)
        v.addWidget(curv)
        self.layout.addWidget(box)
        self._refresh_loads()

    def _load_curve(self):
        """Načte dvojice (x, q) z textového souboru a vytvoří po částech lineární
        spojité zatížení (série 'distributed' segmentů)."""
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        path, _ = QFileDialog.getOpenFileName(
            self, tr("Spojité zatížení z křivky (x, q)"), "",
            "Text/CSV (*.txt *.csv *.dat);;Všechny soubory (*)")
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                text = f.read()
        except Exception as e:
            QMessageBox.critical(self, tr("Chyba"), tr("Nelze číst soubor: ") + str(e))
            return
        from ..loadgen import parse_xq_curve, loads_from_curve
        pts = parse_xq_curve(text)
        if len(pts) < 2:
            QMessageBox.warning(self, tr("Křivka zatížení"),
                                tr("Soubor musí obsahovat aspoň 2 dvojice (x, q). "
                                   "Dvě čísla na řádek, oddělené mezerou/tab/středníkem "
                                   "(desetinná tečka i čárka); # nebo ; = komentář."))
            return
        import os
        nm = os.path.splitext(os.path.basename(path))[0][:20] or "q(x)"
        lc_id = self.state.load_cases[0].id if self.state.load_cases else ""
        new_loads = loads_from_curve(pts, lc_id, nm)
        self.state.loads.extend(new_loads)
        if new_loads:
            self._expand_obj = new_loads[-1]
        self._refresh_loads()
        self._emit()
        R = sum((l.q1 + l.q2) / 2 * (l.x2 - l.x1) for l in new_loads)
        QMessageBox.information(
            self, tr("Křivka zatížení"),
            tr("Načteno %d bodů → %d spojitých úseků.\nVýslednice R = %.1f N.")
            % (len(pts), len(new_loads), R))

    def _refresh_loads(self):
        while self.loads_layout.count():
            w = self.loads_layout.takeAt(0).widget()
            if w:
                w.hide()                # do deleteLater by jinak přečníval
                w.deleteLater()
        for ld in self.state.loads:
            self.loads_layout.addWidget(self._load_row(ld))
        self.loads_sep.setVisible(bool(self.state.loads))
        self._expand_obj = None

    def _load_title(self, ld):
        labels = {"point_force": "Bodová síla", "distributed": "Spojité",
                  "moment": "Ohyb. moment", "torsion": "Krut", "thermal": "Teplota",
                  "self_weight": "Vlastní tíha"}
        base = tr(labels.get(ld.type, ld.type))
        nm = f" · {ld.name}" if ld.name else ""
        if ld.type == "point_force":
            v = f"  Fz={ld.Fz:.0f} N @ x={ld.x:.0f}"
            if abs(getattr(ld, "Fy", 0.0)) > 1e-9:
                v += f"  Fy={ld.Fy:.0f} N"
        elif ld.type == "distributed":
            v = f"  q={ld.q1:.4g}→{ld.q2:.4g} ({ld.x1:.0f}–{ld.x2:.0f})"
            if abs(getattr(ld, "qy1", 0.0)) > 1e-9 or abs(getattr(ld, "qy2", 0.0)) > 1e-9:
                v += f"  qy={ld.qy1:.4g}→{ld.qy2:.4g}"
        elif ld.type == "moment":
            v = f"  My={ld.My:.0f} @ x={ld.x:.0f}"
            if abs(getattr(ld, "Mz", 0.0)) > 1e-9:
                v += f"  Mz={ld.Mz:.0f}"
        elif ld.type == "self_weight":
            v = f"  ({ld.x1:.0f}–{ld.x2:.0f})"
        elif ld.type == "thermal":
            v = f"  ΔT={ld.dT:.0f} °C ({ld.x1:.0f}–{ld.x2:.0f})"
            if abs(getattr(ld, "dT_grad", 0.0)) > 1e-9:
                v += f"  grad {ld.dT_grad:.0f} °C"
        else:
            v = f"  Mx={ld.Mx:.0f} @ x={ld.x:.0f}"
        return f"{base}{nm}{v}"

    def _load_row(self, ld):
        n = len(self.state.loads)
        box = CollapsibleBox(self._load_title(ld),
                             expanded=(n <= 3 or ld is getattr(self, "_expand_obj", None)))
        cl = box.content_layout
        f = QFormLayout()
        cl.addLayout(f)

        name = QLineEdit(ld.name)
        name.setPlaceholderText(tr("popisek zatížení"))
        name.textChanged.connect(lambda s, l=ld, b=box: (setattr(l, "name", s),
                                                         b.setTitle(self._load_title(l)), self._emit()))
        f.addRow(tr("Název:"), name)

        # zatěžovací stav (LC) – kvůli kombinacím v Load Case Builderu
        if len(self.state.load_cases) > 1:
            lccb = NoWheelComboBox()
            for lc in self.state.load_cases:
                lccb.addItem(lc.name, lc.id)
            lccb.setCurrentIndex(max(0, lccb.findData(ld.load_case_id)))
            lccb.currentIndexChanged.connect(
                lambda _, l=ld, c=lccb: (setattr(l, "load_case_id", c.currentData()), self._emit()))
            f.addRow(tr("Stav (LC):"), lccb)

        def bind(attr, suffix, dec=2, step=1.0):
            sp = _spin(getattr(ld, attr), -1e9, 1e9, step, dec, suffix)
            sp.valueChanged.connect(lambda v, a=attr, b=box: (setattr(ld, a, v),
                                                             b.setTitle(self._load_title(ld)), self._emit()))
            return sp

        if ld.type == "point_force":
            import math as _m
            f.addRow("x:", bind("x", " mm", 1, 50))
            f.addRow("Fx:", bind("Fx", " N"))
            fz_sp = bind("Fz", " N")
            fy_sp = bind("Fy", " N")
            f.addRow(tr("Fz (svislá, +nahoru):"), fz_sp)
            f.addRow(tr("Fy (vodorovná):"), fy_sp)
            # Alternativní zadání příčné síly velikostí + úhlem (obousměrně
            # provázané s Fy/Fz). Úhel od svislé DOLŮ (gravitace = 0°), + k Fy.
            mag0 = _m.hypot(ld.Fy, ld.Fz)
            ang0 = _m.degrees(_m.atan2(ld.Fy, -ld.Fz)) if mag0 > 1e-9 else 0.0
            mag_sp = _spin(mag0, 0.0, 1e9, 1.0, 2, " N")
            ang_sp = _spin(ang0, -180.0, 180.0, 5.0, 1, " °")
            ang_sp.setToolTip(tr("Úhel příčné síly od svislé dolů (0° = dolů, "
                                 "90° = ve směru +Fy). Velikost + úhel se přepočtou na Fy, Fz."))
            _lock = {"on": False}

            def _from_polar():
                if _lock["on"]:
                    return
                _lock["on"] = True
                F = mag_sp.value(); a = _m.radians(ang_sp.value())
                fz_sp.setValue(-F*_m.cos(a)); fy_sp.setValue(F*_m.sin(a))
                _lock["on"] = False

            def _from_comp():
                if _lock["on"]:
                    return
                _lock["on"] = True
                mag_sp.setValue(_m.hypot(ld.Fy, ld.Fz))
                if abs(ld.Fy) + abs(ld.Fz) > 1e-9:
                    ang_sp.setValue(_m.degrees(_m.atan2(ld.Fy, -ld.Fz)))
                _lock["on"] = False

            mag_sp.valueChanged.connect(lambda _v: _from_polar())
            ang_sp.valueChanged.connect(lambda _v: _from_polar())
            fz_sp.valueChanged.connect(lambda _v: _from_comp())
            fy_sp.valueChanged.connect(lambda _v: _from_comp())
            f.addRow(tr("│F│ příčná (nebo):"), mag_sp)
            f.addRow(tr("úhel od svislé [°]:"), ang_sp)
            # Zadání hmotností: Fz = −m·g (tíha dolů; násobek g/přetížení dá
            # faktor zatěžovacího stavu/kombinace). Provázané obousměrně s Fz.
            m_sp = _spin(-ld.Fz / G_STD, -1e9, 1e9, 1.0, 3, " kg")
            m_sp.setToolTip(tr("Hmotnost břemene: Fz = −m·g (g = 9,80665 m/s²). "
                               "Přetížení n zadej faktorem zatěžovacího stavu."))
            _mlock = {"on": False}

            def _from_mass(val):
                if _mlock["on"]:
                    return
                _mlock["on"] = True
                fz_sp.setValue(-val * G_STD)
                _mlock["on"] = False

            def _to_mass(_v):
                if _mlock["on"]:
                    return
                _mlock["on"] = True
                m_sp.setValue(-ld.Fz / G_STD)
                _mlock["on"] = False

            m_sp.valueChanged.connect(_from_mass)
            fz_sp.valueChanged.connect(_to_mass)
            f.addRow(tr("hmotnost m (nebo):"), m_sp)
            f.addRow(tr("excentricita:"), bind("eccentricity", " mm"))
            repl = QPushButton(tr("↦ Nahradit spojitým…"))
            repl.clicked.connect(lambda _, l=ld: self._open_loadgen(l))
            cl.addWidget(repl)
        elif ld.type == "distributed":
            f.addRow("x1:", bind("x1", " mm", 1, 50))
            f.addRow("x2:", bind("x2", " mm", 1, 50))
            q1_sp = bind("q1", " N/mm", 3, 0.1)
            q2_sp = bind("q2", " N/mm", 3, 0.1)
            f.addRow(tr("q1 (svislé, +nahoru):"), q1_sp)
            f.addRow(tr("q2 (svislé):"), q2_sp)
            f.addRow(tr("qy1 (vodorovné, +y):"), bind("qy1", " N/mm", 3, 0.1))
            f.addRow(tr("qy2 (vodorovné):"), bind("qy2", " N/mm", 3, 0.1))
            self._mass_rows_distributed(f, ld, box, q1_sp, q2_sp)
        elif ld.type == "moment":
            f.addRow("x:", bind("x", " mm", 1, 50))
            f.addRow(tr("My (kolem y):"), bind("My", " N·mm"))
            f.addRow(tr("Mz (kolem z):"), bind("Mz", " N·mm"))
        elif ld.type == "torsion":
            f.addRow("x:", bind("x", " mm", 1, 50))
            f.addRow("Mx:", bind("Mx", " N·mm"))
        elif ld.type == "self_weight":
            x1_sp = bind("x1", " mm", 1, 50)
            x2_sp = bind("x2", " mm", 1, 50)
            f.addRow("x1:", x1_sp)
            f.addRow("x2:", x2_sp)
            info = QLabel()
            info.setObjectName("hint")
            info.setWordWrap(True)

            def _sw_info(*_):
                try:
                    from ..selfweight import summary
                    M, W = summary(self.state, ld)
                    info.setText(tr("Hmotnost M = %.3f kg, tíha G = %.2f N") % (M, W))
                except Exception as e:
                    info.setText(tr("Vlastní tíhu nelze spočítat: ") + str(e))

            _sw_info()
            x1_sp.valueChanged.connect(_sw_info)
            x2_sp.valueChanged.connect(_sw_info)
            self._sw_infos = [i for i in getattr(self, "_sw_infos", [])
                              if _alive(i[0])] + [(info, _sw_info)]
            cl.addWidget(info)
            hint = QLabel(tr("q(x) = −ρ·A(x)·g svisle dolů, po úsecích z hustoty "
                             "materiálu a plochy průřezu (náběh i složený PID). "
                             "Přepočítá se při každé změně průřezu či materiálu. "
                             "Přetížení n zadej faktorem zatěžovacího stavu."))
            hint.setWordWrap(True); hint.setObjectName("hint")
            cl.addWidget(hint)
        elif ld.type == "thermal":
            f.addRow("x1:", bind("x1", " mm", 1, 50))
            f.addRow("x2:", bind("x2", " mm", 1, 50))
            f.addRow(tr("ΔT [°C]:"), bind("dT", " °C", 1, 5))
            f.addRow(tr("gradient ΔT [°C]:"), bind("dT_grad", " °C", 1, 5))
            hint = QLabel(tr("ΔT = rovnoměrný ohřev → osová dilatace (pnutí jen při "
                             "vazbě). Gradient = teplota horního vlákna − dolního → "
                             "křivost/ohyb (napětí jen při vazbě; α z materiálu)."))
            hint.setWordWrap(True); hint.setObjectName("hint")
            cl.addWidget(hint)

        cl.addLayout(self._dup_del_row(
            tr("Duplikovat zatížení"), lambda: self._dup_load(ld),
            tr("Smazat zatížení"), lambda: self._del_load(ld)))
        return box

    def _mass_rows_distributed(self, f, ld, box, q1_sp, q2_sp):
        """Zadání spojitého zatížení hmotností: m' [kg/m] na začátku/konci
        (q = −m'·g/1000 N/mm) nebo celková hmotnost M [kg] rozložená rovnoměrně
        na x1–x2. Vše obousměrně provázané s q1/q2; do modelu se zapíše přesná
        hodnota (pole q ukazuje zaokrouhleně), takže se nic neztratí."""
        k = G_STD / 1000.0                 # kg/m → N/mm
        m1 = _spin(-ld.q1 / k, -1e9, 1e9, 0.1, 3, " kg/m")
        m2 = _spin(-ld.q2 / k, -1e9, 1e9, 0.1, 3, " kg/m")
        mt = _spin(0.0, -1e9, 1e9, 1.0, 3, " kg")
        for w in (m1, m2):
            w.setToolTip(tr("Hmotnost na metr délky: q = −m'·g (tíha dolů)."))
        mt.setToolTip(tr("Celková hmotnost rozložená rovnoměrně na x1–x2 "
                         "(q1 = q2 = −M·g/(x2−x1)). Přetížení n zadej faktorem "
                         "zatěžovacího stavu."))
        lock = {"on": False}

        def total():
            L = ld.x2 - ld.x1
            return -(ld.q1 + ld.q2) / 2.0 * L / G_STD

        def sync_from_q(*_):
            if lock["on"]:
                return
            lock["on"] = True
            m1.setValue(-ld.q1 / k)
            m2.setValue(-ld.q2 / k)
            mt.setValue(total())
            lock["on"] = False

        def set_q(q1, q2):
            lock["on"] = True
            for sp, a, v in ((q1_sp, "q1", q1), (q2_sp, "q2", q2)):
                sp.blockSignals(True)
                sp.setValue(v)
                sp.blockSignals(False)
                setattr(ld, a, v)          # přesně, bez zaokrouhlení pole
            m1.setValue(-ld.q1 / k)
            m2.setValue(-ld.q2 / k)
            mt.setValue(total())
            lock["on"] = False
            box.setTitle(self._load_title(ld))
            self._emit()

        def from_m1(v):
            if not lock["on"]:
                set_q(-v * k, ld.q2)

        def from_m2(v):
            if not lock["on"]:
                set_q(ld.q1, -v * k)

        def from_total(v):
            L = ld.x2 - ld.x1
            if lock["on"] or abs(L) < 1e-9:
                return
            q = -v * G_STD / L
            set_q(q, q)

        sync_from_q()
        m1.valueChanged.connect(from_m1)
        m2.valueChanged.connect(from_m2)
        mt.valueChanged.connect(from_total)
        # q1/q2 i x1/x2 mění celkovou hmotnost → přepočet zobrazených hmotností
        for sp in (q1_sp, q2_sp):
            sp.valueChanged.connect(sync_from_q)
        for i in range(f.rowCount()):
            it = f.itemAt(i, QFormLayout.FieldRole)
            w = it.widget() if it is not None else None
            if isinstance(w, NoWheelDoubleSpinBox) and w.suffix() == " mm":
                w.valueChanged.connect(sync_from_q)
        f.addRow(tr("m'1 hmotnost (nebo):"), m1)
        f.addRow(tr("m'2 hmotnost:"), m2)
        f.addRow(tr("celková hmotnost M:"), mt)

    def _add_load(self, tp):
        lc_id = self.state.load_cases[0].id if self.state.load_cases else ""
        mass = tp == "point_mass"          # bodová síla zadaná hmotností
        if mass:
            tp = "point_force"
        ld = Load(new_id("load"), tp, tr("Hmotnost") if mass else "Zatížení", lc_id)
        if mass:
            ld.x = self.state.length/2
            ld.Fz = -10.0 * G_STD          # 10 kg
        elif tp == "distributed":
            ld.x1 = 0
            ld.x2 = self.state.length
            ld.q1 = ld.q2 = -1.0
        elif tp == "self_weight":
            ld.name = tr("Vlastní tíha")
            ld.x1 = 0
            ld.x2 = self.state.length
        elif tp == "point_force":
            ld.x = self.state.length/2
            ld.Fz = -1000.0
        elif tp == "moment":
            ld.x = self.state.length/2
            ld.My = 1e5
        elif tp == "torsion":
            ld.x = self.state.length/2
            ld.Mx = 1e5
        elif tp == "thermal":
            ld.x1 = 0
            ld.x2 = self.state.length
            ld.dT = 50.0
        self.state.loads.append(ld)
        self._expand_obj = ld
        self._refresh_loads()
        self._emit()

    def _dup_load(self, ld):
        import copy as _c
        dup = _c.deepcopy(ld)
        dup.id = new_id("load")
        dup.name = (ld.name + " " + tr("(kopie)")) if ld.name else tr("(kopie)")
        i = self.state.loads.index(ld)
        self.state.loads.insert(i + 1, dup)
        # Kopie patří do stejného stavu a automaticky tedy sdílí jeho faktor.
        self._expand_obj = dup
        self._refresh_loads()
        self._emit()

    def _del_load(self, ld):
        self.state.loads.remove(ld)
        self._refresh_loads()
        self._emit()

    def _open_loadgen(self, preset=None):
        from .loadgen_dialog import LoadGenDialog
        dlg = getattr(self, "_loadgen_dialog", None)
        if dlg is None:
            dlg = LoadGenDialog(self.state, self)
            dlg.generated.connect(lambda: (self._refresh_loads(), self._emit()))
            self._loadgen_dialog = dlg
        else:
            dlg.set_state(self.state)
        if preset is not None:
            i = dlg.src_cb.findData(preset.id)
            if i >= 0:
                dlg.src_cb.setCurrentIndex(i)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    # ── součinitel + plasticita ──
    def _build_factors(self):
        box = self._group(tr("Součinitel"), expanded=False, persist_key="factors")
        f = QFormLayout()
        box.content_layout.addLayout(f)
        self.af_sp = _spin(self.state.additional_factor, 0.0, 100.0, 0.05, 3)
        self.af_sp.valueChanged.connect(lambda v: (setattr(self.state, "additional_factor", v), self._emit()))
        f.addRow(tr("Dodatečný součinitel:"), self.af_sp)
        note = QLabel(tr("Zatížení se zadává jako početní (ultimate) síla."))
        note.setWordWrap(True)
        note.setObjectName("hint")
        f.addRow(note)

        self.plast_cb = QCheckBox(tr("Využít součinitel plasticity (RF_ultimate)"))
        self.plast_cb.setChecked(self.state.plasticity_enabled)
        self.plast_cb.toggled.connect(self._on_plast_toggle)
        f.addRow(self.plast_cb)
        self.plast_method_cb = NoWheelComboBox()
        self.plast_method_cb.addItem(tr("analyticky (W_pl/W_el)"), "analytic")
        self.plast_method_cb.addItem(tr("tabulkově (známé profily)"), "tabular")
        self.plast_method_cb.setCurrentIndex(
            max(0, self.plast_method_cb.findData(self.state.plasticity_method)))
        self.plast_method_cb.currentIndexChanged.connect(self._on_plast_method)
        self.plast_method_cb.setEnabled(self.state.plasticity_enabled)
        f.addRow(tr("Metoda α_pl:"), self.plast_method_cb)
        self.layout.addWidget(box)

    def _on_plast_toggle(self, on):
        self.state.plasticity_enabled = bool(on)
        self.plast_method_cb.setEnabled(bool(on))
        self._emit()

    def _on_plast_method(self, _):
        self.state.plasticity_method = self.plast_method_cb.currentData()
        self._emit()

    def reload_from_state(self):
        """Přestaví celý panel podle aktuálního state (po načtení projektu).
        Zachová aktivní kartu lišty, je-li to možné."""
        cur = self.rail.currentRow() if getattr(self, "rail", None) else 0
        if self._host is not None:
            self._outer.removeWidget(self._host)
            self._host.deleteLater()
            self._host = None
        self._build()
        if 0 <= cur < self.rail.count():
            self.rail.setCurrentRow(cur)


class ResultsPanel(QWidget):
    """Sbalitelné sekce s výsledky (karta Průřez): vlastnosti průřezu, napětí
    v řezu, VVÚ (extrémy), posouzení celého nosníku.

    Vlastnosti a napětí se aktualizují ihned (živě); VVÚ a posouzení po výpočtu.
    Stav rozbalení každé sekce se pamatuje (persist_key)."""

    def __init__(self):
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        host = QWidget()
        self._v = QVBoxLayout(host)
        self._v.setContentsMargins(0, 0, 0, 0)
        self._v.setSpacing(4)
        scroll.setWidget(host)
        outer.addWidget(scroll)

        self.box_props = CollapsibleBox(tr("Vlastnosti průřezu"), expanded=True, persist_key="res_props")
        self.box_stress = CollapsibleBox(tr("Napětí v řezu"), expanded=True, persist_key="res_stress")
        self.box_vvu = CollapsibleBox(tr("VVÚ (extrémy)"), expanded=False, persist_key="res_vvu")
        self.box_assess = CollapsibleBox(tr("Posouzení (celý nosník)"), expanded=True, persist_key="res_assess")
        self.tbl_props = self._mk_table(self.box_props)
        self.tbl_stress = self._mk_table(self.box_stress)
        self.tbl_vvu = self._mk_table(self.box_vvu)
        self.tbl_assess = self._mk_table(self.box_assess)
        for b in (self.box_props, self.box_stress, self.box_vvu, self.box_assess):
            self._v.addWidget(b)
        self._v.addStretch(1)
        self.clear_analysis()

    def _mk_table(self, box):
        t = QTableWidget(0, 2)
        t.horizontalHeader().setVisible(False)
        t.verticalHeader().setVisible(False)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        t.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        t.setEditTriggers(QTableWidget.NoEditTriggers)
        box.content_layout.addWidget(t)
        return t

    def _fill(self, table, rows):
        table.setRowCount(0)
        for name, val in rows:
            r = table.rowCount()
            table.insertRow(r)
            table.setItem(r, 0, QTableWidgetItem(name))
            table.setItem(r, 1, QTableWidgetItem(val))
        _fit_table(table)

    def set_section(self, sec, title=None, assess=None):
        """Živá aktualizace charakteristik průřezu. `assess` (dict z analysis._assess
        / values_at_x) = posouzení PRO TENTO řez (σ/τ/σ_red/RF) – zobrazí se hned
        pod charakteristikami, aby sedělo s vybraným úsekem i s grafem."""
        if title is None:
            title = tr("— Průřez —")
        # posouzení vybraného řezu
        prows = []
        if assess is not None and not assess.get("assessment_available", True):
            prows.append((tr("⚠ Posouzení není dostupné"),
                          tr(assess.get("assessment_note", ""))))
        elif assess is not None and assess.get("materials"):
            # složený PID z různých materiálů → napětí a RF per materiál
            # (σ modulem vážené + τ z variabilní-G torze → von Mises)
            prows.append((tr("Složený průřez – napětí per materiál (σ, τ, σ_red):"), ""))
            if assess.get("b1_fallback"):
                prows.append((tr("  ⚠ FEM pole selhalo – jen normálové σ (τ=0)!"), ""))
                if assess.get("fallback_reason"):
                    prows.append((tr("  Důvod"), assess["fallback_reason"]))
            if assess.get("sigma_red_combined"):
                prows.append((tr("  σ_red = konzervativní σ⊕τ (špičky sečteny)"), ""))
            for m in assess["materials"]:
                prows.append((f"  {m['material']}: σ / τ / σ_red [MPa]",
                              f"{fmt(m.get('sigma_max', 0))} / {fmt(m.get('tau_max', 0))}"
                              f" / {fmt(m.get('mises_max', m.get('sigma_max', 0)))}"))
                prows.append((f"  {m['material']}: RF_yield / RF_ult",
                              f"{fmt(m.get('RF_yield', 0))} / {fmt(m.get('RF_ultimate', 0))}"))
            prows.append(("RF (řídicí = min přes materiály)",
                          f"{fmt(assess.get('RF', 0))} ({assess.get('critical', '')})"))
        elif assess is not None:
            z_sg = assess.get("sigma_z")
            z_tu = assess.get("tau_z")
            sig_lbl = "σ (normál.) [MPa]"
            tau_lbl = "τ (smyk) [MPa]"
            if z_sg is not None:
                sig_lbl = f"σ (normál.) @ z={z_sg:.1f} [MPa]"
            if z_tu is not None:
                tau_lbl = f"τ (smyk) @ z={z_tu:.1f} [MPa]"
            combined = assess.get("sigma_red_combined", False)
            red_lbl = ("σ_red = √(σ_max²+3τ_max²) [MPa]" if combined
                       else "σ_red (max von Mises v řezu) [MPa]")
            prows = [
                (sig_lbl, fmt(assess.get("sigma_max", 0))),
                (tau_lbl, fmt(assess.get("tau_max", 0))),
                (red_lbl, fmt(assess.get("mises_max", 0))),
            ]
            if z_sg is not None and z_tu is not None and not combined \
                    and abs(z_sg - z_tu) > 1e-6:
                prows.append((tr("  σ a τ jsou špičky v různých vláknech"), ""))
            prows += [
                ("RF_yield / RF_ult",
                 f"{fmt(assess.get('RF_yield', 0))} / {fmt(assess.get('RF_ultimate', 0))}"),
            ]
            if assess.get("RF_local_buckling") is not None:
                wall = tr(assess.get("critical_wall", ""))
                prows.append(("RF_local buckling",
                              f"{fmt(assess['RF_local_buckling'])} ({wall})"))
            if assess.get("RF_crippling") is not None:
                prows.append(("RF_crippling", fmt(assess["RF_crippling"])))
            if assess.get("local_stability_note"):
                prows.append((tr("Lokální stabilita"),
                              tr(assess["local_stability_note"])))
            prows.append(("RF", f"{fmt(assess.get('RF', 0))} "
                                  f"({assess.get('critical','')})"))
        # nadpis řezu (který úsek / kde) → do hlavičky boxu vlastností
        cap = (title or "").strip(" —")
        self.box_props.setTitle(tr("Vlastnosti průřezu") + (f" · {cap}" if cap else ""))
        rows = []
        if sec and sec.valid:
            rows += [
                (tr("těžiště yT [mm]"), fmt(getattr(sec, "cx_raw", 0.0))),
                (tr("těžiště zT [mm]"), fmt(getattr(sec, "cz_raw", 0.0))),
                ("A [mm²]", fmt(sec.A)),
                ("Iy [mm⁴]", fmt(sec.Iy)),
                ("Iz [mm⁴]", fmt(sec.Iz)),
                ("Iyz [mm⁴]", fmt(sec.Iyz)),
                ("I1 / I2 [mm⁴]", f"{fmt(sec.I1)} / {fmt(sec.I2)}"),
                ("α [°]", fmt(sec.alpha)),
                ("IT (St.Venant) [mm⁴]", fmt(sec.IT)),
                ("Iω [mm⁶]", fmt(sec.Iw)),
                (tr("metoda IT/Iω"), tr("FEM (přesné)") if getattr(sec, "fem_used", False) else tr("scanline")),
                ("Wy_top / Wy_bot [mm³]", f"{fmt(sec.Wy_top)} / {fmt(sec.Wy_bot)}"),
                ("Wb,y = Iy/iy [mm³]", fmt(getattr(sec, "Wb_y", 0))),
                ("Wb,z = Iz/iz [mm³]", fmt(getattr(sec, "Wb_z", 0))),
                ("Wt = IT/it [mm³]", fmt(getattr(sec, "Wb_t", 0))),
                ("Wel,y / Wpl,y [mm³]", f"{fmt(getattr(sec,'Wel_y',0))} / {fmt(getattr(sec,'Wpl_y',0))}"),
                ("α_pl,y (souč. plasticity)", fmt(getattr(sec, "alpha_pl", 1.0))),
                ("iy / iz [mm]", f"{fmt(sec.iy)} / {fmt(sec.iz)}"),
                (tr("střed smyku z_SC [mm]"), fmt(sec.z_SC)),
                (tr("κ (Timoshenko)"), fmt(sec.kappa)),
                ("A_sz [mm²]", fmt(sec.Asz)),
            ]
        else:
            rows = [(tr("neplatný průřez"), "")]
        self._fill(self.tbl_props, rows)
        self._fill(self.tbl_stress, prows or [(tr("(stiskněte Spočítat)"), "")])

    def set_analysis(self, result, state, margins):
        """VVÚ extrémy + MS – po výpočtu."""
        vrows = []
        if result and result.is_stable and result.points:
            from ..analysis import curve_points
            pts = curve_points(result)
            N = [p.N for p in pts]
            V = [p.V for p in pts]
            M = [p.M for p in pts]
            Mk = [p.Mk for p in pts]
            w = [p.w for p in pts]
            vrows += [
                ("N max/min [N]", f"{fmt(max(N))} / {fmt(min(N))}"),
                ("V max/min [N]", f"{fmt(max(V))} / {fmt(min(V))}"),
                ("M max/min [N·mm]", f"{fmt(max(M))} / {fmt(min(M))}"),
                ("Mk max/min [N·mm]", f"{fmt(max(Mk))} / {fmt(min(Mk))}"),
                ("w max/min [mm]", f"{fmt(max(w))} / {fmt(min(w))}"),
            ]
            if getattr(state, "torsion_theory", "saint-venant") == "vlasov":
                B = [getattr(p, "B", 0.0) for p in pts]
                Tsv = [getattr(p, "T_sv", p.Mk) for p in pts]
                Tw = [getattr(p, "T_w", 0.0) for p in pts]
                beta = [getattr(p, "warping_rate", 0.0) for p in pts]
                vrows += [
                    ("Tsv max/min [N·mm]", f"{fmt(max(Tsv))} / {fmt(min(Tsv))}"),
                    ("Tω max/min [N·mm]", f"{fmt(max(Tw))} / {fmt(min(Tw))}"),
                    ("B max/min [N·mm²]", f"{fmt(max(B))} / {fmt(min(B))}"),
                    ("θ' max/min [1/mm]", f"{fmt(max(beta))} / {fmt(min(beta))}"),
                ]
            for i, rc in enumerate(result.reactions):
                vrows.append((f"{tr('Reakce')} {i+1} (x={rc.x:.0f}) Rz [N]", fmt(rc.Rz)))
                if getattr(state, "torsion_theory", "saint-venant") == "vlasov":
                    vrows.append((f"{tr('Reakce')} {i+1} B [N·mm²]",
                                  fmt(getattr(rc, "B_warping", 0.0))))
        arows = []
        if margins:
            crit = min(margins, key=lambda m: m.RF)
            arows += [
                ("σ max (normál.) [MPa]", fmt(max(m.sigma_max for m in margins))),
                ("τ max (smyk) [MPa]", fmt(max(m.tau_max for m in margins))),
                ("σ_red max (von Mises) [MPa]", fmt(max(m.mises_max for m in margins))),
                (tr("v kritickém řezu (RF_min):"), ""),
                ("  σ / τ / σ_red [MPa]",
                 f"{fmt(crit.sigma_max)} / {fmt(crit.tau_max)} / {fmt(crit.mises_max)}"),
                ("  RF_min", f"{fmt(crit.RF)} ({crit.critical}) @ x={crit.x:.0f}"),
                ("  RF_yield / RF_ult", f"{fmt(crit.RF_yield)} / {fmt(crit.RF_ultimate)}"),
            ]
            if crit.RF_local_buckling is not None:
                arows.append(("  RF_local buckling",
                              f"{fmt(crit.RF_local_buckling)} ({tr(crit.critical_wall)})"))
            if crit.RF_crippling is not None:
                arows.append(("  RF_crippling", fmt(crit.RF_crippling)))
        self._fill(self.tbl_vvu, vrows or [(tr("(stiskněte Spočítat)"), "")])
        self._fill(self.tbl_assess, arows or [(tr("(stiskněte Spočítat)"), "")])

    def clear_analysis(self):
        self._fill(self.tbl_vvu, [(tr("(stiskněte Spočítat)"), "")])
        self._fill(self.tbl_assess, [(tr("(stiskněte Spočítat)"), "")])


class ReportPanel(QWidget):
    """Karta Report: hodnoty (VVÚ, napětí, RF) v libovolně zvoleném řezu x.

    Souřadnici lze zadat ručně, nebo skočit tlačítky na charakteristické řezy
    (max |V|, max |M|, max |Mk|, nejkritičtější řez). Data se naplní přes
    `set_context(result, state, reserves)` po výpočtu.
    """

    def __init__(self):
        super().__init__()
        self._result = None
        self._state = None
        self._reserves = None
        self._peaks_attr = None     # cyklování špiček: aktivní veličina
        self._peaks = []            # seznam x špiček (sestupně dle velikosti)
        self._peak_i = 0

        v = QVBoxLayout(self)

        # ── volba souřadnice ──
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("Souřadnice x [mm]:")))
        self.x_spin = NoWheelDoubleSpinBox()
        self.x_spin.setDecimals(1)
        self.x_spin.setRange(0.0, 1e9)
        self.x_spin.setSingleStep(10.0)
        self.x_spin.setKeyboardTracking(False)
        row.addWidget(self.x_spin, 1)
        self.btn_show = QPushButton(tr("Zobrazit"))
        self.btn_show.clicked.connect(self._on_show)
        row.addWidget(self.btn_show)
        v.addLayout(row)

        # ── tlačítka na charakteristické řezy ──
        grid = QHBoxLayout()
        self.btn_v = QPushButton(tr("Max |V|"))
        self.btn_m = QPushButton(tr("Max |M|"))
        self.btn_mk = QPushButton(tr("Max |Mk|"))
        self.btn_crit = QPushButton(tr("Kritický (min RF)"))
        self.btn_v.clicked.connect(lambda: self._cycle_peak("V"))
        self.btn_m.clicked.connect(lambda: self._cycle_peak("M"))
        self.btn_mk.clicked.connect(lambda: self._cycle_peak("Mk"))
        self.btn_crit.clicked.connect(self._jump_critical)
        for b in (self.btn_v, self.btn_m, self.btn_mk, self.btn_crit):
            grid.addWidget(b)
        v.addLayout(grid)
        hint = QLabel(tr("Tip: opakovaný klik na Max cykluje mezi špičkami veličiny."))
        hint.setObjectName("hint")
        v.addWidget(hint)

        # ── výstupní tabulka ──
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels([tr("Veličina"), tr("Hodnota")])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        v.addWidget(self.table, 1)

        self._set_enabled(False)
        self._info(tr("Spusťte výpočet (Spočítat) a zvolte řez."))

    # ── veřejné API ──
    def set_context(self, result, state, reserves):
        self._result = result
        self._state = state
        self._reserves = reserves
        self._peaks_attr = None      # nový výsledek → reset cyklu špiček
        ok = bool(result and getattr(result, "is_stable", False) and result.points)
        self._set_enabled(ok)
        if not ok:
            self._info(tr("Výsledek není k dispozici (nosník nestabilní?)."))
            return
        # rozsah x dle délky nosníku, klampni aktuální hodnotu
        L = float(getattr(state, "length", 0.0) or result.points[-1].x)
        self.x_spin.setMaximum(L)
        if self.x_spin.value() > L:
            self.x_spin.setValue(L)
        self._show_at(self.x_spin.value())

    # ── interní ──
    def _set_enabled(self, on):
        for wdg in (self.x_spin, self.btn_show, self.btn_v, self.btn_m,
                    self.btn_mk, self.btn_crit):
            wdg.setEnabled(on)

    def _info(self, msg):
        self.table.setRowCount(0)
        self.table.insertRow(0)
        self.table.setItem(0, 0, QTableWidgetItem(msg))
        self.table.setItem(0, 1, QTableWidgetItem(""))

    def _on_show(self):
        self._peaks_attr = None      # ruční zadání x ukončí cyklus špiček
        self._show_at(self.x_spin.value())

    def _cycle_peak(self, attr):
        """Cykluje špičky veličiny: 1. klik → největší špička, další klik →
        další v pořadí (sestupně dle velikosti)."""
        from ..analysis import peaks_x, extremum_x
        if attr != self._peaks_attr:
            self._peaks = peaks_x(self._result, attr)
            self._peaks_attr = attr
            self._peak_i = 0
        elif self._peaks:
            self._peak_i = (self._peak_i + 1) % len(self._peaks)
        if not self._peaks:
            x = extremum_x(self._result, attr)
            if x is not None:
                self._set_x(x)
            return
        note = tr("špička %d/%d |%s|") % (self._peak_i + 1, len(self._peaks), attr)
        self._set_x(self._peaks[self._peak_i], note=note)

    def _jump_critical(self):
        from ..analysis import critical_x
        x = critical_x(self._reserves)
        if x is None:
            return
        self._peaks_attr = None
        self._set_x(x)

    def _set_x(self, x, note=None):
        self.x_spin.blockSignals(True)
        self.x_spin.setValue(float(x))
        self.x_spin.blockSignals(False)
        self._show_at(float(x), note=note)

    def _show_at(self, x, note=None):
        from ..analysis import values_at_x_multi
        import math
        ds = values_at_x_multi(self._result, self._state, x)
        if not ds:
            self._info(tr("Výsledek není k dispozici."))
            return
        d0 = ds[0]
        deg = 180.0 / math.pi

        def force(attr):
            """Hodnota VVÚ; na rozhraní se skokem „vlevo / vpravo“."""
            values = [fmt(d[attr]) for d in ds]
            return values[0] if len(set(values)) == 1 else " / ".join(values)

        head = f"— {tr('Řez')} x = {fmt(d0['x'])} mm —"
        if note:
            head += f"   ({note})"
        rows = [
            (head, ""),
            (tr("— Vnitřní účinky —"), ""),
            ("N [N]", force("N")),
            ("V [N]", force("V")),
            ("M [N·mm]", force("M")),
            ("Mk [N·mm]", force("Mk")),
            ("w (průhyb) [mm]", fmt(d0["w"])),
            ("φ (ohyb. pootočení) [°]", fmt(d0["phi"] * deg)),
            ("θ (torzní pootočení) [°]", fmt(d0["theta"] * deg)),
        ]
        if getattr(self._state, "torsion_theory", "saint-venant") == "vlasov":
            rows[6:6] = [
                ("Tsv [N·mm]", fmt(d0["T_sv"])),
                ("Tω [N·mm]", fmt(d0["T_w"])),
                ("B [N·mm²]", fmt(d0["B"])),
                ("θ' (deplanace) [1/mm]", fmt(d0["warping_rate"])),
            ]
        if abs(d0.get("u", 0.0)) > 1e-9:       # osově zatížený prut
            rows.insert(5, (tr("u (osový posun) [mm]"), fmt(d0["u"])))
        # na rozhraní úseků: blok průřez/napětí/RF pro každý přiléhající úsek
        for d in ds:
            sec = d["section"]; mat = d["material"]
            if d.get("seg_side"):
                seg_hdr = (f"— {tr('Úsek')} {d['seg_index']+1} – {tr(d['seg_side'])} —")
            else:
                seg_hdr = tr("— Průřez v řezu —")
            rows.append((seg_hdr, ""))
            if sec is not None and getattr(sec, "valid", False):
                rows += [
                    (tr("typ"), str(getattr(sec, "section_type", "?"))),
                    ("A [mm²]", fmt(sec.A)),
                    ("Iy [mm⁴]", fmt(sec.Iy)),
                    ("IT [mm⁴]", fmt(sec.IT)),
                    ("Iω [mm⁶]", fmt(sec.Iw)),
                ]
            if mat is not None:
                rows.append((tr("materiál"), getattr(mat, "name", "?")))
            rows += [
                ("σ max [MPa]", fmt(d["sigma_max"])),
                ("τ max [MPa]", fmt(d["tau_max"])),
                ("σ_red (von Mises) [MPa]", fmt(d["mises_max"])),
                ("RF_yield / RF_ult", f"{fmt(d['RF_yield'])} / {fmt(d['RF_ultimate'])}"),
            ]
            if d.get("RF_local_buckling") is not None:
                rows.append(("RF_local buckling",
                             f"{fmt(d['RF_local_buckling'])} ({tr(d.get('critical_wall', ''))})"))
            if d.get("RF_crippling") is not None:
                rows.append(("RF_crippling", fmt(d["RF_crippling"])))
            if d.get("local_stability_note"):
                rows.append((tr("Lokální stabilita"), tr(d["local_stability_note"])))
            rows.append(("RF", f"{fmt(d['RF'])}  ({d['critical']})"))
            if d.get("materials"):        # složený PID → rozpad per materiál
                rows.append((tr("  — per materiál (σ / τ / σ_red) —"), ""))
                if d.get("b1_fallback"):
                    rows.append((tr("  ⚠ FEM pole selhalo – jen normálové σ (τ=0)!"), ""))
                for mm in d["materials"]:
                    rows.append((f"  {mm['material']} [MPa]",
                                 f"{fmt(mm.get('sigma_max', 0))} / {fmt(mm.get('tau_max', 0))}"
                                 f" / {fmt(mm.get('mises_max', mm.get('sigma_max', 0)))}"))
                    rows.append((f"  {mm['material']}: RF_y / RF_u",
                                 f"{fmt(mm.get('RF_yield', 0))} / {fmt(mm.get('RF_ultimate', 0))}"))
        self.table.setRowCount(0)
        for name, val in rows:
            r = self.table.rowCount()
            self.table.insertRow(r)
            self.table.setItem(r, 0, QTableWidgetItem(name))
            self.table.setItem(r, 1, QTableWidgetItem(val))
