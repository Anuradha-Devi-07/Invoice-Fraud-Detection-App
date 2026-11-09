from app.agents.risk_scorer import band, compute_score
from app.graph import routing


def f(code, severity):
    return {"code": code, "severity": severity, "message": "", "source": "test"}


def test_no_findings_scores_zero():
    assert compute_score([]) == 0
    assert band(0) == "low"


def test_scores_and_bands():
    assert compute_score([f("A", "low")]) == 10
    assert band(compute_score([f("A", "medium")])) == "medium"       # 35 -> review
    assert band(compute_score([f("A", "high")])) == "medium"         # 60 -> review
    assert band(compute_score([f("A", "critical")])) == "high"       # 80 -> block
    assert band(compute_score([f("A", "high"), f("B", "medium")])) == "high"


def test_score_is_capped_and_codes_counted_once():
    assert compute_score([f("A", "critical"), f("B", "critical")]) == 100
    assert compute_score([f("A", "high"), f("A", "high")]) == 60


def test_band_boundaries():
    assert band(30) == "low"
    assert band(31) == "medium"
    assert band(70) == "medium"
    assert band(71) == "high"


def test_extract_routing():
    assert routing.after_extract({"error": None, "extract_attempts": 1}) == "ok"
    assert routing.after_extract({"error": "x", "extract_attempts": 1}) == "retry"
    assert routing.after_extract({"error": "x", "extract_attempts": 3}) == "fail"


def test_score_routing():
    for risk_band, node in [("low", "auto_approve"), ("medium", "human_review"), ("high", "block_and_alert")]:
        assert routing.after_score({"risk": {"band": risk_band}}) == node
    assert routing.after_score({"error": "boom"}) == "needs_review"
