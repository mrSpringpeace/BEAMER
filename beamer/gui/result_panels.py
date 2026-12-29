"""Karty Výsledky, Průřez, Místa a Kombinace: kopírování, výběr místa, zvýrazněný RF."""
from __future__ import annotations

from PySide6.QtCore import QMimeData, Qt, Signal
from PySide6.QtGui import (QBrush, QColor, QFontMetricsF, QKeySequence, QTextBlockFormat,
                           QTextCursor, QTextOption)
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QFrame, QHBoxLayout, QHeaderView,
    QLabel, QPushButton, QScrollArea, QSizePolicy, QSplitter, QTableWidget, QTableWidgetItem,
    QTextEdit, QVBoxLayout, QWidget,
)

from ..i18n import tr
from ..result_text import (Table, combination_table, num, overview_rows, pos, property_rows,
                           reserve_status, section_rows, sorted_by_reserve, to_text)
from ..settings import SETTINGS
from .flow_layout import FlowLayout
from .plots import RFStripCanvas, SectionCanvas, StressCanvas
from .spin import NoWheelComboBox, NoWheelDoubleSpinBox
from .theme import tokens


class TableText(QTextEdit):
    """Text jen pro čtení se sloupci z tabulátorů. Do schránky dává prostý text,
    aby ho Excel rozdělil do buněk (formátovaný by vložil do jedné)."""

    def __init__(self):
        super().__init__()
        self.setReadOnly(True)
        self.setAcceptRichText(False)
        self._rows = None

    def set_font_size(self, px):
        self.setStyleSheet(f"font-family:'Consolas',monospace; font-size:{px}px;")
        self.ensurePolished()
        self._set_columns()

    def set_rows(self, rows):
        """Řádky buněk; pozice v textu zůstane, aby výběr místa neskákal."""
        self._show(to_text(rows), rows)

    def set_text(self, text):
        self._show(text, None)

    def _show(self, text, rows):
        bar = self.verticalScrollBar()
        keep = bar.value()
        same_view = (rows is None) == (self._rows is None)
        self._rows = rows
        self.setPlainText(text)
        self._set_columns()
        bar.setValue(keep if same_view else 0)

    def _set_columns(self):
        """Zarážky podle nejširší buňky. Řádky tabulky se nelámou (úzký panel má
        vodorovný posuvník), poznámky o jedné buňce ano."""
        metrics = QFontMetricsF(self.font())
        # poslední buňka řádku šířku sloupce neurčuje – může to být dlouhá poznámka
        cells = [row[:-1] for row in self._rows or []]
        stops, edge = [], 0.0
        for i in range(max(map(len, cells), default=0)):
            edge += max(metrics.horizontalAdvance(r[i]) for r in cells if len(r) > i)
            edge += metrics.horizontalAdvance("00")
            stops.append(QTextOption.Tab(edge, QTextOption.LeftTab))
        cursor = QTextCursor(self.document())
        cursor.select(QTextCursor.Document)
        fmt_all = QTextBlockFormat()
        fmt_all.setTabPositions(stops)
        cursor.mergeBlockFormat(fmt_all)
        fixed = QTextBlockFormat()
        fixed.setNonBreakableLines(True)
        for i, row in enumerate(self._rows or []):
            if len(row) > 1:
                QTextCursor(self.document().findBlockByNumber(i)).mergeBlockFormat(fixed)

    def createMimeDataFromSelection(self):
        data = QMimeData()
        data.setText(self.textCursor().selection().toPlainText())
        return data

    def copy_all(self):
        QApplication.clipboard().setText(self.toPlainText())


