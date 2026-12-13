"""Приют для животных — REST API (Flask + SQLite).

Запуск:  python app.py   ->  http://127.0.0.1:5000
"""
import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from functools import wraps

from flask import Flask, g, jsonify, request, send_from_directory, session
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

from images import detect_image
from seed import seed

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?[0-9\s\-()]{7,20}$")
PET_STATUSES = ("available", "reserved", "adopted")
APP_STATUSES = ("pending", "approved", "rejected")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def create_app(db_path=None, upload_dir=None):
    app = Flask(__name__, static_folder="static", static_url_path="")
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-secret-change-me"),
        DATABASE=db_path or os.environ.get("SHELTER_DB", os.path.join(BASE_DIR, "shelter.db")),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        JSON_AS_ASCII=False,
        UPLOAD_DIR=upload_dir or os.environ.get("SHELTER_UPLOADS", os.path.join(BASE_DIR, "uploads")),
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,  # максимум 5 МБ на запрос
    )
    os.makedirs(app.config["UPLOAD_DIR"], exist_ok=True)

    # ------------------------------------------------------------ БД
    def get_db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DATABASE"])
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys = ON")
        return g.db

    @app.teardown_appcontext
    def close_db(_exc):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    def init_db():
        db = sqlite3.connect(app.config["DATABASE"])
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        with open(os.path.join(BASE_DIR, "schema.sql"), encoding="utf-8") as f:
            db.executescript(f.read())
        seed(db)
        db.close()

    init_db()

    # ------------------------------------------------------ Вспомогательное
    def error(message, code=400, fields=None):
        body = {"error": message}
        if fields:
            body["fields"] = fields
        return jsonify(body), code

    def json_body():
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else None

    def current_user():
        uid = session.get("user_id")
        if not uid:
            return None
        return get_db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()

    def user_public(u):
        return {"id": u["id"], "username": u["username"], "email": u["email"], "role": u["role"]}

    def login_required(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            user = current_user()
            if user is None:
                return error("Требуется авторизация", 401)
            g.user = user
            return fn(*a, **kw)
        return wrapper

    def admin_required(fn):
        @wraps(fn)
        @login_required
        def wrapper(*a, **kw):
            if g.user["role"] != "admin":
                return error("Недостаточно прав", 403)
            return fn(*a, **kw)
        return wrapper

    @app.errorhandler(HTTPException)
    def http_error(e):
        if request.path.startswith("/api/"):
            messages = {404: "Ресурс не найден", 405: "Метод не поддерживается",
                        413: "Файл слишком большой (максимум 5 МБ)"}
            return error(messages.get(e.code, e.description), e.code)
        return e

    @app.errorhandler(Exception)
    def unhandled(e):
        app.logger.exception(e)
        return error("Внутренняя ошибка сервера", 500)

    # ----------------------------------------------------------- Страницы
    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.get("/uploads/<path:filename>")
    def uploaded_file(filename):
        return send_from_directory(app.config["UPLOAD_DIR"], filename)

    # ---------------------------------------------------------------- Auth
    @app.post("/api/auth/register")
    def register():
        data = json_body()
        if data is None:
            return error("Тело запроса должно быть JSON-объектом")
        username = str(data.get("username", "")).strip()
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))
        errs = {}
        if not 3 <= len(username) <= 30:
            errs["username"] = "Логин: от 3 до 30 символов"
        if not EMAIL_RE.match(email):
            errs["email"] = "Некорректный email"
        if len(password) < 6:
            errs["password"] = "Пароль: минимум 6 символов"
        if errs:
            return error("Ошибка валидации", 400, errs)
        db = get_db()
        if db.execute("SELECT 1 FROM users WHERE username = ? OR email = ?", (username, email)).fetchone():
            return error("Пользователь с таким логином или email уже существует", 409)
        cur = db.execute(
            "INSERT INTO users(username,email,password_hash,role,created_at) VALUES (?,?,?,?,?)",
            (username, email, generate_password_hash(password), "user", now()))
        db.commit()
        session["user_id"] = cur.lastrowid
        user = db.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
        return jsonify(user_public(user)), 201

    @app.post("/api/auth/login")
    def login():
        data = json_body()
        if data is None:
            return error("Тело запроса должно быть JSON-объектом")
        login_ = str(data.get("login", "")).strip()
        password = str(data.get("password", ""))
        if not login_ or not password:
            return error("Введите логин и пароль", 400,
                         {"login": "Обязательное поле" if not login_ else "",
                          "password": "Обязательное поле" if not password else ""})
        user = get_db().execute(
            "SELECT * FROM users WHERE username = ? OR email = ?", (login_, login_.lower())).fetchone()
        if user is None or not check_password_hash(user["password_hash"], password):
            return error("Неверный логин или пароль", 401)
        session["user_id"] = user["id"]
        return jsonify(user_public(user)), 200

    @app.post("/api/auth/logout")
    def logout():
        session.clear()
        return jsonify({"ok": True}), 200

    @app.get("/api/auth/me")
    @login_required
    def me():
        return jsonify(user_public(g.user)), 200

    # ------------------------------------------------------------- Species
    @app.get("/api/species")
    def species_list():
        rows = get_db().execute("SELECT id, name FROM species ORDER BY name").fetchall()
        return jsonify([dict(r) for r in rows]), 200

    @app.post("/api/species")
    @admin_required
    def species_create():
        data = json_body() or {}
        name = str(data.get("name", "")).strip()
        if not 2 <= len(name) <= 40:
            return error("Ошибка валидации", 400, {"name": "Название: от 2 до 40 символов"})
        db = get_db()
        # lower() в SQLite не работает с кириллицей, поэтому сравниваем в Python
        if any(r["name"].casefold() == name.casefold() for r in db.execute("SELECT name FROM species")):
            return error("Такой вид уже существует", 409)
        cur = db.execute("INSERT INTO species(name) VALUES (?)", (name,))
        db.commit()
        return jsonify({"id": cur.lastrowid, "name": name}), 201

    @app.delete("/api/species/<int:sid>")
    @admin_required
    def species_delete(sid):
        db = get_db()
        if not db.execute("SELECT 1 FROM species WHERE id = ?", (sid,)).fetchone():
            return error("Вид не найден", 404)
        if db.execute("SELECT 1 FROM pets WHERE species_id = ?", (sid,)).fetchone():
            return error("Нельзя удалить вид, к которому привязаны питомцы", 409)
        db.execute("DELETE FROM species WHERE id = ?", (sid,))
        db.commit()
        return jsonify({"ok": True}), 200

    # ---------------------------------------------------------------- Pets
    PET_SELECT = (
        "SELECT p.*, s.name AS species_name FROM pets p JOIN species s ON s.id = p.species_id")

    def pet_dict(r):
        return dict(r)

    def validate_pet(data):
        errs, clean = {}, {}
        name = str(data.get("name", "")).strip()
        if not 1 <= len(name) <= 50:
            errs["name"] = "Кличка: от 1 до 50 символов"
        clean["name"] = name

        try:
            sid = int(data.get("species_id"))
            if not get_db().execute("SELECT 1 FROM species WHERE id = ?", (sid,)).fetchone():
                errs["species_id"] = "Такого вида не существует"
            clean["species_id"] = sid
        except (TypeError, ValueError):
            errs["species_id"] = "Выберите вид животного"

        breed = str(data.get("breed", "")).strip()
        if len(breed) > 60:
            errs["breed"] = "Порода: не длиннее 60 символов"
        clean["breed"] = breed

        gender = data.get("gender")
        if gender not in ("male", "female"):
            errs["gender"] = "Пол: male или female"
        clean["gender"] = gender

        try:
            age = int(data.get("age_months"))
            if not 0 <= age <= 400:
                raise ValueError
            clean["age_months"] = age
        except (TypeError, ValueError):
            errs["age_months"] = "Возраст в месяцах: целое число от 0 до 400"

        desc = str(data.get("description", "")).strip()
        if len(desc) > 2000:
            errs["description"] = "Описание: не длиннее 2000 символов"
        clean["description"] = desc

        photo = str(data.get("photo_url", "")).strip()
        if photo and not re.match(r"^(https?://|/uploads/)", photo):
            errs["photo_url"] = "Ссылка должна начинаться с http:// или https://"
        clean["photo_url"] = photo

        status = data.get("status", "available")
        if status not in PET_STATUSES:
            errs["status"] = "Статус: available, reserved или adopted"
        clean["status"] = status
        return clean, errs

    @app.get("/api/pets")
    def pets_list():
        where, params = [], []
        q = request.args.get("q", "").strip()
        if q:
            where.append("(p.name LIKE ? OR p.breed LIKE ? OR p.description LIKE ?)")
            params += [f"%{q}%"] * 3
        for arg, col in (("species_id", "p.species_id"), ("status", "p.status"), ("gender", "p.gender")):
            val = request.args.get(arg, "").strip()
            if val:
                where.append(f"{col} = ?")
                params.append(val)
        try:
            page = max(1, int(request.args.get("page", 1)))
            per_page = min(50, max(1, int(request.args.get("per_page", 9))))
        except ValueError:
            return error("page и per_page должны быть числами")
        clause = (" WHERE " + " AND ".join(where)) if where else ""
        db = get_db()
        total = db.execute(f"SELECT COUNT(*) FROM pets p{clause}", params).fetchone()[0]
        rows = db.execute(
            f"{PET_SELECT}{clause} ORDER BY p.id DESC LIMIT ? OFFSET ?",
            params + [per_page, (page - 1) * per_page]).fetchall()
        return jsonify({
            "items": [pet_dict(r) for r in rows], "total": total, "page": page,
            "per_page": per_page, "pages": max(1, -(-total // per_page)),
        }), 200

    @app.get("/api/pets/<int:pid>")
    def pet_get(pid):
        row = get_db().execute(f"{PET_SELECT} WHERE p.id = ?", (pid,)).fetchone()
        if row is None:
            return error("Питомец не найден", 404)
        return jsonify(pet_dict(row)), 200

    @app.post("/api/pets")
    @admin_required
    def pet_create():
        data = json_body()
        if data is None:
            return error("Тело запроса должно быть JSON-объектом")
        clean, errs = validate_pet(data)
        if errs:
            return error("Ошибка валидации", 400, errs)
        db = get_db()
        cur = db.execute(
            "INSERT INTO pets(name,species_id,breed,gender,age_months,description,photo_url,status,created_at)"
            " VALUES (:name,:species_id,:breed,:gender,:age_months,:description,:photo_url,:status,:created_at)",
            {**clean, "created_at": now()})
        db.commit()
        row = db.execute(f"{PET_SELECT} WHERE p.id = ?", (cur.lastrowid,)).fetchone()
        return jsonify(pet_dict(row)), 201

    @app.put("/api/pets/<int:pid>")
    @admin_required
    def pet_update(pid):
        db = get_db()
        old = db.execute("SELECT photo_url FROM pets WHERE id = ?", (pid,)).fetchone()
        if old is None:
            return error("Питомец не найден", 404)
        data = json_body()
        if data is None:
            return error("Тело запроса должно быть JSON-объектом")
        clean, errs = validate_pet(data)
        if errs:
            return error("Ошибка валидации", 400, errs)
        if clean["photo_url"] != old["photo_url"]:
            remove_photo_file(old["photo_url"])
        db.execute(
            "UPDATE pets SET name=:name, species_id=:species_id, breed=:breed, gender=:gender,"
            " age_months=:age_months, description=:description, photo_url=:photo_url, status=:status"
            " WHERE id=:id", {**clean, "id": pid})
        db.commit()
        row = db.execute(f"{PET_SELECT} WHERE p.id = ?", (pid,)).fetchone()
        return jsonify(pet_dict(row)), 200

    @app.delete("/api/pets/<int:pid>")
    @admin_required
    def pet_delete(pid):
        db = get_db()
        pet = db.execute("SELECT photo_url FROM pets WHERE id = ?", (pid,)).fetchone()
        if pet is None:
            return error("Питомец не найден", 404)
        db.execute("DELETE FROM pets WHERE id = ?", (pid,))
        db.commit()
        remove_photo_file(pet["photo_url"])
        return jsonify({"ok": True}), 200

    # ----------------------------------------------------- Фото питомцев
    def remove_photo_file(photo_url):
        """Удаляет файл, только если он был загружен на сервер (/uploads/...)."""
        if photo_url and photo_url.startswith("/uploads/"):
            path = os.path.join(app.config["UPLOAD_DIR"], os.path.basename(photo_url))
            if os.path.isfile(path):
                os.remove(path)

    @app.post("/api/pets/<int:pid>/photo")
    @admin_required
    def pet_photo_upload(pid):
        db = get_db()
        pet = db.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone()
        if pet is None:
            return error("Питомец не найден", 404)
        f = request.files.get("photo")
        if f is None or not f.filename:
            return error("Ошибка валидации", 400, {"photo": "Выберите файл с фото"})
        data = f.read()
        ext = detect_image(data)
        if ext is None:
            return error("Ошибка валидации", 400, {"photo": "Допустимые форматы: JPG, PNG, GIF, WEBP"})
        name = f"pet_{pid}_{uuid.uuid4().hex[:10]}.{ext}"
        with open(os.path.join(app.config["UPLOAD_DIR"], name), "wb") as out:
            out.write(data)
        remove_photo_file(pet["photo_url"])
        db.execute("UPDATE pets SET photo_url = ? WHERE id = ?", (f"/uploads/{name}", pid))
        db.commit()
        return jsonify(pet_dict(db.execute(f"{PET_SELECT} WHERE p.id = ?", (pid,)).fetchone())), 200

    @app.delete("/api/pets/<int:pid>/photo")
    @admin_required
    def pet_photo_delete(pid):
        db = get_db()
        pet = db.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone()
        if pet is None:
            return error("Питомец не найден", 404)
        remove_photo_file(pet["photo_url"])
        db.execute("UPDATE pets SET photo_url = '' WHERE id = ?", (pid,))
        db.commit()
        return jsonify(pet_dict(db.execute(f"{PET_SELECT} WHERE p.id = ?", (pid,)).fetchone())), 200

    # -------------------------------------------------------- Applications
    APP_SELECT = (
        "SELECT a.*, p.name AS pet_name, p.status AS pet_status, u.username AS username"
        " FROM applications a JOIN pets p ON p.id = a.pet_id JOIN users u ON u.id = a.user_id")

    def validate_app_fields(data):
        errs, clean = {}, {}
        full_name = str(data.get("full_name", "")).strip()
        if not 3 <= len(full_name) <= 100:
            errs["full_name"] = "ФИО: от 3 до 100 символов"
        clean["full_name"] = full_name
        phone = str(data.get("phone", "")).strip()
        if not PHONE_RE.match(phone):
            errs["phone"] = "Телефон: 7–20 символов (цифры, +, -, пробелы, скобки)"
        clean["phone"] = phone
        message = str(data.get("message", "")).strip()
        if len(message) > 2000:
            errs["message"] = "Сообщение: не длиннее 2000 символов"
        clean["message"] = message
        return clean, errs

    def get_visible_application(aid):
        row = get_db().execute(f"{APP_SELECT} WHERE a.id = ?", (aid,)).fetchone()
        if row is None or (g.user["role"] != "admin" and row["user_id"] != g.user["id"]):
            return None
        return row

    @app.get("/api/applications")
    @login_required
    def applications_list():
        where, params = [], []
        if g.user["role"] != "admin":
            where.append("a.user_id = ?")
            params.append(g.user["id"])
        status = request.args.get("status", "").strip()
        if status:
            where.append("a.status = ?")
            params.append(status)
        pet_id = request.args.get("pet_id", "").strip()
        if pet_id:
            where.append("a.pet_id = ?")
            params.append(pet_id)
        clause = (" WHERE " + " AND ".join(where)) if where else ""
        rows = get_db().execute(f"{APP_SELECT}{clause} ORDER BY a.id DESC", params).fetchall()
        return jsonify([dict(r) for r in rows]), 200

    @app.get("/api/applications/<int:aid>")
    @login_required
    def application_get(aid):
        row = get_visible_application(aid)
        if row is None:
            return error("Заявка не найдена", 404)
        return jsonify(dict(row)), 200

    @app.post("/api/applications")
    @login_required
    def application_create():
        if g.user["role"] == "admin":
            return error("Администратор не может подавать заявки", 403)
        data = json_body()
        if data is None:
            return error("Тело запроса должно быть JSON-объектом")
        clean, errs = validate_app_fields(data)
        try:
            pet_id = int(data.get("pet_id"))
        except (TypeError, ValueError):
            errs["pet_id"] = "Не указан питомец"
            pet_id = None
        if errs:
            return error("Ошибка валидации", 400, errs)
        db = get_db()
        pet = db.execute("SELECT * FROM pets WHERE id = ?", (pet_id,)).fetchone()
        if pet is None:
            return error("Питомец не найден", 404)
        if pet["status"] != "available":
            return error("Этот питомец уже не доступен для усыновления", 409)
        if db.execute("SELECT 1 FROM applications WHERE pet_id = ? AND user_id = ? AND status = 'pending'",
                      (pet_id, g.user["id"])).fetchone():
            return error("Вы уже подали заявку на этого питомца", 409)
        ts = now()
        cur = db.execute(
            "INSERT INTO applications(pet_id,user_id,full_name,phone,message,status,created_at,updated_at)"
            " VALUES (?,?,?,?,?,'pending',?,?)",
            (pet_id, g.user["id"], clean["full_name"], clean["phone"], clean["message"], ts, ts))
        db.commit()
        row = db.execute(f"{APP_SELECT} WHERE a.id = ?", (cur.lastrowid,)).fetchone()
        return jsonify(dict(row)), 201

    @app.put("/api/applications/<int:aid>")
    @login_required
    def application_update(aid):
        row = get_visible_application(aid)
        if row is None:
            return error("Заявка не найдена", 404)
        data = json_body()
        if data is None:
            return error("Тело запроса должно быть JSON-объектом")
        db = get_db()

        if g.user["role"] == "admin":
            status = data.get("status", row["status"])
            if status not in APP_STATUSES:
                return error("Ошибка валидации", 400, {"status": "Статус: pending, approved или rejected"})
            comment = str(data.get("admin_comment", row["admin_comment"])).strip()
            if len(comment) > 1000:
                return error("Ошибка валидации", 400, {"admin_comment": "Комментарий: до 1000 символов"})
            if status == "approved" and row["pet_status"] == "adopted" and row["status"] != "approved":
                return error("Питомец уже пристроен по другой заявке", 409)
            db.execute("UPDATE applications SET status=?, admin_comment=?, updated_at=? WHERE id=?",
                       (status, comment, now(), aid))
            if status == "approved" and row["status"] != "approved":
                db.execute("UPDATE pets SET status='adopted' WHERE id=?", (row["pet_id"],))
                db.execute(
                    "UPDATE applications SET status='rejected', updated_at=?,"
                    " admin_comment=CASE WHEN admin_comment='' THEN 'Питомец пристроен по другой заявке'"
                    " ELSE admin_comment END"
                    " WHERE pet_id=? AND id<>? AND status='pending'", (now(), row["pet_id"], aid))
            elif row["status"] == "approved" and status != "approved":
                db.execute("UPDATE pets SET status='available' WHERE id=?", (row["pet_id"],))
        else:
            if row["status"] != "pending":
                return error("Редактировать можно только заявку на рассмотрении", 403)
            merged = {"full_name": row["full_name"], "phone": row["phone"], "message": row["message"]}
            merged.update({k: data[k] for k in merged if k in data})
            clean, errs = validate_app_fields(merged)
            if errs:
                return error("Ошибка валидации", 400, errs)
            db.execute("UPDATE applications SET full_name=?, phone=?, message=?, updated_at=? WHERE id=?",
                       (clean["full_name"], clean["phone"], clean["message"], now(), aid))
        db.commit()
        return jsonify(dict(db.execute(f"{APP_SELECT} WHERE a.id = ?", (aid,)).fetchone())), 200

    @app.delete("/api/applications/<int:aid>")
    @login_required
    def application_delete(aid):
        row = get_visible_application(aid)
        if row is None:
            return error("Заявка не найдена", 404)
        if g.user["role"] != "admin" and row["status"] != "pending":
            return error("Отменить можно только заявку на рассмотрении", 403)
        db = get_db()
        if row["status"] == "approved":
            db.execute("UPDATE pets SET status='available' WHERE id=?", (row["pet_id"],))
        db.execute("DELETE FROM applications WHERE id = ?", (aid,))
        db.commit()
        return jsonify({"ok": True}), 200

    # ---------------------------------------------------------- Статистика
    @app.get("/api/stats")
    def stats():
        db = get_db()
        by_status = {r["status"]: r["c"] for r in db.execute(
            "SELECT status, COUNT(*) c FROM pets GROUP BY status")}
        return jsonify({
            "pets_total": sum(by_status.values()),
            "available": by_status.get("available", 0),
            "adopted": by_status.get("adopted", 0),
        }), 200

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=False)
