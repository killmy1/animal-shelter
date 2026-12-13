PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS species (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS pets (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    species_id  INTEGER NOT NULL REFERENCES species(id) ON DELETE RESTRICT,
    breed       TEXT NOT NULL DEFAULT '',
    gender      TEXT NOT NULL CHECK (gender IN ('male', 'female')),
    age_months  INTEGER NOT NULL CHECK (age_months >= 0),
    description TEXT NOT NULL DEFAULT '',
    photo_url   TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'available'
                CHECK (status IN ('available', 'reserved', 'adopted')),
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS applications (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    pet_id        INTEGER NOT NULL REFERENCES pets(id) ON DELETE CASCADE,
    user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    full_name     TEXT NOT NULL,
    phone         TEXT NOT NULL,
    message       TEXT NOT NULL DEFAULT '',
    status        TEXT NOT NULL DEFAULT 'pending'
                  CHECK (status IN ('pending', 'approved', 'rejected')),
    admin_comment TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_pets_species ON pets(species_id);
CREATE INDEX IF NOT EXISTS idx_pets_status  ON pets(status);
CREATE INDEX IF NOT EXISTS idx_app_pet      ON applications(pet_id);
CREATE INDEX IF NOT EXISTS idx_app_user     ON applications(user_id);
