"""Popisky schématu nosníku: řádky nad a pod nosníkem, které se nepřekrývají.

Kreslení schématu popisky jen ohlásí (`add`, `add_segment`). Rozmístí je až
`arrange`, protože jejich šířka v mm závisí na velikosti okna."""
from __future__ import annotations

DRAW = 21.0             # výška kresby nad a pod osou nosníku (jednotky osy z)
FONT = 7.0
ROW = 11.5              # výška řádku popisků [pt]
MIN_DRAW = 72.0         # nejmenší výška samotné kresby [pt]
GAP = 5.0               # mezera mezi popisky [pt]
MAX_ROWS = 6


_CODES = {"point_force": "F", "distributed": "q", "moment": "M", "torsion": "T"}


def load_codes(loads) -> dict:
    """Označení zatížení ve schématu i v seznamu vlevo: id objektu → „F1", „q2"…
    Čísluje všechna zatížení, takže se přepnutím kombinace nemění."""
    counts, codes = {}, {}
    for load in loads:
        letter = _CODES.get(load.type)
        if letter:
            counts[letter] = counts.get(letter, 0) + 1
            codes[id(load)] = f"{letter}{counts[letter]}"
    return codes


def place_rows(centers, widths, left, right, gap, reach):
    """Rozdělí popisky do řádků. `centers` jsou vzestupně seřazená místa, výsledek
    je [(řádek, střed)]. Použije nejméně řádků, při kterých se žádný popisek
    neposune o víc než `reach`."""
    best = None
    for count in range(1, MAX_ROWS + 1):
        ends = [left - gap] * count
        rows = [[] for _ in range(count)]
        for i, (c, w) in enumerate(zip(centers, widths)):
            wanted = max(left, min(c - w / 2, right - w))
            starts = [max(wanted, end + gap) for end in ends]
            row = min(range(count), key=lambda r: (starts[r] - wanted, r))
            rows[row].append([i, starts[row]])
            ends[row] = starts[row] + w
        # co přeteklo vpravo, odsune předchozí popisky doleva
        for row in rows:
            limit = right
            for item in reversed(row):
                item[1] = min(item[1], limit - widths[item[0]])
                limit = item[1] - gap
        placed = [None] * len(centers)
        for r, row in enumerate(rows):
            for i, start in row:
                placed[i] = (r, start + widths[i] / 2)
        shift = max((abs(p[1] - max(left + w / 2, min(c, right - w / 2)))
                     for p, c, w in zip(placed, centers, widths)), default=0.0)
        if best is None or shift < best[0]:
            best = (shift, placed)
        if shift <= reach:
            break
    return best[1]


class SchemaLabels:
    def __init__(self, ax, panel):
        self.ax, self.panel = ax, panel
        self.items = {"above": [], "below": []}
        self.segments = []

    def add(self, side, x, y, text, color, short=None, bold=False):
        """Popisek místa (x, y); `side` = "above" | "below". `short` se použije,
        když se plné popisky do výšky okna nevejdou."""
        line, = self.ax.plot([x, x], [y, y], color=color, lw=0.7, alpha=0.6, zorder=4)
        label = self.ax.text(x, y, text, ha="center", va="center", fontsize=FONT,
                             color=color, fontweight="bold" if bold else "normal", zorder=6,
                             bbox=dict(boxstyle="square,pad=0.1", fc=self.panel, ec="none"))
        self.items[side].append((x, y, label, line, (text, short or text)))

    def add_segment(self, x1, x2, variants, color):
        """Popis úseku; z `variants` (od nejdelší) se použije první, která se vejde."""
        label = self.ax.text((x1 + x2) / 2, DRAW, variants[0], ha="center", va="center",
                             fontsize=6.5, color=color, zorder=5)
        self.segments.append((x1, x2, variants, label))

    def arrange(self, figure, renderer, height_pt) -> float:
        """Rozmístí popisky a rozsah osy z. Vrátí výšku os, kterou potřebují [pt]."""
        ax, pt = self.ax, figure.dpi / 72.0
        box = ax.get_window_extent(renderer)
        lo, hi = ax.get_xlim()
        per_px = (hi - lo) / max(box.width, 1.0)
        needed = self._rows(renderer, 0, lo, hi, per_px, pt)[2]
        full = needed <= height_pt + 2.0
        placed, (top, bottom), _ = self._rows(renderer, 0 if full else 1, lo, hi, per_px, pt)
        unit = 2 * DRAW / max(height_pt - top - bottom, 0.5 * MIN_DRAW)    # jednotky na 1 pt
        ax.set_ylim(-DRAW - bottom * unit, DRAW + top * unit)

        for side, sign in (("above", 1), ("below", -1)):
            for (x, y, label, line, _), ((row, center), width) in zip(self.items[side], placed[side]):
                level = sign * (DRAW + (row + 0.5) * ROW * unit)
                label.set_position((center, level))
                inner = max(0.0, width / 2 - 3 * pt * per_px)
                foot = max(center - inner, min(x, center + inner))
                line.set_data([x, x, foot], [y, sign * DRAW * 0.97, level])
        for x1, x2, variants, label in self.segments:
            label.set_position(((x1 + x2) / 2, DRAW + top * unit - 0.5 * ROW * unit))
            for text in (*variants, ""):        # do úzkého úseku se nevejde nic
                label.set_text(text)
                if label.get_window_extent(renderer).width * per_px <= (x2 - x1) * 0.94:
                    break
        return needed

    def _rows(self, renderer, variant, lo, hi, per_px, pt):
        """Řádky pro plné (0) nebo krátké (1) popisky: (místa, výšky pásů, výška os) [pt]."""
        placed = {}
        for side, items in self.items.items():
            for item in items:
                item[2].set_text(item[4][variant])
            items.sort(key=lambda t: t[0])
            widths = [t[2].get_window_extent(renderer).width * per_px for t in items]
            spots = place_rows([t[0] for t in items], widths, lo, hi,
                               GAP * pt * per_px, 70 * pt * per_px)
            placed[side] = [(spot, w) for spot, w in zip(spots, widths)]
        rows = {side: 1 + max((s[0] for s, _ in p), default=-1) for side, p in placed.items()}
        top = (rows["above"] + bool(self.segments)) * ROW
        bottom = rows["below"] * ROW
        return placed, (top, bottom), MIN_DRAW + top + bottom
