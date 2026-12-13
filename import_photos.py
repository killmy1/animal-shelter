"""Массовая подстановка фото питомцам.

Как пользоваться:
  1. Создайте рядом с app.py папку  seed_photos
  2. Положите туда фото, назвав файл по кличке питомца: Бобик.jpg, Мурка.png, Кеша.webp ...
     (можно и по номеру питомца: 1.jpg, 2.png)
  3. Запустите:  python import_photos.py

Фото копируются в папку uploads и привязываются к питомцам. Старые фото заменяются.
Запускать можно когда сервер выключен или включён — база SQLite одна и та же.
"""
import os
import shutil
import sqlite3
import uuid

from images import detect_image

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("SHELTER_DB", os.path.join(BASE, "shelter.db"))
UPLOADS = os.environ.get("SHELTER_UPLOADS", os.path.join(BASE, "uploads"))
SRC = os.path.join(BASE, "seed_photos")


def main():
    if not os.path.isdir(SRC):
        os.makedirs(SRC)
        print(f"Создана папка {SRC}\nПоложите туда фото (Бобик.jpg, Мурка.png ...) и запустите скрипт снова.")
        return
    if not os.path.exists(DB):
        print("Базы shelter.db ещё нет — сначала один раз запустите python app.py")
        return
    os.makedirs(UPLOADS, exist_ok=True)
    db = sqlite3.connect(DB)
    pets = db.execute("SELECT id, name, photo_url FROM pets").fetchall()
    by_name = {name.casefold(): (pid, old) for pid, name, old in pets}
    by_id = {str(pid): (pid, old) for pid, _, old in pets}
    done = skipped = 0
    for fname in sorted(os.listdir(SRC)):
        stem = os.path.splitext(fname)[0].strip().casefold()
        path = os.path.join(SRC, fname)
        if not os.path.isfile(path):
            continue
        target = by_name.get(stem) or by_id.get(stem)
        if target is None:
            print(f"  пропуск {fname}: нет питомца с такой кличкой или номером")
            skipped += 1
            continue
        with open(path, "rb") as f:
            ext = detect_image(f.read(32))
        if ext is None:
            print(f"  пропуск {fname}: это не JPG/PNG/GIF/WEBP")
            skipped += 1
            continue
        pid, old = target
        new_name = f"pet_{pid}_{uuid.uuid4().hex[:10]}.{ext}"
        shutil.copyfile(path, os.path.join(UPLOADS, new_name))
        if old and old.startswith("/uploads/"):
            old_path = os.path.join(UPLOADS, os.path.basename(old))
            if os.path.isfile(old_path):
                os.remove(old_path)
        db.execute("UPDATE pets SET photo_url = ? WHERE id = ?", (f"/uploads/{new_name}", pid))
        print(f"  ok: {fname} -> питомец №{pid}")
        done += 1
    db.commit()
    db.close()
    print(f"Готово: привязано {done}, пропущено {skipped}.")


if __name__ == "__main__":
    main()
