# Lite: workout tracker (CS 4750 final project)

Akhil Gogineni (pqa3up), Pranav Kulkarni (sff9kd), William Wo (spn7qm)

Lite is a web app for logging workouts. It is a Flask app with hand-written SQL (no ORM) and a shared
MySQL 8 database on Google Cloud SQL.

## Project layout

| Path | What it is |
|---|---|
| `sql/01_schema.sql` | The 11 tables with CHECK constraints |
| `sql/02_advanced.sql` | Triggers and stored procedures |
| `sql/03_data.sql` | Generated data (from `scripts/generate_data.py`) |
| `sql/04_queries.sql` | Every query the app runs, written as plain SQL (Milestone 2) |
| `sql/06_security.sql` | Roles, accounts, GRANT/REVOKE |
| `scripts/setup_cloudsql.sh` | Creates the Cloud SQL instance and loads the SQL files |
| `app/` | The Flask app (one file per feature area, templates, static files) |
| `docs/` | Smoke-test checklist, demo script, report plan |

## 1. Create the shared database (once, by Akhil)

Requires the `gcloud` CLI, the `mysql` client, and `cloud-sql-proxy`
(`brew install mysql-client cloud-sql-proxy`).

```bash
# gcloud on Python 3.13 crashes with "No module named imp"; point it at the system Python:
export CLOUDSDK_PYTHON=/usr/bin/python3
gcloud auth login
gcloud auth application-default login     # lets cloud-sql-proxy use your account

PROJECT_ID=your-project-id \
DB_ROOT_PASSWORD='choose-one' APP_DB_PASSWORD='choose-one' DEV_TEMP_PASSWORD='choose-one' \
./scripts/setup_cloudsql.sh
```

Use passwords without `/` or `&`, because the script inserts them with `sed`.

The script creates a MySQL 8 instance with `log_bin_trust_function_creators=on` (required for the
triggers), creates `lite_db`, loads files 01, 02, 03, and 06, and prints the instance's connection name.

Each teammate's MySQL account (`akhil`, `pranav`, `william`) starts with `DEV_TEMP_PASSWORD` and must choose
a new password the first time they connect:

```bash
mysql -h 127.0.0.1 -P 3306 -u pranav -p
ALTER USER USER() IDENTIFIED BY 'your-new-password';
```

## 2. Run the app locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then fill in SECRET_KEY and DB_PASS (the lite_app password)
```

In one terminal, start the Cloud SQL Auth Proxy (Akhil shares the connection name `PROJECT:REGION:lite-mysql`):

```bash
cloud-sql-proxy PROJECT:REGION:lite-mysql --port 3306
```

In another terminal, start the app:

```bash
python run.py
```

Open http://127.0.0.1:5001.

The demo account is `akhil.gogineni` with the password `Password123!`. Every generated user has that
password, so you can log in as a second user (for example `jacksons998`) in another browser.

The app connects only as `lite_app`, the restricted account created by `06_security.sql`.

## 3. Deploying to Cloud Run later (optional extra credit)

All settings come from environment variables, so deploying needs no code changes:

1. Add a `Dockerfile` that installs `requirements.txt` and runs
   `gunicorn -w 3 -b :$PORT run:app`.
2. Run `gcloud run deploy lite --source . --add-cloudsql-instances PROJECT:REGION:lite-mysql`.
3. Set these environment variables on the service:
   - `SECRET_KEY`
   - `DB_USER=lite_app`, `DB_PASS`, `DB_NAME=lite_db`
   - `INSTANCE_UNIX_SOCKET=/cloudsql/PROJECT:REGION:lite-mysql`
   - `SESSION_COOKIE_SECURE=1`
