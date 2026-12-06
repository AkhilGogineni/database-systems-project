-- =====================================================================
-- CS 4750 Project (Lite) - Milestone 2
-- 04_queries.sql : every SQL command the app uses
--
-- In the app, each @variable below is a ? placeholder in a prepared
-- statement. Here they are set to real values so the whole file can be run
-- top to bottom as a test:
--   Part 1 (RETRIEVE) reads the data of user 1 (the first registered account;
--   03_data.sql seeds only the exercise library, so register one first).
--   Part 2 (ADD / UPDATE / DELETE) walks a brand-new demo user through every
--   write the app makes, then deletes the account, so the database ends up
--   exactly as it started.
-- =====================================================================


-- #####################################################################
-- PART 1: RETRIEVE DATA
-- #####################################################################
SET @user_id = 1;
SET @exercise_id = 25;              -- Barbell Bench Press
SET @routine_id = (SELECT MIN(routine_id) FROM Routine WHERE user_id = @user_id);

-- ---------- Account ----------

-- R1. Log in: fetch the account by username or email (app checks the bcrypt hash)
SET @login = (SELECT username FROM `User` WHERE user_id = @user_id);
SELECT user_id, username, password, weight_unit
FROM `User`
WHERE username = @login OR email = @login;

-- R2. View profile with lifetime stats
SELECT u.username, u.email, u.first_name, u.last_name, u.phone, u.weight_unit, u.created_at,
       (SELECT COUNT(*) FROM Workout w WHERE w.user_id = u.user_id AND w.end_time IS NOT NULL) AS total_workouts,
       (SELECT MAX(w.start_time) FROM Workout w WHERE w.user_id = u.user_id) AS last_workout
FROM `User` u
WHERE u.user_id = @user_id;

-- ---------- Exercise library: browse, search, filter ----------

-- R3. Muscle groups for the filter dropdown
SELECT muscle_group_id, name
FROM MuscleGroup
ORDER BY name;

-- R4. Equipment types for the filter dropdown
SELECT DISTINCT equipment
FROM Exercise
WHERE equipment IS NOT NULL
ORDER BY equipment;

