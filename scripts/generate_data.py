#!/usr/bin/env python3
"""
Generates sql/03_data.sql (INSERT statements for every table).

- Exercise library (Exercise, MuscleGroup, AlsoWorks, ExerciseInstruction) comes from
  the dataset named in our proposal: https://github.com/hasaneyldrm/exercises-dataset
  (data is MIT licensed; we only use names, muscles, equipment, and English steps).
- Users, custom exercises, routines, and ~7 months of workout logs are synthetic,
  modeled on common training programs with realistic weights and progressive overload.
- User 1 (the demo account, akhil.gogineni) instead gets the real workout history in
  scripts/source_data/workout_data.csv (a Hevy export), read with app/hevy.py the same way
  the app's CSV import does. Exercises missing from the library become that user's
  custom exercises. User 1 has no routines.
- Output is deterministic (fixed random seed), so re-running gives the same file.

Requires: pip install bcrypt
Usage:    python3 scripts/generate_data.py
"""
import datetime as dt
import json
import math
import random
import sys
from pathlib import Path

import bcrypt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import hevy  # noqa: E402  (app/hevy.py: the same Hevy CSV reader the import page uses)

SOURCE = ROOT / "scripts" / "source_data" / "exercises_raw.json"
DEMO_HISTORY = ROOT / "scripts" / "source_data" / "workout_data.csv"   # Akhil's real Hevy export
OUTPUT = ROOT / "sql" / "03_data.sql"

SEED = 4750
DATA_END = dt.date(2026, 10, 22)            # last day with finished workouts
NOW = dt.datetime(2026, 10, 23, 15, 30)     # "current time" for in-progress workouts
SEED_PASSWORD = b"Password123!"             # every generated user can log in with this

rng = random.Random(SEED)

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
                instructions.append((ex_id, step))
    return muscles, muscle_id, exercises, also_works, instructions


# ---------------------------------------------------------------------------
# How each exercise used in the generated logs behaves.
# kind: w = weighted reps, bw = bodyweight reps, timew = weighted timed hold,
#       cardio = one timed set with distance.
# base: working weight in lb for ~8 reps (w), reps (bw), or seconds (timew)
#       for an intermediate lifter.
# ---------------------------------------------------------------------------
PROFILE = {
    # chest
    25: ("w", 185, True), 289: ("w", 65, True), 577: ("w", 150, False), 47: ("w", 155, True),
    314: ("w", 55, True), 757: ("w", 135, True), 227: ("w", 30, False), 308: ("w", 30, False),
    596: ("w", 110, False), 251: ("bw", 12, False), 662: ("bw", 20, False),
    # shoulders
    91: ("w", 95, True), 426: ("w", 45, True), 405: ("w", 50, True), 603: ("w", 110, False),
    334: ("w", 20, False), 178: ("w", 15, False), 203: ("w", 50, False), 602: ("w", 90, False),
    378: ("w", 15, False),
    # triceps
    201: ("w", 60, False), 200: ("w", 50, False), 241: ("w", 60, False), 60: ("w", 65, False),
    30: ("w", 155, True), 814: ("bw", 12, False), 430: ("w", 50, False),
    # back
    32: ("w", 275, True), 811: ("w", 285, True), 652: ("bw", 8, True), 1326: ("bw", 9, True),
    2330: ("w", 140, False), 198: ("w", 140, False), 861: ("w", 140, False), 27: ("w", 155, True),
    293: ("w", 60, False), 606: ("w", 115, True), 581: ("w", 180, False), 1350: ("w", 150, False),
    238: ("w", 50, False), 95: ("w", 225, False), 406: ("w", 70, False),
    # biceps
    31: ("w", 75, False), 294: ("w", 30, False), 313: ("w", 35, False), 447: ("w", 70, False),
    70: ("w", 60, False), 318: ("w", 25, False), 165: ("w", 50, False),
    # legs
    43: ("w", 225, True), 42: ("w", 165, True), 743: ("w", 230, True), 739: ("w", 360, True),
    1760: ("w", 60, False), 85: ("w", 205, True), 1459: ("w", 60, False), 1409: ("w", 205, True),
    336: ("w", 40, False), 410: ("w", 35, False), 586: ("w", 100, False), 599: ("w", 110, False),
    585: ("w", 130, False), 605: ("w", 180, False), 594: ("w", 115, False),
    # core
    2135: ("timew", 60, False), 472: ("bw", 12, False), 175: ("w", 80, False), 274: ("bw", 20, False),
    687: ("bw", 24, False), 276: ("bw", 12, False),
    # cardio
    685: ("cardio", 0, False), 798: ("cardio", 0, False), 2141: ("cardio", 0, False),
    3666: ("cardio", 0, False), 2311: ("cardio", 0, False), 2612: ("cardio", 0, False),
}

