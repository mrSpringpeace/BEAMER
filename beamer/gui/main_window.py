"""Hlavní okno aplikace BEAMER."""
from __future__ import annotations

import os
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence, QShortcut, QIcon, QPixmap
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QSplitter, QTabWidget, QVBoxLayout, QHBoxLayout,
    QFileDialog, QMessageBox, QStatusBar, QScrollArea, QPushButton,
    QProgressBar, QLabel, QCheckBox,
)

from ..defaults import create_default_state, create_empty_state
from .. import project_io
from ..i18n import tr
from ..result_text import CRITICAL, pick_x, place_table, resolve_place, snap_points
from ..settings import SETTINGS, local
from .result_panels import (CombinationsPanel, OverviewPanel, PlacesPanel, SectionPanel,
                            scrollable)
from .spin import NoWheelDoubleSpinBox
from .widgets import InputPanel
from .flow_layout import FlowLayout
from .plots import (BeamDiagramCanvas, SchemaCanvas, MarginCanvas,
                    StressAlongCanvas, BucklingCanvas)
from .worker import CombinationWorker, ComputeWorker
from .spin import NoWheelComboBox


def _labeled(text, widget):
    """Popisek + prvek jako jeden celek (v zalamovací liště se nerozdělí)."""
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(4)
    h.addWidget(QLabel(text))
    h.addWidget(widget)
    return w


def _combinations_title():
    """Množné číslo; klíč „Kombinace“ je v překladu jednotné (Combination)."""
    return "Combinations" if SETTINGS.language == "en" else "Kombinace"


