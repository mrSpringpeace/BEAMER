"""Vzhled aplikace (šedý / světlý / tmavý motiv) – design tokeny + Qt style sheet (QSS).

Tokeny i pravidla jsou převzaté z projektu OpenAPL: rovné plochy, jeden zvýrazňující
odstín, zaoblené jen ovládací prvky. Klíčové pravidlo pro čistý tmavý režim: pozadí
kreslí jen *kontejnery*, `QLabel` je průhledný – text tak nikdy nesedí na obdélníku
jiného odstínu než panel za ním. Motiv se nastaví přes :func:`apply_theme`.

Motiv „system" je podle nastavení Windows světlý, nebo tmavý.
"""
from __future__ import annotations

# ── design tokeny ────────────────────────────────────────────────────────────
# shell = nabídka a stavový řádek, s0 = pracovní plocha, s1 = navigace a hlavičky,
# s2 = vstupní pole. Text má na všech čtyřech kontrast aspoň 4,5 : 1 (test_theme.py).
# ok/danger = výsledek posouzení, attn = upozornění.
GREY = {
    "shell": "#c6cad0", "s0": "#e9ebee", "s1": "#d4d7dc", "s2": "#f8f9fa",
    "border": "#bfc4cb", "border_strong": "#a4abb4",
    "text": "#181d23", "text2": "#3d4650", "muted": "#48525c",
    "accent": "#1b5da6", "accent_bg": "#cddff1", "accent_fg": "#0f4680",
    "on_accent": "#ffffff",
    "ok_fg": "#14532f", "ok_bg": "#cfe3d6", "ok_border": "#7fa68d",
    "danger_fg": "#8f1a13", "danger_bg": "#f0d4d0", "danger_border": "#c98e86",
    "warn_fg": "#74390a",
    "attn_fg": "#6e3a00", "attn_bg": "#f2dfc2",
}
LIGHT = {
    "shell": "#e6e9ed", "s0": "#ffffff", "s1": "#f1f3f5", "s2": "#ffffff",
    "border": "#d2d7dd", "border_strong": "#b4bcc5",
    "text": "#181d23", "text2": "#414b56", "muted": "#59636e",
    "accent": "#1b5da6", "accent_bg": "#dceafa", "accent_fg": "#0f4680",
    "on_accent": "#ffffff",
    "ok_fg": "#1a683b", "ok_bg": "#e2f0e7", "ok_border": "#8fb69a",
    "danger_fg": "#a8241b", "danger_bg": "#fbe3e0", "danger_border": "#d39a92",
    "warn_fg": "#8f430c",
    "attn_fg": "#7d4300", "attn_bg": "#fdecd2",
}
DARK = {
    "shell": "#111316", "s0": "#1d2126", "s1": "#171a1e", "s2": "#282d34",
    "border": "#343a43", "border_strong": "#4a525d",
    "text": "#e2e6eb", "text2": "#b4bcc6", "muted": "#949eaa",
    "accent": "#6aaae8", "accent_bg": "#1c3652", "accent_fg": "#b9d8f7",
    "on_accent": "#0c1a28",
    "ok_fg": "#7fcf9a", "ok_bg": "#20382a", "ok_border": "#4f765c",
    "danger_fg": "#f0998c", "danger_bg": "#442420", "danger_border": "#8a5a53",
    "warn_fg": "#e8b07f",
    "attn_fg": "#edb768", "attn_bg": "#3e301a",
}
_TOKENS = {"grey": GREY, "light": LIGHT, "dark": DARK}


def resolve(theme: str) -> str:
    """Přeloží 'system' na 'light'/'dark' podle Windows, neznámý motiv na 'grey'."""
    if theme != "system":
        return theme if theme in _TOKENS else "grey"
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication
    # ne podle palety aplikace: tu už přebarvil dříve zvolený motiv
    app = QGuiApplication.instance()
    dark = app is not None and app.styleHints().colorScheme() == Qt.ColorScheme.Dark
    return "dark" if dark else "light"


def tokens(theme: str) -> dict:
    return _TOKENS[resolve(theme)]


