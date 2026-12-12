-- CS348 Project: Trainly - sample data

INSERT INTO members (member_id, name, email) VALUES
    (1, 'Alex Rivera', 'alex.rivera@example.com'),
    (2, 'Priya Shah',  'priya.shah@example.com'),
    (3, 'Jordan Lee',  'jordan.lee@example.com'),
    (4, 'Maya Chen',   'maya.chen@example.com'),
    (5, 'Sam Okafor',  'sam.okafor@example.com');

INSERT INTO workout_types (type_id, name) VALUES
    (1, 'Strength'),
    (2, 'Cardio'),
    (3, 'HIIT'),
    (4, 'Yoga'),
    (5, 'Mobility');

INSERT INTO locations (location_id, name, address) VALUES
    (1, 'Campus Rec Center', '355 N Martin Jischke Dr'),
    (2, 'Downtown Fitness',  '120 Main St'),
    (3, 'Home Gym',          NULL),
    (4, 'Riverside Track',   '900 River Rd');

INSERT INTO exercises (exercise_id, name, muscle_group) VALUES
    (1,  'Back Squat',       'Legs'),
    (2,  'Deadlift',         'Back'),
    (3,  'Bench Press',      'Chest'),
    (4,  'Overhead Press',   'Shoulders'),
    (5,  'Pull-Up',          'Back'),
    (6,  'Barbell Row',      'Back'),
    (7,  'Walking Lunge',    'Legs'),
    (8,  'Plank',            'Core'),
    (9,  'Burpee',           'Full Body'),
    (10, 'Kettlebell Swing', 'Full Body'),
    (11, 'Jump Rope',        'Cardio'),
    (12, 'Sun Salutation',   'Mobility');

INSERT INTO workouts (workout_id, member_id, type_id, location_id, workout_date, duration_min, calories, notes) VALUES
    (1,  1, 1, 1, '2026-09-15', 60, 420, 'Leg day'),
    (2,  2, 2, 4, '2026-09-17', 35, 380, '5k tempo run'),
    (3,  3, 3, 2, '2026-09-21', 25, 310, NULL),
    (4,  1, 1, 1, '2026-09-24', 55, 400, 'Upper body'),
    (5,  4, 4, 3, '2026-09-28', 45, 160, 'Morning flow'),
    (6,  5, 1, 2, '2026-10-02', 70, 510, 'Heavy deadlifts'),
    (7,  2, 2, 1, '2026-10-05', 40, 430, 'Jump rope intervals'),
    (8,  3, 1, 1, '2026-10-09', 50, 360, NULL),
    (9,  4, 5, 3, '2026-10-13', 30,  90, 'Recovery day'),
    (10, 1, 3, 2, '2026-10-16', 30, 350, NULL),
    (11, 5, 2, 4, '2026-10-20', 50, 540, 'Long run'),
    (12, 2, 1, 1, '2026-10-26', 60, 410, 'Full body'),
    (13, 3, 4, 3, '2026-10-30', 40, 150, NULL),
    (14, 1, 1, 1, '2026-11-03', 65, 450, 'Squat PR attempt'),
    (15, 4, 3, 2, '2026-11-06', 20, 260, NULL),
    (16, 5, 1, 2, '2026-11-09', 60, 440, 'Push day');

INSERT INTO workout_exercises (workout_id, exercise_id, sets, reps) VALUES
    (1, 1, 5, 5),   (1, 7, 3, 12),  (1, 8, 3, 1),
    (3, 9, 4, 15),  (3, 10, 4, 20), (3, 11, 5, 100),
    (4, 3, 4, 8),   (4, 4, 3, 10),  (4, 5, 3, 8),
    (5, 12, 1, 10),
    (6, 2, 5, 3),   (6, 6, 4, 8),
    (7, 11, 8, 120),
    (8, 1, 4, 8),   (8, 3, 4, 8),   (8, 6, 3, 10),
    (9, 12, 1, 6),  (9, 8, 3, 1),
    (10, 9, 5, 12), (10, 10, 5, 15),
    (12, 1, 3, 10), (12, 3, 3, 10), (12, 5, 3, 6),  (12, 8, 3, 1),
    (13, 12, 1, 12),
    (14, 1, 6, 3),  (14, 7, 3, 10),
    (15, 9, 6, 10), (15, 11, 6, 80),
    (16, 3, 5, 5),  (16, 4, 4, 8);

-- The rows above set their own ids, so move each id counter past them.
SELECT setval(pg_get_serial_sequence('members', 'member_id'),        (SELECT MAX(member_id)   FROM members));
SELECT setval(pg_get_serial_sequence('workout_types', 'type_id'),    (SELECT MAX(type_id)     FROM workout_types));
SELECT setval(pg_get_serial_sequence('locations', 'location_id'),    (SELECT MAX(location_id) FROM locations));
SELECT setval(pg_get_serial_sequence('exercises', 'exercise_id'),    (SELECT MAX(exercise_id) FROM exercises));
SELECT setval(pg_get_serial_sequence('workouts', 'workout_id'),      (SELECT MAX(workout_id)  FROM workouts));
