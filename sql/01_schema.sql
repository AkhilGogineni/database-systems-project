-- =====================================================================
-- CS 4750 Project - Milestone 2
-- 01_schema.sql : CREATE TABLE statements (all 11 tables from Milestone 1)
--
-- Run this first, inside your project database, e.g.
--   USE your_database_name;
--   SOURCE 01_schema.sql;
--
-- CHECK constraints (advanced SQL command #1) are declared inline below,
-- each with a name starting with chk_ so they are easy to find.
-- `Set` is a reserved word in MySQL, so it is always written in backticks.
-- =====================================================================

-- Drop in child-to-parent order so the script can be re-run safely
DROP TABLE IF EXISTS `Set`;
DROP TABLE IF EXISTS WorkoutExercise;
DROP TABLE IF EXISTS Has;
DROP TABLE IF EXISTS Workout;
DROP TABLE IF EXISTS Routine;
DROP TABLE IF EXISTS CustomExercise;
DROP TABLE IF EXISTS AlsoWorks;
DROP TABLE IF EXISTS ExerciseInstruction;
DROP TABLE IF EXISTS Exercise;
DROP TABLE IF EXISTS MuscleGroup;
DROP TABLE IF EXISTS `User`;


-- User(user_id, username, email, password, first_name, last_name, phone, weight_unit, created_at)
CREATE TABLE `User` (
    user_id      INT           NOT NULL AUTO_INCREMENT,
    username     VARCHAR(30)   NOT NULL,
    email        VARCHAR(255)  NOT NULL,
    password     VARCHAR(255)  NOT NULL,          -- bcrypt hash, never plain text
    first_name   VARCHAR(50),
    last_name    VARCHAR(50),
    phone        VARCHAR(20),
    weight_unit  VARCHAR(2)    NOT NULL DEFAULT 'lb',
    created_at   DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id),
    UNIQUE (username),
    UNIQUE (email),
    CONSTRAINT chk_user_weight_unit CHECK (weight_unit IN ('lb', 'kg')),
    CONSTRAINT chk_user_username_len CHECK (CHAR_LENGTH(username) >= 3),
    CONSTRAINT chk_user_email_format CHECK (email LIKE '%_@_%._%')
);


-- MuscleGroup(muscle_group_id, name)
CREATE TABLE MuscleGroup (
    muscle_group_id  INT          NOT NULL AUTO_INCREMENT,
    name             VARCHAR(50)  NOT NULL,
    PRIMARY KEY (muscle_group_id),
    UNIQUE (name)
);


-- Exercise(exercise_id, primary_muscle_group_id, name, equipment)
CREATE TABLE Exercise (
    exercise_id              INT           NOT NULL AUTO_INCREMENT,
    primary_muscle_group_id  INT           NOT NULL,
    name                     VARCHAR(100)  NOT NULL,
    equipment                VARCHAR(50),
    PRIMARY KEY (exercise_id),
    CONSTRAINT fk_exercise_muscle FOREIGN KEY (primary_muscle_group_id)
        REFERENCES MuscleGroup (muscle_group_id)
);


-- CustomExercise(exercise_id, user_id, created_at)   -- ISA subclass of Exercise
CREATE TABLE CustomExercise (
    exercise_id  INT       NOT NULL,
    user_id      INT       NOT NULL,
    created_at   DATETIME  NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (exercise_id),
    CONSTRAINT fk_custom_exercise FOREIGN KEY (exercise_id)
        REFERENCES Exercise (exercise_id) ON DELETE CASCADE,
    CONSTRAINT fk_custom_user FOREIGN KEY (user_id)
        REFERENCES `User` (user_id) ON DELETE CASCADE
);


-- AlsoWorks(exercise_id, muscle_group_id)   -- secondary muscle groups
CREATE TABLE AlsoWorks (
    exercise_id      INT  NOT NULL,
    muscle_group_id  INT  NOT NULL,
    PRIMARY KEY (exercise_id, muscle_group_id),
    CONSTRAINT fk_alsoworks_exercise FOREIGN KEY (exercise_id)
        REFERENCES Exercise (exercise_id) ON DELETE CASCADE,
    CONSTRAINT fk_alsoworks_muscle FOREIGN KEY (muscle_group_id)
        REFERENCES MuscleGroup (muscle_group_id) ON DELETE CASCADE
);


-- ExerciseInstruction(exercise_id, instruction, step_number)   -- multivalued attribute
-- step_number keeps the steps in order (rows have no order of their own)
CREATE TABLE ExerciseInstruction (
    exercise_id  INT           NOT NULL,
    instruction  VARCHAR(255)  NOT NULL,
    step_number  INT           NOT NULL,
    PRIMARY KEY (exercise_id, instruction),
    UNIQUE (exercise_id, step_number),
    CONSTRAINT fk_instruction_exercise FOREIGN KEY (exercise_id)
        REFERENCES Exercise (exercise_id) ON DELETE CASCADE,
    CONSTRAINT chk_instruction_step CHECK (step_number >= 1)
);


