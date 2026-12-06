"""Reading and writing workout CSVs in the Hevy export format.

Plain Python with no Flask or database code, so both the app (app/csv_io.py)
and the seed generator (scripts/generate_data.py) can use it.
"""
import csv
import io
from datetime import datetime

COLUMNS = ["title", "start_time", "end_time", "description", "exercise_title", "superset_id",
           "exercise_notes", "set_index", "set_type", "weight_lbs", "reps", "distance_miles",
           "duration_seconds", "rpe"]
SET_TYPES = ("warmup", "normal", "dropset", "failure")
DATE_FORMAT = "%d %b %Y, %H:%M"          # 1 Oct 2026, 12:44
LB_PER_KG = 2.20462
METERS_PER_MILE = 1609.344
FORMULA_CHARS = ("=", "+", "-", "@")

# Hevy exercise names that match an exercise already in our library.
# Names not listed here (and not an exact library name) become a custom exercise.
LIBRARY_NAMES = {
    "Bench Press (Barbell)": "Barbell Bench Press",
    "Bench Press (Dumbbell)": "Dumbbell Bench Press",
    "Incline Bench Press (Barbell)": "Barbell Incline Bench Press",
    "Incline Bench Press (Dumbbell)": "Dumbbell Incline Bench Press",
    "Incline Bench Press (Smith Machine)": "Smith Incline Bench Press",
    "Decline Bench Press (Barbell)": "Barbell Decline Bench Press",
    "Incline Chest Press (Machine)": "Lever Incline Chest Press",
    "Chest Press (Machine)": "Lever Chest Press",
    "Chest Fly (Machine)": "Lever Seated Fly",
    "Chest Fly (Dumbbell)": "Dumbbell Fly",
    "Cable Fly Crossovers": "Cable Standing Fly",
    "Low Cable Fly Crossovers": "Cable Low Fly",
    "Chest Dip": "Chest Dip",
    "Chest Dip (Weighted)": "Chest Dip",
    "Push Up": "Push-Up",
    "Deadlift (Barbell)": "Barbell Deadlift",
    "Romanian Deadlift (Barbell)": "Barbell Romanian Deadlift",
    "Romanian Deadlift (Dumbbell)": "Dumbbell Romanian Deadlift",
    "Squat (Barbell)": "Barbell Full Squat",
    "Front Squat": "Barbell Front Squat",
    "Front Squat (Barbell)": "Barbell Front Squat",
    "Hack Squat (Machine)": "Sled Hack Squat",
    "Goblet Squat": "Kettlebell Goblet Squat",
    "Leg Press (Machine)": "Sled 45 Degrees Leg Press",
    "Leg Extension (Machine)": "Lever Leg Extension",
    "Lying Leg Curl (Machine)": "Lever Lying Leg Curl",
    "Seated Leg Curl (Machine)": "Lever Seated Leg Curl",
    "Hip Abduction (Machine)": "Lever Seated Hip Abduction",
    "Hip Adduction (Machine)": "Lever Seated Hip Adduction",
    "Seated Calf Raise": "Lever Seated Calf Raise",
    "Standing Calf Raise (Machine)": "Lever Standing Calf Raise",
    "Standing Calf Raise (Smith)": "Smith Standing Leg Calf Raise",
    "Calf Press (Machine)": "Sled 45 Degrees Calf Press",
    "Lat Pulldown (Cable)": "Cable Pulldown",
    "Straight Arm Lat Pulldown (Cable)": "Cable Straight Arm Pulldown",
    "Pull Up": "Pull-Up",
    "Pull Up (Weighted)": "Weighted Pull-Up",
    "Chin Up": "Chin-Up",
    "Bent Over Row (Barbell)": "Barbell Bent over Row",
    "Dumbbell Row": "Dumbbell One Arm Bent-Over Row",
    "Seated Row (Machine)": "Lever Seated Row",
    "Seated Cable Row - Bar Grip": "Cable Seated Row",
    "Seated Cable Row - V Grip (Cable)": "Cable Seated Row",
    "Seated Cable Row - Bar Wide Grip": "Cable Seated Wide-Grip Row",
    "T Bar Row": "Lever T Bar Row",
    "Iso-Lateral Row (Machine)": "Lever Unilateral Row",
    "Iso-Lateral High Row (Machine)": "Lever High Row",
    "Lateral Raise (Cable)": "Cable Lateral Raise",
    "Lateral Raise (Dumbbell)": "Dumbbell Lateral Raise",
    "Lateral Raise (Machine)": "Lever Lateral Raise",
    "Rear Delt Reverse Fly (Machine)": "Lever Seated Reverse Fly",
    "Rear Delt Reverse Fly (Dumbbell)": "Dumbbell Reverse Fly",
    "Shoulder Press (Dumbbell)": "Dumbbell Seated Shoulder Press",
    "Seated Shoulder Press (Machine)": "Lever Shoulder Press",
    "Smith Machine Shoulder Press": "Smith Shoulder Press",
    "Seated Overhead Press (Barbell)": "Barbell Seated Overhead Press",
    "Bicep Curl (Barbell)": "Barbell Curl",
    "Bicep Curl (Dumbbell)": "Dumbbell Biceps Curl",
    "Hammer Curl (Dumbbell)": "Dumbbell Hammer Curl",
    "Hammer Curl (Cable)": "Cable Hammer Curl (with Rope)",
    "Preacher Curl (Barbell)": "Barbell Preacher Curl",
    "Preacher Curl (Dumbbell)": "Dumbbell Preacher Curl",
    "Preacher Curl (Machine)": "Lever Preacher Curl",
    "Seated Incline Hammer Curl (Dumbbell)": "Dumbbell Incline Hammer Curl",
    "Triceps Pushdown": "Cable Pushdown",
    "Triceps Rope Pushdown": "Cable Pushdown (with Rope Attachment)",
    "Triceps Extension (Cable)": "Cable Overhead Triceps Extension (rope Attachment)",
    "Skullcrusher (Barbell)": "Barbell Lying Triceps Extension Skull Crusher",
    "Leg Raise Parallel Bars": "Vertical Leg Raise (on Parallel Bars)",
    "Crunch": "Crunch Floor",
    "Crunch (Weighted)": "Weighted Crunch",
    "Decline Crunch (Weighted)": "Decline Crunch",
    "Cable Crunch": "Cable Kneeling Crunch",
    "Back Extension (Weighted Hyperextension)": "Hyperextension",
    "Back Extension (Hyperextension)": "Hyperextension",
    "Back Extension (Machine)": "Lever Back Extension",
}

