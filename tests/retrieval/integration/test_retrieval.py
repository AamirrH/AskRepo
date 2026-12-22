from importlib import import_module
import sys

import pytest


URL = "https://example.org/owner/project"
QUESTION = "Where is the entry point?"


@pytest.fixture
def pipeline(db, database, encoder, monkeypatch):
    import numpy as np
    import psycopg
    import retrieval
    import storage

    monkeypatch.setenv("DATABASE_URL", psycopg.conninfo.make_conninfo(**database))
    # Known directions make the expected cosine distances independent of MiniLM.
    directions = {
        QUESTION: (1, 0),
        "closest": (3, 0),
        "near": (1, 1),
        "orthogonal": (0, 1),
        "opposite": (-1, 0),
    }

    def encode(texts, **kwargs):
        vectors = np.zeros((len(texts), 384), dtype=np.float32)
        for i, text in enumerate(texts):
            vectors[i, :2] = directions[text]
        return vectors

    encoder.model.encode.side_effect = encode
    writer = import_module("storage.store")
    search = import_module("retrieval.vector_search")
    try:
        yield writer.store_chunks, search.retrieve
    finally:
        sys.modules.pop(search.__name__)
        sys.modules.pop(writer.__name__)
        del retrieval.vector_search
        del storage.store


def chunk(text, start=1, path="src/app.py"):
    return dict(file_path=path, start_line=start, end_line=start, text=text)


@pytest.fixture
def ranked(pipeline):
    store, retrieve = pipeline
    store(URL, [
        chunk("opposite", 91), chunk("near", 41),
        chunk("closest", 1), chunk("orthogonal", 81),
    ])
    return retrieve


def test_distances_are_cosine_in_ascending_order(ranked):
    hits = ranked(URL, QUESTION)
    assert [hit.text for hit in hits] == ["closest", "near", "orthogonal", "opposite"]
    assert [hit.distance for hit in hits] == pytest.approx([0, 1 - 2 ** -0.5, 1, 2])
    assert [hit.start_line for hit in hits] == [1, 41, 81, 91]


@pytest.mark.parametrize("k", [0, 1, 2, 4, 10])
def test_top_k_is_applied_after_ranking(ranked, k):
    hits = ranked(URL, QUESTION, k=k)
    assert [hit.text for hit in hits] == ["closest", "near", "orthogonal", "opposite"][:k]


def test_better_match_in_another_repository_cannot_displace_local_hit(pipeline):
    store, retrieve = pipeline
    store(URL, [chunk("opposite")])
    store(URL + "-fork", [chunk("closest")])
    hits = retrieve(URL, QUESTION, k=1)
    assert [hit.text for hit in hits] == ["opposite"]


def test_unknown_repo_does_not_fall_back_to_global_search(ranked):
    assert ranked(URL + "-unknown", QUESTION) == []


def test_empty_repo_returns_no_hits(pipeline):
    store, retrieve = pipeline
    store(URL, [])
    assert retrieve(URL, QUESTION) == []


def test_reindex_removes_stale_hits(pipeline):
    store, retrieve = pipeline
    store(URL, [chunk("closest"), chunk("near")])
    assert len(retrieve(URL, QUESTION)) == 2
    store(URL, [chunk("opposite", 17)])
    hits = retrieve(URL, QUESTION)
    assert [(hit.text, hit.start_line) for hit in hits] == [("opposite", 17)]
    store(URL, [])
    assert retrieve(URL, QUESTION) == []


def test_equal_scores_preserve_distinct_citations_and_default_limit(pipeline):
    store, retrieve = pipeline
    store(URL, [chunk("closest", i) for i in range(1, 8)])
    hits = retrieve(URL, QUESTION)
    # SQL does not guarantee an order within a tie.
    assert len(hits) == len({hit.start_line for hit in hits}) == 5
    assert {hit.start_line for hit in retrieve(URL, QUESTION, k=7)} == set(range(1, 8))


def test_quoted_url_and_unicode_path_round_trip(pipeline):
    store, retrieve = pipeline
    url = URL + "'s fork"
    source = chunk("near", 41, "src/世界.py")
    source["end_line"] = 90
    store(url, [source])
    hit, = retrieve(url, QUESTION)
    assert hit.model_dump(exclude={"distance"}) == source
