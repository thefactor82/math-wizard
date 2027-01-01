"""Macchina a stati generale dell'applicazione e fasi delle scene."""

GAME_STATE_SPLASH = "splash"
GAME_STATE_PROFILE_SELECT = "profile_select"
GAME_STATE_MENU = "menu"
GAME_STATE_OPTIONS = "options"
GAME_STATE_CONFIRM_DELETE = "confirm_delete"
GAME_STATE_PROGRESS = "progress"
GAME_STATE_OPTIONS_AUTO = "options_auto"
GAME_STATE_CONFIG_FIXED = "config_fixed"
GAME_STATE_CONFIG_PLUS = "config_plus"
GAME_STATE_GAME = "game"
GAME_STATE_GAME_OVER = "gameover"
GAME_STATE_LEVEL_COMPLETE = "level_complete"
GAME_STATE_PLAYER_EXIT = "player_exit"
GAME_STATE_STORY = "story"
GAME_STATE_LOADING = "loading"
GAME_STATE_TUTORIAL_PROMPT = "tutorial_prompt"
GAME_STATE_CELEBRATION = "celebration"
GAME_STATE_CHALLENGE_CONFIG = "challenge_config"
GAME_STATE_CHALLENGE_RESULT = "challenge_result"
GAME_STATE_LEADERBOARD = "leaderboard"
GAME_STATE_SESSION_LOG = "session_log"

# stati ridisegnati a ogni frame: senza eventi di input devono comunque animarsi
# (il disegno continuo e' indispensabile per i tooltip che contano il tempo sul mouse fermo)
ANIMATED_STATES = (
    "splash",
    "profile_select",
    "game",
    "story",
    "player_exit",
    "loading",
    "options",
    "options_auto",
    "config_fixed",
    "config_plus",
    "celebration",
    "challenge_config",
    "challenge_result",
    "leaderboard",
    "session_log",
)

SCENE_PHASE_ENTER = "enter"
SCENE_PHASE_DIALOGUE = "dialogue"
SCENE_PHASE_EXIT = "exit"


def normalize_game_state(value):
    if value is None:
        return None
    if isinstance(value, str):
        return value.strip().lower()
    return value


def normalize_scene_phase(value):
    if value is None:
        return None
    if isinstance(value, str):
        return value.strip().lower()
    return value
