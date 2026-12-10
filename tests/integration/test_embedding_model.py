from __future__ import annotations

import math
import os

import pytest
from fastapi.testclient import TestClient

from services.embedding.config import EmbeddingSettings
from services.embedding.main import create_app


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


@pytest.mark.integration
@pytest.mark.req("R02.b")
@pytest.mark.skipif(
    os.getenv("RUN_REAL_MODEL_TESTS") != "1",
    reason="Set RUN_REAL_MODEL_TESTS=1 to run real BAAI/bge-small-en-v1.5 inference",
)
def test_real_bge_small_embeddings_are_384d_normalized_and_asymmetric():
    app = create_app(settings=EmbeddingSettings(deployment_mode="online"))
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200

        q_resp = client.post(
            "/embed",
            json={"texts": ["Is accidental glass damage covered?"], "input_type": "query"},
        )
        d_resp = client.post(
            "/embed",
            json={
                "texts": [
                    "Motor Policy > Coverage\nAccidental windscreen and glass damage is covered.",
                    "Recipe for chocolate cake with flour and sugar.",
                    "Is accidental glass damage covered?",
                ],
                "input_type": "document",
            },
        )
        assert q_resp.status_code == 200
        assert d_resp.status_code == 200

        q_vec = q_resp.json()["embeddings"][0]
        d_vecs = d_resp.json()["embeddings"]
        assert len(q_vec) == 384
        assert all(len(v) == 384 for v in d_vecs)

        for vec in [q_vec, *d_vecs]:
            norm = math.sqrt(sum(x * x for x in vec))
            assert math.isclose(norm, 1.0, rel_tol=1e-4)

        # Query prefix changes the representation vs document mode on identical text.
        assert q_vec != d_vecs[2]
        # Relevant insurance clause scores higher than unrelated text.
        assert _cosine(q_vec, d_vecs[0]) > _cosine(q_vec, d_vecs[1])