def _svg(color: str, name: str) -> str:
    """Zapíše tenkou šipku dolů nebo fajfku v barvě `color` jako SVG a vrátí cestu
    pro QSS `url(...)`. Cache per barva v temp adresáři; nejde-li zapsat, vrátí ""."""
    import hashlib
    import tempfile
    from pathlib import Path
    shape = {"down": "M3 4.5 L6 7.5 L9 4.5", "tick": "M2.5 6.2 L5 8.7 L9.5 3.5"}[name]
    cache = (Path(tempfile.gettempdir()) / "beamer_theme"
             / hashlib.md5(color.encode()).hexdigest()[:8])
    svg = cache / f"{name}.svg"
    try:
        if not svg.exists():
            cache.mkdir(parents=True, exist_ok=True)
            svg.write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 12 12" fill="none" '
                f'stroke="{color}" stroke-width="1.5" stroke-linecap="round" '
                f'stroke-linejoin="round"><path d="{shape}"/></svg>',
                encoding="utf-8")
    except OSError:
        return ""
    return str(svg).replace("\\", "/")


def build_qss(theme: str) -> str:
    t = tokens(theme)
    chev, tick = _svg(t["text2"], "down"), _svg(t["on_accent"], "tick")
    arrow = (f'QComboBox::down-arrow {{ image: url("{chev}"); width: 10px; height: 10px; }}'
             if chev else "")
    check = f'image: url("{tick}");' if tick else ""
    return f"""
    /* Základ: barva textu všude; pozadí kreslí jen kontejnery, QLabel je průhledný,
       takže text vždy odpovídá panelu za ním (čitelnost v tmavém režimu). */
    QWidget {{ color: {t['text']}; }}
    QMainWindow, QDialog {{ background: {t['s0']}; }}
    QLabel {{ background: transparent; }}
    QLabel#hint {{ color: {t['muted']}; font-size: 11px; }}
    QLabel#dirty {{ color: {t['danger_fg']}; font-weight: bold; }}
    QLabel#notice {{ background: {t['attn_bg']}; color: {t['attn_fg']};
        padding: 4px; font-size: 11px; }}
    QLabel#groupTitle {{ color: {t['text']}; font-weight: 600; font-size: 17px;
        padding: 2px 0 6px 0; }}
    QToolTip {{ background: {t['s2']}; color: {t['text']}; border: 1px solid {t['border']}; }}

    /* Řídicí RF na kartě Průřez */
    QWidget#rfBand {{ background: {t['s1']}; border: 1px solid {t['border_strong']};
        border-radius: 3px; }}
    QWidget#rfBand[rf="ok"] {{ background: {t['ok_bg']}; border-color: {t['ok_border']}; }}
    QWidget#rfBand[rf="bad"] {{ background: {t['danger_bg']}; border-color: {t['danger_border']}; }}
    QLabel#rfValue {{ font-size: 20px; font-weight: bold; }}
    QLabel#rfValue[rf="ok"], QLabel#rfText[rf="ok"] {{ color: {t['ok_fg']}; }}
    QLabel#rfValue[rf="bad"], QLabel#rfText[rf="bad"] {{ color: {t['danger_fg']}; }}

    QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox, QAbstractSpinBox {{
        background: {t['s2']}; color: {t['text']};
        border: 1px solid {t['border_strong']}; border-radius: 3px;
        padding: 2px 7px; selection-background-color: {t['accent']};
        selection-color: {t['on_accent']};
    }}
    QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus,
    QDoubleSpinBox:focus, QComboBox:focus,
    QAbstractSpinBox:focus {{ border: 1px solid {t['accent']}; }}
    QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{
        color: {t['muted']}; background: {t['s1']}; border-color: {t['border']}; }}
    QComboBox {{ padding-right: 18px; }}
    QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right;
        width: 18px; border: none; background: transparent; }}
    {arrow}
    QComboBox QAbstractItemView {{
        background: {t['s2']}; color: {t['text']}; border: 1px solid {t['border']};
        selection-background-color: {t['accent_bg']}; selection-color: {t['accent_fg']};
    }}

    QPushButton {{
        background: {t['s2']}; color: {t['text']};
        border: 1px solid {t['border_strong']}; border-radius: 4px; padding: 4px 12px;
    }}
    QPushButton:hover {{ background: {t['s1']}; border-color: {t['accent']}; }}
    QPushButton:pressed {{ background: {t['accent_bg']}; }}
    QPushButton:disabled {{ color: {t['muted']}; border-color: {t['border']}; }}
    QPushButton#choice:checked {{ background: {t['accent_bg']}; color: {t['accent_fg']};
        border: 1px solid {t['accent']}; }}
    QPushButton#primary {{ background: {t['accent']}; color: {t['on_accent']}; border: none;
        font-weight: bold; padding: 6px 16px; }}
    QPushButton#primary:hover {{ background: {t['accent_fg']}; }}
    QPushButton#primary:disabled {{ background: {t['border']}; color: {t['muted']}; }}
    QProgressBar {{ background: {t['s2']}; color: {t['text']}; text-align: center;
        border: 1px solid {t['border_strong']}; border-radius: 3px; }}
    QProgressBar::chunk {{ background: {t['accent_bg']}; }}

    /* Oddělovače: seznam vs. tlačítka „+ Přidat" */
    QFrame#panelSep {{ background: {t['border']}; border: none; }}

    /* Karty: ploché, otevřenou značí čára pod názvem */
    QTabWidget::pane {{ border: none; border-top: 1px solid {t['border']}; }}
    QTabBar {{ qproperty-drawBase: 0; }}
    QTabBar::tab {{ background: transparent; color: {t['text2']}; padding: 6px 12px;
        border: none; border-bottom: 2px solid transparent; }}
    QTabBar::tab:selected {{ color: {t['accent_fg']}; border-bottom-color: {t['accent']}; }}
    QTabBar::tab:hover:!selected {{ color: {t['text']}; border-bottom-color: {t['border_strong']}; }}

    QTableWidget, QTableView, QTreeView, QListWidget {{
        background: {t['s0']}; alternate-background-color: {t['s0']};
        border: 1px solid {t['border']}; gridline-color: {t['border']};
        selection-background-color: {t['accent_bg']}; selection-color: {t['accent_fg']}; }}
    QTableWidget#resultTable {{ outline: 0; }}
    QTableWidget#resultTable::item {{ padding: 2px 5px; }}
    QTableWidget#resultTable::item:selected {{ background: {t['accent_bg']}; color: {t['accent_fg']}; }}
    QHeaderView::section {{ background: {t['s1']}; color: {t['text2']}; padding: 4px 8px;
        border: none; border-bottom: 1px solid {t['border']}; }}
    QTableCornerButton::section {{ background: {t['s1']}; border: none; }}

    QMenuBar {{ background: {t['shell']}; border-bottom: 1px solid {t['border']}; }}
    QMenuBar::item {{ background: transparent; padding: 5px 10px; }}
    QMenuBar::item:selected {{ background: {t['accent_bg']}; color: {t['accent_fg']}; }}
    QMenu {{ background: {t['s2']}; color: {t['text']}; border: 1px solid {t['border']}; }}
    QMenu::item {{ padding: 5px 22px; }}
    QMenu::item:selected {{ background: {t['accent_bg']}; color: {t['accent_fg']}; }}
    QMenu::item:disabled {{ color: {t['muted']}; }}
    QMenu::separator {{ height: 1px; background: {t['border']}; margin: 4px 8px; }}
    QStatusBar, QStatusBar QLabel {{ background: {t['shell']}; color: {t['text2']}; }}

    QGroupBox {{ border: none; border-top: 1px solid {t['border']}; margin-top: 10px;
        padding-top: 6px; }}
    QGroupBox::title {{ subcontrol-origin: margin; left: 0px; padding: 0 6px 0 0;
        color: {t['text']}; font-weight: 600; }}

    /* Sbalitelné sekce levého panelu */
    QToolButton#collapsibleHeader {{ background: {t['s1']}; border: none;
        border-top: 1px solid {t['border']}; font-weight: 600;
        text-align: left; padding: 5px 6px; margin-top: 3px; }}
    QToolButton#collapsibleHeader:hover {{ background: {t['accent_bg']}; }}

    QScrollArea {{ border: none; background: {t['s0']}; }}
    QSplitter::handle {{ background: {t['border']}; }}
    QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {t['border_strong']}; border-radius: 4px; min-height: 24px; }}
    QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover {{ background: {t['muted']}; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 0; }}
    QScrollBar::handle:horizontal {{ background: {t['border_strong']}; border-radius: 4px; min-width: 24px; }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

    QCheckBox, QRadioButton {{ background: transparent; spacing: 6px; }}
    QCheckBox:disabled, QRadioButton:disabled {{ color: {t['muted']}; }}
    QCheckBox::indicator, QRadioButton::indicator {{ width: 13px; height: 13px;
        border: 1px solid {t['muted']}; border-radius: 3px; background: {t['s2']}; }}
    QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: {t['accent']}; }}
    QCheckBox::indicator:checked {{ background: {t['accent']}; border-color: {t['accent']}; {check} }}
    QRadioButton::indicator {{ border-radius: 7px; }}
    QRadioButton::indicator:checked {{ background: {t['accent']}; border-color: {t['accent']}; }}
    QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{
        border-color: {t['border']}; background: {t['s1']}; }}
    QCheckBox::indicator:checked:disabled, QRadioButton::indicator:checked:disabled {{
        background: {t['muted']}; }}

    QFrame#supportRow {{ border: 1px solid {t['border_strong']}; border-radius: 3px; }}

    /* Levá ikonová lišta karet: vycentrovaná tlačítka + skupinové oddělovače */
    QFrame#card_rail {{ background: {t['s1']}; border: none;
        border-right: 1px solid {t['border']}; }}
    QScrollArea#card_rail_scroll {{ background: {t['s1']}; border: none; }}
    QToolButton#railBtn {{ background: transparent; border: none; padding: 0; }}
    QToolButton#railBtn:hover {{ background: {t['s2']}; }}
    QToolButton#railBtn:checked {{ background: {t['accent_bg']}; }}
    QFrame#railSep {{ background: {t['border_strong']}; border: none; }}
    """