class PlacePicker(QWidget):
    """Pole x a přepínač strany. Strana je vidět jen tam, kde se hodnoty liší."""
    picked = Signal(float, object)      # x, strana ("vlevo"/"vpravo") nebo None

    def __init__(self):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        row.addWidget(QLabel("x [mm]"))
        self.x_spin = NoWheelDoubleSpinBox()
        self.x_spin.setDecimals(1)
        self.x_spin.setSingleStep(10.0)
        self.x_spin.setKeyboardTracking(False)
        self.x_spin.valueChanged.connect(lambda x: self.picked.emit(float(x), None))
        row.addWidget(self.x_spin)
        self._group = QButtonGroup(self)
        self.sides = {}
        for side in ("vlevo", "vpravo"):
            b = QPushButton()
            b.setCheckable(True)
            b.setObjectName("choice")
            b.clicked.connect(lambda _=False, s=side: self.picked.emit(self._x, s))
            self._group.addButton(b)
            row.addWidget(b)
            self.sides[side] = b
        row.addStretch(1)
        self._x = 0.0
        self.retranslate()
        self.show_place(None, 0.0)

    def retranslate(self):
        for side, b in self.sides.items():
            b.setText(tr(side))

    def show_place(self, place, length):
        self.setEnabled(place is not None)
        self.x_spin.blockSignals(True)
        if place is not None:
            self._x = place.x
            self.x_spin.setRange(0.0, length)
            self.x_spin.setValue(place.x)
        self.x_spin.blockSignals(False)
        two = place is not None and len(place.sides) == 2
        for side, b in self.sides.items():
            b.setVisible(two)
            b.setChecked(two and place.d["seg_side"] == side)


