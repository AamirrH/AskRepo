import type { Answer, AskRequest, IndexRequest, Source } from './api'

const delay = () => new Promise(resolve => setTimeout(resolve, 450))

export async function index({ repo_url }: IndexRequest) {
  await delay()
  return { repo_url, chunks_indexed: 412, already_indexed: false }
}

function source(file_path: string, start_line: number, end_line: number, distance: number, text: string): Source {
  return { file_path, start_line, end_line, distance, text }
}

const sources = [
  source('src/db.py', 41, 90, 0.142, `def get_engine(database_url: str) -> Engine:
    """Create a pooled SQLAlchemy engine."""
    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
    )`),
  source('src/app.py', 12, 30, 0.189, 'def get_session():\n    with Session(engine) as session:\n        yield session'),
  source('src/config.py', 1, 28, 0.274, 'import os\n\ndatabase_url = os.environ["DATABASE_URL"]'),
  source('tests/test_db.py', 14, 48, 0.318, 'def test_engine(engine):\n    assert engine.pool'),
  source('alembic/env.py', 22, 55, 0.351, 'from src.db import get_engine'),
]

export async function reply({ question }: AskRequest): Promise<Answer> {
  await delay()
  if (/not found|unknown/i.test(question)) return {
    answer: "I couldn't find this in the repository.", sources,
    citations: { verified: 0, total: 0 }, not_found: true,
  }
  const unmatched = /unverified/i.test(question)
  return {
    answer: 'The SQLAlchemy engine and session factory are created in [src/db.py:41-90] and reused across request handlers via dependency injection in ' +
      (unmatched ? '[missing.py:1-2].' : '[src/app.py:12-30].'),
    sources, citations: { verified: unmatched ? 1 : 2, total: 2 }, not_found: false,
  }
}