# For exercises we have to create: first keyword found in the name picks the muscle group.
MUSCLE_KEYWORDS = [
    ("stair", "Cardiovascular System"), ("treadmill", "Cardiovascular System"),
    ("running", "Cardiovascular System"), ("cycling", "Cardiovascular System"),
    ("elliptical", "Cardiovascular System"), ("rowing machine", "Cardiovascular System"),
    ("calf", "Calves"), ("abduct", "Abductors"), ("adduct", "Adductors"),
    ("leg curl", "Hamstrings"), ("deadlift", "Hamstrings"),
    ("squat", "Quadriceps"), ("leg press", "Quadriceps"), ("leg extension", "Quadriceps"), ("lunge", "Quadriceps"),
    ("hip thrust", "Glutes"), ("glute", "Glutes"),
    ("face pull", "Shoulders"), ("rear delt", "Shoulders"), ("reverse fly", "Shoulders"),
    ("lateral raise", "Shoulders"), ("shoulder press", "Shoulders"), ("overhead press", "Shoulders"),
    ("tricep", "Triceps"), ("pushdown", "Triceps"), ("pressdown", "Triceps"), ("skull", "Triceps"),
    ("curl", "Biceps"),
    ("pulldown", "Lats"), ("pull up", "Lats"), ("pull-up", "Lats"), ("chin up", "Lats"),
    ("shrug", "Traps"), ("row", "Upper Back"),
    ("back extension", "Lower Back"), ("hyperextension", "Lower Back"),
    ("fly", "Chest"), ("flies", "Chest"), ("flys", "Chest"), ("bench", "Chest"), ("chest", "Chest"),
    ("dip", "Chest"), ("push up", "Chest"),
    ("crunch", "Abs"), ("leg raise", "Abs"), ("plank", "Abs"), ("sit up", "Abs"),
]
EQUIPMENT_KEYWORDS = [("smith", "Smith Machine"), ("barbell", "Barbell"), ("dumbbell", "Dumbbell"),
                      ("cable", "Cable"), ("machine", "Leverage Machine"), ("weighted", "Weighted"),
                      ("band", "Band"), ("kettlebell", "Kettlebell")]
DEFAULT_MUSCLE = "Abs"


class HevyError(Exception):
    pass


def guess_muscle(name):
    lower = name.lower()
    return next((muscle for word, muscle in MUSCLE_KEYWORDS if word in lower), DEFAULT_MUSCLE)


def guess_equipment(name):
    lower = name.lower()
    return next((equipment for word, equipment in EQUIPMENT_KEYWORDS if word in lower), None)


def csv_safe(value):
    """Stops spreadsheet apps from running a cell as a formula."""
    if isinstance(value, str) and value.startswith(FORMULA_CHARS):
        return "'" + value
    return value


def text(value):
    value = (value or "").strip()
    if value.startswith("'") and value[1:2] in FORMULA_CHARS:
        value = value[1:]
    return value


def number(value, field, whole=False):
    value = text(value)
    if not value:
        return None
    try:
        result = float(value)
    except ValueError:
        raise ValueError(f"{field} must be a number.")
    if result != result or result in (float("inf"), float("-inf")):
        raise ValueError(f"{field} must be a number.")
    if whole:
        if result != int(result):
            raise ValueError(f"{field} must be a whole number.")
        return int(result)
    return result


