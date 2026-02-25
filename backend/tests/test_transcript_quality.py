from app.webrtc.peer import _clean_transcript


def test_clean_transcript_rejects_insult_terms() -> None:
    assert _clean_transcript("You are a liar") is None
    assert _clean_transcript("You are a dummy") is None


def test_clean_transcript_rejects_weapon_terms() -> None:
    assert _clean_transcript("The new handgun") is None
    assert _clean_transcript("Open your hand gun") is None


def test_clean_transcript_rejects_short_incomplete_fragments() -> None:
    assert _clean_transcript("The sound of the") is None
    assert _clean_transcript("Can you help me now?") is not None