# meters per minute (low, high), minutes (low, high); None speed = no distance tracked
CARDIO = {
    685: (150, 195, 20, 40),    # run
    798: (300, 420, 20, 40),    # stationary bike
    2141: (130, 170, 20, 30),   # elliptical
    3666: (80, 100, 20, 40),    # incline treadmill walk
    2311: (None, None, 15, 25),  # stepmill
    2612: (None, None, 8, 15),   # jump rope
}
PROFILE_ALL = dict(PROFILE)      # custom exercises are added in main()

# Routine templates: (candidate exercise ids, target set options, target rep options)
PUSH = [([25, 289, 577], [4], [6, 8]), ([314, 47, 757], [3], [8, 10]), ([91, 405, 603], [3], [8, 10]),
        ([334, 178], [3, 4], [12, 15]), ([201, 200, 241], [3], [10, 12]), ([227, 308, 596, 60, 814], [3], [10, 12])]
PULL = [([652, 1326, 2330], [3, 4], [8]), ([27, 606, 861], [3, 4], [8, 10]), ([198, 293, 581, 1350, 238], [3], [10, 12]),
        ([203, 602, 378], [3], [15]), ([31, 447, 294], [3], [10]), ([313, 318, 165, 70], [2, 3], [12])]
LEGS = [([43, 42, 743], [4], [5, 6, 8]), ([85, 1459, 1409], [3], [8, 10]), ([739, 336, 410, 1760], [3], [10, 12]),
        ([586, 599], [3], [12]), ([585], [3], [12, 15]), ([605, 594], [3, 4], [12, 15])]
UPPER_A = [([25, 289], [4], [5, 6]), ([27, 606], [4], [6, 8]), ([91, 405], [3], [8, 10]),
           ([2330, 198], [3], [10]), ([31, 294], [3], [12]), ([201, 200], [3], [12])]
LOWER_A = [([43], [4], [5, 6]), ([85], [3], [8]), ([739], [3], [10]), ([586, 599], [3], [12]),
           ([605], [4], [12]), ([2135], [3], [None])]
UPPER_B = [([47, 314], [4], [6, 8]), ([652, 1326], [4], [None]), ([426, 603], [3], [10]),
           ([861, 1350], [3], [10, 12]), ([334, 178], [3], [15]), ([313, 60], [3], [12])]
LOWER_B = [([32, 811], [3], [5]), ([42, 743], [3], [8]), ([336, 410], [3], [10]), ([585], [3], [15]),
           ([594], [4], [15]), ([472], [3], [None])]
FULL_A = [([43], [3], [5]), ([25], [3], [5]), ([27], [3], [8]), ([334], [3], [12]), ([2135], [3], [None])]
FULL_B = [([32], [3], [5]), ([91, 426], [3], [8]), ([2330, 652], [3], [10]), ([336], [3], [10]),
          ([294], [2], [12]), ([175], [3], [15])]
FULL_C = [([739, 1760], [3], [10]), ([314], [3], [10]), ([861], [3], [10]), ([85], [3], [8]),
          ([201], [3], [12]), ([472], [3], [None])]
CHEST = [([25], [4], [6, 8]), ([314, 47], [3], [10]), ([577, 757], [3], [10]), ([596, 227, 308], [3], [12]),
         ([251, 662], [3], [None])]
BACK = [([32, 811], [3], [5]), ([652, 1326], [3], [None]), ([27, 606], [3], [8]), ([2330, 198], [3], [10]),
        ([293, 1350], [3], [12]), ([95, 406], [3], [12])]
SHOULDERS = [([91, 426], [4], [6, 8]), ([405, 603], [3], [10]), ([334], [4], [15]), ([178], [3], [15]),
             ([203, 602, 378], [3], [15]), ([406], [3], [12])]
ARMS = [([31, 447], [3], [10]), ([30], [3], [8]), ([313, 165], [3], [12]), ([200, 241], [3], [12]),
        ([70, 318], [3], [12]), ([60, 430], [3], [12])]
STR_A = [([43], [5], [5]), ([25], [5], [5]), ([27], [5], [5])]
STR_B = [([43], [5], [5]), ([91], [5], [5]), ([32], [1, 3], [5])]
CARDIO_CORE = [([685, 798, 2141, 3666, 2311, 2612], [1], [None]), ([2135], [3], [None]),
               ([472, 175, 274, 687, 276], [3], [None])]

