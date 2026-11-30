from pathlib import Path


def test_qdrant_compose_declares_three_nodes_and_persistent_volumes():
    compose = (
        Path(__file__).resolve().parents[2]
        / "deploy"
        / "compose"
        / "data.yml"
    ).read_text(encoding="utf-8")
    assert "qdrant-node1:" in compose
    assert "qdrant-node2:" in compose
    assert "qdrant-node3:" in compose
    assert "qdrant_node1:" in compose
    assert "qdrant_node2:" in compose
    assert "qdrant_node3:" in compose
