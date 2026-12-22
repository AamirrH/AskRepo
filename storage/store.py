import psycopg
from pgvector.psycopg import register_vector

from core.config import required_setting
from embeddings.encoder import embed


def store_chunks(repo_url: str, chunks: list[dict]) -> int:
    with psycopg.connect(required_setting("DATABASE_URL")) as conn:
        register_vector(conn)                         # must run AFTER the extension exists (schema.sql)
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO repos (url) VALUES (%s) "
                "ON CONFLICT (url) DO UPDATE SET url = EXCLUDED.url "   # no-op update so RETURNING works on repeat
                "RETURNING id",
                (repo_url,),
            )
            repo_id = cur.fetchone()[0]               # the id of this repo row

            cur.execute("DELETE FROM chunks WHERE repo_id = %s", (repo_id,))
            # re-indexing replaces old chunks instead of duplicating them

            vectors = embed([c["text"] for c in chunks])   # one vector per chunk, same order

            cur.executemany(
                "INSERT INTO chunks (repo_id, file_path, start_line, end_line, chunk_text, embedding) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                [
                    (repo_id, c["file_path"], c["start_line"], c["end_line"], c["text"], v)
                    for c, v in zip(chunks, vectors)       # pair each chunk with its own vector
                ],
            )
        conn.commit()                                 # nothing is saved until commit
    return len(chunks)
