#!/usr/bin/env python3
"""
Word Clock CUI
A terminal-based word clock with a letter grid and real-time animation.

Features:
  - 10x11 English / 9x9 Korean letter grid
  - Active words highlighted with pulse animation
  - Cyan flash on newly activated words when the time changes
  - Real-time second counter in footer
  - 256-color support with 8-color fallback
  - 4 font sizes (← → keys), 6 color styles (↑ ↓ keys)
  - Language toggle: English ↔ 한국어 (l key)
  - Debug time offset (q / w / r keys)

Controls:
  ← / →       : font size smaller / larger
  ↑ / ↓       : previous / next color style
  l           : toggle English / 한국어
  q / w       : debug time +1 min / -1 min
  r           : reset to real time
  x  or ESC  : quit
"""

import curses
import math
import time
import unicodedata
from dataclasses import dataclass
from typing import Callable

# ── Language config ───────────────────────────────────────────────────────────

@dataclass
class LanguageConfig:
    name: str
    grid: list[str]
    word_positions: dict[str, list[tuple[int, int]]]
    minute_words: dict[int, list[str]]
    hour_words: dict[int, str]
    word_text: dict[str, str]
    sentence_order: list[str]
    get_active_fn: Callable[[int, int], "set[str]"]
    is_wide: bool       # True = wide (한글) chars → addstr, grid_w+1
    min_size_idx: int   # minimum size index (Korean needs CELL_W ≥ 3)
    title: str

# ── English grid ──────────────────────────────────────────────────────────────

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

# ── Korean grid ───────────────────────────────────────────────────────────────
#
# 9 rows × 9 cols. Rows 0-3 carry all functional syllables; rows 4-8 are filler.
#
# Row 0: 지(0) 금(1) 은(2) 오(3) 전(4) 후(5) 낮(6) 밤(7) 저(8)
# Row 1: 한(0) 두(1) 세(2) 네(3) 다(4) 여(5) 섯(6) 덟(7) 시(8)
# Row 2: 일(0) 곱(1) 아(2) 홉(3) 열(4) 이(5) 삼(6) 사(7) 봄(8)
# Row 3: 정(0) 각(1) 반(2) 분(3) 오(4) 십(5) 오(6) 여(7) 름(8)
#                                  ↑오₁             ↑오₂

GRID_KO = [
    "지금은오전후낮밤저",   # row 0
    "한두세네다여섯덟시",   # row 1
    "일곱아홉열이삼사봄",   # row 2
    "정각반분오십오여름",   # row 3
    "가을겨울봄비바람눈",   # row 4  (filler)
    "하늘구름해달별빛길",   # row 5  (filler)
    "강산바다숲꽃새풀잎",   # row 6  (filler)
    "노래춤빛색향기사랑",   # row 7  (filler)
    "꿈희망기쁨소원행복",   # row 8  (filler)
]

