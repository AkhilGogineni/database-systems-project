-- =====================================================================
-- CS 4750 Project (Lite) - Final Deliverable
-- 06_security.sql : database-level access control
--
-- Run as an administrator (Cloud SQL "root") after 01-03.
-- scripts/setup_cloudsql.sh replaces the __..._PASSWORD__ placeholders
-- so no real passwords are stored in the repository.
--
-- Roles
--   lite_admin_role : project lead (Akhil) - full control of lite_db
--   lite_dev_role   : developers (Pranav, William) - read and change data,
--                     run procedures; no schema changes, no deletes
--   lite_app_role   : the account the running web app uses on behalf of
--                     every end user - only the operations the app performs
-- =====================================================================

CREATE ROLE IF NOT EXISTS 'lite_admin_role', 'lite_dev_role', 'lite_app_role';

-- ---------- Developers ----------
GRANT ALL PRIVILEGES ON lite_db.* TO 'lite_admin_role';

GRANT SELECT, INSERT, UPDATE, DELETE, EXECUTE, SHOW VIEW ON lite_db.* TO 'lite_dev_role';
-- Developers may not delete production data by hand; deletes happen through the app.
REVOKE DELETE ON lite_db.* FROM 'lite_dev_role';

-- ---------- End users (through the web app's account) ----------
-- Read-only reference data
GRANT SELECT ON lite_db.MuscleGroup TO 'lite_app_role';

-- Exercise library: users can read it and add/remove their own custom exercises
GRANT SELECT, INSERT, DELETE ON lite_db.Exercise            TO 'lite_app_role';
GRANT SELECT, INSERT         ON lite_db.CustomExercise      TO 'lite_app_role';
GRANT SELECT, INSERT         ON lite_db.AlsoWorks           TO 'lite_app_role';
GRANT SELECT, INSERT         ON lite_db.ExerciseInstruction TO 'lite_app_role';

-- Accounts: no DELETE here; deleting an account is only possible through
-- the delete_user_account procedure, which removes everything the user owns
GRANT SELECT, INSERT, UPDATE ON lite_db.`User` TO 'lite_app_role';

-- Users' own training data
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.Routine         TO 'lite_app_role';
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.Has             TO 'lite_app_role';
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.Workout         TO 'lite_app_role';
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.WorkoutExercise TO 'lite_app_role';
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.`Set`           TO 'lite_app_role';

GRANT EXECUTE ON PROCEDURE lite_db.start_workout_from_routine TO 'lite_app_role';
GRANT EXECUTE ON PROCEDURE lite_db.delete_user_account        TO 'lite_app_role';

-- ---------- Accounts ----------
-- Developers must choose their own password on first login (PASSWORD EXPIRE).
CREATE USER IF NOT EXISTS 'akhil'@'%'   IDENTIFIED BY '__DEV_TEMP_PASSWORD__' PASSWORD EXPIRE;
CREATE USER IF NOT EXISTS 'pranav'@'%'  IDENTIFIED BY '__DEV_TEMP_PASSWORD__' PASSWORD EXPIRE;
CREATE USER IF NOT EXISTS 'william'@'%' IDENTIFIED BY '__DEV_TEMP_PASSWORD__' PASSWORD EXPIRE;
CREATE USER IF NOT EXISTS 'lite_app'@'%' IDENTIFIED BY '__APP_PASSWORD__';

GRANT 'lite_admin_role' TO 'akhil'@'%';
GRANT 'lite_dev_role'   TO 'pranav'@'%', 'william'@'%';
GRANT 'lite_app_role'   TO 'lite_app'@'%';

SET DEFAULT ROLE ALL TO 'akhil'@'%', 'pranav'@'%', 'william'@'%', 'lite_app'@'%';
