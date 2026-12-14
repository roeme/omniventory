-- Inventory system data model — PostgreSQL

CREATE TABLE skus (
    id               SERIAL PRIMARY KEY,
    name             VARCHAR(255) NOT NULL,
    description      TEXT,
    sku_identifier   VARCHAR(100) NOT NULL UNIQUE,
    picture          TEXT                          -- nullable file path or URL
);

CREATE TABLE containers (
    id                   SERIAL PRIMARY KEY,
    name                 VARCHAR(255) NOT NULL,
    parent_container_id  INTEGER REFERENCES containers (id) ON DELETE RESTRICT
);

CREATE TABLE container_sku_contents (
    container_id  INTEGER NOT NULL REFERENCES containers (id) ON DELETE RESTRICT,
    sku_id        INTEGER NOT NULL REFERENCES skus (id)       ON DELETE RESTRICT,
    count         INTEGER NOT NULL CHECK (count >= 0),
    PRIMARY KEY (container_id, sku_id)
);
