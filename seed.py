"""Начальные данные: виды животных, администратор, демо-пользователь, питомцы."""
from datetime import datetime, timezone
from werkzeug.security import generate_password_hash


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


SPECIES = ["Собака", "Кошка", "Кролик", "Птица", "Грызун", "Рыба"]
 
PETS = [
    ("Бобик", "Собака", "Дворняжка", "male", 24, "Добрый и активный пёс. Ладит с детьми, привит, приучен к поводку.", "available"),
    ("Рекс", "Собака", "Немецкая овчарка", "male", 48, "Спокойный, умный, знает базовые команды. Подойдёт для частного дома.", "available"),
    ("Найда", "Собака", "Лайка", "female", 18, "Энергичная девочка, любит длинные прогулки и игры с мячом.", "reserved"),
    ("Мурка", "Кошка", "Домашняя короткошёрстная", "female", 36, "Ласковая, стерилизована, приучена к лотку. Любит сидеть на руках.", "available"),
    ("Барсик", "Кошка", "Британская", "male", 12, "Игривый котёнок с плюшевой шерстью. Привит, здоров.", "available"),
    ("Снежок", "Кошка", "Персидская", "male", 60, "Спокойный пушистый кот, подойдёт для квартиры и неспешной жизни.", "adopted"),
    ("Пушок", "Кролик", "Декоративный", "male", 8, "Любопытный кролик, приучен к клетке и лотку, ест из рук.", "available"),
    ("Кеша", "Птица", "Волнистый попугай", "male", 14, "Весёлый попугай, уже повторяет несколько слов.", "available"),
    ("Тоша", "Грызун", "Морская свинка", "female", 10, "Тихая и дружелюбная, любит свежую зелень и общение.", "available"),
    ("Лайма", "Собака", "Метис", "female", 6, "Щенок, активный и любознательный, нуждается в воспитании.", "available"),
]


def seed(db):
    if db.execute("SELECT COUNT(*) FROM species").fetchone()[0] == 0:
        db.executemany("INSERT INTO species(name) VALUES (?)", [(s,) for s in SPECIES])
    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        db.execute("INSERT INTO users(username,email,password_hash,role,created_at) VALUES (?,?,?,?,?)",
                   ("admin", "admin@shelter.local", generate_password_hash("admin123"), "admin", now()))
        db.execute("INSERT INTO users(username,email,password_hash,role,created_at) VALUES (?,?,?,?,?)",
                   ("demo", "demo@shelter.local", generate_password_hash("demo123"), "user", now()))
    if db.execute("SELECT COUNT(*) FROM pets").fetchone()[0] == 0:
        ids = {r["name"]: r["id"] for r in db.execute("SELECT id, name FROM species")}
        for name, sp, breed, gender, age, desc, status in PETS:
            db.execute(
                "INSERT INTO pets(name,species_id,breed,gender,age_months,description,status,created_at)"
                " VALUES (?,?,?,?,?,?,?,?)", (name, ids[sp], breed, gender, age, desc, status, now()))
    db.commit()