def _apply_palette(app, theme: str) -> None:
    """Nastaví QPalette dle motivu – aby i nestylované plochy (pozadí karet,
    vstupní pole) měly správnou barvu (samotný QSS je neobarví)."""
    from PySide6.QtGui import QPalette, QColor
    t = tokens(theme)
    C = lambda h: QColor(h)
    p = QPalette()
    p.setColor(QPalette.Window, C(t["s0"]))
    p.setColor(QPalette.WindowText, C(t["text"]))
    p.setColor(QPalette.Base, C(t["s2"]))
    p.setColor(QPalette.AlternateBase, C(t["s1"]))
    p.setColor(QPalette.Text, C(t["text"]))
    p.setColor(QPalette.Button, C(t["s2"]))
    p.setColor(QPalette.ButtonText, C(t["text"]))
    p.setColor(QPalette.ToolTipBase, C(t["s2"]))
    p.setColor(QPalette.ToolTipText, C(t["text"]))
    p.setColor(QPalette.PlaceholderText, C(t["muted"]))
    p.setColor(QPalette.Highlight, C(t["accent"]))
    p.setColor(QPalette.HighlightedText, C(t["on_accent"]))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, C(t["muted"]))
    app.setPalette(p)


def apply_theme(app, theme: str) -> None:
    """Aplikuje paletu + QSS motivu na QApplication + zachová platnou velikost fontu."""
    if app is None:
        return
    _apply_palette(app, theme)
    app.setStyleSheet(build_qss(theme))
    font = app.font()
    if font.pointSize() <= 0:
        font.setPointSize(10)
    app.setFont(font)


# ── matplotlib „inženýrský" styl grafů (připraveno pro kartu grafů) ──────────
def chart_rc(theme: str) -> dict:
    """rcParams pro čistý technický vzhled (bez horní/pravé osy, ticky dovnitř,
    jemný major+minor grid). Barvy dle motivu."""
    t = tokens(theme)
    return {
        "axes.titlesize": 10.5, "axes.titlelocation": "left",
        "axes.titlecolor": t["text"], "axes.labelsize": 9.5,
        "axes.labelcolor": t["text2"], "axes.edgecolor": t["border_strong"],
        "axes.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
        "axes.axisbelow": True, "axes.facecolor": t["s2"],
        "figure.facecolor": t["s2"],
        "xtick.direction": "in", "ytick.direction": "in",
        "xtick.color": t["text2"], "ytick.color": t["text2"],
        "xtick.labelsize": 8.5, "ytick.labelsize": 8.5,
        "grid.color": t["border"], "legend.frameon": False, "legend.fontsize": 8.5,
        "lines.linewidth": 1.9, "text.color": t["text"],
    }
