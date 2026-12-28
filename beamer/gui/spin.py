"""Číselná pole bez šipek a bez reakce na kolečko myši.

Hodnota se mění výhradně ručním zápisem. Kolečko se ignoruje (a propadne
nadřazenému scrollu, takže panel lze rolovat).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtCore import QLocale
from PySide6.QtWidgets import QAbstractSpinBox, QComboBox, QDoubleSpinBox, QFormLayout, QSpinBox

from ..settings import SETTINGS, local


def with_unit(label: str, unit: str) -> str:
    """Popisek pole s jednotkou: „x:" + „mm" → „x [mm]:". Vlastní [..] popisku má přednost."""
    if not unit or "[" in label:
        return label
    return f"{label.removesuffix(':')} [{unit}]" + (":" if label.endswith(":") else "")


class UnitForm(QFormLayout):
    """Formulář, který jednotku pole (`field.unit`) připíše k jeho popisku."""

    def addRow(self, *args):
        if len(args) == 2 and isinstance(args[0], str):
            args = (with_unit(args[0], getattr(args[1], "unit", "")), args[1])
        super().addRow(*args)


class NoWheelDoubleSpinBox(QDoubleSpinBox):
    """Číslo s tečkou nebo čárkou podle Nastavení, ne podle Windows; napsat jde obojí."""
    unit = ""           # jednotka hodnoty; v poli se neukazuje, patří k popisku

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        locale = QLocale.c()
        locale.setNumberOptions(QLocale.OmitGroupSeparator)
        self.setLocale(locale)
        self.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.setFocusPolicy(Qt.StrongFocus)
        # hodnotu „commitneme" až na Enter / opuštění pole – jinak by každá
        # zadaná číslice (1, 10, 100…) spustila živý přepočet a editace by lagovala
        self.setKeyboardTracking(False)

    def wheelEvent(self, e):
        e.ignore()

    def validate(self, text, position):
        state, text, position = super().validate(text.replace(",", "."), position)
        # Qt vrácený text zapíše do pole, proto v něm musí být zvolený oddělovač
        return state, text.replace(".", ",") if SETTINGS.decimal_comma else text, position

    def textFromValue(self, value):
        return local(super().textFromValue(value))

    def refresh_text(self):
        """Vypíše hodnotu znovu po změně oddělovače v Nastavení."""
        self.setDecimals(self.decimals())

    def valueFromText(self, text):
        return super().valueFromText(text.replace(",", "."))


class NoWheelSpinBox(QSpinBox):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setKeyboardTracking(False)

    def wheelEvent(self, e):
        e.ignore()


class NoWheelComboBox(QComboBox):
    """Rozbalovací seznam, který nereaguje na kolečko myši. Rolování panelu tak
    nechtěně nemění vybranou hodnotu (materiál, PID, typ…) – kolečko propadne
    nadřazenému scrollu. Výběr jen kliknutím/klávesnicí."""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumWidth(64)     # jinak by dlouhá položka roztáhla úzký panel

    def wheelEvent(self, e):
        e.ignore()
