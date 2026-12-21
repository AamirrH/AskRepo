import pytest


def test_minilm_is_loaded_once_for_multiple_batches(store):
    store.embed(["first"])
    store.embed(["second"])
    store.SentenceTransformer.assert_called_once_with("all-MiniLM-L6-v2")
    assert store.model.encode.call_count == 2


@pytest.mark.parametrize("count", [0, 1, 63, 64, 65, 129])
def test_embed_delegates_batching_without_reordering(store, count):
    texts = [f"source {i}" for i in range(count)]
    expected = [[float(i)] * 384 for i in range(count)]
    store.model.encode.return_value = expected

    result = store.embed(texts.copy())

    store.model.encode.assert_called_once_with(
        texts, batch_size=64, show_progress_bar=True
    )
    assert result is expected


def test_embed_preserves_duplicates_unicode_and_whitespace(store):
    texts = ["  def f():\n\tpass\n", "café 世界", "", "café 世界", "x" * 5000]
    store.embed(texts.copy())
    assert store.model.encode.call_args.args[0] == texts


def test_encoder_failure_reaches_the_caller(store):
    store.model.encode.side_effect = RuntimeError("encoder unavailable")
    with pytest.raises(RuntimeError, match="encoder unavailable"):
        store.embed(["source"])
