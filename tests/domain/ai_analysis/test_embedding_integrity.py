from app.domain.ai_analysis.value_objects import EmbeddingFingerprint


def test_embedding_fingerprint_is_deterministic_for_normalized_description():
    first = EmbeddingFingerprint.from_text("  Build APIs with Python.  ")
    second = EmbeddingFingerprint.from_text("Build APIs with Python.")

    assert first.value == second.value
    assert len(first.value) == 64


def test_embedding_fingerprint_rejects_empty_text():
    try:
        EmbeddingFingerprint.from_text("   ")
    except ValueError as exc:
        assert "empty" in str(exc)
    else:
        raise AssertionError("Expected empty embedding input to be rejected")
