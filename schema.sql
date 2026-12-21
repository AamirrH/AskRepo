CREATE EXTENSION IF NOT EXISTS vector;          -- enables the vector column type

CREATE TABLE IF NOT EXISTS repos (
    id SERIAL PRIMARY KEY,                      -- auto-assigned id
    url TEXT UNIQUE NOT NULL                    -- UNIQUE so the same repo isn't registered twice
);

CREATE TABLE IF NOT EXISTS chunks (
    id SERIAL PRIMARY KEY,
    repo_id INT REFERENCES repos(id) ON DELETE CASCADE,   -- deleting a repo deletes its chunks
    file_path TEXT NOT NULL,
    start_line INT NOT NULL,
    end_line INT NOT NULL,
    chunk_text TEXT NOT NULL,                         -- the raw chunk text, returned later as context
    embedding vector(384)                       -- 384 = output size of all-MiniLM-L6-v2
);