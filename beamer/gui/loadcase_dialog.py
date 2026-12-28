"""Load Case Builder – nemodální okno pro správu zatěžovacích stavů (LC),
kombinací a souhrnné tabulky výsledků (extrémy VVÚ, reakce, RF, kontrolní body).

Jednoznačný model:
  • zatížení patří do stavu (LC) – přiřazení v hlavním panelu,
  • kombinace = Σ faktor·LC,
  • tabulka: 1 řádek = 1 kombinace; CSV / schránka (TSV pro Excel) / zobrazení
    vybrané kombinace v hlavním okně.
"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGroupBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QPushButton, QLabel, QLineEdit, QFileDialog,
    QMessageBox, QApplication, QAbstractItemView, QCheckBox,
)

from ..i18n import tr
from ..settings import fmt, shown
from ..model import LoadCase, LoadCombination, new_id, migrate_combinations_to_loads
from .spin import NoWheelDoubleSpinBox


class LoadCaseBuilderDialog(QDialog):
    show_combination = Signal(str)     # id kombinace k zobrazení v hlavním okně
    changed = Signal()                 # model se změnil (kvůli _modified / uložení)

    def __init__(self, state, parent=None):
        super().__init__(parent)
        self.state = state
        self.setWindowTitle(tr("Load Case Builder"))
        from .screen import fit_resize
        fit_resize(self, 1000, 640)
        self.setModal(False)
        root = QVBoxLayout(self)

        toprow = QHBoxLayout()
        toprow.addWidget(self._build_cases_box(), 1)
        toprow.addWidget(self._build_combos_box(), 2)
        root.addLayout(toprow)

        # ── souhrnná tabulka ──
        tbar = QHBoxLayout()
        b_calc = QPushButton(tr("↻ Přepočítat tabulku")); b_calc.clicked.connect(self._rebuild_table)
        b_csv = QPushButton(tr("⤒ Export CSV…")); b_csv.clicked.connect(self._export_csv)
        b_clip = QPushButton(tr("⧉ Kopírovat (Excel)")); b_clip.clicked.connect(self._copy_clipboard)
        b_show = QPushButton(tr("Zobrazit vybranou v hlavním okně")); b_show.clicked.connect(self._show_selected)
        b_env = QPushButton(tr("◆ Graf obálky"))
        b_env.setCheckable(True)
        b_env.toggled.connect(self._toggle_envelope)
        self._b_env = b_env
        tbar.addWidget(b_calc); tbar.addWidget(b_csv); tbar.addWidget(b_clip)
        tbar.addWidget(b_env)
        tbar.addStretch(1); tbar.addWidget(b_show)
        root.addLayout(tbar)

        from PySide6.QtWidgets import QSplitter
        from PySide6.QtCore import Qt as _Qt
        split = QSplitter(_Qt.Vertical)
        self.table = QTableWidget(0, 0)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        split.addWidget(self.table)
        from .plots import EnvelopeCanvas
        from PySide6.QtWidgets import QScrollArea, QWidget as _QW, QVBoxLayout as _VB
        env_wrap = _QW()
        ev = _VB(env_wrap)
        ev.setContentsMargins(0, 0, 0, 0)
        self._env_status_lbl = QLabel("")
        self._env_status_lbl.setWordWrap(True)
        self._env_status_lbl.setObjectName("notice")
        self._env_status_lbl.setVisible(False)
        ev.addWidget(self._env_status_lbl)
        self.env_canvas = EnvelopeCanvas()
        env_scroll = QScrollArea()
        env_scroll.setWidgetResizable(True)
        env_scroll.setWidget(self.env_canvas)
        env_scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget "
                                 "{ background:#ffffff; }")
        ev.addWidget(env_scroll, 1)
        self._env_wrap = env_wrap
        env_wrap.setVisible(False)
        split.addWidget(env_wrap)
        split.setSizes([420, 380])
        root.addWidget(split, 1)

        self._reload_all()

    def _toggle_envelope(self, on):
        self._env_wrap.setVisible(on)
        if on:
            # obálka se počítá JEDNOU a sdílí (graf + konzervativní text) –
            # je to n_kombinací × (solve+reserves)
            from ..analysis import envelope_over_combinations
            try:
                env = envelope_over_combinations(self.state)
            except Exception:
                env = None
            self.env_canvas.plot(env)
            failed = list(getattr(env, "failed_combos", None) or []) if env else []
            self._env_status_lbl.setVisible(bool(failed))
            self._env_status_lbl.setText(
                tr("Obálka je neúplná. Nevyhodnocené kombinace: ") + ", ".join(failed)
                if failed else "")

    # ── set_state (po načtení projektu) ──
    def set_state(self, state):
        self.state = state
        self._reload_all()

    def _reload_all(self):
        migrate_combinations_to_loads(self.state)
        self._refresh_cases()
        self._refresh_combos()
        self._rebuild_table()

    # ════════════════════════════════════════════════════════════
    #  ZATĚŽOVACÍ STAVY (LC)
    # ════════════════════════════════════════════════════════════
    def _build_cases_box(self):
        g = QGroupBox(tr("Zatěžovací stavy"))
        v = QVBoxLayout(g)
        self.cases_tbl = QTableWidget(0, 3)
        self.cases_tbl.setHorizontalHeaderLabels(
            [tr("Název stavu"), tr("Již faktorované ULS"), ""])
        self.cases_tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.cases_tbl.verticalHeader().setVisible(False)
        v.addWidget(self.cases_tbl)
        b = QPushButton(tr("+ Přidat stav")); b.clicked.connect(self._add_case)
        v.addWidget(b)
        return g

    def _refresh_cases(self):
        self.cases_tbl.setRowCount(0)
        for lc in self.state.load_cases:
            r = self.cases_tbl.rowCount(); self.cases_tbl.insertRow(r)
            nm = QLineEdit(lc.name)
            nm.textChanged.connect(lambda s, c=lc: (setattr(c, "name", s), self._on_cases_renamed()))
            self.cases_tbl.setCellWidget(r, 0, nm)
            uls = QCheckBox()
            uls.setChecked(bool(lc.is_ultimate))
            uls.setToolTip(tr("Zapnuto: dodatečný součinitel projektu se na tento stav znovu nepoužije."))
            uls.toggled.connect(lambda on, c=lc: (setattr(c, "is_ultimate", on), self.changed.emit()))
            self.cases_tbl.setCellWidget(r, 1, uls)
            db = QPushButton("✕"); db.setMaximumWidth(30)
            db.clicked.connect(lambda _, c=lc: self._del_case(c))
            self.cases_tbl.setCellWidget(r, 2, db)

    def _on_cases_renamed(self):
        self._refresh_combos()      # hlavičky faktorů nesou názvy stavů
        self.changed.emit()

    def _add_case(self):
        self.state.load_cases.append(LoadCase(new_id("lc"), tr("Stav") + f" {len(self.state.load_cases)+1}", False))
        self._refresh_cases(); self._refresh_combos(); self.changed.emit()

    def _del_case(self, lc):
        if len(self.state.load_cases) <= 1:
            QMessageBox.information(self, tr("Zatěžovací stavy"),
                                   tr("Musí zůstat aspoň jeden stav."))
            return
        if any(ld.load_case_id == lc.id for ld in self.state.loads):
            QMessageBox.information(
                self, tr("Zatěžovací stavy"),
                tr("Stav obsahuje zatížení. Nejprve je přesuňte do jiného stavu nebo smažte."))
            return
        self.state.load_cases.remove(lc)
        for comb in self.state.load_combinations:
            comb.factors.pop(lc.id, None)
        self._refresh_cases(); self._refresh_combos(); self.changed.emit()

    # ════════════════════════════════════════════════════════════
    #  KOMBINACE
    # ════════════════════════════════════════════════════════════
    def _build_combos_box(self):
        g = QGroupBox(tr("Kombinace (Σ faktor × zatěžovací stav)"))
        v = QVBoxLayout(g)
        hint = QLabel(tr("Řádek = kombinace. U každého zatěžovacího stavu zadej faktor "
                         "(0 = nepoužito, 1 = plně, např. 1.35 / 1.5)."))
        hint.setWordWrap(True); hint.setObjectName("hint")
        v.addWidget(hint)
        self.combos_tbl = QTableWidget(0, 0)
        self.combos_tbl.verticalHeader().setVisible(False)
        v.addWidget(self.combos_tbl)
        row = QHBoxLayout()
        b1 = QPushButton(tr("+ Kombinace")); b1.clicked.connect(self._add_combo)
        b2 = QPushButton(tr("+ Vše ×1")); b2.clicked.connect(self._add_all_combo)
        row.addWidget(b1); row.addWidget(b2)
        v.addLayout(row)
        return g

    def _refresh_combos(self):
        cases = self.state.load_cases
        headers = [tr("Název kombinace")] + [c.name for c in cases] + [""]
        self.combos_tbl.clear()
        self.combos_tbl.setColumnCount(len(headers))
        self.combos_tbl.setHorizontalHeaderLabels(headers)
        self.combos_tbl.setRowCount(0)
        self.combos_tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for comb in self.state.load_combinations:
            r = self.combos_tbl.rowCount(); self.combos_tbl.insertRow(r)
            nm = QLineEdit(comb.name)
            nm.textChanged.connect(lambda s, cb=comb: (setattr(cb, "name", s), self.changed.emit()))
            self.combos_tbl.setCellWidget(r, 0, nm)
            for j, lc in enumerate(cases):
                sp = NoWheelDoubleSpinBox(); sp.setRange(-100, 100); sp.setDecimals(2); sp.setSingleStep(0.05)
                sp.setValue(float(comb.factors.get(lc.id, 0.0)))
                sp.valueChanged.connect(
                    lambda val, cb=comb, cid=lc.id: (cb.factors.__setitem__(cid, val), self.changed.emit()))
                self.combos_tbl.setCellWidget(r, 1 + j, sp)
            db = QPushButton("✕"); db.setMaximumWidth(30)
            db.clicked.connect(lambda _, cb=comb: self._del_combo(cb))
            self.combos_tbl.setCellWidget(r, len(cases) + 1, db)

    def _add_combo(self):
        n = len(self.state.load_combinations) + 1
        self.state.load_combinations.append(
            LoadCombination(new_id("comb"), tr("Kombinace") + f" {n}", {}))
        self._refresh_combos(); self.changed.emit()

    def _add_all_combo(self):
        """Vytvoří kombinaci se všemi zatěžovacími stavy faktorem 1."""
        n = len(self.state.load_combinations) + 1
        factors = {c.id: 1.0 for c in self.state.load_cases}
        self.state.load_combinations.append(
            LoadCombination(new_id("comb"), tr("Vše ×1") + f" ({n})", factors))
        self._refresh_combos(); self._rebuild_table(); self.changed.emit()

    def _del_combo(self, comb):
        self.state.load_combinations.remove(comb)
        self._refresh_combos(); self.changed.emit()

    # ════════════════════════════════════════════════════════════
    #  SOUHRNNÁ TABULKA
    # ════════════════════════════════════════════════════════════
    def _compute_rows(self):
        from ..analysis import load_case_summary
        rows = []
        col_order = []
        for comb in self.state.load_combinations:
            cols, _ = load_case_summary(self.state, comb.factors, comb.name)
            d = {}
            for name, val in cols:
                d[name] = val
                if name not in col_order:
                    col_order.append(name)
            d["_combo_id"] = comb.id
            rows.append(d)
        env = self._envelope_row(col_order, rows)
        if env is not None:
            rows.append(env)
        return col_order, rows

    def _envelope_row(self, col_order, rows):
        """Řádek OBÁLKA přes všechny kombinace: u „…min" a RF sloupců minimum,
        jinak maximum. x(RFmin) a název řídicí kombinace se berou od kombinace
        s celkově nejnižším RF (min přes kombinace = min přes stanice i kombinace,
        protože každý řádek už nese své minimum přes stanice)."""
        num_rows = [d for d in rows if not d.get("_envelope")]
        if len(num_rows) < 2:                 # obálka má smysl až od 2 kombinací
            return None
        env = {"Kombinace": "◆ OBÁLKA", "_combo_id": None, "_envelope": True}
        failed = [d.get("Kombinace", "") for d in num_rows
                  if d.get(tr("stav")) == tr("NESTABILNÍ")]
        if failed:
            env["Kombinace"] = "◆ OBÁLKA NEÚPLNÁ"
        for col in col_order:
            if col == "Kombinace":
                continue
            vals = [d[col] for d in num_rows if isinstance(d.get(col), (int, float))]
            if not vals:
                continue
            low = ("min" in col) or col.startswith("RF") or "RF" in col
            env[col] = min(vals) if low else max(vals)
        # řídicí kombinace (nejnižší RF min) → její x a název
        gov = None
        rf_pairs = [(d.get("RF min"), d) for d in num_rows
                    if isinstance(d.get("RF min"), (int, float))]
        if rf_pairs:
            gov = min(rf_pairs, key=lambda t: t[0])[1]
            env["RF min"] = gov.get("RF min")
            if "x(RFmin) [mm]" in col_order:
                env["x(RFmin) [mm]"] = gov.get("x(RFmin) [mm]")
            prefix = "◆ OBÁLKA NEÚPLNÁ" if failed else "◆ OBÁLKA"
            env["Kombinace"] = prefix + " · řídí " + str(gov.get("Kombinace", ""))
        return env

    def _rebuild_table(self):
        col_order, rows = self._compute_rows()
        self._rows = rows
        self.table.clear()
        self.table.setColumnCount(len(col_order))
        self.table.setHorizontalHeaderLabels(col_order)
        self.table.setRowCount(len(rows))
        from ..settings import SETTINGS
        from .theme import tokens
        colors = tokens(SETTINGS.theme)
        for i, d in enumerate(rows):
            is_env = bool(d.get("_envelope"))
            for j, col in enumerate(col_order):
                v = d.get(col, "")
                txt = v if isinstance(v, str) else shown(v)
                it = QTableWidgetItem(txt)
                if is_env:                     # zvýrazni řádek obálky
                    f = QFont(); f.setBold(True); it.setFont(f)
                    it.setBackground(QColor(colors["attn_bg"]))
                    it.setForeground(QColor(colors["attn_fg"]))
                self.table.setItem(i, j, it)
        self.table.resizeColumnsToContents()
        self._col_order = col_order

    def _table_as_tsv(self):
        lines = ["\t".join(self._col_order)]
        for d in self._rows:
            cells = []
            for col in self._col_order:
                v = d.get(col, "")
                cells.append(v if isinstance(v, str) else shown(v))
            lines.append("\t".join(cells))
        return "\n".join(lines)

    def _copy_clipboard(self):
        if not getattr(self, "_rows", None):
            return
        QApplication.clipboard().setText(self._table_as_tsv())
        QMessageBox.information(self, tr("Kopírovat (Excel)"),
                               tr("Tabulka zkopírována do schránky (vložte do Excelu)."))

    def _export_csv(self):
        if not getattr(self, "_rows", None):
            return
        from ..settings import SETTINGS
        import os
        start = os.path.join(SETTINGS.last_dir or "", "load_cases.csv") if SETTINGS.last_dir else "load_cases.csv"
        path, _ = QFileDialog.getSaveFileName(self, tr("Export CSV…"), start, "CSV (*.csv)")
        if not path:
            return
        import csv
        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f, delimiter=",")
                w.writerow(self._col_order)
                for d in self._rows:
                    w.writerow([(d.get(c, "") if isinstance(d.get(c, ""), str) else fmt(d.get(c, "")))
                                for c in self._col_order])
            try:
                SETTINGS.last_dir = os.path.dirname(path); SETTINGS.save()
            except Exception:
                pass
        except Exception as e:
            QMessageBox.critical(self, tr("Chyba"), tr("Nelze exportovat: ") + str(e))

    def _show_selected(self):
        r = self.table.currentRow()
        if r < 0 or not getattr(self, "_rows", None) or r >= len(self._rows):
            QMessageBox.information(self, tr("Load Case Builder"),
                                   tr("Vyberte řádek (kombinaci) v tabulce."))
            return
        row = self._rows[r]
        if row.get("_envelope") or not row.get("_combo_id"):
            QMessageBox.information(self, tr("Load Case Builder"),
                                   tr("Řádek OBÁLKA je souhrn přes všechny "
                                      "kombinace, nelze ho zobrazit jako jednu."))
            return
        self.show_combination.emit(row["_combo_id"])
