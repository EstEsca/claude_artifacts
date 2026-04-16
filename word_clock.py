#!/usr/bin/env python3
"""
Word Clock CUI
A terminal-based word clock with a letter grid and real-time animation.

Features:
  - 10x11 letter grid (Idea 1: grid-based word clock)
  - Active words highlighted with pulse animation (Idea 4: animation)
  - Cyan flash on newly activated words when the time changes
  - Real-time second counter in footer
  - 256-color support with 8-color fallback
  - 4 font sizes (← → keys), 6 color styles (↑ ↓ keys)
  - Debug time offset (q / w / r keys)

Controls:
  ← / →       : font size smaller / larger
  ↑ / ↓       : previous / next color style
  q / w       : debug time +1 min / -1 min
  r           : reset to real time
  x  or ESC  : quit
"""

import curses
import math
import time

# ── Grid ─────────────────────────────────────────────────────────────────────

GRID = [
    "ITLISASAMPM",   # row 0
    "ACQUARTERDC",   # row 1
    "TWENTYFIVEX",   # row 2
    "HALFSTENFTO",   # row 3
    "PASTERUNINE",   # row 4
    "ONESIXTHREE",   # row 5
    "FOURFIVETWO",   # row 6
    "EIGHTELEVEN",   # row 7
    "SEVENTWELVE",   # row 8
    "TENSEOCLOCK",   # row 9
]

# ── Word → cell positions ────────────────────────────────────────────────────

WORD_POSITIONS: dict[str, list[tuple[int, int]]] = {
    "IT":       [(0, 0), (0, 1)],
    "IS":       [(0, 3), (0, 4)],
    "QUARTER":  [(1, 2), (1, 3), (1, 4), (1, 5), (1, 6), (1, 7), (1, 8)],
    "TWENTY":   [(2, 0), (2, 1), (2, 2), (2, 3), (2, 4), (2, 5)],
    "FIVE_MIN": [(2, 6), (2, 7), (2, 8), (2, 9)],
    "HALF":     [(3, 0), (3, 1), (3, 2), (3, 3)],
    "TEN_MIN":  [(3, 5), (3, 6), (3, 7)],
    "TO":       [(3, 9), (3, 10)],
    "PAST":     [(4, 0), (4, 1), (4, 2), (4, 3)],
    "NINE":     [(4, 7), (4, 8), (4, 9), (4, 10)],
    "ONE":      [(5, 0), (5, 1), (5, 2)],
    "SIX":      [(5, 3), (5, 4), (5, 5)],
    "THREE":    [(5, 6), (5, 7), (5, 8), (5, 9), (5, 10)],
    "FOUR":     [(6, 0), (6, 1), (6, 2), (6, 3)],
    "FIVE_HR":  [(6, 4), (6, 5), (6, 6), (6, 7)],
    "TWO":      [(6, 8), (6, 9), (6, 10)],
    "EIGHT":    [(7, 0), (7, 1), (7, 2), (7, 3), (7, 4)],
    "ELEVEN":   [(7, 5), (7, 6), (7, 7), (7, 8), (7, 9), (7, 10)],
    "SEVEN":    [(8, 0), (8, 1), (8, 2), (8, 3), (8, 4)],
    "TWELVE":   [(8, 5), (8, 6), (8, 7), (8, 8), (8, 9), (8, 10)],
    "TEN_HR":   [(9, 0), (9, 1), (9, 2)],
    "OCLOCK":   [(9, 5), (9, 6), (9, 7), (9, 8), (9, 9), (9, 10)],
}

# ── Time → word mapping ──────────────────────────────────────────────────────

MINUTE_WORDS: dict[int, list[str]] = {
    0:  ["OCLOCK"],
    5:  ["FIVE_MIN", "PAST"],
    10: ["TEN_MIN", "PAST"],
    15: ["QUARTER", "PAST"],
    20: ["TWENTY", "PAST"],
    25: ["TWENTY", "FIVE_MIN", "PAST"],
    30: ["HALF", "PAST"],
    35: ["TWENTY", "FIVE_MIN", "TO"],
    40: ["TWENTY", "TO"],
    45: ["QUARTER", "TO"],
    50: ["TEN_MIN", "TO"],
    55: ["FIVE_MIN", "TO"],
}

