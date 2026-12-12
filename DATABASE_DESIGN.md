# Trainly database design

Trainly is a gym workout log. Members record workouts, and each workout lists the
exercises that were done in it. The full `CREATE TABLE` statements are in
[schema.sql](schema.sql).

## Tables

Primary keys are in **bold**. Foreign keys are marked with the table they point to.

| Table | Columns |
| --- | --- |
| `members` | **member_id**, name, email (unique) |
| `workout_types` | **type_id**, name (unique) |
| `locations` | **location_id**, name (unique), address |
| `exercises` | **exercise_id**, name (unique), muscle_group |
| `workouts` | **workout_id**, member_id → `members`, type_id → `workout_types`, location_id → `locations`, workout_date, duration_min, calories, notes |
| `workout_exercises` | **workout_id** → `workouts`, **exercise_id** → `exercises`, sets, reps |

## Relationships

- A member has many workouts. Each workout belongs to one member.
- A workout type has many workouts. Each workout has one type.
- A location has many workouts. Each workout happens at one location.
- Workouts and exercises are many-to-many. `workout_exercises` is the join table,
  with the composite primary key (workout_id, exercise_id), so an exercise appears
  at most once per workout.

## Constraints

- `workout_exercises.workout_id` uses `ON DELETE CASCADE`, so deleting a workout
  also deletes its exercise rows.
- `CHECK` constraints: `duration_min > 0`, `calories >= 0`, `sets > 0`, `reps > 0`.
- `members.email` and the `name` columns of the lookup tables are `UNIQUE`.

## Indexes

PostgreSQL creates an index for every primary key and `UNIQUE` constraint. Two more
were added for specific queries. Both are defined at the end of [schema.sql](schema.sql).

| Index | Columns | Queries that use it |
| --- | --- | --- |
| `idx_workouts_date` | `workouts (workout_date DESC, workout_id DESC)` | **Workouts page:** the 50 newest workouts are read in index order, with no sort. **Report:** the From date / To date filter becomes a range scan. |
| `idx_workouts_member_date` | `workouts (member_id, workout_date)` | **Report filtered by member**, with or without a date range. |
| `workout_exercises_pkey` (automatic) | `workout_exercises (workout_id, exercise_id)` | Finding the exercises of one workout: the exercises column on the Workouts page and the report, the edit form, and the delete-and-reinsert when a workout is saved. |

Measured with `index_benchmark.py` on 200,000 generated workouts:

| Query | With indexes | Without |
| --- | --- | --- |
| Workouts page (newest 50) | 0.10 ms | 36 ms |
| Report: one month | 9.1 ms | 11.9 ms |
| Report: one member | 0.16 ms | 3.2 ms |
| Report: one member, one month | 0.02 ms | 3.7 ms |

Workout type and location were tested as index candidates and left out. Each has
only a handful of distinct values, so a filter on one of them alone matches about a
fifth of the table and PostgreSQL reads the whole table either way. Combined with a
date range, `idx_workouts_date` already narrows the rows; a dedicated index made
those queries 15 to 30 percent faster in testing (a few milliseconds at most),
which did not justify the extra work on every insert and update.

## How the two requirements use the tables

- **Requirement 1 (add, edit, delete):** `workouts` is the main table. Saving a
  workout also inserts and deletes rows in the supporting table `workout_exercises`.
- **Requirement 2 (report):** filters `workouts` by date range, member, type,
  location and duration, then shows the matching rows with averages and totals.
- **Dynamic interface:** the member, type and location drop-downs and the exercise
  check-box list are read from `members`, `workout_types`, `locations` and
  `exercises` on every page load.
