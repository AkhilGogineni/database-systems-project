#!/usr/bin/env python3
"""
Generates sql/03_data.sql: the shared exercise library every account sees
(MuscleGroup, Exercise, AlsoWorks, ExerciseInstruction). No users, routines,
or workouts are seeded; people register and import their own history
(for example a Hevy CSV export) from the Import / Export page.

The library comes from the dataset named in our proposal:
https://github.com/hasaneyldrm/exercises-dataset
(MIT licensed; we only use names, muscles, equipment, and English steps).

Usage: python3 scripts/generate_data.py
"""
import datetime as dt
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "scripts" / "source_data" / "exercises_raw.json"
OUTPUT = ROOT / "sql" / "03_data.sql"

# ---------------------------------------------------------------------------
# Exercise library
# ---------------------------------------------------------------------------
# The source mixes two vocabularies (target muscles vs. free-text secondary
# muscles), so both are mapped onto one canonical list of muscle groups.
MUSCLE_MAP = {
    "abs": "Abs", "core": "Abs", "abdominals": "Abs", "lower abs": "Abs",
    "obliques": "Obliques",
    "pectorals": "Chest", "chest": "Chest", "upper chest": "Chest",
    "delts": "Shoulders", "shoulders": "Shoulders", "deltoids": "Shoulders",
    "rear deltoids": "Shoulders", "rotator cuff": "Shoulders",
    "biceps": "Biceps", "brachialis": "Biceps",
    "triceps": "Triceps",
    "forearms": "Forearms", "wrists": "Forearms", "wrist flexors": "Forearms",
    "wrist extensors": "Forearms", "hands": "Forearms", "grip muscles": "Forearms",
    "lats": "Lats", "latissimus dorsi": "Lats",
    "upper back": "Upper Back", "rhomboids": "Upper Back", "back": "Upper Back",
    "traps": "Traps", "trapezius": "Traps",
    "spine": "Lower Back", "lower back": "Lower Back",
    "glutes": "Glutes",
    "quads": "Quadriceps", "quadriceps": "Quadriceps",
    "hamstrings": "Hamstrings",
    "calves": "Calves", "soleus": "Calves", "ankles": "Calves",
    "ankle stabilizers": "Calves", "feet": "Calves", "shins": "Calves",
    "adductors": "Adductors", "groin": "Adductors", "inner thighs": "Adductors",
    "abductors": "Abductors",
    "hip flexors": "Hip Flexors",
    "serratus anterior": "Serratus Anterior",
    "levator scapulae": "Neck", "sternocleidomastoid": "Neck",
    "cardiovascular system": "Cardiovascular System",
}

SMALL_WORDS = {"and", "on", "with", "to", "of", "the", "a", "in", "over", "off", "from", "at", "for", "or"}
UPPER_WORDS = {"ez": "EZ", "v": "V", "t": "T", "pov": "POV"}


def clean_text(text):
    text = text.replace("в°", "°").replace("°", " degrees").replace("в", "")
    return " ".join(text.split())


def title_case(name):
    words = []
    for i, word in enumerate(clean_text(name).split(" ")):
        if word in UPPER_WORDS:
            words.append(UPPER_WORDS[word])
        elif i > 0 and word in SMALL_WORDS:
            words.append(word)
        else:
            words.append("-".join(p[:1].upper() + p[1:] for p in word.split("-")))
    return " ".join(words)


def load_library():
    raw = json.loads(SOURCE.read_text(encoding="utf-8"))
    muscles = sorted(set(MUSCLE_MAP.values()))
    muscle_id = {m: i + 1 for i, m in enumerate(muscles)}

    exercises, also_works, instructions = [], [], []
    for ex in sorted(raw, key=lambda e: int(e["id"])):
        ex_id = int(ex["id"])
        primary = MUSCLE_MAP[ex["target"]]
        exercises.append((ex_id, muscle_id[primary], title_case(ex["name"]), title_case(ex["equipment"])))
        secondary = {MUSCLE_MAP[m] for m in ex["secondary_muscles"]} - {primary}
        for m in sorted(secondary):
            also_works.append((ex_id, muscle_id[m]))
        seen = set()
        for step in ex["instruction_steps"]["en"]:
            step = clean_text(step)
            if step and step.lower() not in seen:
                seen.add(step.lower())
                instructions.append((ex_id, step, len(seen)))
    return muscles, muscle_id, exercises, also_works, instructions


# ---------------------------------------------------------------------------
# SQL helpers
# ---------------------------------------------------------------------------
def sql_value(v):
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return ("%.2f" % v).rstrip("0").rstrip(".")
    if isinstance(v, dt.datetime):
        return "'" + v.strftime("%Y-%m-%d %H:%M:%S") + "'"
    return "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"


def insert_statements(table, columns, rows, batch=1000):
    out = [f"-- {table}: {len(rows)} rows"]
    for i in range(0, len(rows), batch):
        values = ",\n".join("(" + ", ".join(sql_value(v) for v in row) + ")" for row in rows[i:i + batch])
        out.append(f"INSERT INTO {table} ({', '.join(columns)}) VALUES\n{values};")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    muscles, muscle_id, exercises, also_works, instructions = load_library()
    tables = [
        ("MuscleGroup", ["muscle_group_id", "name"], [(muscle_id[m], m) for m in muscles]),
        ("Exercise", ["exercise_id", "primary_muscle_group_id", "name", "equipment"], exercises),
        ("AlsoWorks", ["exercise_id", "muscle_group_id"], also_works),
        ("ExerciseInstruction", ["exercise_id", "instruction", "step_number"], instructions),
    ]
    header = [
        "-- =====================================================================",
        "-- CS 4750 Project (Lite)",
        "-- 03_data.sql : the shared exercise library (generated by scripts/generate_data.py)",
        "--",
        "-- Source: https://github.com/hasaneyldrm/exercises-dataset (MIT)",
        "-- No users, routines, or workouts: accounts start empty and import their own history.",
        "--",
        "-- Row counts:",
    ] + [f"--   {name:<20} {len(rows):>6}" for name, _, rows in tables] + [
        "-- Run after 01_schema.sql and 02_advanced.sql.",
        "-- =====================================================================",
        "",
        "START TRANSACTION;",
        "",
    ]
    body = [insert_statements(name, cols, rows) for name, cols, rows in tables]
    OUTPUT.write_text("\n".join(header) + "\n\n".join(body) + "\n\nCOMMIT;\n", encoding="utf-8")
    for name, _, rows in tables:
        print(f"{name:<20} {len(rows):>6}")
    print(f"wrote {OUTPUT} ({OUTPUT.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
