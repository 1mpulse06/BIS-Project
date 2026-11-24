from app.services.portal import letter, points

def test_legacy_grade_scale():
    assert letter(95) == "A"
    assert letter(50) == "D"
    assert letter(49) == "F"
    assert points("A") == 4.0

def test_ungraded_mark_has_no_letter():
    assert letter(None) is None
