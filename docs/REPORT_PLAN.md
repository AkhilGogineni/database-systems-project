# Report plan

Write the report in one shared Google Doc and submit it as a single PDF. Put all three names and computing IDs at the top:
Akhil Gogineni (pqa3up), Pranav Kulkarni (sff9kd), William Wo (spn7qm).

| Section | Points | Owner | Sources in the repo |
|---|---|---|---|
| Database design | 4 | William | Milestone 1 E-R diagram (unchanged); `sql/01_schema.sql` (note that `Set` and `User` are in backticks; list the data types and CHECK constraints) |
| Database programming, hosting, deployment | 4 | Akhil | Cloud SQL instance details and screenshots; where the app runs; setup and run steps from `README.md`; GitHub link (make sure graders have access) |
| Advanced SQL | 6 | Pranav | `sql/01_schema.sql` (the `chk_*` constraints), `sql/02_advanced.sql` (4 triggers, 2 procedures); which feature uses each one; how the app shows their errors (`app/db.py` `error_message`) |
| Database-level security | 8 | Akhil | `sql/06_security.sql`: the three roles, who gets which, GRANT/REVOKE statements, and screenshots of denied commands (see the last two items in `docs/SMOKE_TEST.md`) |
| Application-level security | 8 | Pranav and William | Code snippets: bcrypt (`app/auth.py`), `login_required`, parameterized queries (`app/db.py`), CSRF (`app/__init__.py`, `static/workout.js`), ownership checks (`owned_workout`, `owned_routine`), whitelisted `ORDER BY`, secrets in `.env` |
| Reflection and peer evaluation | 5 | Everyone, individually | Submitted separately; do not put it in the report |