SPLITS = {
    "ppl": ([("Push Day", PUSH), ("Pull Day", PULL), ("Leg Day", LEGS)], [3, 4, 5, 6]),
    "upper_lower": ([("Upper A", UPPER_A), ("Lower A", LOWER_A), ("Upper B", UPPER_B), ("Lower B", LOWER_B)], [4]),
    "full_body": ([("Full Body A", FULL_A), ("Full Body B", FULL_B), ("Full Body C", FULL_C)], [2, 3]),
    "bro": ([("Chest Day", CHEST), ("Back Day", BACK), ("Shoulder Day", SHOULDERS), ("Arm Day", ARMS),
             ("Leg Day", LEGS)], [5]),
    "strength": ([("Strength A", STR_A), ("Strength B", STR_B)], [3]),
}
SPLIT_BY_LEVEL = {
    "beginner": ["full_body", "full_body", "strength", "ppl"],
    "intermediate": ["ppl", "ppl", "upper_lower", "bro", "full_body"],
    "advanced": ["ppl", "upper_lower", "bro", "strength"],
}
DAY_OPTIONS = {2: [[1, 4], [2, 5], [5, 6]], 3: [[0, 2, 4], [1, 3, 5], [0, 3, 6]],
               4: [[0, 1, 3, 4], [0, 2, 4, 6], [1, 2, 4, 5]], 5: [[0, 1, 2, 3, 4], [0, 1, 3, 4, 5]],
               6: [[0, 1, 2, 3, 4, 5], [0, 1, 2, 4, 5, 6]]}

ADHOC = [("Quick Arms", [31, 313, 201, 200, 294, 447, 60]),
         ("Hotel Gym Workout", [289, 426, 293, 336, 662, 1760, 274]),
         ("Morning Run", [685]),
         ("Core Finisher", [472, 175, 274, 687, 276, 2135]),
         ("Cardio Session", [798, 2141, 3666, 2311]),
         ("Pump Session", [227, 334, 178, 201, 165, 596])]

ROUTINE_NOTES = ["Rest 2-3 min on compound lifts, 60-90 sec on accessories.",
                 "Add weight once every set hits the target reps.",
                 "Superset the last two exercises if short on time.",
                 "Slow 3-second negatives on everything.",
                 "Warm up with 5 min on the bike first.",
                 "Focus on form over weight."]
WORKOUT_NOTES = ["Felt strong today.", "Low energy, kept it simple.",
                 "Gym was packed so rest times were longer.", "New PR on the first lift!",
                 "Short on time, moved fast.", "Shoulder felt a little tight.",
                 "Great pump, hit every target.", "Trained with a friend today."]
EXERCISE_NOTES = ["Seat on notch 4", "Grip was the limiting factor", "Paused reps at the bottom",
                  "Slow negatives", "Went a bit lighter, knee felt off", "Felt easy, increase weight next time",
                  "Form felt solid", "Use the wider handle next time"]

# Custom exercises users create when something is missing from the library.
CUSTOM_EXERCISES = [
    ("Landmine Press", "Shoulders", "Barbell", ["Chest", "Triceps"], ("w", 70, False),
     ["Wedge one end of a barbell into a landmine attachment or corner.",
      "Hold the loaded end at shoulder height with one hand.",
      "Press the bar up and forward until your arm is fully extended.",
      "Lower under control back to your shoulder and repeat."]),
    ("Banded Pull-Apart", "Shoulders", "Band", ["Upper Back", "Traps"], ("bw", 20, False),
     ["Hold a light band in front of you at shoulder height with straight arms.",
      "Pull the band apart by squeezing your shoulder blades together.",
      "Return slowly to the start position."]),
    ("Smith Machine Hip Thrust", "Glutes", "Smith Machine", ["Hamstrings"], ("w", 185, True),
     ["Sit with your upper back against a bench and the Smith bar over your hips.",
      "Drive through your heels to lift your hips until your body is straight from knees to shoulders.",
      "Squeeze your glutes at the top, then lower under control."]),
    ("Bayesian Cable Curl", "Biceps", "Cable", ["Forearms"], ("w", 25, False),
     ["Set a cable at the lowest position and face away from the machine.",
      "Step forward so your arm is pulled slightly behind your body.",
      "Curl the handle up while keeping your elbow back.",
      "Lower slowly until your arm is fully stretched."]),
    ("JM Press", "Triceps", "Barbell", ["Chest", "Shoulders"], ("w", 95, False),
     ["Lie on a bench holding a barbell with a close grip over your chest.",
      "Lower the bar toward your chin by bending your elbows and letting them drift forward.",
      "Press the bar back up by extending your elbows."]),
    ("Nordic Hamstring Curl", "Hamstrings", "Body Weight", ["Glutes", "Calves"], ("bw", 6, False),
     ["Kneel on a pad with your ankles anchored under a bar or held by a partner.",
      "Keeping your hips straight, slowly lower your torso toward the floor.",
      "Catch yourself with your hands, then pull back up with your hamstrings."]),
    ("Chest-Supported T-Bar Row", "Upper Back", "Leverage Machine", ["Lats", "Biceps"], ("w", 135, True),
     ["Lie face down on the chest pad and grab the handles.",
      "Row the handles toward your chest while squeezing your shoulder blades.",
      "Lower under control until your arms are straight."]),
    ("Pendulum Squat", "Quadriceps", "Leverage Machine", ["Glutes"], ("w", 180, True),
     ["Stand on the platform with your back against the pad and shoulders under the pads.",
      "Release the safety and squat down as deep as possible.",
      "Drive back up through your whole foot."]),
    ("Cable Y-Raise", "Shoulders", "Cable", ["Traps"], ("w", 10, False),
     ["Set both cables at the lowest position and cross the handles in front of you.",
      "Raise your arms up and out into a Y shape above your head.",
      "Lower slowly back to the start."]),
    ("Hip Abduction Machine", "Abductors", "Leverage Machine", ["Glutes"], ("w", 130, False),
     ["Sit in the machine with the pads on the outside of your knees.",
      "Push your knees outward as far as you can.",
      "Return slowly without letting the weight stack touch."]),
    ("Belt Squat", "Quadriceps", "Leverage Machine", ["Glutes", "Hamstrings"], ("w", 180, True),
     ["Attach the belt around your hips and stand on the platform.",
      "Squat down while keeping your torso upright.",
      "Stand back up by driving through your heels."]),
    ("Seal Row", "Upper Back", "Barbell", ["Lats", "Biceps"], ("w", 115, True),
     ["Lie face down on a high bench with a barbell underneath you.",
      "Row the bar up to the underside of the bench.",
      "Lower the bar until your arms are straight."]),
]

