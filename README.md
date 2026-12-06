# Lite: workout tracker (CS 4750 final project)

Akhil Gogineni (pqa3up), Pranav Kulkarni (sff9kd), William Wo (spn7qm)

Lite is a web app for logging workouts. It is a Flask app with hand-written SQL (no ORM) and a shared
MySQL 8 database on Google Cloud SQL.

## Project layout

| Path | What it is |
|---|---|
| `sql/01_schema.sql` | The 11 tables with CHECK constraints |
| `sql/02_advanced.sql` | Triggers and stored procedures |
| `sql/03_data.sql` | The shared exercise library (from `scripts/generate_data.py`); no users or workouts |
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

No accounts are seeded. Click **Sign up** to make one, then load your history on **Import / Export**
(a Hevy CSV export works). For a second user, sign up again in another browser or a private window.

The app connects only as `lite_app`, the restricted account created by `06_security.sql`.

## 3. Deploying to Cloud Run (optional extra credit)

The repo has a `Dockerfile` (gunicorn, 3 workers) and a `.gcloudignore`. All settings come from
environment variables, so no code changes are needed. Run from the repo root, with the Cloud SQL
instance from step 1 already set up. Replace `PROJECT_ID` and the `lite_app` password.

```bash
gcloud auth login
gcloud config set project PROJECT_ID
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com \
    secretmanager.googleapis.com sqladmin.googleapis.com

CONN=$(gcloud sql instances describe lite-mysql --format='value(connectionName)')
PROJECT_NUMBER=$(gcloud projects describe PROJECT_ID --format='value(projectNumber)')
SA=$PROJECT_NUMBER-compute@developer.gserviceaccount.com    # the account Cloud Run runs as

# Secrets live in Secret Manager, not in the service's plain environment variables
python3 -c "import secrets; print(secrets.token_hex(32), end='')" | gcloud secrets create lite-secret-key --data-file=-
printf '%s' 'THE_LITE_APP_PASSWORD' | gcloud secrets create lite-db-pass --data-file=-

gcloud projects add-iam-policy-binding PROJECT_ID --member=serviceAccount:$SA --role=roles/cloudsql.client
gcloud projects add-iam-policy-binding PROJECT_ID --member=serviceAccount:$SA --role=roles/secretmanager.secretAccessor

gcloud run deploy lite --source . --region us-east4 --allow-unauthenticated \
    --add-cloudsql-instances $CONN \
    --set-env-vars DB_USER=lite_app,DB_NAME=lite_db,INSTANCE_UNIX_SOCKET=/cloudsql/$CONN,SESSION_COOKIE_SECURE=1 \
    --set-secrets SECRET_KEY=lite-secret-key:latest,DB_PASS=lite-db-pass:latest
```

The last command builds the image with Cloud Build (answer "Y" if it asks to create an Artifact
Registry repository) and prints the public `https://lite-....run.app` URL. To ship a new version,
run only the `gcloud run deploy` command again. Logs: `gcloud run services logs read lite --region us-east4`.