def _section_title():
    """Samotné & v názvu karty bere Qt jako klávesovou zkratku a nezobrazí ho."""
    return tr("Průřez a napjatost").replace("&", "&&")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self._current_file = None     # cesta k aktuálnímu projektu (pro titulek)
        self._update_title()
        self._apply_icon()
        from .screen import fit_resize
        if fit_resize(self, 1500, 950):
            # malá logická plocha (velké měřítko Windows) → využít celou obrazovku
            self.setWindowState(Qt.WindowMaximized)
        self.state = create_empty_state()
        self.result = None
        self.reserves = []
        self._parts_crit = []
        self._place_key = CRITICAL    # zvolené místo, viz result_text.resolve_place
        self._worker = None
        self._recompute_after_worker = False
        self._combo_worker = None     # výpočet karty Kombinace na pozadí
        self._combo_summaries = None  # None = kombinace nejsou spočtené pro aktuální zadání
        self._combo_token = 0         # mění se, když výsledky kombinací přestanou platit
        self._dirty = True            # výsledky je třeba přepočítat
        self._input_revision = 0      # mění se při každé změně výpočetních vstupů
        self._modified = False        # dokument má neuložené změny (ochrana práce)
        self._shown_comma = SETTINGS.decimal_comma    # oddělovač, se kterým jsou pole vypsaná
        self._lc_dialog = None        # Load Case Builder (nemodální, persistentní)
        self._sec_sig = None

        self._build_ui()
        self._build_menu()

        # vstupy se aktualizují real-time, těžký výpočet (VVÚ+MS) se spouští tlačítkem
        self.input_panel.changed.connect(self._on_input_changed)
        # kontrolní body neovlivní výpočet – jen překreslí schéma + kartu Výsledky
        self.input_panel.control_changed.connect(self._on_control_points_changed)
        QShortcut(QKeySequence("F5"), self, activated=self.compute)

        # debounce pro živou aktualizaci náhledu průřezu
        self._sec_timer = QTimer(self)
        self._sec_timer.setSingleShot(True)
        self._sec_timer.setInterval(150)
        self._sec_timer.timeout.connect(self._live_update_section)

        self._live_update_section()
        self.compute()

    def _build_ui(self):
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(4, 4, 4, 4)

        # ── horní lišta: tlačítko Spočítat + přepínač VVÚ + progress bar ──
        # zalamovací řádek: při velkém měřítku Windows se nevejde na šířku
        bar = FlowLayout(h_spacing=8, v_spacing=4)
        self.compute_btn = QPushButton(tr("▶  Spočítat  (F5)"))
        self.compute_btn.setObjectName("primary")
        self.compute_btn.clicked.connect(self.compute)
        bar.addWidget(self.compute_btn)
        self.dirty_lbl = QLabel("")
        self.dirty_lbl.setObjectName("dirty")
        bar.addWidget(self.dirty_lbl)
        self.vvu_combined_cb = QCheckBox(tr("VVÚ v jednom grafu"))
        self.vvu_combined_cb.setChecked(SETTINGS.vvu_combined)
        self.vvu_combined_cb.toggled.connect(self._on_vvu_combined)
        bar.addWidget(self.vvu_combined_cb)
        self.vvu_deform_cb = QCheckBox(tr("Zobrazit průhyb a pootočení"))
        self.vvu_deform_cb.setChecked(SETTINGS.vvu_show_deform)
        self.vvu_deform_cb.toggled.connect(self._on_vvu_deform)
        bar.addWidget(self.vvu_deform_cb)
        self.show_loads_cb = QCheckBox(tr("Zatížení"))
        self.show_loads_cb.setToolTip(tr("Zobrazit zatížení ve schématu"))
        self.show_loads_cb.setChecked(getattr(SETTINGS, "schema_show_loads", True))
        self.show_loads_cb.toggled.connect(self._on_schema_vis)
        bar.addWidget(self.show_loads_cb)
        self.show_sup_cb = QCheckBox(tr("Podpory"))
        self.show_sup_cb.setToolTip(tr("Zobrazit podpory a reakce ve schématu"))
        self.show_sup_cb.setChecked(getattr(SETTINGS, "schema_show_supports", True))
        self.show_sup_cb.toggled.connect(self._on_schema_vis)
        bar.addWidget(self.show_sup_cb)
        self.show_all_loads_cb = QCheckBox(tr("napříč komb."))
        self.show_all_loads_cb.setToolTip(tr(
            "Zobrazit všechna zadaná zatížení bez ohledu na zobrazenou kombinaci "
            "(jinak schéma ukazuje jen zatížení z aktivní kombinace, škálovaná faktorem)."))
        self.show_all_loads_cb.setChecked(getattr(SETTINGS, "schema_all_loads", False))
        self.show_all_loads_cb.toggled.connect(self._on_schema_vis)
        bar.addWidget(self.show_all_loads_cb)
        self.schema_axo_cb = QCheckBox(tr("axonometrie"))
        self.schema_axo_cb.setToolTip(tr(
            "Prostorové (axonometrické) schéma – ukáže obě ohybové roviny naráz "
            "(svislé Fz/q i vodorovné Fy/Mz, krut) a 3D deformovaný tvar.\n"
            "Vhodné pro biaxiální (mimorovinné) zatížení; boční pohled zůstává "
            "přesnější pro čistě svislé úlohy."))
        self.schema_axo_cb.setChecked(getattr(SETTINGS, "schema_axo", False))
        self.schema_axo_cb.toggled.connect(self._on_schema_vis)
        bar.addWidget(self.schema_axo_cb)
        self.rf_basis_cb = NoWheelComboBox()
        self.rf_basis_cb.addItem(tr("min(Re,Rm)"), "min")
        self.rf_basis_cb.addItem("Re", "yield")
        self.rf_basis_cb.addItem("Rm", "ultimate")
        self.rf_basis_cb.setCurrentIndex(
            max(0, self.rf_basis_cb.findData(getattr(self.state, "rf_basis", "min"))))
        self.rf_basis_cb.currentIndexChanged.connect(self._on_rf_basis)
        bar.addWidget(_labeled(tr("RF k:"), self.rf_basis_cb))
        self.sigred_cb = NoWheelComboBox()
        self.sigred_cb.addItem(tr("přesné max"), "exact")
        self.sigred_cb.addItem(tr("konzervativní (σ⊕τ)"), "combined")
        self.sigred_cb.setToolTip(tr(
            "přesné max = skutečné maximum von Mises po řezu (špička σ a τ obecně "
            "v různých vláknech)\nkonzervativní = √(σ_max²+3·τ_max²), špičky sečteny "
            "na povrchu – pro čepy/šrouby"))
        self.sigred_cb.setCurrentIndex(
            max(0, self.sigred_cb.findData(getattr(self.state, "sigma_red_mode", "exact"))))
        self.sigred_cb.currentIndexChanged.connect(self._on_sigred_mode)
        bar.addWidget(_labeled(tr("σ_red:"), self.sigred_cb))
        self.tau_cb = NoWheelComboBox()
        self.tau_cb.addItem(tr("konzervativní (|τV|+|τt|)"), "conservative")
        self.tau_cb.addItem(tr("přesné 2D pole (FEM)"), "exact")
        self.tau_cb.setToolTip(tr(
            "konzervativní = Žuravskij V·Q/(I·b) a torze sečtené velikostmi\n"
            "přesné 2D pole = smykové funkce Ψ/Φ (Pilkey), vektorové skládání "
            "s torzí; přesnější u tenkostěnných otevřených profilů, ale vyžaduje "
            "FEM průřezu (první výpočet trvá jednotky sekund, pak se cachuje).\n"
            "POZOR: u profilů s OSTRÝM vnitřním koutem (r=0) je špička v koutě "
            "singulární a závisí na síti – zadej zaoblení r."))
        self.tau_cb.setCurrentIndex(
            max(0, self.tau_cb.findData(getattr(self.state, "tau_mode", "conservative"))))
        self.tau_cb.currentIndexChanged.connect(self._on_tau_mode)
        bar.addWidget(_labeled(tr("τ:"), self.tau_cb))
        self.lc_btn = QPushButton(tr("⊞ Load Cases"))
        self.lc_btn.clicked.connect(self.open_loadcase_builder)
        bar.addWidget(self.lc_btn)
        self.combo_lbl = QLabel("")     # indikátor aktivní kombinace
        self.combo_lbl.setStyleSheet("font-weight:bold;")
        bar.addWidget(self.combo_lbl)
        self.progress = QProgressBar()
        self.progress.setMaximumWidth(260)
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(True)
        bar.addWidget(self.progress)
        root.addLayout(bar)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(6)
        root.addWidget(splitter, 1)

        self.input_panel = InputPanel(self.state)
        # bez horní meze → volně tažitelné. Explicitní (malá) minima všech tří
        # panelů přebijí minima obsahu: při velkém měřítku Windows (malá logická
        # plocha) by se jinak panely nevešly a překrývaly.
        self.input_panel.setMinimumWidth(260)
        splitter.addWidget(self.input_panel)

        # ── STŘED: karty [VVÚ | Průřez a napjatost] ──
        # pozadí středu je ZÁMĚRNĚ vždy světlé (i v tmavém režimu) – grafy působí
        # jako inženýrský výkres a zůstávají přehledné.
        self.center_tabs = QTabWidget()
        self.center_tabs.setMinimumWidth(220)

        # karta VVÚ: nahoře schéma nosníku (1/3), dole scrollovatelné diagramy (2/3)
        vvu_tab = QWidget()
        vvu_l = QVBoxLayout(vvu_tab)
        vvu_l.setContentsMargins(0, 0, 0, 0)
        center = QSplitter(Qt.Vertical)
        self.schema_canvas = SchemaCanvas()
        center.addWidget(self.schema_canvas)
        self.beam_canvas = BeamDiagramCanvas()
        beam_scroll = QScrollArea()
        beam_scroll.setWidgetResizable(True)
        beam_scroll.setWidget(self.beam_canvas)
        beam_scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget "
                                  "{ background:#ffffff; }")
        center.addWidget(beam_scroll)
        center.setStretchFactor(0, 1)
        center.setStretchFactor(1, 2)
        center.setSizes([220, 600])
        self._center_split = center
        self.schema_canvas.height_wanted.connect(self._grow_schema)
        vvu_l.addWidget(center)
        self.center_tabs.addTab(vvu_tab, tr("VVÚ"))

        # karta Napětí podél nosníku (obálka σ_red + složky σ, τ)
        stressx_tab = QWidget()
        sx_l = QVBoxLayout(stressx_tab)
        sx_l.setContentsMargins(0, 0, 0, 0)
        self.stress_along_canvas = StressAlongCanvas()
        sx_scroll = QScrollArea()
        sx_scroll.setWidgetResizable(True)
        sx_scroll.setWidget(self.stress_along_canvas)
        sx_scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget "
                                "{ background:#ffffff; }")
        sx_l.addWidget(sx_scroll)
        self.center_tabs.addTab(stressx_tab, tr("Napětí podél nosníku"))

        # karta Vzpěr (bifurkace soustavy; eigen ~0,3 s → na tlačítko)
        buck_tab = QWidget()
        bk_l = QVBoxLayout(buck_tab)
        bkbar = QHBoxLayout()
        self.buck_btn = QPushButton(tr("▶ Spočítat vzpěr"))
        self.buck_btn.clicked.connect(self.compute_buckling)
        bkbar.addWidget(self.buck_btn)
        self.buck_lbl = QLabel(tr("Vzpěr soustavy – stiskni „Spočítat vzpěr“."))
        self.buck_lbl.setStyleSheet("font-weight:bold;")
        bkbar.addWidget(self.buck_lbl, 1)
        bk_l.addLayout(bkbar)
        self.buckling_canvas = BucklingCanvas()
        bk_scroll = QScrollArea()
        bk_scroll.setWidgetResizable(True)
        bk_scroll.setWidget(self.buckling_canvas)
        bk_scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget "
                                "{ background:#ffffff; }")
        bk_l.addWidget(bk_scroll)
        self._buck_tab_index = self.center_tabs.addTab(buck_tab, tr("Vzpěr"))
        self._buck_stale = True
        self.center_tabs.currentChanged.connect(self._on_center_tab_changed)

        # karta Průřez a napjatost
        self.section_panel = SectionPanel()
        self.section_panel.place_selected.connect(self._select_place)
        self.section_panel.picker.picked.connect(self._pick_x)
        self._section_tab = scrollable(self.section_panel)
        self.center_tabs.addTab(self._section_tab, _section_title())
        splitter.addWidget(self.center_tabs)

        # ── PRAVÝ panel: karty Výsledky / Posouzení / Místa / Kombinace ──
        self.right_tabs = QTabWidget()
        self.right_tabs.setMinimumWidth(180)

        self.overview_panel = OverviewPanel()
        self.overview_panel.picker.picked.connect(self._pick_x)
        self.overview_panel.font_step.connect(self._results_font)
        self.overview_panel.go_to_section.connect(
            lambda: self.center_tabs.setCurrentWidget(self._section_tab))
        self._results_font_pt = 11
        self._apply_results_font()
        self.right_tabs.addTab(scrollable(self.overview_panel), tr("Výsledky"))

        margin_tab = QWidget()
        mv = QVBoxLayout(margin_tab)
        self.margin_canvas = MarginCanvas()
        mv.addWidget(self.margin_canvas)
        self.right_tabs.addTab(margin_tab, tr("Posouzení (RF)"))

        self.places_panel = PlacesPanel()
        self.places_panel.place_selected.connect(self._select_place)
        self.right_tabs.addTab(self.places_panel, tr("Místa"))

        self.combinations_panel = CombinationsPanel()
        self.combinations_panel.combination_selected.connect(self._on_combination_row)
        self.right_tabs.addTab(self.combinations_panel, _combinations_title())
        self.right_tabs.setTabVisible(3, False)       # až od dvou kombinací
        self.right_tabs.currentChanged.connect(lambda _: self._update_combinations())

        self._place_canvases = (self.schema_canvas, self.beam_canvas, self.stress_along_canvas,
                                self.margin_canvas, self.buckling_canvas, self.section_panel.strip)
        for canvas in self._place_canvases:
            canvas.clicked.connect(self._on_chart_click)

        splitter.addWidget(self.right_tabs)
        splitter.setSizes([320, 720, 460])
        self.setCentralWidget(central)
        self.setStatusBar(QStatusBar())

    def _build_menu(self):
        """Menu se staví jen jednou; při změně jazyka se aktualizují texty
        existujících akcí (`_retranslate_menu`) – žádné mazání QAction
        (mazání uvnitř události menu by způsobilo pád)."""
        mb = self.menuBar()
        self._menu_file = mb.addMenu("")
        m = self._menu_file
        self._a_new = QAction(self); self._a_new.triggered.connect(self.new_project); m.addAction(self._a_new)
        self._a_open = QAction(self); self._a_open.setShortcut(QKeySequence.Open)
        self._a_open.triggered.connect(self.open_project); m.addAction(self._a_open)
        self._recent_menu = m.addMenu("")
        self._recent_menu.setToolTipsVisible(True)
        self._a_save = QAction(self); self._a_save.setShortcut(QKeySequence.Save)
        self._a_save.triggered.connect(self.save_project); m.addAction(self._a_save)
        self._a_saveas = QAction(self)
        self._a_saveas.setShortcut(QKeySequence("Ctrl+Shift+S"))
        self._a_saveas.triggered.connect(self.save_project_as); m.addAction(self._a_saveas)
        m.addSeparator()
        self._a_demo = QAction(self); self._a_demo.triggered.connect(self.load_demo); m.addAction(self._a_demo)
        m.addSeparator()
        self._a_nos = QAction(self); self._a_nos.triggered.connect(self.import_nos); m.addAction(self._a_nos)
        m.addSeparator()
        self._a_exp = QAction(self); self._a_exp.triggered.connect(self.export_report); m.addAction(self._a_exp)
        self._a_docx = QAction(self); self._a_docx.triggered.connect(self.export_report_docx); m.addAction(self._a_docx)
        self._a_png = QAction(self); self._a_png.triggered.connect(self.export_png); m.addAction(self._a_png)
        self._a_csv = QAction(self); self._a_csv.triggered.connect(self.export_csv); m.addAction(self._a_csv)
        m.addSeparator()
        self._a_quit = QAction(self); self._a_quit.triggered.connect(self.close); m.addAction(self._a_quit)

        self._a_set = QAction(self); self._a_set.triggered.connect(self.open_settings); mb.addAction(self._a_set)
        self._a_about = QAction(self); self._a_about.triggered.connect(self.open_about); mb.addAction(self._a_about)
        self._retranslate_menu()

    def _retranslate_menu(self):
        self._menu_file.setTitle(tr("&Soubor"))
        self._a_new.setText(tr("Nový"))
        self._a_open.setText(tr("Otevřít…"))
        self._recent_menu.setTitle(tr("Naposledy otevřeno"))
        self._a_save.setText(tr("Uložit"))
        self._a_saveas.setText(tr("Uložit jako…"))
        self._a_nos.setText(tr("Importovat Ministatik (*.nos)…"))
        self._a_exp.setText(tr("Export protokolu (TXT)…"))
        self._a_docx.setText(tr("Export protokolu (DOCX)…"))
        self._a_png.setText(tr("Export VVÚ (PNG)…"))
        self._a_csv.setText(tr("Export křivek (CSV)…"))
        self._a_quit.setText(tr("Konec"))
        self._a_demo.setText(tr("Demo nosník"))
        self._a_set.setText(tr("Nastavení…"))
        self._a_about.setText(tr("O programu"))
        self._refresh_recent_menu()

    def _update_title(self):
        from .. import __version__
        import os
        name = os.path.basename(self._current_file) if getattr(self, "_current_file", None) \
            else tr("(neuložený projekt)")
        dot = "● " if getattr(self, "_modified", False) else ""
        self.setWindowTitle(f"{dot}{name} — BEAMER v{__version__}")

    def _set_current_file(self, path):
        """Zapamatuje aktuální soubor projektu (titulek + Naposledy otevřeno)."""
        self._current_file = path
        if path:
            SETTINGS.add_recent(path)
            self._refresh_recent_menu()
        self._update_title()

    def _refresh_recent_menu(self):
        if not hasattr(self, "_recent_menu"):
            return
        import os
        self._recent_menu.clear()
        recents = [p for p in (SETTINGS.recent_files or []) if os.path.exists(p)]
        if not recents:
            a = self._recent_menu.addAction(tr("(žádné)"))
            a.setEnabled(False)
            return
        for p in recents:
            act = self._recent_menu.addAction(os.path.basename(p))
            act.setToolTip(p)
            act.triggered.connect(lambda _=False, path=p: self._open_recent(path))
        self._recent_menu.addSeparator()
        clr = self._recent_menu.addAction(tr("Vymazat seznam"))
        clr.triggered.connect(self._clear_recent)

    def _open_recent(self, path):
        import os
        if not os.path.exists(path):
            QMessageBox.warning(self, tr("Soubor nenalezen"), path)
            return
        if not self._confirm_discard():
            return
        self._remember(path)
        try:
            state = project_io.load_project(path)
        except Exception as e:
            QMessageBox.critical(self, tr("Chyba"), tr("Nelze načíst: ") + str(e))
            return
        self._load_state(state)
        self._set_current_file(path)

    def _clear_recent(self):
        SETTINGS.recent_files = []
        SETTINGS.save()
        self._refresh_recent_menu()

    def _apply_icon(self):
        from .. import icon_path
        for ext in ("ico", "png"):
            p = icon_path(ext)
            if os.path.exists(p):
                self.setWindowIcon(QIcon(p))
                break

    def open_about(self):
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QDialogButtonBox
        from PySide6.QtCore import QUrl
        from .. import __version__, icon_path, licenses_path
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("O programu"))
        dlg.setMinimumWidth(440)
        v = QVBoxLayout(dlg)
        top = QHBoxLayout()
        ip = icon_path("png")
        if os.path.exists(ip):
            lbl_icon = QLabel()
            lbl_icon.setPixmap(QPixmap(ip).scaledToWidth(72, Qt.SmoothTransformation))
            top.addWidget(lbl_icon, 0, Qt.AlignTop)
        desc = tr("Statická analýza přímého nosníku a posouzení napjatosti po průřezu. "
                  "Letecké konstrukční výpočty (VVÚ, průhyb, RF).")
        libs = tr("Používá knihovny Qt, PySide6 a GEOS pod licencí GNU LGPL "
                  "a další knihovny s otevřeným kódem.")
        licenses_url = QUrl.fromLocalFile(licenses_path()).toString()
        txt = QLabel(
            f"<h3>BEAMER&nbsp;&nbsp;v{__version__}</h3>"
            f"<p>{desc}</p>"
            f"<p>© mrSpringpeace, Apache License 2.0</p>"
            f"<p>{libs}<br><a href=\"{licenses_url}\">"
            f"{tr('Licence použitých knihoven')}</a></p>")
        txt.setOpenExternalLinks(True)
        txt.setWordWrap(True)
        top.addWidget(txt, 1)
        v.addLayout(top)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(dlg.accept)
        bb.accepted.connect(dlg.accept)
        v.addWidget(bb)
        if os.path.exists(icon_path("ico")):
            dlg.setWindowIcon(QIcon(icon_path("ico")))
        dlg.exec()

    def open_settings(self):
        from .settings_dialog import SettingsDialog
        lang_before = SETTINGS.language
        dlg = SettingsDialog(self)
        dlg.display_changed.connect(self._on_display_settings)
        dlg.exec()
        # Přestavbu rozhraní po změně jazyka odložíme až po doběhnutí události
        # menu (jinak by se přestavovalo/maláo menu uvnitř jeho vlastní akce → pád).
        if SETTINGS.language != lang_before:
            QTimer.singleShot(0, self._retranslate)

    def _on_display_settings(self):
        # formát čísel / sloučené VVÚ → překreslit bez přepočtu
        self.input_panel.recolor_icons()
        self.beam_canvas.combined = SETTINGS.vvu_combined
        self.beam_canvas.show_deform = SETTINGS.vvu_show_deform
        for cb, val in ((self.vvu_combined_cb, SETTINGS.vvu_combined),
                        (self.vvu_deform_cb, SETTINGS.vvu_show_deform)):
            if cb.isChecked() != val:
                cb.blockSignals(True)
                cb.setChecked(val)
                cb.blockSignals(False)
        if SETTINGS.decimal_comma != self._shown_comma:
            self._shown_comma = SETTINGS.decimal_comma
            self.input_panel.reload_from_state()
            for field in self.findChildren(NoWheelDoubleSpinBox):
                field.refresh_text()
            if self._lc_dialog is not None:
                self._lc_dialog.set_state(self.state)
        self._sec_sig = None
        self._live_update_section()
        self._refresh_views()

    def _on_vvu_combined(self, on):
        SETTINGS.vvu_combined = bool(on)
        SETTINGS.save()
        self.beam_canvas.combined = bool(on)
        self.beam_canvas.plot(self.state, self.result)

    def _on_vvu_deform(self, on):
        SETTINGS.vvu_show_deform = bool(on)
        SETTINGS.save()
        self.beam_canvas.show_deform = bool(on)
        self.beam_canvas.plot(self.state, self.result)

    def open_loadcase_builder(self):
        from .loadcase_dialog import LoadCaseBuilderDialog
        if self._lc_dialog is None:
            self._lc_dialog = LoadCaseBuilderDialog(self.state, self)
            self._lc_dialog.show_combination.connect(self._on_show_combination)
            self._lc_dialog.changed.connect(self._on_lc_changed)
        else:
            self._lc_dialog.set_state(self.state)
        self._lc_dialog.show()
        self._lc_dialog.raise_()
        self._lc_dialog.activateWindow()

    def _on_lc_changed(self):
        # nové/přejmenované stavy → obnov LC selektory u zatížení
        try:
            self.input_panel._refresh_loads()
        except Exception:
            pass
        self._on_input_changed(refresh_loadcase=False)

    def _on_show_combination(self, combo_id):
        self.state.selected_active_combination_id = combo_id
        self._update_combo_label()
        summaries = self._combo_summaries
        self._on_input_changed(refresh_loadcase=False)
        self._combo_summaries = summaries      # zadání je stejné, jen se zobrazuje jiná
        self._update_combinations()
        self.compute()

    # ── karta Kombinace ──
    def _on_combination_row(self, combo_id):
        if combo_id == self.state.selected_active_combination_id:
            return
        self._place_key = CRITICAL             # ukázat nejhorší místo vybrané kombinace
        self._on_show_combination(combo_id)

    def _discard_combinations(self):
        self._combo_summaries = None
        self._combo_token += 1
        if self._combo_worker is not None:
            self._combo_worker.requestInterruption()
        self._update_combinations()

    def _update_combinations(self):
        """Ukáže kartu od dvou kombinací. Spočte je až při jejím otevření, protože
        každá kombinace trvá jako celý výpočet."""
        combinations = getattr(self.state, "load_combinations", None) or []
        index = self.right_tabs.indexOf(self.combinations_panel)
        if self.right_tabs.isTabVisible(index) != (len(combinations) > 1):
            self.right_tabs.setTabVisible(index, len(combinations) > 1)
        wanted = (self._combo_summaries is None and self.result is not None
                  and len(combinations) > 1 and self.right_tabs.currentIndex() == index)
        if wanted and self._combo_worker is None:
            worker = CombinationWorker(self.state)
            self._combo_worker = worker
            token = self._combo_token
            worker.done.connect(lambda summaries: self._on_combinations_done(summaries, token))
            worker.finished.connect(self._on_combination_worker_finished)
            worker.start()
        self.combinations_panel.show_combinations(
            self._combo_summaries, self.state.selected_active_combination_id, wanted)

    def _on_combinations_done(self, summaries, token):
        if token == self._combo_token:         # zadání se mezitím nezměnilo
            self._combo_summaries = summaries

    def _on_combination_worker_finished(self):
        self._combo_worker = None
        self._update_combinations()

    def _active_combo_name(self):
        """Název aktuálně zobrazené kombinace, nebo None."""
        try:
            comb = self.state.active_combination()
        except Exception:
            comb = None
        return comb.name if comb else None

    def _update_combo_label(self):
        name = self._active_combo_name()
        n = len(getattr(self.state, "load_combinations", []) or [])
        if name:
            txt, tip = "▶ " + name, tr("Zobrazená kombinace")
        elif n:
            txt, tip = tr("▶ (žádná kombinace)"), tr("Vyber kombinaci v Load Cases → Zobrazit vybranou")
        else:
            txt, tip = "", ""
        self.combo_lbl.setText(txt)
        self.combo_lbl.setToolTip(tip)
        self.section_panel.combo_lbl.setText(txt)     # stejný indikátor i na kartě Průřez
        self.section_panel.combo_lbl.setToolTip(tip)

    def _on_rf_basis(self, _):
        """Změna řídicí báze RF (min / Re / Rm) – jen přepočet posouzení
        z existujícího výsledku, bez re-solve."""
        self.state.rf_basis = self.rf_basis_cb.currentData()
        self._modified = True
        if self.result and self.result.is_stable and self.result.points:
            from ..analysis import reserves_along_beam
            self.reserves = reserves_along_beam(self.result, self.state)
            self._discard_combinations()
            self._refresh_views()

    def _on_sigred_mode(self, _):
        """Změna modelu σ_red (přesné max / konzervativní kombinace) – přepočet
        posouzení z existujícího výsledku, bez re-solve."""
        self.state.sigma_red_mode = self.sigred_cb.currentData()
        self._modified = True
        if self.result and self.result.is_stable and self.result.points:
            from ..analysis import reserves_along_beam
            self.reserves = reserves_along_beam(self.result, self.state)
            self._discard_combinations()
            self._refresh_views()

    def _on_tau_mode(self, _):
        """Změna modelu skládání smyku (konzervativní / přesné 2D pole). Přesný
        režim staví průřez s FEM (build_section(exact=True)) – první přepočet
        proto může trvat jednotky sekund, pak se cachuje."""
        self.state.tau_mode = self.tau_cb.currentData()
        self._modified = True
        if self.result and self.result.is_stable and self.result.points:
            from ..analysis import reserves_along_beam
            self.statusBar().showMessage(tr("Počítám…"))
            try:
                self.reserves = reserves_along_beam(self.result, self.state)
            finally:
                self.statusBar().clearMessage()
            self._discard_combinations()
            self._refresh_views()

    def _apply_results_font(self):
        for panel in (self.overview_panel, self.section_panel):
            panel.text.set_font_size(self._results_font_pt)

    def _results_font(self, delta):
        self._results_font_pt = max(7, min(28, self._results_font_pt + delta))
        self._apply_results_font()

    def _retranslate(self):
        """Přestaví UI po změně jazyka."""
        self._update_title()
        self._retranslate_menu()
        self.compute_btn.setText(tr("▶  Spočítat  (F5)"))
        self.vvu_combined_cb.setText(tr("VVÚ v jednom grafu"))
        self.vvu_deform_cb.setText(tr("Zobrazit průhyb a pootočení"))
        self.center_tabs.setTabText(0, tr("VVÚ"))
        self.center_tabs.setTabText(1, tr("Napětí podél nosníku"))
        self.center_tabs.setTabText(2, tr("Vzpěr"))
        self.center_tabs.setTabText(3, _section_title())
        self.overview_panel.retranslate()
        self.section_panel.retranslate()
        self.right_tabs.setTabText(0, tr("Výsledky"))
        self.right_tabs.setTabText(1, tr("Posouzení (RF)"))
        self.right_tabs.setTabText(2, tr("Místa"))
        self.right_tabs.setTabText(3, _combinations_title())
        self.places_panel.retranslate()
        self.combinations_panel.retranslate()
        self.input_panel.reload_from_state()
        self._sec_sig = None
        self._live_update_section()
        self._refresh_views()

    # ── přepočet (worker thread) ──
    def _on_input_changed(self, refresh_loadcase=True):
        """Vstup se změnil – real-time překreslí schéma a (debounced) náhled
        průřezu + charakteristiky; VVÚ a MS se počítají až tlačítkem."""
        self._dirty = True
        self._input_revision += 1
        was_mod = self._modified
        self._modified = True
        if not was_mod:
            self._update_title()      # tečka neuložených změn v titulku
        self.dirty_lbl.setText("● " + tr("změněno – stiskněte Spočítat"))
        self._invalidate_results()
        self._discard_combinations()
        try:
            self._plot_schema()                   # živý náhled zadání (bez reakcí)
        except Exception:
            pass
        # Load Case Builder obnovujeme při změně modelu mimo samotný dialog.
        # Faktorová editace v dialogu nesmí během signálu přestavět jeho widgety.
        if (refresh_loadcase and getattr(self, "_lc_dialog", None) is not None
                and self._lc_dialog.isVisible()):
            try:
                self._lc_dialog._refresh_combos()
            except Exception:
                pass
        self._sec_timer.start()

    def _live_section(self):
        """Postaví reprezentativní průřez pro náhled (rychlý, bez FEM).
        FEM přesné hodnoty IT/Iω/střed smyku se počítají až při výpočtu
        (Spočítat) nebo v editoru průřezu tlačítkem „Spočítat (FEM)"."""
        from ..section import build_section
        from ..sections_along import segment_at, def_for_segment
        try:
            if self.state.section_segments:
                x = self.state.length/2
                seg = segment_at(self.state, x)
                return build_section(def_for_segment(self.state, seg, x), fem=False)
            return build_section(self.state.cross_section, fem=False)
        except Exception:
            return None

    def _section_signature(self):
        import json

        def sig_def(d):
            if d is None:
                return None
            return (d.type, dict(d.params or {}), d.polygon_points, d.polygon_holes,
                    d.bodies, d.shapes, getattr(d, "rotation", 0.0),
                    getattr(d, "id", None))

        segs = [(s.x1, s.x2, sig_def(s.sec1), sig_def(s.sec2),
                 getattr(s, "sec1_id", None), getattr(s, "sec2_id", None),
                 getattr(s, "property_id", None))
                for s in self.state.section_segments]
        # knihovní průřezy a PID (změna se propíše do náhledu)
        lib = [sig_def(x) for x in getattr(self.state, "sections", [])]
        props = [(getattr(p, "id", None), getattr(p, "sec1_id", None),
                  getattr(p, "sec2_id", None), sig_def(p.sec1), sig_def(p.sec2),
                  getattr(p, "rotation", 0.0), getattr(p, "composite_parts", None))
                 for p in getattr(self.state, "properties", [])]
        return json.dumps([self.state.variable_section, self.state.length,
                           sig_def(self.state.cross_section), segs, lib, props],
                          default=str, sort_keys=True)

    def _live_update_section(self):
        """Aktualizuje náhled průřezu + charakteristiky, jen pokud se průřez
        skutečně změnil (vyhne se zbytečnému FEM přepočtu při editaci podpor).
        Po výpočtu patří karta Průřez zvolenému místu, náhled ji nepřepíše."""
        if self.result is not None:
            return
        sig = self._section_signature()
        if sig == self._sec_sig:
            return
        self._sec_sig = sig
        self.section_panel.show_preview(self._live_section())

    def compute(self):
        if self._worker is not None and self._worker.isRunning():
            return
        self.compute_btn.setEnabled(False)
        self.progress.setValue(0)
        self.statusBar().showMessage(tr("Počítám…"))
        revision = self._input_revision
        self._worker = ComputeWorker(self.state, n_stations=120)
        worker = self._worker
        self._worker.progress.connect(lambda f: self.progress.setValue(int(f*100)))
        self._worker.done.connect(
            lambda result, reserves, rev=revision, w=worker:
            self._on_compute_done(result, reserves, rev, w))
        self._worker.finished.connect(self._on_worker_finished)
        self._worker.start()

    def _on_worker_finished(self):
        if self._recompute_after_worker:
            self._recompute_after_worker = False
            QTimer.singleShot(0, self.compute)

    def _on_compute_done(self, result, reserves, revision=None, worker=None):
        # Vstupy se mohly změnit, zatímco worker počítal deepcopy snapshotu.
        # Takový výsledek nesmí být vydáván za aktuální ani exportován.
        if revision is not None and revision != self._input_revision:
            self.compute_btn.setEnabled(True)
            self.progress.setValue(0)
            self._dirty = True
            self.dirty_lbl.setText("● " + tr("vstupy se během výpočtu změnily – přepočítejte"))
            self.statusBar().showMessage(tr("Výsledek nebyl převzat, protože se během výpočtu změnily vstupy."))
            return
        self.result = result
        self.reserves = reserves
        self._dirty = False
        self.dirty_lbl.setText("")
        self.compute_btn.setEnabled(True)
        self.progress.setValue(100)
        self._refresh_views()

    def _plot_schema(self, result=None):
        """Vykreslí schéma nosníku s respektováním přepínačů viditelnosti
        zatížení / podpor (horní lišta). `result` (reakce/deformace) jen po
        výpočtu; při živé editaci se nepředává (None)."""
        self.schema_canvas.plot(
            self.state, result,
            show_loads=self.show_loads_cb.isChecked(),
            show_supports=self.show_sup_cb.isChecked(),
            filter_by_combination=not self.show_all_loads_cb.isChecked(),
            axo=self.schema_axo_cb.isChecked())

    def _on_schema_vis(self, _=None):
        SETTINGS.schema_show_loads = self.show_loads_cb.isChecked()
        SETTINGS.schema_show_supports = self.show_sup_cb.isChecked()
        SETTINGS.schema_all_loads = self.show_all_loads_cb.isChecked()
        SETTINGS.schema_axo = self.schema_axo_cb.isChecked()
        SETTINGS.save()
        self._plot_schema(None if getattr(self, "_dirty", True) else self.result)
        self._sync_place_line()

    def _on_center_tab_changed(self, idx):
        # přepnutí na kartu Vzpěr → dopočítej, pokud je zneplatněný a je výsledek
        if idx == getattr(self, "_buck_tab_index", -1) and getattr(self, "_buck_stale", True):
            self.compute_buckling()

    def compute_buckling(self):
        """Vzpěr soustavy (bifurkace) pro aktuální stav+výsledek. Počítá se
        na vyžádání (eigen ~0,3 s), ne v hlavním přepočtu."""
        if not self.result or not getattr(self.result, "is_stable", False):
            self.buck_lbl.setText(tr("Nejdřív spočítej výsledky (F5)."))
            self.buckling_canvas.plot(self.state, None)
            return
        from ..analysis import buckling_eigen_check
        try:
            be = buckling_eigen_check(self.state, self.result)
        except Exception:
            be = None
        self._buck_stale = False
        if be is None:
            self.buck_lbl.setText(tr("Bez tlakové osové síly – vzpěr se neřeší."))
        else:
            self.buck_lbl.setText(
                local(f"λ_cr = {be.lam_cr:.3g}  (RF_vzpěr)    "
                      f"P_cr = {be.P_cr:.0f} N    μ_eff = {be.mu_eff:.3g}    "
                      f"N_ref = {be.N_ref:.0f} N"))
        self.buckling_canvas.plot(self.state, be)

    def _refresh_views(self):
        self._update_combo_label()
        self._plot_schema(self.result)                     # schéma + reakce
        self.beam_canvas.plot(self.state, self.result)
        # kritický řez/napětí na každém úseku → přepínač úseku
        from ..analysis import critical_per_part
        stable = bool(self.result and self.result.is_stable and self.result.points)
        self._parts_crit = (critical_per_part(self.state, self.reserves)
                            if stable else [])
        self._refresh_places()
        self._show_place()
        if stable:
            self.section_panel.strip.plot(self.reserves, self._parts_crit)
        self.margin_canvas.plot(self.reserves)
        self.stress_along_canvas.plot(self.reserves)
        self._update_combinations()
        self._refresh_results_text()
        # vzpěr je drahý → nepřepočítávat automaticky; jen zneplatnit (přepočte se
        # tlačítkem nebo při přepnutí na kartu Vzpěr)
        self._reset_buckling()
        if self.center_tabs.currentIndex() == getattr(self, "_buck_tab_index", -1):
            self.compute_buckling()
        if self.result and not self.result.is_stable:
            self.statusBar().showMessage("⚠ " + self.result.error_message)
        elif self._inactive_loads_warning():
            self.statusBar().showMessage("⚠ " + self._inactive_loads_warning())
        else:
            self.statusBar().showMessage(tr("Přepočítáno."))

    def _reset_buckling(self):
        self._buck_stale = True
        self.buck_lbl.setText(tr("Vzpěr soustavy – stiskni „Spočítat vzpěr“."))
        self.buckling_canvas.plot(self.state, None)

    def _inactive_loads_warning(self):
        """Hlídač „spočítal jsem nulu“: model má zatížení, ale zobrazená
        kombinace jim dává nulový faktor → výsledky by byly prázdné bez zjevné
        příčiny. Vrací text varování, nebo None."""
        from ..solver import _load_multiplier
        loads = getattr(self.state, "loads", None) or []
        if not loads:
            return None
        active = [ld for ld in loads if abs(_load_multiplier(self.state, ld)) > 1e-12]
        if active:
            return None
        comb = self.state.active_combination()
        name = comb.name if comb is not None else "—"
        return tr("Kombinace „%s“ nezahrnuje žádné zatížení (všechny faktory 0) "
                  "– otevři ⊞ Load Cases a nastav faktory.") % name

    def _refresh_results_text(self):
        """Přegeneruje celý protokol (karta Výsledky) z aktuálního výsledku.
        Volá se po výpočtu i při změně kontrolních bodů (bez přepočtu)."""
        try:
            from ..report import build_report, names_in
            header = ""
            name = self._active_combo_name()
            if name:
                header = tr("Zobrazená kombinace: ") + name + "\n" + ("─" * 40) + "\n"
            self.overview_panel.set_protocol(
                local(header + build_report(self.state, self.result, self.reserves),
                      names_in(self.state)))
        except Exception:
            pass

    def _on_control_points_changed(self):
        """Kontrolní body se změnily – nemění fyziku, takže žádný přepočet.
        Jen překreslíme schéma (značky) a přegenerujeme kartu Výsledky."""
        self._modified = True
        try:
            self._plot_schema(self.result)
        except Exception:
            pass
        self._refresh_results_text()
        self._refresh_places()
        self._show_place()              # nové kontrolní body i ve výběru místa

    # ── zvolené místo na nosníku (společné pro karty Výsledky a Průřez) ──
    def _select_place(self, key):
        self._place_key = key
        self._show_place()

    def _grow_schema(self, wanted):
        """Zvětší schéma, aby se vešly popisky; nejvýš na polovinu výšky karty."""
        sizes = self._center_split.sizes()
        height = min(wanted, sum(sizes) // 2)
        if sizes[0] < height:
            self._center_split.setSizes([height, sum(sizes) - height])

    def _on_chart_click(self, x, tolerance):
        points = snap_points(self.state, self.result, self.reserves)
        self._pick_x(pick_x(x, tolerance, points, float(self.result.points[-1].x)), None)

    def _refresh_places(self):
        self.places_panel.show_places(place_table(self.state, self.result, self.reserves))

    def _sync_place_line(self):
        """Čára zvoleného místa ve všech grafech; bez výsledku žádná."""
        place = self.section_panel.current_place()
        for canvas in self._place_canvases:
            canvas.set_place(None if place is None else place.x)
        if self.schema_axo_cb.isChecked():      # v prostorovém pohledu x není vodorovná osa
            self.schema_canvas.set_place(None)

    def _pick_x(self, x, side):
        self._select_place(("x", x, side))

    def _show_place(self):
        """Ukáže zvolené místo na obou kartách. Bez výsledku zůstane na kartě
        Průřez náhled ze zadání (kreslí ho _live_update_section)."""
        place = resolve_place(self._place_key, self.state, self.result,
                              self.reserves, self._parts_crit)
        if place is not None:
            self._place_key = place.key
        header = []
        if self.result is not None:
            name = self._active_combo_name()
            if name:
                header.append([tr("Kombinace"), name])
            warning = self._inactive_loads_warning()
            if warning:
                header.append(["⚠ " + warning])
            if header:
                header.append([])
        self.overview_panel.show_results(self.state, self.result, self.reserves,
                                         self._parts_crit, place, header)
        if place is not None:
            self.section_panel.show_place(self.state, place, self._parts_crit,
                                          float(self.state.length))
        elif self.result is not None:
            self.section_panel.show_unavailable(
                self._live_section(), "⚠ " + tr(self.result.error_message))
        else:
            self.section_panel.forget_place()
        self.places_panel.mark_place(place)
        self._sync_place_line()

    def _invalidate_results(self):
        """Vstupy se změnily: spočtené hodnoty zmizí všude najednou, takže je
        nevrátí ani přepínače zobrazení."""
        if self.result is None:
            return
        self.result = None
        self.reserves = []
        self._parts_crit = []
        self.beam_canvas.plot(self.state, None)
        self.margin_canvas.plot([])
        self.stress_along_canvas.plot([])
        self._refresh_places()
        self._reset_buckling()
        self._show_place()
        self._sec_sig = None
        self._live_update_section()

    # ── ochrana neuložené práce ──
    def _confirm_discard(self) -> bool:
        """Vrátí True, pokud lze pokračovat (žádné změny, uloženo, nebo zahozeno);
        False pokud uživatel zvolil Storno. Při neuložených změnách se zeptá."""
        if not self._modified:
            return True
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle(tr("Neuložené změny"))
        box.setText(tr("Projekt obsahuje neuložené změny. Chcete je uložit?"))
        box.setStandardButtons(
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        box.setDefaultButton(QMessageBox.Save)
        box.button(QMessageBox.Save).setText(tr("Uložit"))
        box.button(QMessageBox.Discard).setText(tr("Zavřít bez uložení"))
        box.button(QMessageBox.Cancel).setText(tr("Storno"))
        ret = box.exec()
        if ret == QMessageBox.Save:
            return self.save_project()        # True jen při skutečném uložení
        if ret == QMessageBox.Discard:
            return True
        return False                          # Storno

    def closeEvent(self, event):
        if self._confirm_discard():
            if self._combo_worker is not None:      # běžící vlákno nesmí přežít okno
                self._combo_worker.requestInterruption()
                self._combo_worker.wait()
            event.accept()
        else:
            event.ignore()

    # ── pomocné: zapamatování posledního adresáře dialogů ──
    def _start(self, name=""):
        d = SETTINGS.last_dir or ""
        if name:
            return os.path.join(d, name) if d else name
        return d

    def _remember(self, path):
        try:
            SETTINGS.last_dir = os.path.dirname(path)
            SETTINGS.save()
        except Exception:
            pass

    # ── soubor ──
    def new_project(self):
        if not self._confirm_discard():
            return
        self._load_state(create_empty_state())

    def load_demo(self):
        if not self._confirm_discard():
            return
        self._load_state(create_default_state())

    def _load_state(self, state):
        from ..defaults import ensure_parts
        ensure_parts(state)
        worker_running = self._worker is not None and self._worker.isRunning()
        self._input_revision += 1
        self._dirty = True
        self.result = None
        self.reserves = []
        self._place_key = CRITICAL
        self.state = state
        self._discard_combinations()
        self.input_panel.state = self.state
        self.input_panel.reload_from_state()
        # synchronizace přepínačů v horní liště se stavem (bez vyvolání přepočtu)
        for cb, attr, default in ((self.rf_basis_cb, "rf_basis", "min"),
                                  (self.sigred_cb, "sigma_red_mode", "exact"),
                                  (self.tau_cb, "tau_mode", "conservative")):
            cb.blockSignals(True)
            cb.setCurrentIndex(max(0, cb.findData(getattr(self.state, attr, default))))
            cb.blockSignals(False)
        # `changed` je signál InputPanelu (přežije reload_from_state),
        # spojení z __init__ zůstává – nepřipojovat znovu (duplikace).
        self._sec_sig = None
        if self._lc_dialog is not None:
            self._lc_dialog.set_state(self.state)
        self._live_update_section()
        self._refresh_views()
        if worker_running:
            self._recompute_after_worker = True
        else:
            self.compute()
        # čerstvě načtený dokument = bez neuložených změn (reload mohl emitovat
        # `changed`, proto reset až tady, na konci)
        self._modified = False
        self._current_file = None      # open_project/_open_recent přepíšou skutečnou cestou
        self._update_title()

    def open_project(self):
        if not self._confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(self, tr("Otevřít projekt"), self._start(),
            "BEAMER (*.beam *.json);;" + tr("Všechny soubory") + " (*)")
        if not path:
            return
        self._remember(path)
        try:
            state = project_io.load_project(path)
        except Exception as e:
            QMessageBox.critical(self, tr("Chyba"), tr("Nelze načíst: ") + str(e))
            return
        self._load_state(state)
        self._set_current_file(path)

    def import_nos(self):
        if not self._confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(self, tr("Importovat Ministatik (*.nos)…"),
                                              self._start(), "Ministatik (*.nos)")
        if not path:
            return
        self._remember(path)
        from .. import nos_io
        try:
            state = nos_io.load_nos(path)
        except Exception as e:
            QMessageBox.critical(self, tr("Chyba"), tr("Nelze importovat: ") + str(e))
            return
        self._load_state(state)
        self.statusBar().showMessage(tr("Importováno z Ministatik: ") + path)

    def save_project(self) -> bool:
        """Uložit: zapíše do aktuálně otevřeného souboru bez dialogu. Když žádný
        není (nový/demo/import), spadne na Uložit jako. Vrací True při úspěchu."""
        path = getattr(self, "_current_file", None)
        if not path:
            return self.save_project_as()
        return self._write_project(path)

    def save_project_as(self) -> bool:
        """Uložit jako: vždy zobrazí dialog výběru souboru. Vrací True při úspěchu."""
        start = project_io.suggested_project_path(
            self._current_file or self._start("projekt"))
        json_filter = "JSON (*.json)"
        chosen, used_filter = QFileDialog.getSaveFileName(
            self, tr("Uložit projekt"), start, "BEAMER (*.beam);;" + json_filter)
        if not chosen:
            return False
        path = project_io.resolve_save_path(chosen, used_filter == json_filter)
        # dialog se na přepsání ptal jen u cesty, kterou sám vrátil
        if path != chosen and os.path.exists(path):
            if QMessageBox.question(
                    self, tr("Uložit projekt"),
                    tr("Soubor už existuje. Přepsat?") + "\n" + path,
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No) != QMessageBox.Yes:
                return False
        return self._write_project(path)

    def _write_project(self, path) -> bool:
        self._remember(path)
        try:
            project_io.save_project(self.state, path)
            self._modified = False
            self._set_current_file(path)
            self.statusBar().showMessage(tr("Uloženo: ") + path)
            return True
        except Exception as e:
            QMessageBox.critical(self, tr("Chyba"), tr("Nelze uložit: ") + str(e))
            return False

    def _results_are_current(self, notify=True):
        ok = bool(not self._dirty and self.result is not None)
        if not ok and notify:
            QMessageBox.information(
                self, tr("Výsledky nejsou aktuální"),
                tr("Po změně vstupů nejprve stiskněte Spočítat. Export byl zrušen."))
        return ok

    def export_report(self):
        if not self._results_are_current():
            return
        path, _ = QFileDialog.getSaveFileName(self, tr("Export protokolu"), self._start("protokol.txt"), "Text (*.txt)")
        if not path:
            return
        self._remember(path)
        from ..report import build_report, names_in
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(local(build_report(self.state, self.result, self.reserves,
                                           include_envelope=True), names_in(self.state)))
            self.statusBar().showMessage(tr("Protokol uložen: ") + path)
        except Exception as e:
            QMessageBox.critical(self, tr("Chyba"), tr("Nelze exportovat: ") + str(e))

    def export_report_docx(self):
        if not self._results_are_current():
            return
        path, _ = QFileDialog.getSaveFileName(self, tr("Export protokolu (DOCX)"),
                                              self._start("protokol.docx"), "Word (*.docx)")
        if not path:
            return
        self._remember(path)
        import io
        images = {}
        for key, canvas in (("schema", self.schema_canvas),
                            ("vvu", self.beam_canvas),
                            ("margin", self.margin_canvas)):
            try:
                buf = io.BytesIO()
                canvas.fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
                images[key] = buf.getvalue()
            except Exception:
                pass
        # tvar vybočení – vykreslí se jen když je co (tlak → vlastní tvar)
        try:
            from ..analysis import buckling_eigen_check
            from ..gui.plots import draw_buckling_mode
            from matplotlib.figure import Figure
            be = buckling_eigen_check(self.state, self.result)
            if be is not None:
                fig = Figure(figsize=(6, 2.2)); ax = fig.add_subplot(111)
                draw_buckling_mode(ax, self.state, be)
                fig.subplots_adjust(left=0.04, right=0.98, top=0.82, bottom=0.24)
                buf = io.BytesIO()
                fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
                images["buckling"] = buf.getvalue()
        except Exception:
            pass
        try:
            from ..report_docx import build_docx
            build_docx(self.state, self.result, self.reserves, path, images=images,
                       project_name=os.path.basename(self._current_file or ""))
            self.statusBar().showMessage(tr("Protokol (DOCX) uložen: ") + path)
        except Exception as e:
            QMessageBox.critical(self, tr("Chyba"), tr("Nelze exportovat protokol: ") + str(e))

    def export_png(self):
        if not self._results_are_current():
            return
        path, _ = QFileDialog.getSaveFileName(self, tr("Export VVÚ"), self._start("vvu.png"), "PNG (*.png)")
        if not path:
            return
        self._remember(path)
        self.beam_canvas.fig.savefig(path, dpi=150)
        self.statusBar().showMessage(tr("Obrázek uložen: ") + path)

    def export_csv(self):
        if not self._results_are_current():
            return
        if not (self.result and self.result.is_stable and self.result.points):
            QMessageBox.information(self, tr("Export křivek (CSV)…"),
                                    tr("Nejsou k dispozici výsledky."))
            return
        path, _ = QFileDialog.getSaveFileName(self, tr("Export křivek (CSV)…"),
                                              self._start("beamer_curves.csv"), "CSV (*.csv)")
        if not path:
            return
        self._remember(path)
        # volitelné rozlišení (default = plné rozlišení solveru)
        from PySide6.QtWidgets import QInputDialog
        total = len(self.result.points)
        n, ok = QInputDialog.getInt(
            self, tr("Rozlišení exportu"),
            tr("Počet bodů (max = plné rozlišení):"),
            total, 2, total, 1)
        if not ok:
            return
        try:
            from ..csv_export import export_curves_csv
            cnt = export_curves_csv(self.state, self.result, path,
                                    n_points=(None if n >= total else n))
        except Exception as e:
            QMessageBox.critical(self, tr("Chyba"), tr("Nelze exportovat: ") + str(e))
            return
        self.statusBar().showMessage(
            tr("Křivky uloženy: ") + f"{path}  ({cnt} {tr('bodů')})")