-- R5. Search the library by name and filter by muscle group / equipment
--     (shows library exercises plus this user's own custom exercises; NULL filter = no filter)
SET @search = 'press';
SET @muscle_group_id = (SELECT muscle_group_id FROM MuscleGroup WHERE name = 'Chest');
SET @equipment = NULL;
SELECT e.exercise_id, e.name, mg.name AS primary_muscle, e.equipment,
       c.exercise_id IS NOT NULL AS is_custom
FROM Exercise e
JOIN MuscleGroup mg ON mg.muscle_group_id = e.primary_muscle_group_id
LEFT JOIN CustomExercise c ON c.exercise_id = e.exercise_id
WHERE (c.user_id IS NULL OR c.user_id = @user_id)
  AND e.name LIKE CONCAT('%', @search, '%')
  AND (@muscle_group_id IS NULL OR e.primary_muscle_group_id = @muscle_group_id)
  AND (@equipment IS NULL OR e.equipment = @equipment)
ORDER BY e.name
LIMIT 25 OFFSET 0;

-- R6. Exercises that work a muscle group as either the primary or a secondary muscle
SELECT e.exercise_id, e.name, 'primary' AS role
FROM Exercise e
LEFT JOIN CustomExercise c ON c.exercise_id = e.exercise_id
WHERE e.primary_muscle_group_id = @muscle_group_id
  AND (c.user_id IS NULL OR c.user_id = @user_id)
UNION
SELECT e.exercise_id, e.name, 'secondary' AS role
FROM Exercise e
JOIN AlsoWorks a ON a.exercise_id = e.exercise_id
LEFT JOIN CustomExercise c ON c.exercise_id = e.exercise_id
WHERE a.muscle_group_id = @muscle_group_id
  AND (c.user_id IS NULL OR c.user_id = @user_id)
ORDER BY role, name
LIMIT 25;

-- R7. Exercise detail page: main info
SELECT e.exercise_id, e.name, mg.name AS primary_muscle, e.equipment,
       c.user_id AS created_by_user, c.created_at
FROM Exercise e
JOIN MuscleGroup mg ON mg.muscle_group_id = e.primary_muscle_group_id
LEFT JOIN CustomExercise c ON c.exercise_id = e.exercise_id
WHERE e.exercise_id = @exercise_id;

-- R8. Exercise detail page: secondary muscles
SELECT mg.muscle_group_id, mg.name
FROM AlsoWorks a
JOIN MuscleGroup mg ON mg.muscle_group_id = a.muscle_group_id
WHERE a.exercise_id = @exercise_id
ORDER BY mg.name;

-- R9. Exercise detail page: instructions
SELECT instruction
FROM ExerciseInstruction
WHERE exercise_id = @exercise_id
ORDER BY step_number;

-- R10. My custom exercises
SELECT e.exercise_id, e.name, mg.name AS primary_muscle, e.equipment, c.created_at
FROM CustomExercise c
JOIN Exercise e ON e.exercise_id = c.exercise_id
JOIN MuscleGroup mg ON mg.muscle_group_id = e.primary_muscle_group_id
WHERE c.user_id = @user_id
ORDER BY c.created_at DESC;

-- ---------- Routines (workout plans) ----------

-- R11. My routines with exercise count, times performed, and last performed
SELECT r.routine_id, r.name, r.notes,
       (SELECT COUNT(*) FROM Has h WHERE h.routine_id = r.routine_id) AS exercise_count,
       (SELECT COUNT(*) FROM Workout w WHERE w.routine_id = r.routine_id) AS times_performed,
       (SELECT MAX(w.start_time) FROM Workout w WHERE w.routine_id = r.routine_id) AS last_performed
FROM Routine r
WHERE r.user_id = @user_id
ORDER BY r.name;

-- R12. Routine detail: its exercises in order
SELECT h.position, e.exercise_id, e.name, mg.name AS primary_muscle, h.target_sets, h.target_reps
FROM Has h
JOIN Exercise e ON e.exercise_id = h.exercise_id
JOIN MuscleGroup mg ON mg.muscle_group_id = e.primary_muscle_group_id
WHERE h.routine_id = @routine_id
ORDER BY h.position;

-- R13. Routine comparison: which routines work best for me
SELECT r.routine_id, r.name,
       COUNT(*) AS times_performed,
       ROUND(AVG(TIMESTAMPDIFF(MINUTE, w.start_time, w.end_time))) AS avg_minutes,
       ROUND(AVG(v.volume)) AS avg_volume,
       ROUND(AVG(v.sets_done)) AS avg_sets,
       MAX(w.start_time) AS last_performed
FROM Routine r
JOIN Workout w ON w.routine_id = r.routine_id
JOIN (SELECT we.workout_id,
             SUM(CASE WHEN s.completed AND s.set_type <> 'warmup'
                      THEN COALESCE(s.weight, 0) * COALESCE(s.reps, 0) ELSE 0 END) AS volume,
             SUM(s.completed) AS sets_done
      FROM WorkoutExercise we
      JOIN `Set` s ON s.workout_id = we.workout_id AND s.position = we.position
      GROUP BY we.workout_id) v ON v.workout_id = w.workout_id
WHERE r.user_id = @user_id
  AND w.end_time IS NOT NULL
GROUP BY r.routine_id, r.name
ORDER BY avg_volume DESC;

-- ---------- Workout history: filter by date range, sort chronologically ----------

-- R14. Workout history (newest first) with derived duration, exercise/set counts, and volume
SET @from_date = '2026-09-01';
SET @to_date = '2026-10-23';
SELECT w.workout_id, w.title, w.start_time, w.end_time,
       TIMESTAMPDIFF(MINUTE, w.start_time, w.end_time) AS duration_minutes,
       COUNT(DISTINCT we.position) AS exercises,
       SUM(s.completed) AS sets_completed,
       SUM(CASE WHEN s.completed AND s.set_type <> 'warmup'
                THEN COALESCE(s.weight, 0) * COALESCE(s.reps, 0) ELSE 0 END) AS total_volume
FROM Workout w
LEFT JOIN WorkoutExercise we ON we.workout_id = w.workout_id
LEFT JOIN `Set` s ON s.workout_id = we.workout_id AND s.position = we.position
WHERE w.user_id = @user_id
  AND w.start_time >= @from_date
  AND w.start_time < DATE_ADD(@to_date, INTERVAL 1 DAY)
GROUP BY w.workout_id, w.title, w.start_time, w.end_time
ORDER BY w.start_time DESC;

-- R15. Same history sorted oldest first (sort toggle)
SELECT w.workout_id, w.title, w.start_time, w.end_time,
       TIMESTAMPDIFF(MINUTE, w.start_time, w.end_time) AS duration_minutes
FROM Workout w
WHERE w.user_id = @user_id
  AND w.start_time >= @from_date
  AND w.start_time < DATE_ADD(@to_date, INTERVAL 1 DAY)
ORDER BY w.start_time ASC;

-- R16. Workout detail: every exercise and set in one workout
SET @workout_id = (SELECT MAX(workout_id) FROM Workout WHERE user_id = @user_id AND end_time IS NOT NULL);
SELECT w.title, w.description, w.start_time, w.end_time,
       we.position, e.name AS exercise, we.notes, we.superset_id,
       s.set_index, s.set_type, s.weight, s.reps, s.distance, s.duration_seconds, s.rpe, s.completed
FROM Workout w
JOIN WorkoutExercise we ON we.workout_id = w.workout_id
JOIN Exercise e ON e.exercise_id = we.exercise_id
LEFT JOIN `Set` s ON s.workout_id = we.workout_id AND s.position = we.position
WHERE w.workout_id = @workout_id
  AND w.user_id = @user_id
ORDER BY we.position, s.set_index;

-- R17. Current in-progress workout (if any)
SELECT workout_id, title, start_time,
       TIMESTAMPDIFF(MINUTE, start_time, NOW()) AS minutes_elapsed
FROM Workout
WHERE user_id = @user_id
  AND end_time IS NULL
ORDER BY start_time DESC
LIMIT 1;

-- ---------- Progress tracking (progressive overload) ----------

-- R18. History for one exercise: best set, estimated 1-rep max (Epley), and volume per workout
SELECT w.workout_id, DATE(w.start_time) AS workout_date,
       MAX(s.weight) AS top_weight,
       ROUND(MAX(s.weight * (1 + s.reps / 30)), 1) AS est_one_rep_max,
       SUM(s.weight * s.reps) AS volume,
       COUNT(*) AS working_sets
FROM Workout w
JOIN WorkoutExercise we ON we.workout_id = w.workout_id
JOIN `Set` s ON s.workout_id = we.workout_id AND s.position = we.position
WHERE w.user_id = @user_id
  AND we.exercise_id = @exercise_id
  AND s.completed = TRUE
  AND s.set_type <> 'warmup'
GROUP BY w.workout_id, w.start_time
ORDER BY w.start_time;

-- R19. "Previous" column while logging: the sets from the last time I did this exercise
SELECT s.set_index, s.set_type, s.weight, s.reps, s.distance, s.duration_seconds
FROM WorkoutExercise we
JOIN `Set` s ON s.workout_id = we.workout_id AND s.position = we.position
WHERE we.exercise_id = @exercise_id
  AND we.workout_id = (SELECT w.workout_id
                       FROM Workout w
                       JOIN WorkoutExercise we2 ON we2.workout_id = w.workout_id
                       WHERE w.user_id = @user_id
                         AND we2.exercise_id = @exercise_id
                         AND w.end_time IS NOT NULL
                       ORDER BY w.start_time DESC
                       LIMIT 1)
ORDER BY s.set_index;

-- R20. Personal records for every exercise I have done
SELECT e.exercise_id, e.name,
       MAX(s.weight) AS heaviest_weight,
       ROUND(MAX(s.weight * (1 + s.reps / 30)), 1) AS best_est_one_rep_max,
       MAX(s.reps) AS most_reps,
       COUNT(DISTINCT w.workout_id) AS times_performed
FROM Workout w
JOIN WorkoutExercise we ON we.workout_id = w.workout_id
JOIN Exercise e ON e.exercise_id = we.exercise_id
JOIN `Set` s ON s.workout_id = we.workout_id AND s.position = we.position
WHERE w.user_id = @user_id
  AND s.completed = TRUE
  AND s.set_type <> 'warmup'
GROUP BY e.exercise_id, e.name
ORDER BY times_performed DESC, e.name;

-- R21. Weekly summary for the last 12 weeks (dashboard chart)
SELECT DATE_SUB(DATE(w.start_time), INTERVAL WEEKDAY(w.start_time) DAY) AS week_start,
       COUNT(DISTINCT w.workout_id) AS workouts,
       SUM(s.completed) AS sets_completed,
       SUM(CASE WHEN s.completed AND s.set_type <> 'warmup'
                THEN COALESCE(s.weight, 0) * COALESCE(s.reps, 0) ELSE 0 END) AS total_volume
FROM Workout w
JOIN WorkoutExercise we ON we.workout_id = w.workout_id
JOIN `Set` s ON s.workout_id = we.workout_id AND s.position = we.position
WHERE w.user_id = @user_id
  AND w.start_time >= DATE_SUB(CURDATE(), INTERVAL 12 WEEK)
GROUP BY week_start
ORDER BY week_start DESC;

-- R22. Sets per muscle group over the last 30 days (training balance)
SELECT mg.name AS muscle_group, COUNT(*) AS working_sets
FROM Workout w
JOIN WorkoutExercise we ON we.workout_id = w.workout_id
JOIN Exercise e ON e.exercise_id = we.exercise_id
JOIN MuscleGroup mg ON mg.muscle_group_id = e.primary_muscle_group_id
JOIN `Set` s ON s.workout_id = we.workout_id AND s.position = we.position
WHERE w.user_id = @user_id
  AND w.start_time >= DATE_SUB(NOW(), INTERVAL 30 DAY)
  AND s.completed = TRUE
  AND s.set_type <> 'warmup'
GROUP BY mg.muscle_group_id, mg.name
ORDER BY working_sets DESC;

-- ---------- Export to CSV ----------

-- R23. Export workout history: one row per set (the app writes these rows to a CSV file)
SELECT DATE_FORMAT(w.start_time, '%Y-%m-%d %H:%i') AS workout_start,
       DATE_FORMAT(w.end_time, '%Y-%m-%d %H:%i') AS workout_end,
       w.title AS workout_title,
       we.position AS exercise_order,
       e.name AS exercise,
       s.set_index AS set_number, s.set_type, s.weight, u.weight_unit, s.reps,
       s.distance AS distance_m, s.duration_seconds, s.rpe, s.completed
FROM Workout w
JOIN `User` u ON u.user_id = w.user_id
JOIN WorkoutExercise we ON we.workout_id = w.workout_id
JOIN Exercise e ON e.exercise_id = we.exercise_id
JOIN `Set` s ON s.workout_id = we.workout_id AND s.position = we.position
WHERE w.user_id = @user_id
  AND w.end_time IS NOT NULL
  AND w.start_time >= @from_date
  AND w.start_time < DATE_ADD(@to_date, INTERVAL 1 DAY)
ORDER BY w.start_time, we.position, s.set_index;

-- R24. Export my routines (workout plans): one row per routine exercise
SELECT r.name AS routine, h.position, e.name AS exercise, h.target_sets, h.target_reps
FROM Routine r
JOIN Has h ON h.routine_id = r.routine_id
JOIN Exercise e ON e.exercise_id = h.exercise_id
WHERE r.user_id = @user_id
ORDER BY r.name, h.position;


-- #####################################################################
-- PART 2: ADD, UPDATE, DELETE DATA
-- (a full lifecycle for a new demo user; cleaned up at the end)
-- #####################################################################

-- ---------- Account ----------

-- A1. Sign up: is the username or email already taken?
SET @new_username = 'demo_lifter';
SET @new_email = 'demo.lifter@virginia.edu';
SELECT COUNT(*) AS already_taken
FROM `User`
WHERE username = @new_username OR email = @new_email;

-- A2. Sign up: create the account (password is a bcrypt hash made by the app)
INSERT INTO `User` (username, email, password, first_name, last_name, phone, weight_unit)
VALUES (@new_username, @new_email,
        '$2y$10$ZWqBPL2S/Ss0qSy8nZTxzOIIAmORiMGokbkJvq5wNVg6nrbb6wU/G',
        'Demo', 'Lifter', '(434) 555-0100', 'lb');
SET @demo_id = LAST_INSERT_ID();

-- U1. Edit profile
UPDATE `User`
SET first_name = 'Dana', last_name = 'Lifter', phone = NULL, weight_unit = 'kg'
WHERE user_id = @demo_id;

-- U2. Change password (new bcrypt hash from the app)
UPDATE `User`
SET password = '$2y$10$DZKxqlk.jheEYdMZ4t1vCujn4b1RTHqJfhIzRzD.K1nTyPShpC3Jy'
WHERE user_id = @demo_id;

-- ---------- Custom exercises ----------

-- A3. How many custom exercises do I have? (app caps this per user)
SELECT COUNT(*) AS my_custom_exercises
FROM CustomExercise
WHERE user_id = @demo_id;

-- A4. Create a custom exercise (Exercise row + CustomExercise row + muscles + instructions)
START TRANSACTION;
INSERT INTO Exercise (primary_muscle_group_id, name, equipment)
VALUES ((SELECT muscle_group_id FROM MuscleGroup WHERE name = 'Shoulders'), 'Landmine Press', 'Barbell');
SET @custom_id = LAST_INSERT_ID();
INSERT INTO CustomExercise (exercise_id, user_id)
VALUES (@custom_id, @demo_id);
INSERT INTO AlsoWorks (exercise_id, muscle_group_id)
SELECT @custom_id, muscle_group_id FROM MuscleGroup WHERE name IN ('Chest', 'Triceps');
INSERT INTO ExerciseInstruction (exercise_id, instruction, step_number) VALUES
(@custom_id, 'Wedge one end of a barbell into a landmine attachment.', 1),
(@custom_id, 'Press the loaded end up and forward until your arm is straight.', 2),
(@custom_id, 'Lower under control and repeat.', 3);
COMMIT;

-- U3. Edit my custom exercise (only if I own it)
UPDATE Exercise
SET name = 'Half-Kneeling Landmine Press', equipment = 'Barbell'
WHERE exercise_id = @custom_id
  AND exercise_id IN (SELECT exercise_id FROM CustomExercise WHERE user_id = @demo_id);

-- U4. Replace its secondary muscles
DELETE FROM AlsoWorks WHERE exercise_id = @custom_id;
INSERT INTO AlsoWorks (exercise_id, muscle_group_id)
SELECT @custom_id, muscle_group_id FROM MuscleGroup WHERE name IN ('Chest', 'Triceps', 'Abs');

-- U5. Edit one instruction step
UPDATE ExerciseInstruction
SET instruction = 'Lower slowly to your shoulder and repeat.'
WHERE exercise_id = @custom_id
  AND instruction = 'Lower under control and repeat.';

-- ---------- Routines ----------

-- A5. Create a routine
INSERT INTO Routine (user_id, name, notes)
VALUES (@demo_id, 'Push Day', 'Rest 2 min between sets.');
SET @demo_routine_id = LAST_INSERT_ID();

-- A6. Add exercises to the routine
INSERT INTO Has (routine_id, exercise_id, position, target_sets, target_reps) VALUES
(@demo_routine_id, 25, 1, 3, 8),     -- Barbell Bench Press
(@demo_routine_id, 334, 2, 3, 12);   -- Dumbbell Lateral Raise

-- A7. Add an exercise at the end of the routine (next position)
INSERT INTO Has (routine_id, exercise_id, position, target_sets, target_reps)
SELECT @demo_routine_id, @custom_id, COALESCE(MAX(position), 0) + 1, 3, 10
FROM Has
WHERE routine_id = @demo_routine_id;

-- U6. Rename the routine / edit its notes
UPDATE Routine
SET name = 'Push Day (Heavy)', notes = 'Rest 2-3 min between sets.'
WHERE routine_id = @demo_routine_id AND user_id = @demo_id;

-- U7. Change the target sets/reps for an exercise in the routine
UPDATE Has
SET target_sets = 4, target_reps = 6
WHERE routine_id = @demo_routine_id AND exercise_id = 25;

-- ---------- Logging a workout ----------

-- A8. Start an empty workout
INSERT INTO Workout (user_id, title, start_time)
VALUES (@demo_id, 'Evening Lift', NOW());
SET @demo_workout_id = LAST_INSERT_ID();

-- A9. Add an exercise to the workout (next position)
INSERT INTO WorkoutExercise (workout_id, position, exercise_id)
SELECT @demo_workout_id, COALESCE(MAX(position), 0) + 1, 25
FROM WorkoutExercise
WHERE workout_id = @demo_workout_id;

INSERT INTO WorkoutExercise (workout_id, position, exercise_id)
SELECT @demo_workout_id, COALESCE(MAX(position), 0) + 1, 294    -- Dumbbell Biceps Curl
FROM WorkoutExercise
WHERE workout_id = @demo_workout_id;

-- A10. Log sets for an exercise (next set number each time)
INSERT INTO `Set` (workout_id, position, set_index, set_type, weight, reps, rpe, completed)
SELECT @demo_workout_id, 1, COALESCE(MAX(set_index), 0) + 1, 'warmup', 45, 10, NULL, TRUE
FROM `Set` WHERE workout_id = @demo_workout_id AND position = 1;

INSERT INTO `Set` (workout_id, position, set_index, set_type, weight, reps, rpe, completed)
SELECT @demo_workout_id, 1, COALESCE(MAX(set_index), 0) + 1, 'normal', 60, 8, 7.5, TRUE
FROM `Set` WHERE workout_id = @demo_workout_id AND position = 1;

INSERT INTO `Set` (workout_id, position, set_index, set_type, weight, reps, rpe, completed)
SELECT @demo_workout_id, 1, COALESCE(MAX(set_index), 0) + 1, 'normal', 60, 7, 8.5, FALSE
FROM `Set` WHERE workout_id = @demo_workout_id AND position = 1;

INSERT INTO `Set` (workout_id, position, set_index, set_type, weight, reps, completed) VALUES
(@demo_workout_id, 2, 1, 'normal', 12, 12, TRUE),
(@demo_workout_id, 2, 2, 'normal', 12, 10, TRUE);

-- U8. Edit a set (correct weight/reps/RPE and mark it done)
UPDATE `Set`
SET weight = 62.5, reps = 8, rpe = 9, completed = TRUE
WHERE workout_id = @demo_workout_id AND position = 1 AND set_index = 3;

-- U9. Change which exercise was performed (e.g. picked the wrong one)
UPDATE WorkoutExercise
SET exercise_id = 313                 -- Dumbbell Hammer Curl
WHERE workout_id = @demo_workout_id AND position = 2;

-- U10. Add a note to an exercise / group two exercises into a superset
UPDATE WorkoutExercise
SET notes = 'Paused each rep on the chest'
WHERE workout_id = @demo_workout_id AND position = 1;

UPDATE WorkoutExercise
SET superset_id = 1
WHERE workout_id = @demo_workout_id AND position IN (1, 2);

-- U11. Finish the workout
UPDATE Workout
SET end_time = DATE_ADD(start_time, INTERVAL 55 MINUTE),
    description = 'Felt strong today.'
WHERE workout_id = @demo_workout_id AND user_id = @demo_id;

-- U12. Edit the workout's date/time afterwards (e.g. logged it a day late)
UPDATE Workout
SET start_time = DATE_SUB(start_time, INTERVAL 1 DAY),
    end_time = DATE_SUB(end_time, INTERVAL 1 DAY),
    title = 'Upper Body'
WHERE workout_id = @demo_workout_id AND user_id = @demo_id;

-- Check the result
SELECT we.position, e.name, we.notes, we.superset_id, s.set_index, s.set_type, s.weight, s.reps, s.rpe, s.completed
FROM WorkoutExercise we
JOIN Exercise e ON e.exercise_id = we.exercise_id
JOIN `Set` s ON s.workout_id = we.workout_id AND s.position = we.position
WHERE we.workout_id = @demo_workout_id
ORDER BY we.position, s.set_index;

-- A11. Start a workout from a routine (stored procedure in 02_advanced.sql)
CALL start_workout_from_routine(@demo_id, @demo_routine_id, @routine_workout_id);
SELECT we.position, e.name, s.set_index, s.weight AS prefilled_weight, s.reps AS target_reps, s.completed
FROM WorkoutExercise we
JOIN Exercise e ON e.exercise_id = we.exercise_id
JOIN `Set` s ON s.workout_id = we.workout_id AND s.position = we.position
WHERE we.workout_id = @routine_workout_id
ORDER BY we.position, s.set_index;

-- ---------- Import from CSV ----------
-- The app parses each CSV row, validates it, and runs these statements in a
-- transaction. CHECK constraints reject bad numbers (negative reps, etc.).

-- A12. Look up an exercise by name (library or my own custom exercise)
SET @csv_exercise = 'Barbell Full Squat';
SELECT e.exercise_id
FROM Exercise e
LEFT JOIN CustomExercise c ON c.exercise_id = e.exercise_id
WHERE e.name = @csv_exercise
  AND (c.user_id IS NULL OR c.user_id = @demo_id)
ORDER BY c.user_id IS NULL, e.exercise_id
LIMIT 1;

-- A13. Import a routine (workout plan) from CSV
START TRANSACTION;
INSERT INTO Routine (user_id, name, notes)
VALUES (@demo_id, 'Imported Leg Day', 'Imported from CSV');
SET @imported_routine_id = LAST_INSERT_ID();

INSERT INTO Has (routine_id, exercise_id, position, target_sets, target_reps)
SELECT @imported_routine_id, e.exercise_id, 1, 4, 6
FROM Exercise e
LEFT JOIN CustomExercise c ON c.exercise_id = e.exercise_id
WHERE e.name = 'Barbell Full Squat' AND (c.user_id IS NULL OR c.user_id = @demo_id)
ORDER BY c.user_id IS NULL, e.exercise_id
LIMIT 1;

INSERT INTO Has (routine_id, exercise_id, position, target_sets, target_reps)
SELECT @imported_routine_id, e.exercise_id, 2, 3, 12
FROM Exercise e
LEFT JOIN CustomExercise c ON c.exercise_id = e.exercise_id
WHERE e.name = 'Lever Leg Extension' AND (c.user_id IS NULL OR c.user_id = @demo_id)
ORDER BY c.user_id IS NULL, e.exercise_id
LIMIT 1;
COMMIT;

-- A14. Import a past workout from CSV
START TRANSACTION;
INSERT INTO Workout (user_id, routine_id, title, start_time, end_time)
VALUES (@demo_id, NULL, 'Imported Workout', '2026-09-15 18:00:00', '2026-09-15 19:05:00');
SET @imported_workout_id = LAST_INSERT_ID();

INSERT INTO WorkoutExercise (workout_id, position, exercise_id)
SELECT @imported_workout_id, 1, e.exercise_id
FROM Exercise e
LEFT JOIN CustomExercise c ON c.exercise_id = e.exercise_id
WHERE e.name = 'Barbell Full Squat' AND (c.user_id IS NULL OR c.user_id = @demo_id)
ORDER BY c.user_id IS NULL, e.exercise_id
LIMIT 1;

INSERT INTO `Set` (workout_id, position, set_index, set_type, weight, reps, rpe, completed) VALUES
(@imported_workout_id, 1, 1, 'normal', 100, 5, 8, TRUE),
(@imported_workout_id, 1, 2, 'normal', 100, 5, 8.5, TRUE),
(@imported_workout_id, 1, 3, 'normal', 100, 5, 9, TRUE);
COMMIT;

-- ---------- Delete ----------

-- D1. Delete one set
DELETE FROM `Set`
WHERE workout_id = @demo_workout_id AND position = 1 AND set_index = 1;

-- D2. Remove an exercise from a workout (its sets are deleted by ON DELETE CASCADE)
DELETE FROM WorkoutExercise
WHERE workout_id = @demo_workout_id AND position = 2;

-- D3. Delete an entire workout (its exercises and sets cascade)
DELETE FROM Workout
WHERE workout_id = @demo_workout_id AND user_id = @demo_id;

DELETE FROM Workout
WHERE workout_id = @routine_workout_id AND user_id = @demo_id;

-- D4. Remove an exercise from a routine
DELETE FROM Has
WHERE routine_id = @demo_routine_id AND exercise_id = 334;

-- D5. Delete my custom exercise (FK blocks this while a logged workout still uses it)
DELETE FROM Exercise
WHERE exercise_id = @custom_id
  AND exercise_id IN (SELECT exercise_id FROM CustomExercise WHERE user_id = @demo_id);

-- D6. Delete a routine (past workouts keep their data; their routine_id becomes NULL)
DELETE FROM Routine
WHERE routine_id = @demo_routine_id AND user_id = @demo_id;

-- D7. Delete my account and everything I own (stored procedure in 02_advanced.sql)
CALL delete_user_account(@demo_id);

-- Confirm the demo user is completely gone
SELECT (SELECT COUNT(*) FROM `User` WHERE user_id = @demo_id) AS users_left,
       (SELECT COUNT(*) FROM Workout WHERE user_id = @demo_id) AS workouts_left,
       (SELECT COUNT(*) FROM Routine WHERE user_id = @demo_id) AS routines_left,
       (SELECT COUNT(*) FROM CustomExercise WHERE user_id = @demo_id) AS custom_exercises_left;
