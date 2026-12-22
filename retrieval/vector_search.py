import sys
import psycopg                                    # Postgres driver
from pgvector.psycopg import register_vector     # lets psycopg send numpy arrays as vector values

from core.config import required_setting
from embeddings.encoder import embed             # same model + settings used when storing chunks
from models import RetrievedChunk                # Chunk fields + distance

DSN = required_setting("DATABASE_URL")

QUERY = """
SELECT c.file_path,                      -- r[0]
       c.start_line,                     -- r[1]
       c.end_line,                       -- r[2]
       c.chunk_text AS text,             -- r[3]
       c.embedding <=> %s AS distance    -- r[4]: cosine distance (smaller = closer)
FROM chunks c
JOIN repos r ON c.repo_id = r.id         -- chunks.repo_id points at repos.id
WHERE r.url = %s                         -- only this repo's chunks
ORDER BY distance                        -- ascending: best match first
LIMIT %s;
"""


def retrieve(repo_url: str, question: str, k: int = 5) -> list[RetrievedChunk]:
    question_vector = embed([question])[0]        # embed returns (1, 384); [0] gives the (384,) vector

    with psycopg.connect(DSN) as conn:
        register_vector(conn)                     # must be called on each connection before sending vectors
        # tuple order must match the %s placeholders in QUERY, top to bottom
        rows = conn.execute(QUERY, (question_vector, repo_url, k)).fetchall()

    return [
        RetrievedChunk(
            file_path=row[0],
            start_line=row[1],
            end_line=row[2],
            text=row[3],
            distance=row[4],
        )
        for row in rows
    ]


if __name__ == "__main__":
    # usage: python -m retrieval.vector_search <repo_url> "your question"
    repo_url, question = sys.argv[1], sys.argv[2]
    for rank, chunk in enumerate(retrieve(repo_url, question), start=1):
        print(f"{rank}. {chunk.file_path}:{chunk.start_line}-{chunk.end_line}  distance={chunk.distance:.3f}")
