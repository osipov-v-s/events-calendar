from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from api_case import ApiCase

from app.features.notifications.daily import reminders
from app.models import Event


class CalendarTest(ApiCase):
    def setUp(self):
        super().setUp()
        self.today = datetime.now(ZoneInfo(self.client.app.state.settings.calendar_timezone)).date()
        self.event = {
            "title": "Общее собрание",
            "date": self.today.isoformat(),
            "start_time": "00:00",
            "end_time": "01:00",
            "location": "Зал",
            "responsible_id": self.users[0][0],
            "extra_lead_ids": [self.users[1][0]],
            "coorganizer_ids": [self.users[2][0]],
        }
        self.period = f"?start={self.today}&end={self.today}"

    def test_policy_and_files(self):
        (_, user), _, (_, mod) = self.users
        policy = {"enabled": True, "max_mb": 1, "blocked": [".exe"]}
        self.call(mod, "/calendar/options", policy, 403, "PUT")
        self.call(self.admin, "/calendar/options", policy, method="PUT")
        kind = self.call(
            self.admin, "/calendar/types", {"name": "Собрание", "color": "#bb0011", "reportable": False}
        )
        data = dict(self.event, kind_id=kind["id"], uploads=[{"name": "file.EXE", "data": "YQ=="}])
        self.call(mod, "/events", data, 422)
        data["uploads"][0]["name"] = "план.txt"
        row = self.call(mod, "/events", data, 201)
        self.assertEqual(row["kind"]["id"], kind["id"])
        filtered = self.call(mod, "/events" + self.period + f"&user_id={self.users[1][0]}")
        self.assertEqual(filtered[0]["kind"]["id"], kind["id"])
        self.call(self.admin, "/calendar/types/" + str(kind["id"]), code=409, method="DELETE")
        file = "/calendar/files/" + str(row["files"][0]["id"])
        self.call({}, file, code=401)
        self.assertEqual(self.call(user, file), b"a")
        self.call(mod, "/events/" + str(row["id"]), dict(data, uploads=[], keep_files=[]), method="PUT")
        self.call(user, file, code=404)

    def test_participation_and_reminders(self):
        (uid, user), (uid2, other), (_, mod) = self.users
        item = self.call(mod, "/events", self.event, 201)
        path = "/events/" + str(item["id"])
        self.assertEqual(self.call(other, "/events" + self.period + "&mine=true")[0]["id"], item["id"])
        self.call(other, path + "/completion", {"is_held": True}, method="PUT")
        self.call(user, path + "/reply", {"coming": False}, 422, "PUT")
        self.call(user, path + "/reply", {"coming": False, "reason": "Болею"}, method="PUT")
        by_user = "/events" + self.period + f"&user_id={self.users[0][0]}"
        self.call(other, by_user, code=403)
        self.assertIs(self.call(mod, by_user)[0]["coming"], False)
        self.assertEqual(self.call(other, path + "/responses"), [])
        self.assertEqual(self.call(self.admin, path + "/responses")[0]["reason"], "")
        self.assertEqual(self.call(mod, path + "/responses")[0]["reason"], "Болею")
        self.call(other, path + "/reply", {"coming": True}, method="PUT")
        answers = {r["user_id"]: r["coming"] for r in self.call(mod, path + "/responses")}
        self.assertEqual(answers, {uid: False, uid2: True})
        self.assertTrue(
            self.call(mod, "/reports/events.pdf" + self.period + f"&user_id={uid2}").startswith(b"%PDF")
        )
        with self.client.app.state.sessions.begin() as db:
            for _ in range(2):
                reminders(db, self.today, False)
        self.assertEqual(sum(x["daily"] for x in self.call(user, "/notifications")), 1)
        self.call(user, "/notifications/read", {"event_ids": [item["id"]]}, 204)
        self.assertEqual(self.call(user, "/notifications"), [])
        self.call(mod, path, dict(self.event, extra_lead_ids=[]), method="PUT")
        self.call(other, path + "/reply", {"coming": True}, 403, "PUT")
        self.assertEqual(self.call(other, path + "/responses"), [])
        self.call(mod, path, method="DELETE", code=204)

    def test_attendance_follows_last_reply(self):
        (uid, lead), (_, other), (mid, moderator) = self.users
        item = self.call(moderator, "/events", self.event, 201)
        path = f"/events/{item['id']}/reply"
        start = datetime.combine(self.today, datetime.min.time())

        def attendance(now=start):
            with self.client.app.state.sessions.begin() as db:
                return db.get(Event, item["id"]).attendance_ids(now)

        self.assertEqual(attendance(), set())
        self.call(lead, path, {"coming": True}, method="PUT")
        self.call(moderator, path, {"coming": True}, method="PUT")
        self.assertIsNone(attendance(start - timedelta(seconds=1)))
        self.assertEqual(attendance(), {uid, mid})
        self.call(lead, path, {"coming": False, "reason": "Занятие"}, method="PUT")
        self.assertEqual(attendance(), {mid})
        self.call(other, path, {"coming": False, "reason": "Отъезд"}, method="PUT")
        self.assertEqual(attendance(), {mid})

    def test_birthday(self):
        body = {"first_name": "Анна", "last_name": "Лукина", "phone": "+79999999999", "birthday": "02-31"}
        self.call(self.admin, "/users", body, 422)
        body.update(birthday=self.today.strftime("%m-%d"))
        user = self.call(self.admin, "/users", body, 201)
        events = self.call(self.admin, "/events" + self.period)
        self.assertEqual(events[0]["responsible"]["id"], self.users[2][0])
        self.assertEqual(events[0]["birthday_for"], user["id"])
        self.call(self.admin, "/users/" + str(user["id"]), dict(body, birthday=None, role="USER"), method="PUT")
        self.assertEqual(self.call(self.admin, "/events" + self.period), [])

    def test_kind_retention(self):
        self.call(self.admin, "/calendar/options", {"enabled": True, "max_mb": 1, "blocked": []}, method="PUT")
        for days in (90, 91):
            kind = self.call(
                self.admin, "/calendar/types", {"name": str(days), "color": "#123abc", "reportable": True}
            )
            event = dict(self.event, kind_id=kind["id"], date=(self.today - timedelta(days=days)).isoformat())
            row = self.call(self.admin, "/events", event, 201)
            self.call(
                self.admin, "/calendar/types/" + str(kind["id"]), method="DELETE", code=409 if days == 90 else 204
            )
            detail = self.call(self.admin, "/events/" + str(row["id"]))
            self.assertEqual(detail["kind"]["name"], str(days))
