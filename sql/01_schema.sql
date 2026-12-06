-- Drops and recreates all 11 tables, with keys and inline CHECK constraints (chk_*).
-- Run inside the project database after 00_setup.sql.
-- `Set` is a reserved word in MySQL, so it is always written in backticks.

-- drop existing tables, children first, so the schema can be rebuilt cleanly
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

-- User: an account with a unique username and email and a lb/kg weight preference
CREATE TABLE `User` (
    user_id      INT           NOT NULL AUTO_INCREMENT,
    username     VARCHAR(30)   NOT NULL,
    email        VARCHAR(255)  NOT NULL,
    password     VARCHAR(255)  NOT NULL,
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

-- MuscleGroup: the fixed list of muscle groups an exercise can target
CREATE TABLE MuscleGroup (
    muscle_group_id  INT          NOT NULL AUTO_INCREMENT,
    name             VARCHAR(50)  NOT NULL,
    PRIMARY KEY (muscle_group_id),
    UNIQUE (name)
);

-- Exercise: every exercise, library or custom, with its primary muscle group and equipment
CREATE TABLE Exercise (
    exercise_id              INT           NOT NULL AUTO_INCREMENT,
    primary_muscle_group_id  INT           NOT NULL,
    name                     VARCHAR(100)  NOT NULL,
    equipment                VARCHAR(50),
    PRIMARY KEY (exercise_id),
    CONSTRAINT fk_exercise_muscle FOREIGN KEY (primary_muscle_group_id)
        REFERENCES MuscleGroup (muscle_group_id)
);

-- CustomExercise: marks an exercise as user-created and records who owns it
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

-- AlsoWorks: the secondary muscle groups an exercise works
CREATE TABLE AlsoWorks (
    exercise_id      INT  NOT NULL,
    muscle_group_id  INT  NOT NULL,
    PRIMARY KEY (exercise_id, muscle_group_id),
    CONSTRAINT fk_alsoworks_exercise FOREIGN KEY (exercise_id)
        REFERENCES Exercise (exercise_id) ON DELETE CASCADE,
    CONSTRAINT fk_alsoworks_muscle FOREIGN KEY (muscle_group_id)
        REFERENCES MuscleGroup (muscle_group_id) ON DELETE CASCADE
);

-- ExerciseInstruction: numbered how-to steps for an exercise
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

-- Routine: a workout template a user saves
CREATE TABLE Routine (
    routine_id  INT           NOT NULL AUTO_INCREMENT,
    user_id     INT           NOT NULL,
    name        VARCHAR(100)  NOT NULL,
    notes       TEXT,
    PRIMARY KEY (routine_id),
    CONSTRAINT fk_routine_user FOREIGN KEY (user_id)
        REFERENCES `User` (user_id) ON DELETE CASCADE
);

-- Has: the ordered exercises in a routine, with target sets and reps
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

-- Workout: one logged session, optionally started from a routine (NULL end_time means in progress)
CREATE TABLE Workout (
    workout_id   INT           NOT NULL AUTO_INCREMENT,
    user_id      INT           NOT NULL,
    routine_id   INT,
    title        VARCHAR(100),
    description  TEXT,
    start_time   DATETIME      NOT NULL,
    end_time     DATETIME,
    PRIMARY KEY (workout_id),
    CONSTRAINT fk_workout_user FOREIGN KEY (user_id)
        REFERENCES `User` (user_id) ON DELETE CASCADE,
    CONSTRAINT fk_workout_routine FOREIGN KEY (routine_id)
        REFERENCES Routine (routine_id) ON DELETE SET NULL,
    CONSTRAINT chk_workout_times CHECK (end_time IS NULL OR end_time >= start_time)
);

-- WorkoutExercise: the ordered exercises in a workout, with notes and superset grouping
CREATE TABLE WorkoutExercise (
    workout_id   INT  NOT NULL,
    position     INT  NOT NULL,
    exercise_id  INT  NOT NULL,
    notes        TEXT,
    superset_id  INT,
    PRIMARY KEY (workout_id, position),
    CONSTRAINT fk_we_workout FOREIGN KEY (workout_id)
        REFERENCES Workout (workout_id) ON DELETE CASCADE,
    CONSTRAINT fk_we_exercise FOREIGN KEY (exercise_id)
        REFERENCES Exercise (exercise_id),
    CONSTRAINT chk_we_position CHECK (position >= 1),
    CONSTRAINT chk_we_superset CHECK (superset_id >= 1)
);

-- Set: each set logged for a workout exercise (weight, reps, distance, time, RPE)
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
