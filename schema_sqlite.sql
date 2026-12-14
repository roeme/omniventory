-- Inventory system data model — SQLite
-- Foreign key enforcement is off by default in SQLite; enable it per connection.
PRAGMA foreign_keys = ON;

CREATE TABLE skus (
    id              INTEGER PRIMARY KEY,
    name            TEXT    NOT NULL,
    description     TEXT,
    sku_identifier  TEXT    NOT NULL UNIQUE,
    picture         TEXT                    -- nullable file path or URL
);

CREATE TABLE containers (
    id                   INTEGER PRIMARY KEY,
    name                 TEXT NOT NULL,
    parent_container_id  INTEGER REFERENCES containers (id) ON DELETE RESTRICT
);

CREATE TABLE container_sku_contents (
    container_id  INTEGER NOT NULL REFERENCES containers (id) ON DELETE RESTRICT,
    sku_id        INTEGER NOT NULL REFERENCES skus (id)       ON DELETE RESTRICT,
    count         INTEGER NOT NULL CHECK (count >= 0),
    PRIMARY KEY (container_id, sku_id)
);
