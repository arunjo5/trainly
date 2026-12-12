"""The Workouts pages, the report, and SQL injection attempts."""

from tests.helpers import WORKOUT_FORM, TrainlyTestCase, count, query, stat


class WorkoutPages(TrainlyTestCase):
    """Requirement 1: add, edit and delete workouts."""

    def test_home_redirects_to_the_workouts_page(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/workouts")

    def test_workouts_page_lists_the_sample_data(self):
        html = self.page("/workouts")
        self.assertEqual(html.count("<tr>") - 1, 16)  # minus the header row

    def test_dropdowns_are_built_from_the_database(self):
        query("INSERT INTO members (name, email) VALUES ('New Member', 'new@example.com')")
        self.assertIn("New Member", self.page("/workouts/new"))
        self.assertIn("New Member", self.page("/report"))

    def test_add_saves_the_workout_and_its_exercises(self):
        response = self.client.post("/workouts/new", data=WORKOUT_FORM)
        self.assertEqual(response.status_code, 302)

        workout_id = query("SELECT MAX(workout_id) FROM workouts")[0][0]
        self.assertEqual(
            query("SELECT member_id, duration_min, calories FROM workouts "
                  "WHERE workout_id = %s", workout_id),
            [(1, 90, 600)])
        self.assertEqual(
            query("SELECT exercise_id, sets, reps FROM workout_exercises "
                  "WHERE workout_id = %s ORDER BY exercise_id", workout_id),
            [(2, 5, 5), (5, 3, 8)])

    def test_edit_updates_the_workout_and_replaces_its_exercises(self):
        form = dict(WORKOUT_FORM, duration_min="30", exercise_ids=["5", "8"],
                    sets_5="4", reps_5="8", sets_8="2", reps_8="1")
        response = self.client.post("/workouts/1/edit", data=form)
        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            query("SELECT duration_min FROM workouts WHERE workout_id = 1"), [(30,)])
        self.assertEqual(
            query("SELECT exercise_id, sets, reps FROM workout_exercises "
                  "WHERE workout_id = 1 ORDER BY exercise_id"),
            [(5, 4, 8), (8, 2, 1)])

    def test_delete_removes_the_workout_and_its_exercises(self):
        self.client.post("/workouts/1/delete")
        self.assertEqual(query("SELECT COUNT(*) FROM workouts WHERE workout_id = 1"), [(0,)])
        self.assertEqual(
            query("SELECT COUNT(*) FROM workout_exercises WHERE workout_id = 1"), [(0,)])
        self.assertEqual(count("workouts"), 15)

    def test_invalid_form_saves_nothing(self):
        bad = dict(WORKOUT_FORM, member_id="999", duration_min="0", workout_date="2026-13-40")
        response = self.client.post("/workouts/new", data=bad)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(count("workouts"), 16)

    def test_exercise_without_sets_and_reps_is_rejected(self):
        bad = dict(WORKOUT_FORM, exercise_ids=["3"])  # Bench Press ticked, no sets or reps
        response = self.client.post("/workouts/new", data=bad)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(count("workouts"), 16)

    def test_editing_a_missing_workout_returns_404(self):
        self.assertEqual(self.client.get("/workouts/99999/edit").status_code, 404)


class Report(TrainlyTestCase):
    """Requirement 2: filtered report with statistics."""

    def summary(self, **filters):
        html = self.page("/report", **filters)
        return stat(html, "Workouts"), stat(html, "Avg minutes"), stat(html, "Avg calories")

    def test_no_filters_shows_everything(self):
        self.assertEqual(self.summary(), ("16", "45.9", "353.8"))

    def test_filter_by_member(self):
        self.assertEqual(self.summary(member_id=1), ("4", "52.5", "405.0"))

    def test_filter_by_date_range(self):
        october = {"date_from": "2026-10-01", "date_to": "2026-10-31"}
        self.assertEqual(self.summary(**october), ("8", "46.3", "355.0"))

    def test_filters_combine(self):
        october_strength = {"date_from": "2026-10-01", "date_to": "2026-10-31", "type_id": 1}
        self.assertEqual(self.summary(**october_strength), ("3", "60.0", "426.7"))

    def test_filter_by_duration_range(self):
        self.assertEqual(self.summary(min_duration=50, max_duration=60)[0], "6")

    def test_no_matches(self):
        self.assertEqual(self.summary(member_id=1, type_id=5), ("0", "—", "—"))

    def test_report_reflects_changes_to_the_data(self):
        self.assertEqual(self.summary(member_id=1), ("4", "52.5", "405.0"))

        self.client.post("/workouts/new", data=WORKOUT_FORM)
        self.assertEqual(self.summary(member_id=1), ("5", "60.0", "444.0"))

        workout_id = query("SELECT MAX(workout_id) FROM workouts")[0][0]
        self.client.post(f"/workouts/{workout_id}/delete")
        self.assertEqual(self.summary(member_id=1), ("4", "52.5", "405.0"))


class SqlInjection(TrainlyTestCase):
    """Injection attempts must be treated as plain data, never as SQL."""

    ATTACK = "x'); DROP TABLE workout_exercises; --"

    def test_attack_in_a_text_field_is_stored_as_plain_text(self):
        self.client.post("/workouts/new", data=dict(WORKOUT_FORM, notes=self.ATTACK))
        self.assertEqual(
            query("SELECT notes FROM workouts ORDER BY workout_id DESC LIMIT 1"),
            [(self.ATTACK,)])
        self.assertEqual(count("workout_exercises"), 31 + 2)  # table intact, 2 rows added

    def test_attack_in_a_number_field_is_rejected(self):
        bad = dict(WORKOUT_FORM, duration_min="90; DROP TABLE workouts")
        response = self.client.post("/workouts/new", data=bad)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(count("workouts"), 16)

    def test_attack_in_the_report_url_never_reaches_the_database(self):
        for filters in ({"member_id": "1; DROP TABLE workouts"},
                        {"date_from": "2026-10-01'; DROP TABLE workouts; --"}):
            response = self.client.get("/report", query_string=filters)
            self.assertEqual(response.status_code, 200)
        self.assertEqual(count("workouts"), 16)
        self.assertEqual(count("workout_exercises"), 31)