WORD_POSITIONS_KO: dict[str, list[tuple[int, int]]] = {
    # Always-on prefix
    "IT_KO":     [(0, 0), (0, 1), (0, 2)],          # 지금은

    # AM / PM — 오 at (0,3) is shared anchor; 오전 and 오후 are mutually exclusive
    "AM":        [(0, 3), (0, 4)],                    # 오전
    "PM":        [(0, 3), (0, 5)],                    # 오후

    # Hours (native Korean numerals)
    "HR_1":  [(1, 0)],                                # 한
    "HR_2":  [(1, 1)],                                # 두
    "HR_3":  [(1, 2)],                                # 세
    "HR_4":  [(1, 3)],                                # 네
    "HR_5":  [(1, 4), (1, 6)],                        # 다섯  (다·섯 non-adjacent: 여 between)
    "HR_6":  [(1, 5), (1, 6)],                        # 여섯
    "HR_7":  [(2, 0), (2, 1)],                        # 일곱
    "HR_8":  [(1, 5), (1, 7)],                        # 여덟  (여·덟 non-adjacent: 섯 between)
    "HR_9":  [(2, 2), (2, 3)],                        # 아홉
    "HR_10": [(2, 4)],                                # 열
    "HR_11": [(2, 4), (1, 0)],                        # 열한  (열 shared with HR_10; 한 with HR_1)
    "HR_12": [(2, 4), (1, 1)],                        # 열두  (열 shared with HR_10; 두 with HR_2)
    "SI":    [(1, 8)],                                # 시 (always-on with hour)

    # Minutes
    "JEONG_GAK": [(3, 0), (3, 1)],                   # 정각    (0분; 분 suppressed)
    "BAN":        [(3, 2)],                            # 반      (30분; 분 suppressed)
    "BUN":        [(3, 3)],                            # 분      (suppressed for 정각 and 반)
    "MIN_5":      [(3, 4)],                            # 오₁    (5분)
    "MIN_10":     [(3, 5)],                            # 십
    "MIN_15":     [(3, 5), (3, 6)],                   # 십오
    "MIN_20":     [(2, 5), (3, 5)],                   # 이십   (이 above 십)
    "MIN_25":     [(2, 5), (3, 5), (3, 6)],           # 이십오
    "MIN_35":     [(2, 6), (3, 5), (3, 6)],           # 삼십오
    "MIN_40":     [(2, 7), (3, 5)],                   # 사십
    "MIN_45":     [(2, 7), (3, 5), (3, 6)],           # 사십오
    "MIN_50":     [(3, 4), (3, 5)],                   # 오십   (오₁십, adjacent)
    "MIN_55":     [(3, 4), (3, 5), (3, 6)],           # 오십오 (오₁십오₂, adjacent)
}

MINUTE_WORDS_KO: dict[int, list[str]] = {
    0:  ["JEONG_GAK"],
    5:  ["MIN_5",  "BUN"],
    10: ["MIN_10", "BUN"],
    15: ["MIN_15", "BUN"],
    20: ["MIN_20", "BUN"],
    25: ["MIN_25", "BUN"],
    30: ["BAN"],
    35: ["MIN_35", "BUN"],
    40: ["MIN_40", "BUN"],
    45: ["MIN_45", "BUN"],
    50: ["MIN_50", "BUN"],
    55: ["MIN_55", "BUN"],
}

HOUR_WORDS_KO: dict[int, str] = {
    1: "HR_1", 2: "HR_2",  3: "HR_3",  4: "HR_4",
    5: "HR_5", 6: "HR_6",  7: "HR_7",  8: "HR_8",
    9: "HR_9", 10: "HR_10", 11: "HR_11", 12: "HR_12",
}

WORD_TEXT_KO: dict[str, str] = {
    "IT_KO": "지금은",
    "AM": "오전", "PM": "오후",
    "HR_1": "한",   "HR_2": "두",   "HR_3": "세",   "HR_4": "네",
    "HR_5": "다섯", "HR_6": "여섯", "HR_7": "일곱", "HR_8": "여덟",
    "HR_9": "아홉", "HR_10": "열",  "HR_11": "열한", "HR_12": "열두",
    "SI": "시",
    "JEONG_GAK": "정각",
    "BAN": "반", "BUN": "분",
    "MIN_5":  "오",    "MIN_10": "십",
    "MIN_15": "십오",  "MIN_20": "이십",   "MIN_25": "이십오",
    "MIN_35": "삼십오", "MIN_40": "사십",  "MIN_45": "사십오",
    "MIN_50": "오십",  "MIN_55": "오십오",
}

SENTENCE_ORDER_KO = [
    "IT_KO", "AM", "PM",
    "HR_1", "HR_2", "HR_3", "HR_4", "HR_5", "HR_6",
    "HR_7", "HR_8", "HR_9", "HR_10", "HR_11", "HR_12",
    "SI",
    "JEONG_GAK",
    "MIN_5", "MIN_10", "MIN_15", "MIN_20", "MIN_25",
    "MIN_35", "MIN_40", "MIN_45", "MIN_50", "MIN_55",
    "BAN", "BUN",
]

# ── Font sizes ────────────────────────────────────────────────────────────────

SIZES      = [(2, 1), (3, 2), (5, 2), (7, 3)]
SIZE_NAMES = ["Compact", "Normal", "Large", "Huge"]
DEFAULT_SIZE_IDX = 1

