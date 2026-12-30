from api_case import ApiCase
from sqlalchemy import select

from app.features.journal.models import CancelledLesson, Schedule


class JournalChanges(ApiCase):
    def setUp(self):
        super().setUp()
        (uid, self.teacher), (_, self.other), (_, self.mod) = self.users
        self.gid = self.call(self.teacher, "/journal/groups", {"name": "5А", "students": ["Иван Иванов"]})["id"]
        program = {"teacher_id": uid, "name": "План", "hours": 3, "topics": [{"name": "Основы", "hours": 3}]}
        pid = self.call(self.teacher, "/journal/programs", program)["id"]
        self.path = f"/journal/programs/{pid}"
        self.sid = self.call(
            self.teacher,
            self.path + "/schedules",
            {"group_id": self.gid, "start": "2024-01-01", "end": "2024-01-30", "days": [0], "count": 1},
        )["id"]
        self.student = self.current()["students"][0]["id"]
        self.people = f"/journal/groups/{self.gid}/students"
        self.entries = self.path + f"/schedules/{self.sid}/entries"

    def current(self):
        return self.call(self.teacher, self.path + f"?schedule_id={self.sid}")["selected"]

    def mark(self, index, marks, code=200):
        s = self.current()
        row = s["lessons"][index]
        data = {
            "program_version": 1,
            "version": s["version"],
            "group_version": s["group_version"],
            "lessons": [{"key": row["key"], "topic": "Урок", "note": "", "marks": marks}],
        }
        self.call(self.teacher, self.entries, data, code, "PUT")

    def test_holiday_confirmation(self):
        self.mark(0, {self.student: "+"})
        data = {
            "name": "Школа",
            "city": "",
            "region": "",
            "year": "",
            "version": 0,
            "holidays": [{"name": "Каникулы", "start": "2024-01-01", "end": "2024-01-08"}],
        }

        def change():
            return self.call(self.admin, "/journal/school", data, method="PUT")

        conflicts = change()["conflicts"]
        self.assertEqual([c["filled"] for c in conflicts], [1, 0])
        self.assertEqual(self.current()["lessons"][0]["marks"][self.student], "+")
        data["approved"] = [c["id"] for c in conflicts]
        self.mark(0, {self.student: "Н"})
        # Старое подтверждение уже недействительно.
        updated = change()["conflicts"]
        self.assertTrue(updated)
        data["approved"] = [c["id"] for c in updated]
        result = change()
        self.assertEqual(result["conflicts"], [])
        self.assertEqual(self.current()["lessons"][0]["date"], "2024-01-15")
        self.assertFalse(self.current()["outside"])
        with self.client.app.state.sessions() as db:
            archived = db.scalar(select(CancelledLesson))
            self.assertEqual(archived.record["marks"][self.student], "Н")
        self.call(self.admin, "/journal/school", data, 409, "PUT")
        data.update(holidays=[], version=result["version"])
        data["approved"] = [c["id"] for c in change()["conflicts"]]
        self.assertFalse(change()["conflicts"])
        self.assertEqual(self.current()["lessons"][0]["marks"], {})

    def test_dates_and_marks(self):
        new = {"name": "Новый ученик", "joined": "2024-01-08", "version": 1}
        self.call(self.mod, self.people, new, 403)
        self.call(self.teacher, self.people, new)
        second = self.current()["students"][1]["id"]
        self.mark(0, {second: "+"}, 422)
        self.mark(0, {self.student: "Н*"}, 422)
        self.mark(1, {self.student: "+", second: "Н"})
        url = self.people + "/" + self.student
        self.call(self.teacher, url, {"version": 2, "withdrawn": "2024-01-08"}, method="PUT")
        self.mark(0, {self.student: "Н"})
        self.mark(1, {self.student: "Н"}, 422)
        self.mark(1, {second: "+"})
        self.assertEqual(self.current()["lessons"][1]["marks"], {second: "+"})
        self.call(self.teacher, url, {"version": 3, "withdrawn": "2024-01-15"}, method="PUT")
        self.assertEqual(self.current()["lessons"][1]["marks"], {second: "+", self.student: "+"})
        row = self.call(self.mod, self.path)["schedules"][0]
        self.assertEqual((row["filled"], row["expected"], row["marked_hours"], row["hours_due"]), (3, 4, 2, 3))

    def test_plan_and_old_marks(self):
        with self.client.app.state.sessions.begin() as db:
            db.get(Schedule, self.sid).records = {"2024-01-01_1": {"simulated": [self.student]}}
        self.assertEqual(self.current()["lessons"][0]["marks"], {})
        payload = {"version": 1, "topics": [{"name": "Введение", "hours": 2}]}
        self.call(self.mod, self.path + "/topics", payload, 403, "PUT")
        self.call(self.teacher, self.path + "/topics", payload, method="PUT")
        self.call(self.teacher, self.path + "/topics", payload, 409, "PUT")
        self.assertEqual(self.current()["lessons"][1]["plan"], "Введение")
        self.call(self.teacher, self.path + "/topics", {"version": 2, "topics": []}, method="PUT")
        self.assertEqual(self.current()["lessons"][0]["plan"], "")
