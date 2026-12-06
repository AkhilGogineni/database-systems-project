-- Creates the admin and app roles and accounts, each with least-privilege grants.
-- Run as the Cloud SQL root user after 01-03. scripts/setup_cloudsql.sh fills in
-- the __..._PASSWORD__ placeholders, so no real passwords are stored in the repo.

-- create the two roles
CREATE ROLE IF NOT EXISTS 'lite_admin_role', 'lite_app_role';

-- admin role: full control of lite_db
GRANT ALL PRIVILEGES ON lite_db.* TO 'lite_admin_role';

-- app role: muscle groups are read-only
GRANT SELECT ON lite_db.MuscleGroup TO 'lite_app_role';

-- app role: browse and create exercises and their details, and delete exercises
GRANT SELECT, INSERT, DELETE ON lite_db.Exercise            TO 'lite_app_role';
GRANT SELECT, INSERT         ON lite_db.CustomExercise      TO 'lite_app_role';
GRANT SELECT, INSERT         ON lite_db.AlsoWorks           TO 'lite_app_role';
GRANT SELECT, INSERT         ON lite_db.ExerciseInstruction TO 'lite_app_role';

-- app role: register users and edit profiles, but never delete them directly;
-- accounts are deleted only through the delete_user_account procedure
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.`User` TO 'lite_app_role';
REVOKE DELETE ON lite_db.`User` FROM 'lite_app_role';

-- app role: full read and write on routines, workouts and sets
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.Routine         TO 'lite_app_role';
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.Has             TO 'lite_app_role';
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.Workout         TO 'lite_app_role';
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.WorkoutExercise TO 'lite_app_role';
GRANT SELECT, INSERT, UPDATE, DELETE ON lite_db.`Set`           TO 'lite_app_role';

-- app role: run the two stored procedures
GRANT EXECUTE ON PROCEDURE lite_db.start_workout_from_routine TO 'lite_app_role';
GRANT EXECUTE ON PROCEDURE lite_db.delete_user_account        TO 'lite_app_role';

-- create the admin login and the app login
CREATE USER IF NOT EXISTS 'lite_admin'@'%' IDENTIFIED BY '__ADMIN_PASSWORD__';
CREATE USER IF NOT EXISTS 'lite_app'@'%'   IDENTIFIED BY '__APP_PASSWORD__';

-- give each account its role
GRANT 'lite_admin_role' TO 'lite_admin'@'%';
GRANT 'lite_app_role'   TO 'lite_app'@'%';

-- turn the roles on automatically at login
SET DEFAULT ROLE ALL TO 'lite_admin'@'%', 'lite_app'@'%';