FIRST_NAMES = ["James", "Olivia", "Liam", "Emma", "Noah", "Ava", "Ethan", "Sophia", "Lucas", "Mia", "Mason",
               "Isabella", "Aiden", "Harper", "Elijah", "Amelia", "Logan", "Evelyn", "Daniel", "Abigail",
               "Jackson", "Emily", "Sebastian", "Ella", "Henry", "Chloe", "Owen", "Priya", "Arjun", "Mei", "Wei",
               "Carlos", "Sofia", "Diego", "Fatima", "Omar", "Kenji", "Yuna", "Tyler", "Grace", "Marcus",
               "Jasmine", "Andre", "Nina", "Ravi", "Hannah"]
LAST_NAMES = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez",
              "Martinez", "Hernandez", "Lopez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson",
              "Martin", "Lee", "Thompson", "White", "Harris", "Clark", "Lewis", "Walker", "Hall", "Young", "King",
              "Wright", "Patel", "Shah", "Nguyen", "Kim", "Chen", "Wang", "Singh", "Kumar", "O'Connor", "Murphy",
              "Reyes", "Ali", "Tanaka", "Park", "Brooks", "Foster"]
AREA_CODES = ["434", "540", "571", "703", "757", "804", "202", "301", "410", "919"]
NUM_ACTIVE_USERS = 30
NUM_CASUAL_USERS = 8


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
# Users
# ---------------------------------------------------------------------------
def random_datetime(start, end):
    span = int((end - start).total_seconds())
    return start + dt.timedelta(seconds=rng.randint(0, span))


def make_users():
    names = rng.sample([(f, l) for f in FIRST_NAMES for l in LAST_NAMES], NUM_ACTIVE_USERS + NUM_CASUAL_USERS)
    users, usernames, emails = [], set(), set()
    for i, (first, last) in enumerate(names, start=1):
        f, l = first.lower(), last.lower().replace("'", "")
        while True:
            style = rng.randrange(5)
            if style == 0:
                username = f"{f}{l}{rng.randint(1, 99)}"
            elif style == 1:
                username = f"{f}.{l}"
            elif style == 2:
                username = f"{f}_{rng.choice(['lifts', 'gains', 'fit', 'strong', 'pr'])}"
            elif style == 3:
                username = f"{f[0]}{l}{rng.randint(10, 99)}"
            else:
                username = f"{f}{l[0]}{rng.randint(100, 999)}"
            if username not in usernames:
                break
        usernames.add(username)
        while True:
            domain = rng.choice(["gmail.com", "gmail.com", "gmail.com", "virginia.edu", "outlook.com",
                                 "yahoo.com", "icloud.com"])
            if domain == "virginia.edu":
                letters = "abcdefghijklmnopqrstuvwxyz"
                local = f"{f[0]}{rng.choice(letters)}{l[0]}{rng.randint(1, 9)}{rng.choice(letters)}{rng.choice(letters)}"
            else:
                local = rng.choice([f"{f}.{l}", f"{f}{l}{rng.randint(1, 99)}", f"{f[0]}{l}", username.replace(".", "")])
            email = f"{local}@{domain}"
            if email not in emails:
                break
        emails.add(email)

        active = i <= NUM_ACTIVE_USERS
        if active:
            created = random_datetime(dt.datetime(2026, 3, 1, 8), dt.datetime(2026, 8, 20, 22))
        else:
            created = random_datetime(dt.datetime(2026, 3, 1, 8), dt.datetime(2026, 10, 10, 22))
        level = rng.choices(["beginner", "intermediate", "advanced"], [35, 45, 20])[0]
        factor = {"beginner": (0.45, 0.7), "intermediate": (0.75, 1.05), "advanced": (1.1, 1.45)}[level]
        rate = {"beginner": (0.012, 0.022), "intermediate": (0.005, 0.010), "advanced": (0.002, 0.005)}[level]
        cap = {"beginner": 1.5, "intermediate": 1.25, "advanced": 1.1}[level]
        salt = "$2b$10$" + "".join(rng.choice("./ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789")
                                   for _ in range(21)) + "e"
        users.append({
            "id": i, "username": username, "email": email,
            "password": bcrypt.hashpw(SEED_PASSWORD, salt.encode()).decode().replace("$2b$", "$2y$", 1),
            "first": first if rng.random() > 0.05 else None,
            "last": last if rng.random() > 0.1 else None,
            "phone": f"({rng.choice(AREA_CODES)}) 555-01{rng.randint(0, 99):02d}" if rng.random() < 0.7 else None,
            "unit": "lb" if rng.random() < 0.75 else "kg",
            "created": created, "active": active, "level": level,
            "factor": rng.uniform(*factor), "rate": rate, "cap": cap,
            "logs_rpe": rng.random() < 0.6,
            "pref_minutes": rng.choice([6 * 60 + 15, 7 * 60, 12 * 60, 17 * 60 + 30, 18 * 60 + 30, 20 * 60 + 15]),
            "progress": {}, "routines": [], "customs": [],
        })
    # user 1 is the demo account; set after the loop so the random sequence (and all other data) is unchanged
    users[0].update(username="akhil.gogineni", email="akhil.gogineni@gmail.com", first="Akhil", last="Gogineni")
    return users


