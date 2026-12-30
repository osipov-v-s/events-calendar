from api_case import ApiCase


class JournalTest(ApiCase):
    def test_teacher_and_holidays(self):
        (uid, teacher), (_, other), (_, mod) = self.users
        program = {"name": "Практикум", "teacher_id": uid, "hours": 10, "topics": []}
        pid = self.call(teacher, "/journal/programs", program)["id"]
        path = f"/journal/programs/{pid}"
        group = self.call(teacher, "/journal/groups", {"name": "7А", "students": ["Тестовый ученик"]})
        self.assertEqual(self.call(other, "/journal/groups"), [])
        holidays = [{"name": "Каникулы", "start": "2024-01-01", "end": "2024-01-05"}]
        school = {"name": "Школа", "city": "", "region": "", "year": "", "version": 0, "holidays": holidays}
        self.call(teacher, "/journal/school", school, 403, "PUT")
        self.call(mod, "/journal/school", school, 403, "PUT")
        self.call(self.admin, "/journal/school", school, method="PUT")
        schedule = {"group_id": group["id"], "days": [0], "start": "2024-01-01", "end": "2024-01-10", "count": 2}
        sid = self.call(teacher, path + "/schedules", schedule)["id"]
        selected = self.call(teacher, path + f"?schedule_id={sid}")["selected"]
        self.assertEqual([l["key"] for l in selected["lessons"]], ["2024-01-08_1", "2024-01-08_2"])
        future = dict(schedule, start="2099-01-01", end="2099-01-31")
        sid = self.call(teacher, path + "/schedules", future)["id"]
        selected = self.call(teacher, path + "?schedule_id=" + str(sid))["selected"]
        entry = {"key": selected["lessons"][0]["key"], "topic": "Тема", "marks": {}}
        update = {"version": 1, "program_version": 1, "group_version": 1, "lessons": [entry]}
        self.call(teacher, path + f"/schedules/{sid}/entries", update, 422, "PUT")

    def test_excel(self):
        from io import BytesIO

        from openpyxl import Workbook

        _, teacher = self.users[0]

        def upload(kind, content):
            response = self.client.post(
                "/api/journal/import/" + kind,
                content=content,
                headers={**teacher, "Content-Type": "application/octet-stream"},
            )
            self.assertEqual(response.status_code, 200)
            return response.json()

        roster = upload("classes", self.call(teacher, "/journal/template"))
        self.assertEqual(len(roster["5К"]), 2)
        file = BytesIO()
        book = Workbook()
        book.active.append(["Тема", "Часы"])
        book.active.append(["Знакомство", 2])
        book.save(file)
        self.assertEqual(upload("topics", file.getvalue()), [{"name": "Знакомство", "hours": 2}])

    def test_programs(self):
        (uid, teacher), (_, other), (_, mod) = self.users
        program = {
            "name": "Робототехника",
            "teacher_id": uid,
            "hours": 4,
            "topics": [{"name": "Датчики", "hours": 4}],
        }
        base = "/journal/programs"
        self.call(other, base, program, 403)
        pid = self.call(mod, base, program)["id"]
        path = f"{base}/{pid}"
        self.assertEqual(self.call(other, "/journal")["programs"], [])
        self.call(other, path, code=404)
        group = self.call(teacher, "/journal/groups", {"name": "7А", "students": ["Иванов Иван", "Петров Пётр"]})
        schedule = {
            "group_id": group["id"],
            "days": [0, 2],
            "start": "2024-01-01",
            "end": "2024-01-20",
            "count": 2,
        }
        self.call(mod, path + "/schedules", schedule, 403)
        sid = self.call(teacher, path + "/schedules", schedule)["id"]
        self.assertIsNone(self.call(teacher, path)["selected"])
        data = self.call(teacher, path + f"?schedule_id={sid}")
        current = data["selected"]
        self.assertEqual(
            [l["key"] for l in current["lessons"]],
            ["2024-01-01_1", "2024-01-01_2", "2024-01-03_1", "2024-01-03_2"],
        )
        entry = {
            "key": "2024-01-01_1",
            "topic": "Датчики",
            "note": "Практика",
            "marks": {s["id"]: "+" for s in current["students"]},
        }
        update = {"version": 1, "program_version": 1, "group_version": 1, "lessons": [entry]}
        endpoint = f"{path}/schedules/{sid}/entries"
        self.call(other, endpoint, update, 404, "PUT")
        self.call(teacher, endpoint, update, method="PUT")
        self.call(teacher, endpoint, update, 409, "PUT")
        self.call(teacher, path + "/schedules?schedule_id=" + str(sid), dict(schedule, version=2, days=[2]), 409)
        stats = self.call(mod, "/journal")["programs"][0]["schedules"][0]
        self.assertEqual((stats["completed"], stats["missing_marks"], stats["missing_topics"]), (1, 6, 3))
        self.assertEqual((stats["marks_percent"], stats["hours_percent"]), (25, 25))
        comment = {"schedule_id": sid, "text": "Проверьте посещаемость за среду"}
        self.call(teacher, path + "/reviews", comment, 403)
        review = self.call(mod, path + "/reviews", comment)
        self.assertEqual(self.call(other, "/journal/notifications"), [])
        self.assertEqual(self.call(teacher, "/journal/notifications")[0]["text"], comment["text"])
        another = self.call(mod, path + "/reviews", comment)
        self.call(teacher, path + "/read?review_id=" + str(another["id"]), {}, method="POST")
        self.assertEqual([r["id"] for r in self.call(teacher, "/journal/notifications")], [review["id"]])
        self.call(teacher, path + "/read?review_id=" + str(review["id"]), {}, method="POST")
        self.assertEqual(self.call(teacher, "/journal/notifications"), [])
        self.assertTrue(self.call(mod, path)["reviews"][0]["read"])
        for fmt, magic in (("xlsx", b"PK"), ("pdf", b"%PDF"), ("xls", b"\xd0\xcf")):
            url = f"/journal/print/{fmt}?teacher_id={uid}&start=2024-01-01&end=2024-01-31"
            self.call(other, url, code=422)
            self.assertTrue(self.call(teacher, url).startswith(magic))

    def test_personal_class(self):
        (uid, teacher), (_, other), (_, mod) = self.users
        path = "/journal/groups"
        data = {"name": "5А", "students": ["Ученик А", "Ученик Б"]}
        self.call(mod, path + "?templates=true", data, 403)
        self.call(self.admin, path + "?templates=true", data)
        group = self.call(teacher, path, data)["id"]
        self.assertEqual(self.call(other, path), [])
        pid = self.call(
            teacher,
            "/journal/programs",
            {"name": "Кружок", "teacher_id": uid, "hours": 1, "topics": [{"name": "Основы", "hours": 1}]},
        )["id"]
        url = f"/journal/programs/{pid}"
        sid = self.call(
            teacher,
            url + "/schedules",
            {"group_id": group, "days": [0], "count": 1, "start": "2024-01-01", "end": "2024-01-02"},
        )["id"]
        detail = url + f"?schedule_id={sid}"
        student = self.call(teacher, detail)["selected"]["students"][0]["id"]
        body = {
            "version": 1,
            "group_version": 1,
            "program_version": 1,
            "lessons": [{"key": "2024-01-01_1", "topic": "Основы", "note": "", "marks": {student: "+"}}],
        }
        self.call(teacher, url + f"/schedules/{sid}/entries", body, method="PUT")
        self.call(teacher, path + f"?group_id={group}", dict(data, version=1, students=["Ученик Б"]))
        self.assertEqual(self.call(teacher, path + "?templates=true")[0]["names"], data["students"])
        row = self.call(mod, detail)["selected"]
        self.assertTrue(row["students"][1]["withdrawn"])
        self.assertEqual(row["lessons"][0]["marks"][student], "+")
        from io import BytesIO

        from openpyxl import load_workbook

        book = load_workbook(
            BytesIO(self.call(teacher, f"/journal/print/xlsx?teacher_id={uid}&start=2024-01-01&end=2024-01-02"))
        )
        self.assertFalse(any("выбыл" in str(c.value) for ws in book for r in ws for c in r))
        until = row["students"][1]["withdrawn"]
        book = load_workbook(
            BytesIO(self.call(teacher, f"/journal/print/xlsx?teacher_id={uid}&start=2024-01-01&end={until}"))
        )
        self.assertTrue(any("выбыл с" in str(c.value) for ws in book for r in ws for c in r))
        self.call(mod, url, method="DELETE", code=403)
        self.call(teacher, url, method="DELETE")
        self.call(teacher, url, code=404)
        from app.features.journal.models import Program

        with self.client.app.state.sessions() as db:
            self.assertTrue(db.get(Program, pid).deleted)

    def test_upgrade_shared_classes(self):
        from datetime import date

        from sqlalchemy import select

        from app.features.journal.migration import assign_personal_groups
        from app.features.journal.models import Group, Program, Schedule

        with self.client.app.state.sessions.begin() as db:
            template = Group(name="6Б", students=[{"name": "Ученик", "id": "a"}])
            records = {"2024-01-01_1": {"marks": {"a": "+"}}}
            for owner, _ in self.users[:2]:
                program = Program(name="Проекты", hours=1, teacher_id=owner, topics=[])
                for _ in range(2):
                    db.add(
                        Schedule(
                            group=template,
                            program=program,
                            start=date(2024, 1, 1),
                            end=date(2024, 2, 1),
                            days=[0],
                            count=1,
                            records=records,
                        )
                    )
            db.flush()
            for _ in range(2):
                assign_personal_groups(db)
            self.assertEqual(len(db.scalars(select(Group)).all()), 3)
            for item in db.scalars(select(Schedule)):
                self.assertEqual(item.group.owner_id, item.program.teacher_id)
                self.assertEqual(item.group.students, template.students)
                self.assertEqual(item.records, records)
