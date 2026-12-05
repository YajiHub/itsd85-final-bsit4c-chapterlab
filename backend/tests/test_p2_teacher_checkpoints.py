"""Stage P2-A tests: AI Teacher interactive retrieval checkpoints and audio pauses."""

import hashlib

from app.ratelimit import tts_limiter
from app.tts import (
    _lecture_cache_key,
    clean_text_for_speech,
    parse_lecture_segments,
)


def test_parse_lecture_segments_splits_and_strips_markers():
    raw = (
        "Let's introduce osmosis. Why does water move across a membrane?\n\n"
        "Quick recall check: which direction does water flow across a semipermeable membrane?\n\n"
        "[[PAUSE:5]]\n\n"
        "Water flows from lower solute concentration to higher solute concentration."
    )
    clean_script, segments = parse_lecture_segments(raw)

    assert "[[PAUSE" not in clean_script
    assert "PAUSE" not in clean_script
    assert "Let's introduce osmosis." in clean_script
    assert "Water flows from lower solute concentration" in clean_script

    assert len(segments) == 3
    assert segments[0]["kind"] == "speech"
    assert "Quick recall check:" in segments[0]["text"]
    assert "[[PAUSE" not in segments[0]["text"]

    assert segments[1]["kind"] == "pause"
    assert segments[1]["seconds"] == 5
    assert segments[1]["text"]

    assert segments[2]["kind"] == "speech"
    assert "Water flows from lower solute concentration" in segments[2]["text"]


def test_parse_lecture_segments_clamps_seconds_and_defaults():
    raw = (
        "Question one?\n[[PAUSE:1]]\nAnswer one.\n"
        "Question two?\n[[PAUSE:25]]\nAnswer two.\n"
        "Question three?\n[[PAUSE]]\nAnswer three."
    )
    clean_script, segments = parse_lecture_segments(raw)
    assert "[[PAUSE" not in clean_script

    pauses = [s for s in segments if s["kind"] == "pause"]
    assert [p["seconds"] for p in pauses] == [2, 8, 5]


def test_clean_text_for_speech_strips_pause_markers_by_default():
    raw = "Ask the question.\n[[PAUSE:5]]\nExplain the answer."
    stripped = clean_text_for_speech(raw)
    assert "[[PAUSE" not in stripped
    assert "PAUSE" not in stripped

    preserved = clean_text_for_speech(raw, preserve_pauses=True)
    assert "[[PAUSE:5]]" in preserved


def test_lecture_endpoint_returns_checkpoint_pause_segments_in_stub_mode(make_user, login_as):
    student = make_user()
    tts_limiter.reset(str(student.id))
    c = login_as(student)

    source = (
        "Photosynthesis converts light energy into chemical energy inside chloroplasts, "
        "producing glucose and releasing oxygen as a byproduct."
    )

    for style in ("conversational", "exam_prep"):
        r = c.post(
            "/api/v1/tts/lecture",
            json={"text": source, "title": "Photosynthesis", "style": style},
        )
        assert r.status_code == 200
        data = r.json()
        assert "[[PAUSE" not in data["script"]
        assert "segments" in data
        assert len(data["segments"]) >= 3
        pauses = [seg for seg in data["segments"] if seg["kind"] == "pause"]
        speeches = [seg for seg in data["segments"] if seg["kind"] == "speech"]
        assert len(pauses) >= 1
        assert len(speeches) >= 2
        assert 2 <= pauses[0]["seconds"] <= 8
        assert pauses[0]["text"]
        for seg in speeches:
            assert "[[PAUSE" not in seg["text"]

    # Quick recap remains crisp without mandatory pause markers
    r = c.post(
        "/api/v1/tts/lecture",
        json={"text": source, "title": "Photosynthesis", "style": "quick_recap"},
    )
    assert r.status_code == 200
    recap = r.json()
    assert "[[PAUSE" not in recap["script"]
    assert len(recap["segments"]) >= 1
    assert all(seg["kind"] == "speech" for seg in recap["segments"])


def test_lecture_cache_key_uses_v3_and_blueprint_version():
    source = "Sample reading text for cache key verification."
    expected_v1 = hashlib.sha256(f"v3:bv1:conversational:{source}".encode()).hexdigest()
    expected_v2 = hashlib.sha256(f"v3:bv2:conversational:{source}".encode()).hexdigest()

    assert _lecture_cache_key("conversational", source, blueprint_version=1) == expected_v1
    assert _lecture_cache_key("conversational", source, blueprint_version=2) == expected_v2
    assert expected_v1 != expected_v2
