import io
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app  # noqa: E402


class ApiTest(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.up = tempfile.mkdtemp()
        self.app = create_app(self.path, upload_dir=self.up)
        self.c = self.app.test_client()

    def tearDown(self):
        os.remove(self.path)
        shutil.rmtree(self.up, ignore_errors=True)

    def login(self, client, login, password):
        return client.post("/api/auth/login", json={"login": login, "password": password})

    def admin(self):
        c = self.app.test_client()
        self.assertEqual(self.login(c, "admin", "admin123").status_code, 200)
        return c

    def user(self, name="ivan"):
        c = self.app.test_client()
        r = c.post("/api/auth/register", json={"username": name, "email": f"{name}@mail.ru", "password": "secret1"})
        self.assertEqual(r.status_code, 201)
        return c

    PET = {"name": "Тест", "species_id": 1, "gender": "male", "age_months": 5, "breed": "X"}
    APP = {"full_name": "Иванов Иван", "phone": "+7 701 111 22 33", "message": "Хочу взять"}

    # ---- auth
    def test_register_validation_and_duplicates(self):
        r = self.c.post("/api/auth/register", json={"username": "a", "email": "bad", "password": "1"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(set(r.json["fields"]), {"username", "email", "password"})
        self.user("petr")
        r = self.c.post("/api/auth/register", json={"username": "petr", "email": "x@y.kz", "password": "secret1"})
        self.assertEqual(r.status_code, 409)

    def test_login_and_me(self):
        self.assertEqual(self.c.get("/api/auth/me").status_code, 401)
        self.assertEqual(self.login(self.c, "demo", "wrong").status_code, 401)
        self.assertEqual(self.login(self.c, "demo", "demo123").status_code, 200)
        self.assertEqual(self.c.get("/api/auth/me").json["role"], "user")
        self.c.post("/api/auth/logout")
        self.assertEqual(self.c.get("/api/auth/me").status_code, 401)

    def test_password_is_hashed(self):
        import sqlite3
        h = sqlite3.connect(self.path).execute("SELECT password_hash FROM users WHERE username='admin'").fetchone()[0]
        self.assertNotIn("admin123", h)

    # ---- pets
    def test_pets_public_list_filters_and_pagination(self):
        r = self.c.get("/api/pets")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json["total"], 10)
        self.assertEqual(len(r.json["items"]), 9)
        self.assertEqual(self.c.get("/api/pets?status=adopted").json["total"], 1)
        self.assertEqual(self.c.get("/api/pets?q=Мурка").json["total"], 1)
        self.assertEqual(self.c.get("/api/pets?page=2").json["items"].__len__(), 1)
        self.assertEqual(self.c.get("/api/pets?page=abc").status_code, 400)

    def test_pet_crud_permissions(self):
        self.assertEqual(self.c.post("/api/pets", json=self.PET).status_code, 401)
        u = self.user()
        self.assertEqual(u.post("/api/pets", json=self.PET).status_code, 403)
        a = self.admin()
        r = a.post("/api/pets", json=self.PET)
        self.assertEqual(r.status_code, 201)
        pid = r.json["id"]
        self.assertEqual(self.c.get(f"/api/pets/{pid}").status_code, 200)
        r = a.put(f"/api/pets/{pid}", json={**self.PET, "name": "Новый", "status": "reserved"})
        self.assertEqual((r.status_code, r.json["name"], r.json["status"]), (200, "Новый", "reserved"))
        self.assertEqual(a.delete(f"/api/pets/{pid}").status_code, 200)
        self.assertEqual(self.c.get(f"/api/pets/{pid}").status_code, 404)

    def test_pet_validation(self):
        a = self.admin()
        r = a.post("/api/pets", json={"name": "", "species_id": 999, "gender": "?", "age_months": -1})
        self.assertEqual(r.status_code, 400)
        self.assertTrue({"name", "species_id", "gender", "age_months"} <= set(r.json["fields"]))
        self.assertEqual(a.put("/api/pets/9999", json=self.PET).status_code, 404)
        self.assertEqual(a.post("/api/pets", data="not json", content_type="application/json").status_code, 400)

    # ---- applications
    def test_application_flow_approve(self):
        u1, u2, a = self.user("user1"), self.user("user2"), self.admin()
        pet = 1
        r = u1.post("/api/applications", json={**self.APP, "pet_id": pet})
        self.assertEqual(r.status_code, 201)
        aid1 = r.json["id"]
        self.assertEqual(u1.post("/api/applications", json={**self.APP, "pet_id": pet}).status_code, 409)
        aid2 = u2.post("/api/applications", json={**self.APP, "pet_id": pet}).json["id"]
        self.assertEqual(len(u1.get("/api/applications").json), 1)
        self.assertEqual(u1.get(f"/api/applications/{aid2}").status_code, 404)
        self.assertEqual(len(a.get("/api/applications").json), 2)
        r = a.put(f"/api/applications/{aid1}", json={"status": "approved", "admin_comment": "Ок"})
        self.assertEqual((r.status_code, r.json["status"]), (200, "approved"))
        self.assertEqual(self.c.get(f"/api/pets/{pet}").json["status"], "adopted")
        self.assertEqual(a.get(f"/api/applications/{aid2}").json["status"], "rejected")
        r = u2.post("/api/applications", json={**self.APP, "pet_id": pet})
        self.assertEqual(r.status_code, 409)

    def test_application_rules(self):
        u, a = self.user(), self.admin()
        self.assertEqual(self.c.post("/api/applications", json={**self.APP, "pet_id": 1}).status_code, 401)
        self.assertEqual(a.post("/api/applications", json={**self.APP, "pet_id": 1}).status_code, 403)
        self.assertEqual(u.post("/api/applications", json={**self.APP, "pet_id": 999}).status_code, 404)
        r = u.post("/api/applications", json={"pet_id": 1, "full_name": "A", "phone": "x"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(u.post("/api/applications", json={**self.APP, "pet_id": 6}).status_code, 409)  # adopted
        aid = u.post("/api/applications", json={**self.APP, "pet_id": 1}).json["id"]
        r = u.put(f"/api/applications/{aid}", json={"message": "Обновлено", "status": "approved"})
        self.assertEqual((r.status_code, r.json["message"], r.json["status"]), (200, "Обновлено", "pending"))
        self.assertEqual(u.delete(f"/api/applications/{aid}").status_code, 200)
        self.assertEqual(u.get(f"/api/applications/{aid}").status_code, 404)

    PNG = (b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)

    def test_photo_upload(self):
        a, u = self.admin(), self.user()
        up = lambda cl, data, name="a.png": cl.post(
            "/api/pets/1/photo", data={"photo": (io.BytesIO(data), name)}, content_type="multipart/form-data")
        self.assertEqual(self.c.post("/api/pets/1/photo").status_code, 401)
        self.assertEqual(up(u, self.PNG).status_code, 403)
        self.assertEqual(a.post("/api/pets/1/photo", data={}, content_type="multipart/form-data").status_code, 400)
        # текстовый файл с расширением .png — отклоняется по содержимому
        r = up(a, b"not an image at all", "fake.png")
        self.assertEqual((r.status_code, "photo" in r.json["fields"]), (400, True))
        self.assertEqual(up(a, self.PNG).status_code, 200)
        url = self.c.get("/api/pets/1").json["photo_url"]
        self.assertTrue(url.startswith("/uploads/") and url.endswith(".png"))
        self.assertEqual(self.c.get(url).status_code, 200)
        # повторная загрузка заменяет файл
        up(a, self.PNG)
        self.assertEqual(len(os.listdir(self.up)), 1)
        self.assertEqual(a.delete("/api/pets/1/photo").json["photo_url"], "")
        self.assertEqual(os.listdir(self.up), [])
        self.assertEqual(up(a, self.PNG).status_code, 200)
        a.delete("/api/pets/1")
        self.assertEqual(os.listdir(self.up), [])
        self.assertEqual(a.post("/api/pets/999/photo", data={"photo": (io.BytesIO(self.PNG), "a.png")},
                                content_type="multipart/form-data").status_code, 404)

    def test_photo_too_large(self):
        a = self.admin()
        big = b"\xff\xd8\xff" + b"0" * (6 * 1024 * 1024)
        r = a.post("/api/pets/1/photo", data={"photo": (io.BytesIO(big), "big.jpg")}, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 413)

    def test_species_and_misc(self):
        a = self.admin()
        self.assertEqual(a.post("/api/species", json={"name": "Хорёк"}).status_code, 201)
        self.assertEqual(a.post("/api/species", json={"name": "хорёк"}).status_code, 409)
        self.assertEqual(a.delete("/api/species/1").status_code, 409)  # есть питомцы
        self.assertEqual(a.delete("/api/species/9999").status_code, 404)
        self.assertEqual(self.c.get("/api/unknown").status_code, 404)
        self.assertEqual(self.c.get("/api/stats").json["pets_total"], 10)


if __name__ == "__main__":
    unittest.main()
