# Lite: workout tracker (CS 4750 final project)

Akhil Gogineni (pqa3up), Pranav Kulkarni (sff9kd), William Wo (spn7qm)

A Flask web app for logging workouts, backed by a MySQL 8 database on Google Cloud SQL.

## What you need

- Python 3.10 or later
- `cloud-sql-proxy` (macOS: `brew install cloud-sql-proxy`)
- The Google Cloud CLI (`gcloud`), signed in to an account with access to the project's Cloud SQL instance

## 1. Clone the repo

```bash
git clone https://github.com/AkhilGogineni/database-systems-project.git
cd database-systems-project
```

## 2. Install the dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 3. Configure

```bash
cp .env.example .env
```

Open `.env` and fill in:

- `SECRET_KEY`: any long random string. To make one, run `python3 -c "import secrets; print(secrets.token_hex(32))"`.
- `DB_PASS`: the password for the `lite_app` database account. Ask the team for it.

## 4. Connect to the database

Sign in once, then start the Cloud SQL Auth Proxy and leave it running:

```bash
gcloud auth application-default login
cloud-sql-proxy PROJECT:REGION:lite-mysql --port 3306
```

Replace `PROJECT:REGION:lite-mysql` with the instance's connection name. Ask the team for it.

## 5. Run the app

In a second terminal:

```bash
cd database-systems-project
source .venv/bin/activate
python run.py
```

Open http://127.0.0.1:5001 and click **Sign up** to create an account.
