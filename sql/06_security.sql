-- Creates the admin, developer and app roles and users, each with least-privilege grants.
-- Run as the Cloud SQL root user after 01-03. scripts/setup_cloudsql.sh fills in
-- the __..._PASSWORD__ placeholders, so no real passwords are stored in the repo.

-- create the three roles
CREATE ROLE IF NOT EXISTS 'lite_admin_role', 'lite_dev_role', 'lite_app_role';

-- admin role: full control of lite_db
GRANT ALL PRIVILEGES ON lite_db.* TO 'lite_admin_role';

-- developer role: read, write and run procedures, but no deletes
GRANT SELECT, INSERT, UPDATE, DELETE, EXECUTE, SHOW VIEW ON lite_db.* TO 'lite_dev_role';
REVOKE DELETE ON lite_db.* FROM 'lite_dev_role';

-- app role: muscle groups are read-only
GRANT SELECT ON lite_db.MuscleGroup TO 'lite_app_role';

-- app role: browse and create exercises and their details, and delete exercises
GRANT SELECT, INSERT, DELETE ON lite_db.Exercise            TO 'lite_app_role';
GRANT SELECT, INSERT         ON lite_db.CustomExercise      TO 'lite_app_role';
GRANT SELECT, INSERT         ON lite_db.AlsoWorks           TO 'lite_app_role';
GRANT SELECT, INSERT         ON lite_db.ExerciseInstruction TO 'lite_app_role';

-- app role: register users and edit profiles, but never delete them directly
GRANT SELECT, INSERT, UPDATE ON lite_db.`User` TO 'lite_app_role';

-- app role: full read and write on routines, workouts and sets
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.Routine         TO 'lite_app_role';
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.Has             TO 'lite_app_role';
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.Workout         TO 'lite_app_role';
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.WorkoutExercise TO 'lite_app_role';
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.`Set`           TO 'lite_app_role';

-- app role: run the two stored procedures
GRANT EXECUTE ON PROCEDURE lite_db.start_workout_from_routine TO 'lite_app_role';
GRANT EXECUTE ON PROCEDURE lite_db.delete_user_account        TO 'lite_app_role';

-- create the developer logins (password must be changed on first login) and the app login
CREATE USER IF NOT EXISTS 'akhil'@'%'   IDENTIFIED BY '__DEV_TEMP_PASSWORD__' PASSWORD EXPIRE;
CREATE USER IF NOT EXISTS 'pranav'@'%'  IDENTIFIED BY '__DEV_TEMP_PASSWORD__' PASSWORD EXPIRE;
CREATE USER IF NOT EXISTS 'william'@'%' IDENTIFIED BY '__DEV_TEMP_PASSWORD__' PASSWORD EXPIRE;
CREATE USER IF NOT EXISTS 'lite_app'@'%' IDENTIFIED BY '__APP_PASSWORD__';

-- give each user their role
GRANT 'lite_admin_role' TO 'akhil'@'%';
GRANT 'lite_dev_role'   TO 'pranav'@'%', 'william'@'%';
GRANT 'lite_app_role'   TO 'lite_app'@'%';

-- turn the roles on automatically at login
SET DEFAULT ROLE ALL TO 'akhil'@'%', 'pranav'@'%', 'william'@'%', 'lite_app'@'%';