HOUR_WORDS: dict[int, str] = {
    1: "ONE",   2: "TWO",    3: "THREE", 4: "FOUR",
    5: "FIVE_HR", 6: "SIX", 7: "SEVEN", 8: "EIGHT",
    9: "NINE", 10: "TEN_HR", 11: "ELEVEN", 12: "TWELVE",
}

# Human-readable word text (for sentence display)
WORD_TEXT: dict[str, str] = {
    "IT": "IT", "IS": "IS",
    "QUARTER": "QUARTER", "TWENTY": "TWENTY", "FIVE_MIN": "FIVE",
    "HALF": "HALF", "TEN_MIN": "TEN", "TO": "TO", "PAST": "PAST",
    "ONE": "ONE",   "TWO": "TWO",    "THREE": "THREE", "FOUR": "FOUR",
    "FIVE_HR": "FIVE", "SIX": "SIX", "SEVEN": "SEVEN", "EIGHT": "EIGHT",
    "NINE": "NINE", "TEN_HR": "TEN", "ELEVEN": "ELEVEN", "TWELVE": "TWELVE",
    "OCLOCK": "O'CLOCK",
}

SENTENCE_ORDER = [
    "IT", "IS",
    "HALF", "QUARTER", "TWENTY", "FIVE_MIN", "TEN_MIN",
    "PAST", "TO",
    "ONE", "TWO", "THREE", "FOUR", "FIVE_HR", "SIX",
    "SEVEN", "EIGHT", "NINE", "TEN_HR", "ELEVEN", "TWELVE",
    "OCLOCK",
]

# ── Font sizes ────────────────────────────────────────────────────────────────

# (cell_w, cell_h) — horizontal char spacing, vertical line spacing
SIZES      = [(2, 1), (3, 2), (5, 2), (7, 3)]
SIZE_NAMES = ["Compact", "Normal", "Large", "Huge"]
DEFAULT_SIZE_IDX = 1

# ── Color styles ──────────────────────────────────────────────────────────────

STYLE_NAMES = ["Classic", "Matrix", "Neon", "Rainbow", "Sunset", "Mono"]

# Rainbow: 16-step color wheel (terminal 256-color indices)
RAINBOW_COLORS = [196, 202, 208, 214, 220, 190, 154, 118, 82, 46, 48, 51, 45, 39, 27, 93]

# ── Color pair IDs ────────────────────────────────────────────────────────────

CP_ACTIVE   = 1   # bright yellow  – Classic active
CP_FLASH    = 2   # cyan           – newly activated flash (universal)
CP_INACTIVE = 3   # dark gray      – Classic / Rainbow / Mono inactive
CP_ACCENT   = 4   # cyan bold      – title / footer labels
CP_DIM      = 5   # very dark gray – help text

# Matrix
CP_MATRIX_A = 10  # bright green
CP_MATRIX_I = 11  # dark green

# Neon
CP_NEON_CYA = 12  # cyan
CP_NEON_MAG = 13  # magenta
CP_NEON_I   = 14  # dark indigo (inactive)

# Sunset
CP_SUNSET_I = 15  # dark red (inactive)
CP_SUNSET_0 = 16  # bright yellow  (top rows)
CP_SUNSET_1 = 17  # orange
CP_SUNSET_2 = 18  # dark orange
CP_SUNSET_3 = 19  # red            (bottom rows)

# Mono
CP_MONO_A   = 20  # white
CP_MONO_I   = 21  # dark gray (same as CP_INACTIVE visually)

# Rainbow: pairs 30–45 (16 colours)
CP_RAINBOW_BASE = 30


