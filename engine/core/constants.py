"""Costanti condivise tra motore e mondi (display, palette, UI, parametri).

Le costanti specifiche del mondo Math (operazioni, tooltip delle opzioni,
simboli, elementi narrativi) restano per ora nel mondo stesso.
"""

CANVAS_WIDTH = 1920
CANVAS_HEIGHT = 1080
WINDOWED_SIZES = {"1920x1080": (1920, 1080), "1280x720": (1280, 720)}
FPS = 60
FONT_PATH = "fonts/DynaPuff.ttf"

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (220, 50, 50)
GREEN = (50, 220, 50)
YELLOW = (255, 255, 0)
GOLD = (255, 215, 0)
GRAY = (100, 100, 100)
DARK = (20, 20, 30)
BG_DARK = (30, 30, 50)
SEL_BLUE = (60, 130, 200)

WIZARD_LIVES = 3
DEFAULT_TIMEOUT = 12
CHALLENGE_TIMEOUT = 12
# limite minimo a cui il timeout puo' scendere nella modalita' storia/auto
MIN_STORY_TIMEOUT = 5
CHALLENGE_TOTAL_OPTIONS = (50, 100)

TOOLTIP_DELAY_MS = 1000
TOOLTIP_PAD_X = 24
TOOLTIP_PAD_Y = 16
TOOLTIP_MAX_WIDTH = 640
TOOLTIP_HOVER_PAD_X = 16
TOOLTIP_HOVER_PAD_Y = 10

LEADERBOARD_VISIBLE_ROWS = 10
LEADERBOARD_PANE_W = 1280
LEADERBOARD_ROW_H = 46
LEADERBOARD_HEADER_H = 44
LEADERBOARD_COL_RATIOS = (0.07, 0.33, 0.14, 0.16, 0.15, 0.15)

CHALLENGE_LEADERBOARD_URL = "https://wqzeqsryoezralkbyfed.supabase.co/rest/v1/challenge_scores"
CHALLENGE_LEADERBOARD_ANON_KEY = "sb_publishable_NgdMeZ80IMnuUydE-2WzSQ_Z4khBqiU"

SESSION_LOG_FONT_SIZE = 20
SESSION_LOG_MIN_FONT_SIZE = 12
SESSION_LOG_HEADERS = (
    "Data/Ora",
    "Modalità",
    "Operazione",
    "C/S",
    "Dom./Liv.",
    "T. medio",
    "T. tot.",
    "Dettagli",
    "Errori",
)
SESSION_LOG_COL_RATIOS = (0.12, 0.085, 0.135, 0.06, 0.09, 0.075, 0.075, 0.19, 0.17)
