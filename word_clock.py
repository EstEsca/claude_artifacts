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

Controls: Q or ESC to quit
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

# Color pair IDs
CP_ACTIVE   = 1   # bright yellow  – currently lit words
CP_FLASH    = 2   # cyan           – newly activated words (flash)
CP_INACTIVE = 3   # dark gray      – background letters
CP_ACCENT   = 4   # cyan bold      – title / footer labels
CP_DIM      = 5   # very dark gray – help text


def setup_colors() -> None:
    curses.start_color()
    curses.use_default_colors()
    if curses.COLORS >= 256:
        curses.init_pair(CP_ACTIVE,   220, -1)   # bright yellow
        curses.init_pair(CP_FLASH,     51, -1)   # cyan
        curses.init_pair(CP_INACTIVE, 238, -1)   # dark gray
        curses.init_pair(CP_ACCENT,    51, -1)   # cyan
        curses.init_pair(CP_DIM,      236, -1)   # very dark gray
    else:
        curses.init_pair(CP_ACTIVE,   curses.COLOR_YELLOW, curses.COLOR_BLACK)
        curses.init_pair(CP_FLASH,    curses.COLOR_CYAN,   curses.COLOR_BLACK)
        curses.init_pair(CP_INACTIVE, curses.COLOR_BLUE,   curses.COLOR_BLACK)
        curses.init_pair(CP_ACCENT,   curses.COLOR_CYAN,   curses.COLOR_BLACK)
        curses.init_pair(CP_DIM,      curses.COLOR_BLACK,  curses.COLOR_BLACK)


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
    last_words: set[str],
    new_cells: set[tuple[int, int]],
    change_frame: int,
) -> tuple[set[str], set[tuple[int, int]], int]:

    t = time.localtime()
    active_words = get_active_words(t.tm_hour, t.tm_min)

    # Detect minute-boundary change → record new cells for flash effect
    if active_words != last_words:
        new_cells = words_to_cells(active_words) - words_to_cells(last_words)
        change_frame = frame
        last_words = active_words

    active_cells = words_to_cells(active_words)
    flash_age = frame - change_frame        # frames since last change
    flash_active = flash_age < 12           # flash window ≈ 1.2 s

    # Pulse: gentle sine wave, period ≈ 3 s at 100 ms/frame
    pulse = 0.5 + 0.5 * math.sin(frame * math.pi / 15)

    h, w = stdscr.getmaxyx()

    # Grid geometry: 3-char cell width, 2-line row spacing
    CELL_W, CELL_H = 3, 2
    grid_w = len(GRID[0]) * CELL_W - 2   # 31 chars
    grid_h = len(GRID) * CELL_H - 1      # 19 lines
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
    if h < 22 or w < 36:
        msg = f"Terminal too small (need 36x22, got {w}x{h})"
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
                    # Cyan flash for newly lit cells
                    attr = curses.color_pair(CP_FLASH) | curses.A_BOLD
                elif pulse > 0.55:
                    attr = curses.color_pair(CP_ACTIVE) | curses.A_BOLD
                else:
                    attr = curses.color_pair(CP_ACTIVE)
            else:
                attr = curses.color_pair(CP_INACTIVE)

            try:
                stdscr.addch(y, x, ch, attr)
            except curses.error:
                pass

    # ── Sentence strip ───────────────────────────────────────────────────────
    sentence = build_sentence(active_words)
    try:
        sx = max(0, (w - len(sentence)) // 2)
        sy = gy + len(GRID) * CELL_H
        if sy < h - 2:
            stdscr.addstr(sy, sx, sentence,
                          curses.color_pair(CP_ACCENT))
    except curses.error:
        pass

    # ── Footer ───────────────────────────────────────────────────────────────
    time_str = time.strftime("  %Y-%m-%d  %H:%M:%S  ", t)
    help_str = "Q / ESC : quit"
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
    last_words: set[str] = set()
    new_cells: set[tuple[int, int]] = set()
    change_frame = -100   # large negative → no flash on startup

    while True:
        last_words, new_cells, change_frame = draw(
            stdscr, frame, last_words, new_cells, change_frame
        )
        frame += 1

        key = stdscr.getch()
        if key in (ord("q"), ord("Q"), 27):   # q, Q, or ESC
            break


if __name__ == "__main__":
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        pass