def setup_colors() -> None:
    curses.start_color()
    curses.use_default_colors()
    if curses.COLORS >= 256:
        # Classic
        curses.init_pair(CP_ACTIVE,    220, -1)   # bright yellow
        curses.init_pair(CP_FLASH,      51, -1)   # cyan
        curses.init_pair(CP_INACTIVE,  238, -1)   # dark gray
        curses.init_pair(CP_ACCENT,     51, -1)   # cyan
        curses.init_pair(CP_DIM,       236, -1)   # very dark gray
        # Matrix
        curses.init_pair(CP_MATRIX_A,   46, -1)   # bright green
        curses.init_pair(CP_MATRIX_I,   22, -1)   # dark green
        # Neon
        curses.init_pair(CP_NEON_CYA,   51, -1)   # cyan
        curses.init_pair(CP_NEON_MAG,  201, -1)   # magenta
        curses.init_pair(CP_NEON_I,     17, -1)   # dark indigo
        # Sunset
        curses.init_pair(CP_SUNSET_I,   52, -1)   # dark red
        curses.init_pair(CP_SUNSET_0,  226, -1)   # bright yellow
        curses.init_pair(CP_SUNSET_1,  214, -1)   # orange
        curses.init_pair(CP_SUNSET_2,  202, -1)   # dark orange
        curses.init_pair(CP_SUNSET_3,  196, -1)   # red
        # Mono
        curses.init_pair(CP_MONO_A,    231, -1)   # white
        curses.init_pair(CP_MONO_I,    238, -1)   # dark gray
        # Rainbow (16 pairs)
        for i, fg in enumerate(RAINBOW_COLORS):
            curses.init_pair(CP_RAINBOW_BASE + i, fg, -1)
    else:
        curses.init_pair(CP_ACTIVE,   curses.COLOR_YELLOW,  curses.COLOR_BLACK)
        curses.init_pair(CP_FLASH,    curses.COLOR_CYAN,    curses.COLOR_BLACK)
        curses.init_pair(CP_INACTIVE, curses.COLOR_BLUE,    curses.COLOR_BLACK)
        curses.init_pair(CP_ACCENT,   curses.COLOR_CYAN,    curses.COLOR_BLACK)
        curses.init_pair(CP_DIM,      curses.COLOR_BLACK,   curses.COLOR_BLACK)
        curses.init_pair(CP_MATRIX_A, curses.COLOR_GREEN,   curses.COLOR_BLACK)
        curses.init_pair(CP_MATRIX_I, curses.COLOR_GREEN,   curses.COLOR_BLACK)
        curses.init_pair(CP_NEON_CYA, curses.COLOR_CYAN,    curses.COLOR_BLACK)
        curses.init_pair(CP_NEON_MAG, curses.COLOR_MAGENTA, curses.COLOR_BLACK)
        curses.init_pair(CP_NEON_I,   curses.COLOR_BLUE,    curses.COLOR_BLACK)
        curses.init_pair(CP_SUNSET_I, curses.COLOR_RED,     curses.COLOR_BLACK)
        curses.init_pair(CP_SUNSET_0, curses.COLOR_YELLOW,  curses.COLOR_BLACK)
        curses.init_pair(CP_SUNSET_1, curses.COLOR_YELLOW,  curses.COLOR_BLACK)
        curses.init_pair(CP_SUNSET_2, curses.COLOR_RED,     curses.COLOR_BLACK)
        curses.init_pair(CP_SUNSET_3, curses.COLOR_RED,     curses.COLOR_BLACK)
        curses.init_pair(CP_MONO_A,   curses.COLOR_WHITE,   curses.COLOR_BLACK)
        curses.init_pair(CP_MONO_I,   curses.COLOR_BLACK,   curses.COLOR_BLACK)
        _fallback_rainbow = [
            curses.COLOR_RED, curses.COLOR_YELLOW, curses.COLOR_GREEN,
            curses.COLOR_CYAN, curses.COLOR_BLUE, curses.COLOR_MAGENTA,
        ]
        for i in range(16):
            fg = _fallback_rainbow[i % len(_fallback_rainbow)]
            curses.init_pair(CP_RAINBOW_BASE + i, fg, curses.COLOR_BLACK)


# ── Helpers ───────────────────────────────────────────────────────────────────

def get_display_time(time_offset: int) -> tuple[int, int]:
    """Return (hour, minute) adjusted by time_offset minutes."""
    t = time.localtime()
    total = t.tm_hour * 60 + t.tm_min + time_offset
    total = total % 1440   # wrap around 24-hour day
    return total // 60, total % 60