# ---------------------------------------------------------------------------
# Training simulation
# ---------------------------------------------------------------------------
def round_weight(w, unit):
    if unit == "lb":
        step, low = (5.0 if w >= 40 else 2.5), 5.0
    else:
        step, low = (2.5 if w >= 20 else 1.0), 2.0
    return max(low, round(w / step) * step)


def progress_level(user, ex_id, when, profile):
    """Multiplier/base for an exercise at a point in time (progressive overload)."""
    state = user["progress"].get(ex_id)
    if state is None:
        kind, base, _ = profile
        start = base * user["factor"] * rng.uniform(0.9, 1.05) if kind == "w" else base * math.sqrt(user["factor"])
        if kind == "w" and user["unit"] == "kg":
            start *= 0.4536
        state = user["progress"][ex_id] = {"start": start, "first": when, "rate": rng.uniform(*user["rate"])}
    weeks = (when - state["first"]).days / 7
    return state["start"] * min(user["cap"], 1 + state["rate"] * weeks)


def rpe_for(user, set_number):
    if not user["logs_rpe"]:
        return None
    rpe = 7.0 + 0.5 * set_number + rng.choice([-0.5, 0, 0, 0.5])
    return min(10.0, round(rpe * 2) / 2)


def target_reps_for(user, ex_id, reps_options):
    kind, base, _ = PROFILE_ALL[ex_id]
    reps = rng.choice(reps_options)
    if kind == "bw":
        reps = max(3, round(base * math.sqrt(user["factor"])))
    if kind in ("timew", "cardio"):
        reps = None
    return reps


def log_sets(user, ex_id, target_sets, target_reps, when, position):
    """Returns (list of set dicts, minutes spent)."""
    profile = PROFILE_ALL[ex_id]
    kind, base, compound = profile
    sets, minutes = [], 0.0

    if kind == "cardio":
        lo_speed, hi_speed, lo_min, hi_min = CARDIO[ex_id]
        mins = rng.randint(lo_min, hi_min)
        dist = None if lo_speed is None else float(round(mins * rng.uniform(lo_speed, hi_speed) / 10) * 10)
        sets.append({"type": "normal", "weight": None, "reps": None, "distance": dist, "duration": mins * 60,
                     "rpe": rng.choice([6.0, 6.5, 7.0, 7.5, 8.0]) if user["logs_rpe"] else None})
        return sets, mins + 3

    n = target_sets or 3
    level = progress_level(user, ex_id, when, profile)

    if kind == "w":
        reps_goal = target_reps or 10
        work = round_weight(level * (1 + 8 / 30) / (1 + reps_goal / 30), user["unit"])
        heavy = 95 if user["unit"] == "lb" else 40
        if compound and position <= 2 and work >= heavy:
            warmups = [(0.5, 8)] if work < heavy * 2 else [(0.5, 8), (0.7, 5)]
            for pct, reps in warmups:
                sets.append({"type": "warmup", "weight": round_weight(work * pct, user["unit"]), "reps": reps,
                             "distance": None, "duration": None, "rpe": None})
                minutes += 1.5
        for s in range(n):
            reps = reps_goal + rng.choice([-1, 0, 0, 0, 1, 1, 2]) - (1 if s >= 2 and rng.random() < 0.4 else 0)
            rpe = rpe_for(user, s)
            set_type = "normal"
            if s == n - 1 and not compound and rng.random() < 0.08:
                set_type, rpe = "failure", (10.0 if user["logs_rpe"] else None)
            sets.append({"type": set_type, "weight": work, "reps": max(1, reps), "distance": None,
                         "duration": None, "rpe": rpe})
            minutes += 3.5 if compound else 2.75
        if not compound and rng.random() < 0.06:
            sets.append({"type": "dropset", "weight": round_weight(work * 0.7, user["unit"]), "reps": reps_goal + 3,
                         "distance": None, "duration": None, "rpe": 9.5 if user["logs_rpe"] else None})
            minutes += 1.5
    elif kind == "bw":
        for s in range(n):
            reps = round(level * rng.uniform(0.85, 1.1)) - (s if rng.random() < 0.5 else 0)
            sets.append({"type": "normal", "weight": None, "reps": max(1, reps), "distance": None,
                         "duration": None, "rpe": rpe_for(user, s)})
            minutes += 2.5
    else:  # timew
        plate = round_weight((25 if user["unit"] == "lb" else 10) * user["factor"], user["unit"])
        for s in range(n):
            secs = int(round(level * rng.uniform(0.85, 1.1) / 5) * 5)
            sets.append({"type": "normal", "weight": plate, "reps": None, "distance": None,
                         "duration": max(15, secs), "rpe": rpe_for(user, s)})
            minutes += secs / 60 + 1.5
    return sets, minutes