# ── Color styles ──────────────────────────────────────────────────────────────

STYLE_NAMES = ["Classic", "Matrix", "Neon", "Rainbow", "Sunset", "Mono"]

RAINBOW_COLORS = [196, 202, 208, 214, 220, 190, 154, 118, 82, 46, 48, 51, 45, 39, 27, 93]

# ── Color pair IDs ────────────────────────────────────────────────────────────

CP_ACTIVE   = 1
CP_FLASH    = 2
CP_INACTIVE = 3
CP_ACCENT   = 4
CP_DIM      = 5

CP_MATRIX_A = 10
CP_MATRIX_I = 11

CP_NEON_CYA = 12
CP_NEON_MAG = 13
CP_NEON_I   = 14

CP_SUNSET_I = 15
CP_SUNSET_0 = 16
CP_SUNSET_1 = 17
CP_SUNSET_2 = 18
CP_SUNSET_3 = 19

CP_MONO_A   = 20
CP_MONO_I   = 21

CP_RAINBOW_BASE = 30


def setup_colors() -> None:
    curses.start_color()
    curses.use_default_colors()
    if curses.COLORS >= 256:
        curses.init_pair(CP_ACTIVE,    220, -1)
        curses.init_pair(CP_FLASH,      51, -1)
        curses.init_pair(CP_INACTIVE,  238, -1)
        curses.init_pair(CP_ACCENT,     51, -1)
        curses.init_pair(CP_DIM,       236, -1)
        curses.init_pair(CP_MATRIX_A,   46, -1)
        curses.init_pair(CP_MATRIX_I,   22, -1)
        curses.init_pair(CP_NEON_CYA,   51, -1)
        curses.init_pair(CP_NEON_MAG,  201, -1)
        curses.init_pair(CP_NEON_I,     17, -1)
        curses.init_pair(CP_SUNSET_I,   52, -1)
        curses.init_pair(CP_SUNSET_0,  226, -1)
        curses.init_pair(CP_SUNSET_1,  214, -1)
        curses.init_pair(CP_SUNSET_2,  202, -1)
        curses.init_pair(CP_SUNSET_3,  196, -1)
        curses.init_pair(CP_MONO_A,    231, -1)
        curses.init_pair(CP_MONO_I,    238, -1)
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
        _fb = [
            curses.COLOR_RED, curses.COLOR_YELLOW, curses.COLOR_GREEN,
            curses.COLOR_CYAN, curses.COLOR_BLUE,  curses.COLOR_MAGENTA,
        ]
        for i in range(16):
            curses.init_pair(CP_RAINBOW_BASE + i, _fb[i % len(_fb)], curses.COLOR_BLACK)


# ── Helpers ───────────────────────────────────────────────────────────────────

def display_width(s: str) -> int:
    """Terminal column width of a string (wide chars count as 2)."""
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in s)


def get_display_time(time_offset: int) -> tuple[int, int]:
    t = time.localtime()
    total = t.tm_hour * 60 + t.tm_min + time_offset
    return (total % 1440) // 60, (total % 1440) % 60