def cell_active_attr(
    style: int, ri: int, ci: int, frame: int, pulse_bold: bool
) -> int:
    """Return curses attribute for an *active* cell given the current style."""
    if style == 0:   # Classic — yellow, pulse
        pair = curses.color_pair(CP_ACTIVE)
        return pair | curses.A_BOLD if pulse_bold else pair
    elif style == 1:   # Matrix — green, pulse
        pair = curses.color_pair(CP_MATRIX_A)
        return pair | curses.A_BOLD if pulse_bold else pair
    elif style == 2:   # Neon — cyan/magenta by column, always bold
        cp = CP_NEON_CYA if ci % 2 == 0 else CP_NEON_MAG
        return curses.color_pair(cp) | curses.A_BOLD
    elif style == 3:   # Rainbow — scrolling color wheel
        idx = (ci + frame // 3) % 16
        return curses.color_pair(CP_RAINBOW_BASE + idx) | curses.A_BOLD
    elif style == 4:   # Sunset — row-based gradient
        step = min(ri * 4 // len(GRID), 3)
        pair = curses.color_pair(CP_SUNSET_0 + step)
        return pair | curses.A_BOLD if pulse_bold else pair
    else:              # Mono — white, pulse
        pair = curses.color_pair(CP_MONO_A)
        return pair | curses.A_BOLD if pulse_bold else pair


def cell_inactive_attr(style: int) -> int:
    """Return curses attribute for an *inactive* cell given the current style."""
    if style == 1:
        return curses.color_pair(CP_MATRIX_I)
    elif style == 2:
        return curses.color_pair(CP_NEON_I)
    elif style == 4:
        return curses.color_pair(CP_SUNSET_I)
    else:
        return curses.color_pair(CP_INACTIVE)


def get_active_words(hour: int, minute: int) -> set[str]:
    words = {"IT", "IS"}
    m = (minute // 5) * 5
    words.update(MINUTE_WORDS[m])
    h = hour % 12
    if m >= 35:
        h = (hour + 1) % 12
    if h == 0:
        h = 12
    words.add(HOUR_WORDS[h])
    return words


def words_to_cells(words: set[str]) -> set[tuple[int, int]]:
    cells: set[tuple[int, int]] = set()
    for w in words:
        cells.update(WORD_POSITIONS[w])
    return cells


def build_sentence(words: set[str]) -> str:
    parts = [WORD_TEXT[w] for w in SENTENCE_ORDER if w in words]
    return " ".join(parts)


def draw(
    stdscr,
    frame: int,
    size_idx: int,
    style_idx: int,
    time_offset: int,
    last_words: set[str],
    new_cells: set[tuple[int, int]],
    change_frame: int,
) -> tuple[set[str], set[tuple[int, int]], int]:

    disp_h, disp_m = get_display_time(time_offset)
    active_words = get_active_words(disp_h, disp_m)

    # Detect word-set change → record new cells for flash effect
    if active_words != last_words:
        new_cells = words_to_cells(active_words) - words_to_cells(last_words)
        change_frame = frame
        last_words = active_words

    active_cells = words_to_cells(active_words)
    flash_age    = frame - change_frame
    flash_active = flash_age < 12            # ≈ 1.2 s flash window

    # Pulse: gentle sine wave, period ≈ 3 s at 100 ms/frame
    pulse      = 0.5 + 0.5 * math.sin(frame * math.pi / 15)
    pulse_bold = pulse > 0.55

    h, w = stdscr.getmaxyx()

    CELL_W, CELL_H = SIZES[size_idx]
    grid_w = len(GRID[0]) * CELL_W - (CELL_W - 1)
    grid_h = len(GRID) * CELL_H - (CELL_H - 1)
    gy = max(3, (h - grid_h) // 2)
    gx = max(2, (w - grid_w) // 2)

    stdscr.erase()

    # ── Title ────────────────────────────────────────────────────────────────
    title = "[ W O R D   C L O C K ]"
    try:
        stdscr.addstr(1, max(0, (w - len(title)) // 2), title,
                      curses.color_pair(CP_ACCENT) | curses.A_BOLD)
    except curses.error:
        pass

    # ── Minimum size guard ───────────────────────────────────────────────────
    min_w = grid_w + 4
    min_h = grid_h + 6
    if h < min_h or w < min_w:
        msg = f"Terminal too small (need {min_w}x{min_h}, got {w}x{h})"
        try:
            stdscr.addstr(3, 2, msg, curses.color_pair(CP_ACTIVE) | curses.A_BOLD)
        except curses.error:
            pass
        stdscr.refresh()
        return last_words, new_cells, change_frame

    # ── Letter grid ──────────────────────────────────────────────────────────
    for ri, row_str in enumerate(GRID):
        y = gy + ri * CELL_H
        if y >= h - 3:
            break
        for ci, ch in enumerate(row_str):
            x = gx + ci * CELL_W
            if x >= w - 1:
                break
            pos = (ri, ci)
            is_active = pos in active_cells
            is_new    = pos in new_cells

            if is_active:
                if flash_active and is_new:
                    attr = curses.color_pair(CP_FLASH) | curses.A_BOLD
                else:
                    attr = cell_active_attr(style_idx, ri, ci, frame, pulse_bold)
            else:
                attr = cell_inactive_attr(style_idx)

            try:
                stdscr.addch(y, x, ch, attr)
            except curses.error:
                pass

    # ── Sentence strip ───────────────────────────────────────────────────────
    sentence = build_sentence(active_words)
    try:
        sx = max(0, (w - len(sentence)) // 2)
        sy = gy + (len(GRID) - 1) * CELL_H + 1
        if sy < h - 3:
            stdscr.addstr(sy, sx, sentence, curses.color_pair(CP_ACCENT))
    except curses.error:
        pass

    # ── Footer ───────────────────────────────────────────────────────────────
    t_real = time.localtime()
    time_str = time.strftime("  %Y-%m-%d  %H:%M:%S  ", t_real)
    if time_offset != 0:
        sign = "+" if time_offset > 0 else ""
        time_str = time_str.rstrip() + f"  [{sign}{time_offset}m]  "

    help_str = (
        f"\u2190\u2192 Size: {SIZE_NAMES[size_idx]}  |  "
        f"\u2191\u2193 Style: {STYLE_NAMES[style_idx]}  |  "
        "q/w: time \u00b11m  r: reset  |  x: quit"
    )
    try:
        stdscr.addstr(h - 2, max(0, (w - len(time_str)) // 2),
                      time_str, curses.color_pair(CP_ACCENT))
        stdscr.addstr(h - 1, max(0, (w - len(help_str)) // 2),
                      help_str, curses.color_pair(CP_DIM))
    except curses.error:
        pass

    stdscr.refresh()
    return last_words, new_cells, change_frame


def main(stdscr) -> None:
    curses.curs_set(0)
    stdscr.nodelay(True)
    stdscr.timeout(100)   # 100 ms → smooth animation, low CPU
    setup_colors()

    frame = 0
    last_words:  set[str]            = set()
    new_cells:   set[tuple[int, int]] = set()
    change_frame = -100   # large negative → no flash on startup

    size_idx    = DEFAULT_SIZE_IDX
    style_idx   = 0
    time_offset = 0   # minutes offset from real time (debug)

    while True:
        last_words, new_cells, change_frame = draw(
            stdscr, frame, size_idx, style_idx, time_offset,
            last_words, new_cells, change_frame,
        )
        frame += 1

        key = stdscr.getch()
        if key in (ord("x"), ord("X"), 27):          # x / X / ESC → quit
            break
        elif key == ord("q"):                         # +1 min (debug)
            time_offset += 1
        elif key == ord("Q"):                         # −1 min (debug, shift-q)
            time_offset -= 1
        elif key == ord("w") or key == ord("W"):      # −1 min (debug)
            time_offset -= 1
        elif key == ord("r") or key == ord("R"):      # reset to real time
            time_offset = 0
        elif key == curses.KEY_RIGHT:                 # font size +
            size_idx = min(size_idx + 1, len(SIZES) - 1)
        elif key == curses.KEY_LEFT:                  # font size −
            size_idx = max(size_idx - 1, 0)
        elif key == curses.KEY_DOWN:                  # next style
            style_idx = (style_idx + 1) % len(STYLE_NAMES)
        elif key == curses.KEY_UP:                    # prev style
            style_idx = (style_idx - 1) % len(STYLE_NAMES)


if __name__ == "__main__":
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        pass
