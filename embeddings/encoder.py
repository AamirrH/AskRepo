from sentence_transformers import SentenceTransformer


model = SentenceTransformer("all-MiniLM-L6-v2")      # downloads once, then runs locally


def embed(texts: list[str]):
    # returns a numpy array of shape (len(texts), 384); batching is much faster than one at a time
    return model.encode(texts, batch_size=64, show_progress_bar=True)