def get_active_words(hour: int, minute: int) -> set[str]:
    words: set[str] = {"IT", "IS"}
    m = (minute // 5) * 5
    words.update(MINUTE_WORDS[m])
    h = hour % 12
    if m >= 35:
        h = (hour + 1) % 12
    if h == 0:
        h = 12
    words.add(HOUR_WORDS[h])
    return words


def get_active_words_ko(hour: int, minute: int) -> set[str]:
    words: set[str] = {"IT_KO", "SI"}
    words.add("AM" if 0 <= hour < 12 else "PM")
    m = (minute // 5) * 5
    words.update(MINUTE_WORDS_KO[m])
    h = hour % 12 or 12
    words.add(HOUR_WORDS_KO[h])
    return words


def build_sentence(words: set[str]) -> str:
    return " ".join(WORD_TEXT[w] for w in SENTENCE_ORDER if w in words)


def build_sentence_ko(words: set[str]) -> str:
    return "".join(WORD_TEXT_KO[w] for w in SENTENCE_ORDER_KO if w in words)


# ── Language instances ────────────────────────────────────────────────────────

LANG_EN = LanguageConfig(
    name="English",
    grid=GRID,
    word_positions=WORD_POSITIONS,
    minute_words=MINUTE_WORDS,
    hour_words=HOUR_WORDS,
    word_text=WORD_TEXT,
    sentence_order=SENTENCE_ORDER,
    get_active_fn=get_active_words,
    is_wide=False,
    min_size_idx=0,
    title="[ W O R D   C L O C K ]",
)

LANG_KO = LanguageConfig(
    name="한국어",
    grid=GRID_KO,
    word_positions=WORD_POSITIONS_KO,
    minute_words=MINUTE_WORDS_KO,
    hour_words=HOUR_WORDS_KO,
    word_text=WORD_TEXT_KO,
    sentence_order=SENTENCE_ORDER_KO,
    get_active_fn=get_active_words_ko,
    is_wide=True,
    min_size_idx=1,
    title="[ 한국어  시계 ]",
)

LANGUAGES = [LANG_EN, LANG_KO]


# ── Render helpers ────────────────────────────────────────────────────────────

def cell_active_attr(
    style: int, ri: int, ci: int, frame: int, pulse_bold: bool, n_rows: int
) -> int:
    if style == 0:
        pair = curses.color_pair(CP_ACTIVE)
        return pair | curses.A_BOLD if pulse_bold else pair
    elif style == 1:
        pair = curses.color_pair(CP_MATRIX_A)
        return pair | curses.A_BOLD if pulse_bold else pair
    elif style == 2:
        cp = CP_NEON_CYA if ci % 2 == 0 else CP_NEON_MAG
        return curses.color_pair(cp) | curses.A_BOLD
    elif style == 3:
        idx = (ci + frame // 3) % 16
        return curses.color_pair(CP_RAINBOW_BASE + idx) | curses.A_BOLD
    elif style == 4:
        step = min(ri * 4 // n_rows, 3)
        pair = curses.color_pair(CP_SUNSET_0 + step)
        return pair | curses.A_BOLD if pulse_bold else pair
    else:
        pair = curses.color_pair(CP_MONO_A)
        return pair | curses.A_BOLD if pulse_bold else pair


def cell_inactive_attr(style: int) -> int:
    if style == 1:
        return curses.color_pair(CP_MATRIX_I)
    elif style == 2:
        return curses.color_pair(CP_NEON_I)
    elif style == 4:
        return curses.color_pair(CP_SUNSET_I)
    else:
        return curses.color_pair(CP_INACTIVE)


def draw(
    stdscr,
    frame: int,
    size_idx: int,
    style_idx: int,
    time_offset: int,
    last_words: set[str],
    new_cells: set[tuple[int, int]],
    change_frame: int,
    lang: LanguageConfig,
) -> tuple[set[str], set[tuple[int, int]], int]:

    disp_h, disp_m = get_display_time(time_offset)
    active_words = lang.get_active_fn(disp_h, disp_m)

    def _cells(ws: set[str]) -> set[tuple[int, int]]:
        s: set[tuple[int, int]] = set()
        for w in ws:
            s.update(lang.word_positions[w])
        return s

    if active_words != last_words:
        new_cells    = _cells(active_words) - _cells(last_words)
        change_frame = frame
        last_words   = active_words

    active_cells = _cells(active_words)
    flash_age    = frame - change_frame
    flash_active = flash_age < 12

    pulse      = 0.5 + 0.5 * math.sin(frame * math.pi / 15)
    pulse_bold = pulse > 0.55

    h, w = stdscr.getmaxyx()

    CELL_W, CELL_H = SIZES[size_idx]
    n_cols = len(lang.grid[0])
    n_rows = len(lang.grid)
    # Wide chars occupy 2 terminal columns, so last cell needs +1 extra col
    grid_w = (n_cols - 1) * CELL_W + (2 if lang.is_wide else 1)
    grid_h = (n_rows - 1) * CELL_H + 1
    gy = max(3, (h - grid_h) // 2)
    gx = max(2, (w - grid_w) // 2)

    stdscr.erase()

    # ── Title ────────────────────────────────────────────────────────────────
    title = lang.title
    try:
        stdscr.addstr(1, max(0, (w - display_width(title)) // 2), title,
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
    for ri, row_str in enumerate(lang.grid):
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
                    attr = cell_active_attr(style_idx, ri, ci, frame, pulse_bold, n_rows)
            else:
                attr = cell_inactive_attr(style_idx)

            try:
                if lang.is_wide:
                    stdscr.addstr(y, x, ch, attr)
                else:
                    stdscr.addch(y, x, ch, attr)
            except curses.error:
                pass

    # ── Sentence strip ───────────────────────────────────────────────────────
    if lang.is_wide:
        sentence = build_sentence_ko(active_words)
    else:
        sentence = build_sentence(active_words)
    try:
        sx = max(0, (w - display_width(sentence)) // 2)
        sy = gy + (n_rows - 1) * CELL_H + 1
        if sy < h - 3:
            stdscr.addstr(sy, sx, sentence, curses.color_pair(CP_ACCENT))
    except curses.error:
        pass

    # ── Footer ───────────────────────────────────────────────────────────────
    t_real   = time.localtime()
    time_str = time.strftime("  %Y-%m-%d  %H:%M:%S  ", t_real)
    if time_offset != 0:
        sign     = "+" if time_offset > 0 else ""
        time_str = time_str.rstrip() + f"  [{sign}{time_offset}m]  "

    lang_hint = "EN→한" if lang is LANG_EN else "한→EN"
    help_str = (
        f"\u2190\u2192 Size: {SIZE_NAMES[size_idx]}  |  "
        f"\u2191\u2193 Style: {STYLE_NAMES[style_idx]}  |  "
        f"l: {lang_hint}  |  "
        "q/w: \u00b11m  r: reset  |  x: quit"
    )
    try:
        stdscr.addstr(h - 2, max(0, (w - len(time_str)) // 2),
                      time_str, curses.color_pair(CP_ACCENT))
        stdscr.addstr(h - 1, max(0, (w - display_width(help_str)) // 2),
                      help_str, curses.color_pair(CP_DIM))
    except curses.error:
        pass

    stdscr.refresh()
    return last_words, new_cells, change_frame


def main(stdscr) -> None:
    curses.curs_set(0)
    stdscr.nodelay(True)
    stdscr.timeout(100)
    setup_colors()

    frame        = 0
    last_words:  set[str]             = set()
    new_cells:   set[tuple[int, int]] = set()
    change_frame = -100

    size_idx    = DEFAULT_SIZE_IDX
    style_idx   = 0
    time_offset = 0
    lang_idx    = 0

    while True:
        lang = LANGUAGES[lang_idx]
        last_words, new_cells, change_frame = draw(
            stdscr, frame, size_idx, style_idx, time_offset,
            last_words, new_cells, change_frame, lang,
        )
        frame += 1

        key = stdscr.getch()
        if key in (ord("x"), ord("X"), 27):
            break
        elif key == ord("q"):
            time_offset += 1
        elif key in (ord("Q"), ord("w"), ord("W")):
            time_offset -= 1
        elif key in (ord("r"), ord("R")):
            time_offset = 0
        elif key in (ord("l"), ord("L")):
            lang_idx    = (lang_idx + 1) % len(LANGUAGES)
            size_idx    = max(size_idx, LANGUAGES[lang_idx].min_size_idx)
            last_words  = set()
            new_cells   = set()
        elif key == curses.KEY_RIGHT:
            size_idx = min(size_idx + 1, len(SIZES) - 1)
        elif key == curses.KEY_LEFT:
            size_idx = max(size_idx - 1, LANGUAGES[lang_idx].min_size_idx)
        elif key == curses.KEY_DOWN:
            style_idx = (style_idx + 1) % len(STYLE_NAMES)
        elif key == curses.KEY_UP:
            style_idx = (style_idx - 1) % len(STYLE_NAMES)


if __name__ == "__main__":
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        pass
