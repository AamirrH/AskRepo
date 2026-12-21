import pytest


def test_minilm_is_loaded_once_for_multiple_batches(encoder):
    encoder.embed(["first"])
    encoder.embed(["second"])
    encoder.SentenceTransformer.assert_called_once_with("all-MiniLM-L6-v2")
    assert encoder.model.encode.call_count == 2


@pytest.mark.parametrize("count", [0, 1, 63, 64, 65, 129])
def test_embed_delegates_batching_without_reordering(encoder, count):
    texts = [f"source {i}" for i in range(count)]
    expected = [[float(i)] * 384 for i in range(count)]
    encoder.model.encode.return_value = expected

    result = encoder.embed(texts.copy())

    encoder.model.encode.assert_called_once_with(
        texts, batch_size=64, show_progress_bar=True
    )
    assert result is expected


def test_embed_preserves_duplicates_unicode_and_whitespace(encoder):
    texts = ["  def f():\n\tpass\n", "cafÃ© ä¸–ç•Œ", "", "cafÃ© ä¸–ç•Œ", "x" * 5000]
    encoder.embed(texts.copy())
    assert encoder.model.encode.call_args.args[0] == texts


def test_encoder_failure_reaches_the_caller(encoder):
    encoder.model.encode.side_effect = RuntimeError("encoder unavailable")
    with pytest.raises(RuntimeError, match="encoder unavailable"):
        encoder.embed(["source"])
