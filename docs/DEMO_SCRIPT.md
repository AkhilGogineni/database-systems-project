# 10-minute demo script

Before the demo: start the Cloud SQL Auth Proxy and `python run.py`. Open two browsers. Log in as
account A (with imported Hevy history) in browser A, and keep browser B (or a private window) logged out.

| Time | Who | What to show |
|---|---|---|
| 0:00-1:00 | Akhil | What Lite is. The app runs in Flask and the data lives in Cloud SQL (show the instance in the GCP console). All 11 tables. |
| 1:00-2:00 | Akhil | Register a new user in browser B, log out, and log back in (returning user). Show that `/history` while logged out redirects to login. |
| 2:00-4:00 | Akhil | Browser A: start "Upper A" from a routine (stored procedure). On the workout page, edit a set, tick Done, add a set, delete a set, and add an exercise, all without a reload. Enter a weight of -5 to show the CHECK constraint message. Finish the workout. |
| 4:00-6:00 | Pranav | Exercises: search and filter by muscle and equipment, then open a detail page. Create a custom exercise (try secondary = primary first to show the trigger). Create a routine, add exercises, rename it, remove one. Import / Export: export the CSV, import the sample, re-import to show the duplicates being skipped, then import a bad file to show the rollback. |
| 6:00-8:00 | William | History: date filter and newest/oldest sort. Workout detail: edit the title/date (show the end-before-start error), swap an exercise, delete a workout. Progress: an exercise's history table. Profile: edit, switch lb/kg. |
| 8:00-9:00 | William | Security: in browser B as account B, paste a workout URL from browser A to get a 404. Both users log sets at the same time. |
| 9:00-10:00 | Akhil | Database security: in the mysql client, show `SHOW GRANTS` for `lite_app_role` and `lite_dev_role`, then a denied `DELETE` as `lite_app` and as `pranav`. |

## Code walkthroughs (one per person, if asked)
- **Akhil:** `app/db.py` (parameterized queries, `transaction()`, error messages), `app/workouts.py` `add_exercise` (row lock with `FOR UPDATE`, then A9), and `static/workout.js`.
- **Pranav:** `app/library.py` `new_exercise` (A4 in one transaction) and `app/csv_io.py` `save_workouts` (A12/A14 in one transaction, CHECK errors reported by row).
- **William:** `app/history.py` `history` (R14 with whitelisted sort), `edit` (U12 plus `chk_workout_times`), and `app/profile.py` `delete_account` (`CALL delete_user_account`).