def build_routines(user, next_routine_id):
    split_key = rng.choice(SPLIT_BY_LEVEL[user["level"]])
    templates, per_week_options = SPLITS[split_key]
    user["per_week"] = rng.choice(per_week_options)
    user["days"] = rng.choice(DAY_OPTIONS[user["per_week"]])
    chosen = list(templates)
    if rng.random() < 0.25:
        chosen.append(("Cardio + Core", CARDIO_CORE))
    for name, slots in chosen:
        used, items = set(), []
        for candidates, set_options, rep_options in slots:
            ex_id = rng.choice([c for c in candidates if c not in used])
            used.add(ex_id)
            sets = rng.choice(set_options)
            items.append([ex_id, sets, target_reps_for(user, ex_id, rep_options)])
        user["routines"].append({"id": next_routine_id, "name": name, "items": items,
                                 "notes": rng.choice(ROUTINE_NOTES) if rng.random() < 0.35 else None,
                                 "cardio": name == "Cardio + Core"})
        next_routine_id += 1
    return next_routine_id


def simulate_workouts(user):
    """Returns a list of workout dicts for this user (without ids)."""
    workouts = []
    lifting = [r for r in user["routines"] if not r["cardio"]]
    cardio = [r for r in user["routines"] if r["cardio"]]
    rest_days = [d for d in range(7) if d not in user["days"]]
    cardio_day = rng.choice(rest_days) if cardio and rest_days else None

    first_day = user["created"].date() + dt.timedelta(days=rng.randint(1, 6))
    if user["active"]:
        last_day = DATA_END
        consistency = rng.uniform(0.5, 0.85) if user["level"] == "beginner" else rng.uniform(0.65, 0.95)
    else:
        last_day = min(DATA_END, first_day + dt.timedelta(days=rng.randint(3, 21)))
        consistency = rng.uniform(0.3, 0.6)

    breaks = []
    for _ in range(rng.randint(0, 2)):
        span = (last_day - first_day).days
        if span > 30:
            start = first_day + dt.timedelta(days=rng.randint(10, span - 10))
            breaks.append((start, start + dt.timedelta(days=rng.randint(5, 13))))

    rotation, last_workout_day = 0, None
    day = first_day
    while day <= last_day:
        on_break = any(a <= day <= b for a, b in breaks)
        if not on_break:
            routine, adhoc = None, None
            if day.weekday() in user["days"] and rng.random() < consistency:
                routine = lifting[rotation % len(lifting)]
                rotation += 1
            elif day.weekday() == cardio_day and rng.random() < 0.6:
                routine = cardio[0]
            elif rng.random() < 0.025:
                adhoc = rng.choice(ADHOC)
            if routine or adhoc:
                gap = (day - last_workout_day).days if last_workout_day else 0
                workouts.append(make_workout(user, day, routine, adhoc, gap))
                last_workout_day = day
        day += dt.timedelta(days=1)
    return workouts