-- Routine(routine_id, user_id, name, notes)
CREATE TABLE Routine (
    routine_id  INT           NOT NULL AUTO_INCREMENT,
    user_id     INT           NOT NULL,
    name        VARCHAR(100)  NOT NULL,
    notes       TEXT,
    PRIMARY KEY (routine_id),
    CONSTRAINT fk_routine_user FOREIGN KEY (user_id)
        REFERENCES `User` (user_id) ON DELETE CASCADE
);


-- Has(routine_id, exercise_id, position, target_sets, target_reps)
CREATE TABLE Has (
    routine_id   INT  NOT NULL,
    exercise_id  INT  NOT NULL,
    position     INT  NOT NULL,
    target_sets  INT,
    target_reps  INT,
    PRIMARY KEY (routine_id, exercise_id),
    UNIQUE (routine_id, position),
    CONSTRAINT fk_has_routine FOREIGN KEY (routine_id)
        REFERENCES Routine (routine_id) ON DELETE CASCADE,
    CONSTRAINT fk_has_exercise FOREIGN KEY (exercise_id)
        REFERENCES Exercise (exercise_id) ON DELETE CASCADE,
    CONSTRAINT chk_has_position CHECK (position >= 1),
    CONSTRAINT chk_has_target_sets CHECK (target_sets BETWEEN 1 AND 20),
    CONSTRAINT chk_has_target_reps CHECK (target_reps BETWEEN 1 AND 100)
);


-- Workout(workout_id, user_id, routine_id, title, description, start_time, end_time)
-- duration is a derived attribute: computed as end_time - start_time, not stored
CREATE TABLE Workout (
    workout_id   INT           NOT NULL AUTO_INCREMENT,
    user_id      INT           NOT NULL,
    routine_id   INT,                              -- NULL = ad-hoc workout
    title        VARCHAR(100),
    description  TEXT,
    start_time   DATETIME      NOT NULL,
    end_time     DATETIME,                         -- NULL = workout still in progress
    PRIMARY KEY (workout_id),
    CONSTRAINT fk_workout_user FOREIGN KEY (user_id)
        REFERENCES `User` (user_id) ON DELETE CASCADE,
    CONSTRAINT fk_workout_routine FOREIGN KEY (routine_id)
        REFERENCES Routine (routine_id) ON DELETE SET NULL,
    CONSTRAINT chk_workout_times CHECK (end_time IS NULL OR end_time >= start_time)
);


-- WorkoutExercise(workout_id, position, exercise_id, notes, superset_id)   -- weak entity of Workout
CREATE TABLE WorkoutExercise (
    workout_id   INT  NOT NULL,
    position     INT  NOT NULL,
    exercise_id  INT  NOT NULL,
    notes        TEXT,
    superset_id  INT,                              -- exercises sharing a value are done as a superset
    PRIMARY KEY (workout_id, position),
    CONSTRAINT fk_we_workout FOREIGN KEY (workout_id)
        REFERENCES Workout (workout_id) ON DELETE CASCADE,
    CONSTRAINT fk_we_exercise FOREIGN KEY (exercise_id)
        REFERENCES Exercise (exercise_id),          -- RESTRICT: keep workout history intact
    CONSTRAINT chk_we_position CHECK (position >= 1),
    CONSTRAINT chk_we_superset CHECK (superset_id >= 1)
);


-- Set(workout_id, position, set_index, set_type, weight, reps, distance, duration_seconds, rpe, completed)
-- weight is in the owner's User.weight_unit; distance is in meters
CREATE TABLE `Set` (
    workout_id        INT           NOT NULL,
    position          INT           NOT NULL,
    set_index         INT           NOT NULL,
    set_type          VARCHAR(10)   NOT NULL DEFAULT 'normal',
    weight            DECIMAL(6,2),
    reps              INT,
    distance          DECIMAL(8,2),
    duration_seconds  INT,
    rpe               DECIMAL(3,1),
    completed         BOOLEAN       NOT NULL DEFAULT FALSE,
    PRIMARY KEY (workout_id, position, set_index),
    CONSTRAINT fk_set_workout_exercise FOREIGN KEY (workout_id, position)
        REFERENCES WorkoutExercise (workout_id, position) ON DELETE CASCADE,
    CONSTRAINT chk_set_index CHECK (set_index >= 1),
    CONSTRAINT chk_set_type CHECK (set_type IN ('warmup', 'normal', 'dropset', 'failure')),
    CONSTRAINT chk_set_weight CHECK (weight >= 0),
    CONSTRAINT chk_set_reps CHECK (reps >= 0),
    CONSTRAINT chk_set_distance CHECK (distance >= 0),
    CONSTRAINT chk_set_duration CHECK (duration_seconds >= 0),
    CONSTRAINT chk_set_rpe CHECK (rpe BETWEEN 1 AND 10),
    CONSTRAINT chk_set_has_measurement CHECK (
        reps IS NOT NULL OR duration_seconds IS NOT NULL OR distance IS NOT NULL OR completed = FALSE
    )
);