def scrollable(panel) -> QScrollArea:
    """Karta s posuvníkem: na malé ploše (300 % měřítko) se nesmí prvky překrýt."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    area.setWidget(panel)
    return area


def _fill_height(widget, minimum):
    """Vyplní zbylou výšku; do požadované výšky karty se počítá jen minimum."""
    widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
    widget.setMinimumHeight(minimum)


def _copy_button(text):
    b = QPushButton()
    b.clicked.connect(text.copy_all)
    return b


class OverviewPanel(QWidget):
    """Karta Výsledky: Přehled (reakce, RF, extrémy, zvolené místo) nebo Celý protokol."""
    go_to_section = Signal()
    font_step = Signal(int)

    def __init__(self):
        super().__init__()
        self._rows = [[]]
        self._protocol = ""
        self._stale = True
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        self.text = TableText()

        bar = FlowLayout(h_spacing=6, v_spacing=4)
        self.btn_overview, self.btn_full = QPushButton(), QPushButton()
        self._view = QButtonGroup(self)
        for b in (self.btn_overview, self.btn_full):
            b.setCheckable(True)
            b.setObjectName("choice")
            self._view.addButton(b)
            bar.addWidget(b)
        full = SETTINGS.results_full
        (self.btn_full if full else self.btn_overview).setChecked(True)
        self.btn_full.toggled.connect(self._on_view)
        for sign, step in (("A−", -1), ("A+", 1)):
            b = QPushButton(sign)
            b.setFixedWidth(40)
            b.clicked.connect(lambda _=False, s=step: self.font_step.emit(s))
            bar.addWidget(b)
        self.btn_copy = _copy_button(self.text)
        bar.addWidget(self.btn_copy)
        v.addLayout(bar)

        place_bar = FlowLayout(h_spacing=6, v_spacing=4)
        self.picker = PlacePicker()
        place_bar.addWidget(self.picker)
        self.btn_section = QPushButton()
        self.btn_section.clicked.connect(self.go_to_section)
        place_bar.addWidget(self.btn_section)
        v.addLayout(place_bar)
        v.addWidget(self.text, 1)
        _fill_height(self.text, 140)
        self.retranslate()

    def retranslate(self):
        self.btn_overview.setText(tr("Přehled"))
        self.btn_full.setText(tr("Celý protokol"))
        self.btn_copy.setText(tr("Kopírovat vše"))
        self.btn_section.setText(tr("Průřez v tomto místě →"))
        self.picker.retranslate()

    def _on_view(self, full):
        SETTINGS.results_full = bool(full)
        SETTINGS.save()
        self._render()

    def show_results(self, state, result, reserves, parts, place, header=()):
        """Přehled a výběr místa. Bez výsledku (`result` None) jen výzva k výpočtu."""
        self._stale = result is None
        self._rows = [*header, *overview_rows(state, result, reserves, parts, place)]
        self.picker.show_place(place, float(state.length))
        self.btn_section.setEnabled(place is not None)
        self._render()

    def set_protocol(self, text):
        self._protocol = text
        self._render()

    def _render(self):
        self.btn_copy.setEnabled(not self._stale)
        if self.btn_full.isChecked() and not self._stale:
            self.text.set_text(self._protocol)
        else:
            self.text.set_rows(self._rows)


class SectionPanel(QWidget):
    """Karta Průřez a napjatost: kde, jaké RF, zatížení řezu, napětí."""
    place_selected = Signal(tuple)

    def __init__(self):
        super().__init__()
        self._state = None
        self._place = None
        self._preview = None
        v = QVBoxLayout(self)

        bar = FlowLayout(h_spacing=8, v_spacing=4)
        self.place_cb = NoWheelComboBox()
        self.place_cb.setSizeAdjustPolicy(NoWheelComboBox.AdjustToContents)
        self.place_cb.activated.connect(self._on_place)
        bar.addWidget(self.place_cb)
        self.picker = PlacePicker()
        bar.addWidget(self.picker)
        self.combo_lbl = QLabel("")
        self.combo_lbl.setStyleSheet("font-weight:bold;")
        bar.addWidget(self.combo_lbl)
        v.addLayout(bar)

        self.strip = RFStripCanvas()
        v.addWidget(self.strip)

        band = QWidget()
        band.setObjectName("rfBand")
        band.setAttribute(Qt.WA_StyledBackground, True)
        band_row = QHBoxLayout(band)
        band_row.setContentsMargins(10, 4, 10, 4)
        self.rf_value, self.rf_text = QLabel(), QLabel()
        self.rf_value.setObjectName("rfValue")
        self.rf_text.setObjectName("rfText")
        self.rf_text.setWordWrap(True)
        band_row.addWidget(self.rf_value)
        band_row.addWidget(self.rf_text, 1)
        self.band = band
        v.addWidget(band)

        self.section_canvas = SectionCanvas()
        self.stress_canvas = StressCanvas()
        drawings = QSplitter(Qt.Vertical)
        drawings.addWidget(self.section_canvas)
        drawings.addWidget(self.stress_canvas)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        self.text = TableText()
        rv.addWidget(self.text, 1)
        foot = FlowLayout(h_spacing=8, v_spacing=4)
        self.btn_copy = _copy_button(self.text)
        foot.addWidget(self.btn_copy)
        self.props_cb = QCheckBox()
        self.props_cb.setChecked(SETTINGS.section_props)
        self.props_cb.toggled.connect(self._on_props)
        foot.addWidget(self.props_cb)
        rv.addLayout(foot)
        split = QSplitter(Qt.Horizontal)
        split.addWidget(drawings)
        split.addWidget(right)
        split.setChildrenCollapsible(False)
        split.setSizes([380, 420])
        for w in (self.section_canvas, self.stress_canvas, right):
            w.setMinimumSize(120, 100)
        v.addWidget(split, 1)
        _fill_height(split, 300)
        self.retranslate()

    def retranslate(self):
        self.btn_copy.setText(tr("Kopírovat vše"))
        self.props_cb.setText(tr("i charakteristiky průřezu"))
        self.picker.retranslate()

    def _on_place(self, i):
        key = self.place_cb.itemData(i)
        if key is not None:
            self.place_selected.emit(tuple(key))

    def _on_props(self, on):
        SETTINGS.section_props = bool(on)
        SETTINGS.save()
        self._render_text()

    # ── obsah ──
    def current_place(self):
        return self._place

    def forget_place(self):
        self._place = None

    def show_preview(self, section):
        """Nespočteno: jen tvar a charakteristiky průřezu ze zadání, žádná čísla."""
        self._place, self._preview = None, section
        self.place_cb.clear()
        self.place_cb.setEnabled(False)
        self.picker.show_place(None, 0.0)
        self._set_band("none", "RF —", tr("(stiskněte Spočítat)"))
        self.strip.plot([], [])
        self.section_canvas.plot(section)
        self.stress_canvas.clear_plot(tr("(stiskněte Spočítat)"))
        self._render_text()

    def show_unavailable(self, section, reason):
        """Spočteno, ale bez řešení (nestabilní nosník): tvar a důvod."""
        self.show_preview(section)
        self._set_band("bad", "RF —", reason)
        self.stress_canvas.clear_plot(reason)
        self._render_text(reason)

    def show_place(self, state, place, parts, length):
        self._state, self._place = state, place
        d = place.d
        self._fill_places(state, place, parts)
        self.picker.show_place(place, length)
        status = reserve_status(place)
        value = f"RF {num(d['RF'])}" if status.available else "RF —"
        self._set_band("ok" if status.ok else "bad", value, status.text)
        self.section_canvas.plot(d["section"])
        if status.available:
            self.stress_canvas.plot(
                d["section"], d["N"], d["V"], d["M"], d["Mk"],
                Vy=d["V_y"], Mz=d["M_z"], B=d["B"], T_sv=d["T_sv"], T_w=d["T_w"],
                warping=getattr(state, "torsion_theory", "saint-venant") == "vlasov",
                tau_exact=getattr(state, "tau_mode", "conservative") == "exact",
                samples=d.get("samples", 160),
                assessed=(d["sigma_max"], d["tau_max"], d["mises_max"]))
        else:
            self.stress_canvas.clear_plot(tr("Posouzení není dostupné"))
        self._render_text()

    def _fill_places(self, state, place, parts):
        """Nabídka míst: kritický řez, nejhorší místo každého úseku, kontrolní body."""
        from ..sections_along import normalized_segments, segments_at
        items = [(tr("⚑ Kritický řez (celý nosník)"), ("crit",))]
        for p in parts:
            rf = f"RF {num(p['crit'].RF)}" if p["crit"] else "RF —"
            items.append((f"{tr('Úsek')} {p['idx'] + 1} ({p['x1']:.0f}–{p['x2']:.0f}) · "
                          f"{p['material']} · {rf}", ("seg", p["idx"])))
        segs = normalized_segments(state)
        for i, cp in sorted(enumerate(state.control_points), key=lambda t: t[1].x):
            name = (cp.name or "").strip() or f"K{i + 1}"
            label = f"{tr('Kontrolní bod')}: {name} (x={cp.x:.0f}"
            near = sorted(segments_at(state, float(cp.x)), key=lambda s: s.x1)
            if len(near) == 2:
                for side, seg in zip(("vlevo", "vpravo"), near):
                    k = segs.index(seg)
                    items.append((f"{label}, {tr('úsek')} {k + 1} – {tr(side)})",
                                  ("cp", float(cp.x), k)))
            else:
                items.append((label + ")", ("cp", float(cp.x), None)))
        if place.key[0] == "x":
            items.append((f"{tr('Zadané místo')} x = {pos(place.x)}", place.key))
        self.place_cb.blockSignals(True)
        self.place_cb.clear()
        for text, key in items:
            self.place_cb.addItem(text, key)
        keys = [key for _, key in items]
        self.place_cb.setCurrentIndex(keys.index(place.key) if place.key in keys else 0)
        self.place_cb.blockSignals(False)
        self.place_cb.setEnabled(True)

    def _set_band(self, state, value, text):
        self.rf_value.setText(value)
        self.rf_text.setText(text)
        for w in (self.band, self.rf_value, self.rf_text):
            w.setProperty("rf", state)
            w.style().unpolish(w)
            w.style().polish(w)

    def _render_text(self, reason=None):
        if self._place is not None:
            rows = section_rows(self._state, self._place)
            section = self._place.d["section"]
        else:
            rows = [[reason or tr("(stiskněte Spočítat)")]]
            section = self._preview
        if self.props_cb.isChecked():
            rows = [*rows, [], *property_rows(section)]
        self.btn_copy.setEnabled(self._place is not None)
        self.text.set_rows(rows)


class ResultTable(QTableWidget):
    """Tabulka jen pro čtení. Klik na řádek ho vybere v celém programu, Ctrl+C
    zkopíruje označené řádky, nejnižší RF je tučně červeně."""
    row_chosen = Signal(tuple)
    WRAPPED = 135                       # nejmenší šířka zalamovaného sloupce

    def __init__(self, text_columns, rf_header, wrapped):
        super().__init__(0, 0)
        self._text_columns = text_columns       # sloupce zarovnané vlevo
        self._rf_header = rf_header
        self._wrapped = wrapped                 # sloupec, který vyplní volné místo
        self.setObjectName("resultTable")
        self._table = Table([], [])
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setWordWrap(True)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setMinimumSectionSize(16)
        self.horizontalHeader().setHighlightSections(False)
        self.horizontalHeader().setMinimumSectionSize(30)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.cellClicked.connect(self._on_click)

    def _on_click(self, row, _column):
        if len(self.selectionModel().selectedRows()) <= 1:   # tažením se jen označuje ke kopírování
            self.row_chosen.emit(self._table.rows[row].key)

    def show_table(self, table):
        self._table = table
        self.clearContents()
        self.setRowCount(len(table.rows))
        self.setColumnCount(len(table.header))
        self.setHorizontalHeaderLabels([h.replace(" [", "\n[") for h in table.header])
        lowest = min((r.rf for r in table.rows if r.rf is not None), default=None)
        red = QBrush(QColor(tokens(SETTINGS.theme)["danger_fg"]))
        for i, row in enumerate(table.rows):
            for j, text in enumerate(row.cells):
                item = QTableWidgetItem(text)
                left = j in self._text_columns
                item.setTextAlignment(Qt.AlignVCenter | (Qt.AlignLeft if left else Qt.AlignRight))
                if table.header[j] == self._rf_header and row.rf is not None and row.rf == lowest:
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                    item.setForeground(red)
                self.setItem(i, j, item)
        self._fit_columns()

    def _fit_columns(self):
        """Sloupce podle obsahu; zalamovaný vyplní zbytek a určí výšku řádku."""
        if not self.columnCount():
            return
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.resizeColumnsToContents()
        used = sum(self.columnWidth(j) for j in range(self.columnCount()) if j != self._wrapped)
        width = max(self.WRAPPED, self.viewport().width() - used)
        self.setColumnWidth(self._wrapped, width)
        metrics = self.fontMetrics()
        for i in range(self.rowCount()):
            text = metrics.boundingRect(0, 0, width - 22, 10000, Qt.TextWordWrap,
                                        self.item(i, self._wrapped).text())
            self.setRowHeight(i, max(metrics.height(), text.height()) + 8)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if event.size().width() != event.oldSize().width():
            self._fit_columns()

    def mark(self, wanted):
        """Označí řádky, pro které `wanted(key)` platí. Nic nevybírá."""
        rows = [i for i, r in enumerate(self._table.rows) if wanted(r.key)]
        self.clearSelection()
        if rows:
            self.selectRow(rows[0])
            self.scrollToItem(self.item(rows[0], 0))

    def _copy(self, rows):
        QApplication.clipboard().setText(to_text([self._table.header, *(r.cells for r in rows)]))

    def copy_all(self):
        self._copy(self._table.rows)

    def keyPressEvent(self, event):
        if event.matches(QKeySequence.Copy):
            self._copy([self._table.rows[i.row()] for i in
                        sorted(self.selectionModel().selectedRows(), key=lambda i: i.row())])
        elif event.key() in (Qt.Key_Return, Qt.Key_Enter) and self.currentRow() >= 0:
            self.row_chosen.emit(self._table.rows[self.currentRow()].key)
        else:
            super().keyPressEvent(event)


class PlacesPanel(QWidget):
    """Karta Místa: důležitá místa nosníku vedle sebe."""
    place_selected = Signal(tuple)

    def __init__(self):
        super().__init__()
        self._table = Table([], [])
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        bar = FlowLayout(h_spacing=6, v_spacing=4)
        self.btn_by_x, self.btn_by_rf = QPushButton(), QPushButton()
        self._order = QButtonGroup(self)
        for b in (self.btn_by_x, self.btn_by_rf):
            b.setCheckable(True)
            b.setObjectName("choice")
            self._order.addButton(b)
            bar.addWidget(b)
        self.btn_by_x.setChecked(True)
        self.btn_by_rf.toggled.connect(self._render)
        self.table = ResultTable((1, 3), "RF", 3)
        self.table.row_chosen.connect(self.place_selected)
        self.btn_copy = _copy_button(self.table)
        bar.addWidget(self.btn_copy)
        v.addLayout(bar)
        v.addWidget(self.table, 1)
        self.note = QLabel()
        self.note.setObjectName("hint")
        self.note.setWordWrap(True)
        v.addWidget(self.note)
        self._place = None
        self.retranslate()

    def retranslate(self):
        self.btn_by_x.setText(tr("Podle x"))
        self.btn_by_rf.setText(tr("Od nejnižšího RF"))
        self.btn_copy.setText(tr("Kopírovat vše"))
        self._render()

    def show_places(self, table):
        self._table = table
        self._render()

    def _render(self, _=None):
        rows = self._table.rows
        if self.btn_by_rf.isChecked():
            rows = sorted_by_reserve(rows)
        self.table.show_table(Table(self._table.header, rows))
        self.btn_copy.setEnabled(bool(rows))
        self.note.setText(tr("Klik na řádek vybere místo v grafech i na kartách.") if rows
                          else tr("(stiskněte Spočítat)"))
        self.mark_place(self._place)

    def mark_place(self, place):
        self._place = place
        side = None if place is None else place.d["seg_side"]
        self.table.mark(lambda key: place is not None and abs(key[1] - place.x) <= 0.05
                        and (key[2] is None or key[2] == side))


class CombinationsPanel(QWidget):
    """Karta Kombinace: nejhorší místo a extrémy každé kombinace."""
    combination_selected = Signal(str)

    def __init__(self):
        super().__init__()
        self._summaries = None
        self._computing = False
        self._active = None
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        self.table = ResultTable((0, 3), "RF min", 0)
        self.table.row_chosen.connect(lambda key: self.combination_selected.emit(key[0]))
        bar = FlowLayout(h_spacing=6, v_spacing=4)
        self.btn_copy = _copy_button(self.table)
        bar.addWidget(self.btn_copy)
        v.addLayout(bar)
        v.addWidget(self.table, 1)
        self.note = QLabel()
        self.note.setObjectName("hint")
        self.note.setWordWrap(True)
        v.addWidget(self.note)
        self.retranslate()

    def retranslate(self):
        self.btn_copy.setText(tr("Kopírovat vše"))
        self._render()

    def show_combinations(self, summaries, active, computing=False):
        """`summaries` None = nespočteno; `active` = id zobrazené kombinace."""
        self._summaries, self._active, self._computing = summaries, active, computing
        self._render()

    def _render(self):
        ready = bool(self._summaries)
        self.table.show_table(combination_table(self._summaries) if ready else Table([], []))
        self.table.mark(lambda key: key[0] == self._active)
        self.btn_copy.setEnabled(ready)
        self.note.setText(tr("Klik na řádek zobrazí kombinaci.") if ready
                          else tr("Počítám…") if self._computing else tr("(stiskněte Spočítat)"))
