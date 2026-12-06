-- Defines the triggers that enforce data rules and the stored procedures the app calls.
-- Run after 01_schema.sql and before 03_data.sql, so the triggers validate the seed rows.

-- drop existing triggers and procedures so this file can be re-run
DROP TRIGGER IF EXISTS trg_we_custom_exercise_owner_ins;
DROP TRIGGER IF EXISTS trg_we_custom_exercise_owner_upd;
DROP TRIGGER IF EXISTS trg_has_custom_exercise_owner;
DROP TRIGGER IF EXISTS trg_alsoworks_not_primary;
DROP PROCEDURE IF EXISTS start_workout_from_routine;
DROP PROCEDURE IF EXISTS delete_user_account;

DELIMITER //

-- trigger: block adding another user's custom exercise to a workout
CREATE TRIGGER trg_we_custom_exercise_owner_ins
BEFORE INSERT ON WorkoutExercise
FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1
               FROM CustomExercise c
               JOIN Workout w ON w.workout_id = NEW.workout_id
               WHERE c.exercise_id = NEW.exercise_id
                 AND c.user_id <> w.user_id) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'This custom exercise belongs to another user and cannot be added to this workout';
    END IF;
END //

-- trigger: run the same ownership check when a workout exercise is changed
CREATE TRIGGER trg_we_custom_exercise_owner_upd
BEFORE UPDATE ON WorkoutExercise
FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1
               FROM CustomExercise c
               JOIN Workout w ON w.workout_id = NEW.workout_id
               WHERE c.exercise_id = NEW.exercise_id
                 AND c.user_id <> w.user_id) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'This custom exercise belongs to another user and cannot be added to this workout';
    END IF;
END //

-- trigger: block adding another user's custom exercise to a routine
CREATE TRIGGER trg_has_custom_exercise_owner
BEFORE INSERT ON Has
FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1
               FROM CustomExercise c
               JOIN Routine r ON r.routine_id = NEW.routine_id
               WHERE c.exercise_id = NEW.exercise_id
                 AND c.user_id <> r.user_id) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'This custom exercise belongs to another user and cannot be added to this routine';
    END IF;
END //

-- trigger: stop a secondary muscle group from repeating the exercise's primary one
CREATE TRIGGER trg_alsoworks_not_primary
BEFORE INSERT ON AlsoWorks
FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1
               FROM Exercise e
               WHERE e.exercise_id = NEW.exercise_id
                 AND e.primary_muscle_group_id = NEW.muscle_group_id) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'A secondary muscle group cannot be the same as the primary muscle group';
    END IF;
END //

-- procedure: start a workout from a routine, prefilling sets with target reps and last-used weights
CREATE PROCEDURE start_workout_from_routine(
    IN  p_user_id     INT,
    IN  p_routine_id  INT,
    OUT p_workout_id  INT
)
BEGIN
    DECLARE v_routine_name VARCHAR(100);
    DECLARE v_max_sets INT;
    DECLARE v_i INT DEFAULT 1;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    SET v_routine_name = (SELECT name FROM Routine
                          WHERE routine_id = p_routine_id AND user_id = p_user_id);
    IF v_routine_name IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Routine not found for this user';
    END IF;

    START TRANSACTION;

    INSERT INTO Workout (user_id, routine_id, title, start_time)
    VALUES (p_user_id, p_routine_id, v_routine_name, NOW());
    SET p_workout_id = LAST_INSERT_ID();

    INSERT INTO WorkoutExercise (workout_id, position, exercise_id)
    SELECT p_workout_id, h.position, h.exercise_id
    FROM Has h
    WHERE h.routine_id = p_routine_id;

    SET v_max_sets = (SELECT COALESCE(MAX(COALESCE(target_sets, 1)), 0)
                      FROM Has WHERE routine_id = p_routine_id);

    WHILE v_i <= v_max_sets DO
        INSERT INTO `Set` (workout_id, position, set_index, set_type, weight, reps, completed)
        SELECT p_workout_id, h.position, v_i, 'normal',
               (SELECT s.weight
                FROM `Set` s
                JOIN WorkoutExercise we ON we.workout_id = s.workout_id AND we.position = s.position
                JOIN Workout w ON w.workout_id = we.workout_id
                WHERE w.user_id = p_user_id
                  AND we.exercise_id = h.exercise_id
                  AND w.workout_id <> p_workout_id
                  AND s.set_type = 'normal'
                  AND s.completed = TRUE
                ORDER BY w.start_time DESC, s.set_index DESC
                LIMIT 1),
               h.target_reps, FALSE
        FROM Has h
        WHERE h.routine_id = p_routine_id
          AND COALESCE(h.target_sets, 1) >= v_i;
        SET v_i = v_i + 1;
    END WHILE;

    COMMIT;
END //

-- procedure: delete a user and all their workouts, routines and custom exercises in one transaction
CREATE PROCEDURE delete_user_account(IN p_user_id INT)
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    DELETE FROM Workout WHERE user_id = p_user_id;
    DELETE FROM Routine WHERE user_id = p_user_id;

    DELETE FROM Exercise
    WHERE exercise_id IN (SELECT exercise_id
                          FROM (SELECT exercise_id FROM CustomExercise
                                WHERE user_id = p_user_id) AS owned);

    DELETE FROM `User` WHERE user_id = p_user_id;

    COMMIT;
END //

DELIMITER ;