def parse_time(value, field):
    value = text(value)
    if not value:
        return None
    for fmt in (DATE_FORMAT, "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            pass
    raise ValueError(f"{field} must look like 1 Oct 2026, 12:44.")


def read_csv(text_data, max_rows=20000):
    """Parses a Hevy CSV into workouts. Raises HevyError listing bad rows.

    Returns a list of {title, description, start, end, exercises}, where each
    exercise is {name, notes, superset, sets} and each set is a dict with
    set_type, weight_lbs, reps, distance_m, duration_seconds, rpe.
    Rows for one exercise are consecutive; a new block starts when the
    exercise changes or set_index goes back down.
    """
    reader = csv.DictReader(io.StringIO(text_data))
    missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
    if missing:
        raise HevyError("The CSV is missing these columns: " + ", ".join(missing))
    rows = list(reader)
    if not rows:
        raise HevyError("The CSV has no data rows.")
    if len(rows) > max_rows:
        raise HevyError(f"Please import at most {max_rows} rows at a time.")

    workouts, errors = {}, []
    last = {}  # workout key -> (exercise name, set_index) of the previous row
    for line, raw in enumerate(rows, start=2):  # line 1 is the header
        try:
            start = parse_time(raw["start_time"], "start_time")
            if start is None:
                raise ValueError("start_time is required.")
            end = parse_time(raw["end_time"], "end_time")
            name = text(raw["exercise_title"])
            if not name:
                raise ValueError("exercise_title is required.")
            if len(name) > 100:
                raise ValueError("exercise_title must be 100 characters or fewer.")
            set_index = number(raw["set_index"], "set_index", whole=True)
            if set_index is None:
                raise ValueError("set_index is required.")
            set_type = text(raw["set_type"]).lower() or "normal"
            reps = number(raw["reps"], "reps", whole=True)
            distance = number(raw["distance_miles"], "distance_miles")
            duration = number(raw["duration_seconds"], "duration_seconds", whole=True)
            if reps is not None:
                # Hevy writes 0 for time/distance on ordinary lifting sets
                distance = distance or None
                duration = duration or None
            superset = number(raw["superset_id"], "superset_id", whole=True)
            values = {
                "set_type": set_type,
                "weight_lbs": number(raw["weight_lbs"], "weight_lbs"),
                "reps": reps,
                "distance_m": None if distance is None else round(distance * METERS_PER_MILE, 2),
                "duration_seconds": duration,
                "rpe": number(raw["rpe"], "rpe"),
            }
        except ValueError as exc:
            errors.append(f"Row {line}: {exc}")
            continue

        title = text(raw["title"])[:100] or None
        key = (start, title)
        workout = workouts.setdefault(key, {"title": title, "description": text(raw["description"]) or None,
                                            "start": start, "end": end, "exercises": []})
        previous = last.get(key)
        if previous is None or previous[0] != name or set_index <= previous[1]:
            workout["exercises"].append({"name": name, "notes": text(raw["exercise_notes"]) or None,
                                         "superset": None if superset is None else superset + 1, "sets": []})
        last[key] = (name, set_index)
        workout["exercises"][-1]["sets"].append(values)

    if errors:
        more = f" (and {len(errors) - 8} more)" if len(errors) > 8 else ""
        raise HevyError("; ".join(errors[:8]) + more)
    return list(workouts.values())


def weight_from_lbs(weight_lbs, unit):
    if weight_lbs is None or unit == "lb":
        return weight_lbs
    return round(weight_lbs / LB_PER_KG, 2)


def write_csv(rows, unit):
    """rows: one dict per set, ordered by workout, exercise position, set_index, with keys
    title, description, start_time, end_time, exercise, notes, superset_id, set_index (1-based),
    set_type, weight, reps, distance (m), duration_seconds, rpe. Weights are in `unit`.
    Matches Hevy's layout: text in quotes, numbers bare, blank numbers left empty."""
    def quoted(value):
        return '"' + str(csv_safe(value or "")).replace('"', '""') + '"'

    def num(value, scale=1.0):
        if value is None:
            return ""
        value = round(float(value) * scale, 2)
        return str(int(value)) if value == int(value) else str(value)

    def when(value):
        return f"{value.day} {value:%b %Y, %H:%M}" if value else ""   # Hevy: no leading zero on the day

    lines = [",".join(quoted(c) for c in COLUMNS)]
    for r in rows:
        weight = r["weight"]
        if weight is not None and unit == "kg":
            weight = round(float(weight) * LB_PER_KG * 20) / 20   # nearest 0.05 lb undoes kg rounding
        lines.append(",".join([
            quoted(r["title"]), quoted(when(r["start_time"])), quoted(when(r["end_time"])),
            quoted(r["description"]), quoted(r["exercise"]),
            "" if r["superset_id"] is None else str(r["superset_id"] - 1),
            quoted(r["notes"]), str(r["set_index"] - 1), quoted(r["set_type"]),
            num(weight), num(r["reps"]), num(r["distance"], 1 / METERS_PER_MILE),
            num(r["duration_seconds"]), num(r["rpe"]),
        ]))
    return "\n".join(lines) + "\n"
