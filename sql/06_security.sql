-- Creates the admin, developer and app roles and users, each with least-privilege grants.
-- Run as the Cloud SQL root user after 01-03. scripts/setup_cloudsql.sh fills in
-- the __..._PASSWORD__ placeholders, so no real passwords are stored in the repo.

CREATE ROLE IF NOT EXISTS 'lite_admin_role', 'lite_dev_role', 'lite_app_role';

GRANT ALL PRIVILEGES ON lite_db.* TO 'lite_admin_role';

GRANT SELECT, INSERT, UPDATE, DELETE, EXECUTE, SHOW VIEW ON lite_db.* TO 'lite_dev_role';
REVOKE DELETE ON lite_db.* FROM 'lite_dev_role';

GRANT SELECT ON lite_db.MuscleGroup TO 'lite_app_role';

GRANT SELECT, INSERT, DELETE ON lite_db.Exercise            TO 'lite_app_role';
GRANT SELECT, INSERT         ON lite_db.CustomExercise      TO 'lite_app_role';
GRANT SELECT, INSERT         ON lite_db.AlsoWorks           TO 'lite_app_role';
GRANT SELECT, INSERT         ON lite_db.ExerciseInstruction TO 'lite_app_role';

GRANT SELECT, INSERT, UPDATE ON lite_db.`User` TO 'lite_app_role';

GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.Routine         TO 'lite_app_role';
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.Has             TO 'lite_app_role';
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.Workout         TO 'lite_app_role';
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.WorkoutExercise TO 'lite_app_role';
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.`Set`           TO 'lite_app_role';

GRANT EXECUTE ON PROCEDURE lite_db.start_workout_from_routine TO 'lite_app_role';
GRANT EXECUTE ON PROCEDURE lite_db.delete_user_account        TO 'lite_app_role';

CREATE USER IF NOT EXISTS 'akhil'@'%'   IDENTIFIED BY '__DEV_TEMP_PASSWORD__' PASSWORD EXPIRE;
CREATE USER IF NOT EXISTS 'pranav'@'%'  IDENTIFIED BY '__DEV_TEMP_PASSWORD__' PASSWORD EXPIRE;
CREATE USER IF NOT EXISTS 'william'@'%' IDENTIFIED BY '__DEV_TEMP_PASSWORD__' PASSWORD EXPIRE;
CREATE USER IF NOT EXISTS 'lite_app'@'%' IDENTIFIED BY '__APP_PASSWORD__';

GRANT 'lite_admin_role' TO 'akhil'@'%';
GRANT 'lite_dev_role'   TO 'pranav'@'%', 'william'@'%';
GRANT 'lite_app_role'   TO 'lite_app'@'%';

SET DEFAULT ROLE ALL TO 'akhil'@'%', 'pranav'@'%', 'william'@'%', 'lite_app'@'%';