def make_workout(user, day, routine, adhoc, gap, in_progress=False):
    if routine:
        items = [list(i) for i in routine["items"]]
        if len(items) >= 5 and rng.random() < 0.1:
            items = items[:-rng.randint(1, 2)]
        title = routine["name"]
    else:
        title, pool = adhoc
        picks = pool if len(pool) == 1 else rng.sample(pool, rng.randint(3, min(5, len(pool))))
        items = [[ex_id, 3, target_reps_for(user, ex_id, [10, 12, None])] for ex_id in picks]

    minute_of_day = user["pref_minutes"] + rng.randint(-40, 40)
    start = dt.datetime.combine(day, dt.time()) + dt.timedelta(minutes=minute_of_day)
    if in_progress:
        start = NOW - dt.timedelta(minutes=rng.randint(25, 55))

    exercises, total_minutes = [], 5.0
    for position, (ex_id, target_sets, target_reps) in enumerate(items, start=1):
        sets, minutes = log_sets(user, ex_id, target_sets, target_reps, day, position)
        total_minutes += minutes
        note = rng.choice(EXERCISE_NOTES) if rng.random() < 0.05 else None
        exercises.append({"exercise_id": ex_id, "notes": note, "superset": None, "sets": sets})

    is_arm_day = title in ("Arm Day", "Quick Arms")
    if len(exercises) >= 4 and rng.random() < (0.7 if is_arm_day else 0.25):
        last_two = exercises[-2:]
        if all(not PROFILE_ALL[e["exercise_id"]][2] and PROFILE_ALL[e["exercise_id"]][0] != "cardio"
               for e in last_two):
            for e in last_two:
                e["superset"] = 1

    if in_progress:
        done_through = max(1, len(exercises) // 2)
        for position, e in enumerate(exercises, start=1):
            for i, s in enumerate(e["sets"]):
                s["completed"] = position < done_through or (position == done_through and i < len(e["sets"]) - 1)
                if not s["completed"]:
                    s["rpe"] = None
        end = None
        description = None
    else:
        for e in exercises:
            for s in e["sets"]:
                s["completed"] = rng.random() > 0.025
                if not s["completed"]:
                    s["rpe"] = None
        end = start + dt.timedelta(minutes=round(total_minutes * rng.uniform(0.9, 1.15)))
        if gap >= 8:
            description = "Back after a break."
        else:
            description = rng.choice(WORKOUT_NOTES) if rng.random() < 0.12 else None

    return {"user_id": user["id"], "routine_id": routine["id"] if routine else None, "title": title,
            "description": description, "start": start, "end": end, "exercises": exercises}


# ---------------------------------------------------------------------------
# Demo account: real history from a Hevy export
# ---------------------------------------------------------------------------
def load_demo_history(user, all_workouts, exercises, also_works, instructions, custom_rows,
                      muscle_id, next_ex_id):
    """Swaps the demo user's synthetic data for DEMO_HISTORY. Everything is still generated
    first and then dropped, so the random sequence (and every other user's data) is unchanged.
    Mutates the lists in place and returns the next free exercise id."""
    dropped = {row[0] for row in custom_rows if row[1] == user["id"]}
    custom_rows[:] = [row for row in custom_rows if row[1] != user["id"]]
    exercises[:] = [row for row in exercises if row[0] not in dropped]
    also_works[:] = [row for row in also_works if row[0] not in dropped]
    instructions[:] = [row for row in instructions if row[0] not in dropped]
    all_workouts[:] = [w for w in all_workouts if w["user_id"] != user["id"]]
    user["routines"] = []

    workouts = hevy.read_csv(DEMO_HISTORY.read_text(encoding="utf-8-sig"))
    user["unit"] = "lb"
    user["created"] = min(w["start"] for w in workouts) - dt.timedelta(days=1)
    others_custom = {row[0] for row in custom_rows}
    by_name = {}
    for ex_id, _, name, _ in exercises:
        if ex_id not in others_custom:
            by_name.setdefault(name, ex_id)

    def exercise_id(name):
        nonlocal next_ex_id
        found = by_name.get(name) or by_name.get(hevy.LIBRARY_NAMES.get(name))
        if found:
            return found
        exercises.append((next_ex_id, muscle_id[hevy.guess_muscle(name)], name, hevy.guess_equipment(name)))
        custom_rows.append((next_ex_id, user["id"], user["created"]))
        by_name[name] = next_ex_id
        next_ex_id += 1
        return next_ex_id - 1

    for w in workouts:
        all_workouts.append({
            "user_id": user["id"], "routine_id": None, "title": w["title"], "description": w["description"],
            "start": w["start"], "end": w["end"] or w["start"],
            "exercises": [{"exercise_id": exercise_id(e["name"]), "notes": e["notes"], "superset": e["superset"],
                           "sets": [{"type": s["set_type"], "weight": s["weight_lbs"], "reps": s["reps"],
                                     "distance": s["distance_m"], "duration": s["duration_seconds"],
                                     "rpe": s["rpe"], "completed": True} for s in e["sets"]]}
                          for e in w["exercises"]],
        })
    return next_ex_id


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    muscles, muscle_id, exercises, also_works, instructions = load_library()

    users = make_users()
    active_users = [u for u in users if u["active"]]

    # Custom exercises get the ids AUTO_INCREMENT would assign after the library.
    next_ex_id = max(e[0] for e in exercises) + 1
    custom_rows = []
    assignments = [(owner, spec) for owner in rng.sample(active_users, 10)
                   for spec in rng.sample(CUSTOM_EXERCISES, rng.choice([1, 1, 2]))]
    for owner, spec in assignments:
        name, primary, equipment, secondary, profile, steps = spec
        exercises.append((next_ex_id, muscle_id[primary], name, equipment))
        for m in secondary:
            also_works.append((next_ex_id, muscle_id[m]))
        for step in steps:
            instructions.append((next_ex_id, step))
        PROFILE_ALL[next_ex_id] = profile
        created = owner["created"] + dt.timedelta(minutes=rng.randint(10, 600))
        custom_rows.append((next_ex_id, owner["id"], created))
        owner["customs"].append(next_ex_id)
        next_ex_id += 1

    routine_id = 1
    for u in users:
        routine_id = build_routines(u, routine_id)
        for ex_id in u["customs"]:
            if rng.random() < 0.8:
                target = rng.choice([r for r in u["routines"] if not r["cardio"]])
                kind = PROFILE_ALL[ex_id][0]
                target["items"].append([ex_id, 3, None if kind in ("timew", "cardio") else
                                        (rng.choice([8, 10, 12]) if kind == "w" else 8)])

    all_workouts = []
    for u in users:
        all_workouts.extend(simulate_workouts(u))

    # A few users are mid-workout right now (end_time NULL).
    for u in rng.sample(active_users, 3):
        lifting = [r for r in u["routines"] if not r["cardio"]]
        all_workouts.append(make_workout(u, NOW.date(), rng.choice(lifting), None, 0, in_progress=True))

    next_ex_id = load_demo_history(users[0], all_workouts, exercises, also_works, instructions,
                                   custom_rows, muscle_id, next_ex_id)
    all_workouts.sort(key=lambda w: w["start"])

    user_rows = [(u["id"], u["username"], u["email"], u["password"], u["first"], u["last"], u["phone"],
                  u["unit"], u["created"]) for u in users]
    routine_rows, has_rows = [], []
    for u in users:
        for r in u["routines"]:
            routine_rows.append((r["id"], u["id"], r["name"], r["notes"]))
            for position, (ex_id, target_sets, target_reps) in enumerate(r["items"], start=1):
                has_rows.append((r["id"], ex_id, position, target_sets, target_reps))

    workout_rows, we_rows, set_rows = [], [], []
    for workout_id, w in enumerate(all_workouts, start=1):
        workout_rows.append((workout_id, w["user_id"], w["routine_id"], w["title"], w["description"],
                             w["start"], w["end"]))
        for position, e in enumerate(w["exercises"], start=1):
            we_rows.append((workout_id, position, e["exercise_id"], e["notes"], e["superset"]))
            for set_index, s in enumerate(e["sets"], start=1):
                set_rows.append((workout_id, position, set_index, s["type"], s["weight"], s["reps"],
                                 s["distance"], s["duration"], s["rpe"], s["completed"]))

    tables = [
        ("MuscleGroup", ["muscle_group_id", "name"], [(muscle_id[m], m) for m in muscles]),
        ("Exercise", ["exercise_id", "primary_muscle_group_id", "name", "equipment"], exercises),
        ("AlsoWorks", ["exercise_id", "muscle_group_id"], also_works),
        ("ExerciseInstruction", ["exercise_id", "instruction"], instructions),
        ("`User`", ["user_id", "username", "email", "password", "first_name", "last_name", "phone",
                    "weight_unit", "created_at"], user_rows),
        ("CustomExercise", ["exercise_id", "user_id", "created_at"], custom_rows),
        ("Routine", ["routine_id", "user_id", "name", "notes"], routine_rows),
        ("Has", ["routine_id", "exercise_id", "position", "target_sets", "target_reps"], has_rows),
        ("Workout", ["workout_id", "user_id", "routine_id", "title", "description", "start_time", "end_time"],
         workout_rows),
        ("WorkoutExercise", ["workout_id", "position", "exercise_id", "notes", "superset_id"], we_rows),
        ("`Set`", ["workout_id", "position", "set_index", "set_type", "weight", "reps", "distance",
                   "duration_seconds", "rpe", "completed"], set_rows),
    ]

    header = [
        "-- =====================================================================",
        "-- CS 4750 Project - Milestone 2",
        "-- 03_data.sql : data for every table (generated by scripts/generate_data.py)",
        "--",
        "-- Exercise library: https://github.com/hasaneyldrm/exercises-dataset (MIT)",
        "-- Users / routines / workout logs: synthetic, realistic training data",
        "-- User 1 (akhil.gogineni): real workout history from scripts/source_data/workout_data.csv",
        f"-- All generated users have the password: {SEED_PASSWORD.decode()} (stored as bcrypt hashes)",
        "--",
        "-- Row counts:",
    ] + [f"--   {name.strip('`'):<20} {len(rows):>6}" for name, _, rows in tables] + [
        "-- Run after 01_schema.sql and 02_advanced.sql.",
        "-- =====================================================================",
        "",
        "START TRANSACTION;",
        "",
    ]
    body = [insert_statements(name, cols, rows) for name, cols, rows in tables]
    OUTPUT.write_text("\n".join(header) + "\n\n".join(body) + "\n\nCOMMIT;\n", encoding="utf-8")

    for name, _, rows in tables:
        print(f"{name.strip('`'):<20} {len(rows):>6}")
    print(f"wrote {OUTPUT} ({OUTPUT.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
