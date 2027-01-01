"""Helper puri condivisi tra motore, profili, sessioni e classifica."""

from __future__ import annotations

import json
import os
import re

import pygame

from .constants import (
    SESSION_LOG_FONT_SIZE,
    SESSION_LOG_HEADERS,
    SESSION_LOG_MIN_FONT_SIZE,
)


def sanitize_profile_name(name):
    if not isinstance(name, str):
        return None
    name = name.strip()
    if not name or name in (".", ".."):
        return None
    if "/" in name or "\\" in name:
        return None
    return name if re.match(r"^[A-Za-z0-9_-]+$", name) else None


def parse_version(text):
    nums = re.findall(r"\d+", str(text))
    return tuple(int(n) for n in nums)


def make_placeholder_surface(size, color=(80, 80, 90)):
    surf = pygame.Surface(size, pygame.SRCALPHA)
    surf.fill(color)
    return surf


def scale_to_fit(img, box):
    w, h = img.get_size()
    f = min(box[0] / w, box[1] / h)
    nw = max(1, int(round(w * f)))
    nh = max(1, int(round(h * f)))
    return pygame.transform.smoothscale(img, (nw, nh))


def load_json_file(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"Warning: unable to load JSON '{path}': {e}")
        return None


def save_json_file(path, data):
    try:
        dir_name = os.path.dirname(path)
        if dir_name:
            os.makedirs(dir_name, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except OSError as e:
        print(f"Warning: unable to save JSON '{path}': {e}")


def format_total_time(seconds):
    total = int(round(seconds))
    if total < 60:
        return f"{total}s"
    return f"{total // 60}m {total % 60}s"


def fit_session_line(
    text,
    max_w,
    make_font,
    max_size=SESSION_LOG_FONT_SIZE,
    min_size=SESSION_LOG_MIN_FONT_SIZE,
):
    for size in range(max_size, min_size - 1, -1):
        font = make_font(size)
        if font.size(text)[0] <= max_w:
            return font, text
    font = make_font(min_size)
    disp = text
    while disp and font.size(disp + "...")[0] > max_w:
        disp = disp[:-1]
    return font, disp.rstrip() + "..."


def parse_session_line(line):
    parts = [p.strip() for p in str(line).split(" | ") if p.strip()]
    fields = {h: "" for h in SESSION_LOG_HEADERS}
    if parts:
        fields["Data/Ora"] = parts[0]
    if len(parts) > 1:
        fields["Modalità"] = parts[1]
    if len(parts) > 2:
        fields["Operazione"] = parts[2]
    correct = wrong = ""
    details = []
    for part in parts[3:]:
        if ": " not in part:
            details.append(part)
            continue
        key, val = part.split(": ", 1)
        key, val = key.strip(), val.strip()
        if key == "Corrette":
            correct = val
        elif key == "Sbagliate":
            wrong = val
        elif key == "Domande":
            fields["Dom./Liv."] = val
        elif key == "Livello":
            if not fields["Dom./Liv."]:
                fields["Dom./Liv."] = val
            else:
                details.append(f"Liv: {val}")
        elif key == "Tempo medio":
            fields["T. medio"] = val
        elif key == "Tempo totale":
            fields["T. tot."] = val
        elif key == "Errori":
            fields["Errori"] = val
        else:
            details.append(f"{key}: {val}")
    if correct or wrong:
        fields["C/S"] = f"{correct or '0'}/{wrong or '0'}"
    if details:
        fields["Dettagli"] = " | ".join(details)
    return fields


def new_profile_uuid():
    return os.urandom(16).hex()


def dedupe_challenge_rows(rows):
    best = {}
    for r in rows:
        uid = str(r.get("uuid") or "")
        if not uid:
            continue
        cur = best.get(uid)
        if cur is None:
            best[uid] = r
            continue
        rk = (r.get("correct", 0), -r.get("total_time", 0))
        ck = (cur.get("correct", 0), -cur.get("total_time", 0))
        if rk > ck:
            best[uid] = r
    out = list(best.values())
    out.sort(key=lambda r: (-r.get("correct", 0), r.get("total_time", 0), r.get("name", "")))
    return out
