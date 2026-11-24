import math

import pytest

from parakh.config import get_settings
from parakh.db import EMBEDDING_DIM
from parakh.embed import QUERY_PREFIX, Embedder

MODEL_DIR = get_settings().embedding_model_dir


@pytest.mark.skipif(
    not (MODEL_DIR / "openvino_model.xml").exists(), reason="embedding model not exported"
)
def test_embedder_ranks_the_related_passage_first():
    embed = Embedder(MODEL_DIR, "CPU")  # CPU: runs on any machine
    passages = [
        "Chip shortages disrupted vehicle production during the year.",
        "The Board recommended a final dividend of Rs 30 per share.",
        "x " * 600,  # longer than the model's 512 tokens: cut, not an error
    ]
    query, *docs = embed([QUERY_PREFIX + "semiconductor supply problems", *passages])

    assert len(query) == EMBEDDING_DIM
    assert math.isclose(sum(x * x for x in query), 1, rel_tol=1e-3)
    scores = [sum(a * b for a, b in zip(query, d, strict=True)) for d in docs]
    assert scores[0] > scores[1]
