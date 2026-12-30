from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


class ApiCase(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        password = "private-test-password"
        settings = Settings(
            _env_file=None,
            database_backend="sqlite",
            sqlite_path=Path(temp.name) / "test.db",
            admin_password=password,
            admin_login="admin",
            jwt_secret="x" * 40,
            firebase_credentials_file="",
        )
        self.client = self.enterContext(TestClient(create_app(settings)))
        self.admin = self.login("admin", login="admin", password=password)
        self.users = []
        for i in range(3):
            credentials = {"phone": f"+7900000000{i}"}
            if i == 2:
                credentials["password"] = "123456"
            body = dict(
                **credentials, first_name="Ирина", last_name="Лукина", role="MODERATOR" if i == 2 else "USER"
            )
            user = self.call(self.admin, "/users", body, code=201)
            self.users.append((user["id"], self.login("phone", **credentials)))

    def login(self, kind, **credentials):
        token = self.call({}, "/auth/" + kind, credentials)["token"]
        return {"Authorization": "Bearer " + token}

    def call(self, headers, path, body=None, code=200, method=None):
        result = self.client.request(
            method or ("POST" if body else "GET"), "/api" + path, headers=headers, json=body
        )
        self.assertEqual(result.status_code, code, str(result.content[:240]))
        if "application/json" in result.headers.get("content-type", ""):
            return result.json()
        return result.content
