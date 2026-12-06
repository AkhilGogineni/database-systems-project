# Smoke test checklist

Run this before the demo against the shared Cloud SQL database with the app using `lite_app`.
Sign up for account A and import a Hevy CSV export on Import / Export so there is history to test with. Sign up for account B in a private window for the multi-user steps.

## Accounts and returning users
- [ ] Logged out, open `/history`: you are sent to the login page.
- [ ] A wrong password shows "Incorrect username/email or password." (it doesn't say which one was wrong).
- [ ] Register a new account, log out, and log back in as that account (returning user).
- [ ] Logged in, open `/login`: you are sent to the home page.

## Retrieve
- [ ] Home shows the in-progress workout (if any) and recent workouts.
- [ ] History lists workouts with duration, exercise count, sets, and volume.
- [ ] A workout's detail page shows every exercise and set.
- [ ] Exercises: an exercise's detail page shows primary and secondary muscles and instructions.
- [ ] Progress: click an exercise to see top weight, estimated 1RM, and volume per workout.
- [ ] Profile shows your info and lifetime workout count.

## Add
- [ ] Start workout, then Start empty workout. Search "bench", Add, then "+ Add set" (no page reload).
- [ ] Start a workout from a routine (stored procedure `start_workout_from_routine`): its exercises and sets are prefilled.
- [ ] Create a routine and add exercises with target sets and reps.
- [ ] Create a custom exercise with secondary muscles and instructions.

## Update
- [ ] On the workout page, change weight or reps and tick Done: the status shows "Saved" and the row turns green.
- [ ] Finish the workout with notes.
- [ ] On a workout's detail page, change its title and date.
- [ ] On a workout's detail page, use "Wrong exercise?" to swap an exercise.
- [ ] Rename a routine.
- [ ] Edit your profile and switch lb/kg: existing weights are converted.

## Delete
- [ ] Delete a set and remove an exercise on the workout page.
- [ ] Delete a workout, a routine exercise, a routine, and an unused custom exercise.
- [ ] Delete a custom exercise that is used in a logged workout: you get an error and it is kept (FK).
- [ ] Delete account (needs your password; stored procedure `delete_user_account`): you are logged out.

## Search, filter, sort, import, export
- [ ] Exercises: search "press" and filter by muscle group and equipment; page through results.
- [ ] History: filter by a date range and switch between newest and oldest first.
- [ ] Import / Export: download the CSV export.
- [ ] Import `app/static/sample_import.csv` (Hevy format): 2 workouts are added (Hevy names like "Squat (Barbell)" map to library exercises). Import it again: both are skipped as duplicates.
- [ ] Export, then re-import the exported file: every workout is skipped as a duplicate (round trip works).
- [ ] Import a CSV with a negative duration: "Nothing was imported. Workout starting ...: Duration can't be negative."

## Database constraints shown in the UI
- [ ] Workout page: a weight of -5 shows "Weight can't be negative." (CHECK).
- [ ] Workout page: ticking Done on a set with no reps, time, or distance shows an error (CHECK).
- [ ] Workout detail: an end time before the start time shows "A workout can't end before it starts." (CHECK).
- [ ] Custom exercise whose secondary muscle equals its primary muscle: the trigger message is shown.
- [ ] Routine: adding target sets of 50 shows "Target sets must be between 1 and 20." (CHECK).

## Multiple users and security
- [ ] Log in as account A in one browser and account B in another (or a private window). Log sets in both at the same time; both save.
- [ ] As account B, open a workout URL that belongs to account A (for example `/history/<id>`): "That page doesn't exist or isn't yours." (404).
- [ ] Any form submitted without its CSRF token is rejected (400).
- [ ] As `lite_app` in the mysql client, `DELETE FROM `User`` and `DROP TABLE MuscleGroup` are denied.
- [ ] As `pranav` or `william`, `DELETE FROM Workout ...` is denied (REVOKE), but SELECT and UPDATE work.

## Navigation
- [ ] Every page above is reachable from the top navigation bar without typing a URL.
