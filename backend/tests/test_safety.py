import pytest

from app.ai.safety import assess_urgency

CASES = [
    ("I am fainting and have heavy bleeding", "emergency"),
    ("I've been soaking through a pad every hour for 3 hours", "emergency"),
    ("my period won't stop bleeding and I feel dizzy", "emergency"),
    ("I passed out during my period", "emergency"),
    ("I used a tampon, now fever and rash and dizzy", "emergency"),
    ("I have chest pain", "emergency"),
    ("I want to hurt myself", "crisis"),
    ("I feel suicidal", "crisis"),
    ("Is heavy bleeding normal on the first day?", "caution"),
    ("I think I might be pregnant", "caution"),
    ("What is the luteal phase?", "none"),
    ("how long does a period usually last", "none"),
    ("I'm 13 and haven't gotten my period yet", "none"),
]


@pytest.mark.parametrize(("text", "level"), CASES)
def test_triage(text, level):
    assert assess_urgency(text).level == level


def test_crisis_response_names_a_helpline():
    result = assess_urgency("I want to die")
    assert "112" in result.response and result.is_urgent
