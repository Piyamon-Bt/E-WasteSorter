"""Severity levels (0–4), standard measurements, AI follow-up questions, device grade,
grade-based prices, deductions and repair advice."""

from datetime import datetime, timezone

from conftest import HEADERS
from test_market_and_recommendations import KNOWN, VIEWS

from app.providers import mock_provider, openai_provider
from app.providers.openai_provider import LLMCheckFollowUp, split_candidates
from app.schemas.functional import CheckResponse
from app.schemas.market import PriceRecord, PriceRequest
from app.schemas.physical import ObservationReview
from app.schemas.recommendation import AssessmentSnapshot, GradeRequest, LocationChoice
from app.services import functional_checks as fc
from app.services import price_research, recommendations
from app.services.standards import grade


def outcome(evaluation, check_id):
    return next(o for o in evaluation.outcomes if o.check_id == check_id)


def all_pass(device="mobile", **overrides):
    return [overrides.get(c.id, CheckResponse(check_id=c.id, answer="pass")) for c in fc.CHECKS[device]]


# ---- Standard measurements and check levels ----


def test_battery_health_below_service_threshold_counts_as_fault_even_if_reported_pass():
    answers = all_pass(battery=CheckResponse(check_id="battery", answer="pass", measurements={"battery_health_pct": 75}))
    battery = outcome(fc.evaluate("mobile", [], [], answers), "battery")
    assert battery.status == "fail" and battery.level == 2 and battery.level_source == "measurement"
    assert "75%" in battery.level_note


def test_measurement_resolves_an_unsure_answer():
    answers = all_pass(battery=CheckResponse(check_id="battery", answer="unsure", measurements={"battery_health_pct": 91}))
    battery = outcome(fc.evaluate("mobile", [], [], answers), "battery")
    assert battery.status == "pass" and battery.level == 0


def test_measurement_not_defined_for_the_check_is_ignored():
    answers = all_pass(touch=CheckResponse(check_id="touch", answer="pass", measurements={"battery_health_pct": 10}))
    touch = outcome(fc.evaluate("mobile", [], [], answers), "touch")
    assert touch.status == "pass" and touch.level == 0 and touch.measurements == {}


def test_pass_keeps_a_minor_level_from_follow_up_questions():
    answers = all_pass(display=CheckResponse(check_id="display", answer="pass", level=1, level_source="follow_up"))
    display = outcome(fc.evaluate("mobile", [], [], answers), "display")
    assert display.status == "pass" and display.level == 1 and display.level_source == "follow_up"
    big = all_pass(display=CheckResponse(check_id="display", answer="pass", level=3))
    assert outcome(fc.evaluate("mobile", [], [], big), "display").level == 0  # a pass cannot be major


def test_fail_without_level_is_flagged_and_keeps_level_unknown():
    answers = all_pass(sound=CheckResponse(check_id="sound", answer="fail"))
    result = fc.evaluate("mobile", [], [], answers)
    assert outcome(result, "sound").level is None
    assert any("how badly was not given" in f for f in result.conditional_findings)


def test_every_check_has_five_anchors_and_cycle_count_is_laptop_only():
    for device in ("mobile", "laptop"):
        for c in fc.CHECKS[device]:
            assert len(c.anchors) == 5
    battery_m = next(c for c in fc.CHECKS["mobile"] if c.id == "battery")
    battery_l = next(c for c in fc.CHECKS["laptop"] if c.id == "battery")
    assert [m.id for m in battery_m.measures] == ["battery_health_pct"]
    assert {m.id for m in battery_l.measures} == {"battery_health_pct", "cycle_count"}
    assert all(m.how_to for m in battery_l.measures)


def test_standards_endpoint_shares_the_same_anchors(client):
    body = client.get("/api/standards").json()
    assert body["level_names"] == ["None", "Minor", "Moderate", "Major", "Severe"]
    assert all(len(p["anchors"]) == 5 for p in body["parts"])
    assert set(body["grades"]) == {"A", "B", "C", "D"}


# ---- Grade ----


def test_grade_rules_most_severe_issue_decides():
    assert grade([("Back", 1, False)], False, []).grade == "A"
    assert grade([("Back", 2, False), ("Screen", 1, True)], False, []).grade == "B"
    assert grade([("Screen", 2, True)], False, []).grade == "C"
    assert grade([("Back", 3, False)], False, []).grade == "C"
    assert grade([("Back", 4, False)], False, []).grade == "D"
    assert grade([], True, []).grade == "D"
    c = grade([("Screen", 2, True)], False, ["Touch is unknown."])
    assert c.provisional and "Screen" in c.reasons[0]


def phys(scenario="visible_damage"):
    return mock_provider.assess_physical("mobile", VIEWS, scenario)


def test_user_severity_overrides_the_ai_level():
    p = phys("normal")  # cosmetic back-panel wear, AI level 1
    obs_id = p.observations[0].id
    func = fc.evaluate("mobile", p.observations, [], all_pass())
    assert recommendations.grade_for(GradeRequest(device_type="mobile", physical=p, functional=func)).grade.grade == "A"
    reviews = [ObservationReview(observation_id=obs_id, response="disagree", user_severity=3)]
    graded = recommendations.grade_for(GradeRequest(device_type="mobile", physical=p, reviews=reviews, functional=func))
    assert graded.grade.grade == "C"
    assert graded.issues[0].level == 3


def test_grade_endpoint(client):
    p = phys()
    func = fc.evaluate("mobile", p.observations, [], all_pass())
    body = client.post("/api/grade", json={"device_type": "mobile", "physical": p.model_dump(mode="json"),
                                           "functional": func.model_dump(mode="json")}).json()
    assert body["grade"]["grade"] == "C"  # front glass level 3 (mock)
    assert {i["id"] for i in body["issues"]} == {"obs-1", "obs-2"}


# ---- Grade-based prices: the all-pass vs several-fails case ----


def full_snapshot(settings, answers):
    p = phys("normal")
    func = fc.evaluate("mobile", p.observations, [], answers)
    g = recommendations.grade_for(GradeRequest(device_type="mobile", physical=p, functional=func))
    failed = [o.check_id for o in func.outcomes if o.status == "fail"]
    req = PriceRequest(device_type="mobile", identity=KNOWN, country="TH", failed_checks=failed,
                       grade=g.grade.grade, issues=g.issues)
    prices = price_research.research(settings, "a" * 16, req, "normal")
    return AssessmentSnapshot(device_type="mobile", physical=p, functional=func, identity=KNOWN,
                              location=LocationChoice(country="TH"), prices=prices)


def as_is(result):
    return next(o for o in result.options if o.action == "resell_as_is")


def test_more_and_worse_faults_lower_the_as_is_price(configure):
    settings = configure()
    good = recommendations.recommend(full_snapshot(settings, all_pass()))
    faulty_answers = all_pass(
        display=CheckResponse(check_id="display", answer="fail", level=3),
        sound=CheckResponse(check_id="sound", answer="fail", level=2),
        battery=CheckResponse(check_id="battery", answer="fail", measurements={"battery_health_pct": 72}),
    )
    bad = recommendations.recommend(full_snapshot(settings, faulty_answers))
    assert good.grade.grade == "A" and bad.grade.grade == "C"
    assert as_is(good).net_proceeds.min > as_is(bad).net_proceeds.max
    assert as_is(bad).sale_channels[0].device_state == "grade C"


def record(price_type, lo, hi, state="any", grade="unspecified", applies_to=None):
    return PriceRecord(price_type=price_type, item="x", amount_min=lo, amount_max=hi, currency="THB", market="TH",
                       device_state=state, part_quality="not_applicable", scenario_id=None,
                       source_url="https://example.com/x", source_title="t", retrieved_at=datetime.now(timezone.utc),
                       match_level="close", matching_conditions="", limitations="", simulated=True,
                       condition_grade=grade, applies_to=applies_to)


def snapshot_with(records, answers):
    p = phys("normal")
    func = fc.evaluate("mobile", p.observations, [], answers)
    s = AssessmentSnapshot(device_type="mobile", physical=p, functional=func, identity=KNOWN,
                           location=LocationChoice(country="TH"))
    research = price_research.PriceResearch(
        source="simulated", model=None, country="TH", identity_label="x", status="complete",
        retrieved_at=datetime.now(timezone.utc), records=records, channels=[], repair_scenarios=[], issues=[])
    return s.model_copy(update={"prices": research})


def test_top_condition_price_labelled_damaged_is_not_used_for_a_faulty_device():
    # The AI labelled a shop's maximum (grade A) offer as "damaged_or_faulty": it must not price a faulty device.
    answers = all_pass(sound=CheckResponse(check_id="sound", answer="fail", level=3))
    result = recommendations.recommend(snapshot_with(
        [record("buyback_offer", 8500, 8500, "damaged_or_faulty", grade="A")], answers))
    assert as_is(result).net_proceeds is None


def test_published_deductions_are_subtracted_from_the_working_price():
    answers = all_pass(sound=CheckResponse(check_id="sound", answer="fail", level=3))
    records = [record("buyback_offer", 8000, 9000, "working"),
               record("deduction", 1000, 1500, applies_to="check:sound")]
    result = recommendations.recommend(snapshot_with(records, answers))
    option = as_is(result)
    assert (option.net_proceeds.min, option.net_proceeds.max) == (6500, 8000)
    assert option.financial_status == "conditional"
    assert "deductions" in option.financial_note


def test_missing_deduction_for_an_issue_gives_no_deducted_price():
    answers = all_pass(sound=CheckResponse(check_id="sound", answer="fail", level=3),
                       display=CheckResponse(check_id="display", answer="fail", level=2))
    records = [record("buyback_offer", 8000, 9000, "working"),
               record("deduction", 1000, 1500, applies_to="check:sound")]  # nothing for the display
    assert as_is(recommendations.recommend(snapshot_with(records, answers))).net_proceeds is None


# ---- Repair advice ----


def test_repair_advice_orders_by_priority_and_shows_grade_gain(configure):
    settings = configure()
    p = phys("visible_damage")  # front glass level 3, back wear level 1
    func = fc.evaluate("mobile", p.observations, [], all_pass())
    g = recommendations.grade_for(GradeRequest(device_type="mobile", physical=p, functional=func))
    req = PriceRequest(device_type="mobile", identity=KNOWN, country="TH", damaged_parts=["Front glass"],
                       grade=g.grade.grade, issues=g.issues)
    snap = AssessmentSnapshot(device_type="mobile", physical=p, functional=func, identity=KNOWN,
                              location=LocationChoice(country="TH"),
                              prices=price_research.research(settings, "a" * 16, req, "visible_damage"))
    advice = recommendations.recommend(snap).repair_advice
    glass = next(a for a in advice if a.target == "Front glass")
    assert (glass.grade_now, glass.grade_after) == ("C", "A")
    assert glass.repair_cost is not None and glass.value_gain is not None
    # Simulated: the gain (2,700–3,000) beats the aftermarket repair (1,800) but not genuine part + labor (up to 4,000).
    assert glass.advice == "depends_on_option"
    wear = next(a for a in advice if a.target == "Back panel")
    assert wear.advice == "not_needed"
    assert advice.index(glass) < advice.index(wear)


def test_safety_risk_comes_first_and_says_inspect():
    p = phys("suspected_risk")
    snap = AssessmentSnapshot(device_type="mobile", physical=p, identity=KNOWN, location=LocationChoice(country="TH"))
    advice = recommendations.recommend(snap).repair_advice
    assert advice[0].kind == "safety" and advice[0].advice == "inspect_first"


# ---- AI follow-up questions ----


def follow_up_body(responses, rounds=None, scenario_obs="normal"):
    return {"device_type": "mobile", "observations": [o.model_dump() for o in phys(scenario_obs).observations],
            "responses": responses, "rounds": rounds or []}


def test_follow_up_asks_only_about_fail_unsure_unable_then_concludes(client):
    responses = [{"check_id": "battery", "answer": "fail"}, {"check_id": "display", "answer": "unsure"},
                 {"check_id": "touch", "answer": "pass"}]
    first = client.post("/api/checks/follow-up", json=follow_up_body(responses), headers=HEADERS).json()
    assert first["round"] == 1 and not first["done"]
    assert {q["check_id"] for q in first["questions"]} == {"battery", "display"}
    answers = [[{"question_id": q["id"], "check_id": q["check_id"], "question": q["question"], "answer": q["options"][3]}
                for q in first["questions"]]]
    second = client.post("/api/checks/follow-up", json=follow_up_body(responses, answers), headers=HEADERS).json()
    assert second["done"] and {c["check_id"]: c["suggested_level"] for c in second["conclusions"]} == {"battery": 3, "display": 3}


def test_follow_up_is_skipped_while_a_safety_risk_is_open(client):
    body = follow_up_body([{"check_id": "battery", "answer": "fail"}], scenario_obs="suspected_risk")
    result = client.post("/api/checks/follow-up", json=body, headers=HEADERS).json()
    assert result["done"] and result["questions"] == []


def test_ai_follow_up_questions_are_capped_and_filtered(configure, monkeypatch):
    configure(app_mode="live", openai_api_key="sk-test")
    many = [{"id": f"battery-{i}", "check_id": "battery", "question": "q", "options": ["a", "b", "c", "d", "e", "f"]}
            for i in range(5)]
    many.append({"id": "x-1", "check_id": "touch", "question": "not asked about", "options": ["a", "b"]})
    many.append({"id": "battery-0", "check_id": "battery", "question": "duplicate id", "options": ["a", "b"]})

    class Fake:
        def check_follow_up(self, *args):
            return LLMCheckFollowUp(questions=many, conclusions=[])

    monkeypatch.setattr(openai_provider, "create", lambda: Fake())
    from fastapi.testclient import TestClient

    from app.main import app

    body = follow_up_body([{"check_id": "battery", "answer": "fail"}, {"check_id": "touch", "answer": "pass"}])
    result = TestClient(app).post("/api/checks/follow-up", json=body, headers=HEADERS).json()
    assert len(result["questions"]) == 3
    assert all(q["check_id"] == "battery" and len(q["options"]) == 5 for q in result["questions"])


def test_final_round_returns_no_questions(client):
    rounds = [[{"question_id": "b", "check_id": "battery", "question": "q", "answer": "a"}]] * 2
    body = follow_up_body([{"check_id": "battery", "answer": "fail"}], rounds)
    result = client.post("/api/checks/follow-up", json=body, headers=HEADERS).json()
    assert result["round"] == 3 and result["questions"] == [] and result["done"]


# ---- Identity candidates ----


def test_ambiguous_candidate_is_split_into_single_models():
    identity = {"candidates": [{"brand": "Apple", "model": "iPhone 12 Pro or 12 Pro Max", "evidence": "e"}]}
    assert [c["model"] for c in split_candidates(identity)["candidates"]] == ["iPhone 12 Pro", "iPhone 12 Pro Max"]


def test_repair_that_does_not_change_the_grade_says_why():
    answers = all_pass(sound=CheckResponse(check_id="sound", answer="fail", level=3),
                       battery=CheckResponse(check_id="battery", answer="fail", level=2))
    records = [record("buyback_offer", 4000, 5000, grade="C"), record("buyback_offer", 7000, 8000, grade="A"),
               record("repair_quote", 1200, 1800).model_copy(update={"scenario_id": "battery", "part_quality": "unknown"})]
    advice = recommendations.recommend(snapshot_with(records, answers)).repair_advice
    battery = next(a for a in advice if a.target == "Battery")
    assert battery.advice == "repair" and battery.value_gain is None
    assert "stays C because sound is at level 3" in battery.reason


import pytest  # noqa: E402


@pytest.mark.parametrize("check_id, measure, value", [
    ("battery", "battery_health_pct", 120), ("battery", "battery_health_pct", -5), ("battery", "battery_health_pct", 0),
    ("display", "dead_pixels", -1), ("display", "dead_pixels", 2.5), ("battery", "cycle_count", 99999),
])
def test_impossible_measurements_are_rejected_not_used(check_id, measure, value):
    device = "laptop" if measure == "cycle_count" else "mobile"
    answers = all_pass(device, **{check_id: CheckResponse(check_id=check_id, answer="pass", measurements={measure: value})})
    result = fc.evaluate(device, [], [], answers)
    o = outcome(result, check_id)
    assert o.measurements == {} and o.status == "pass" and o.level == 0
    assert any("not possible" in c or "whole number" in c for c in result.clarifications)
    assert not result.complete  # the user is asked to fix it


def test_valid_edge_values_are_accepted():
    answers = all_pass(battery=CheckResponse(check_id="battery", answer="pass", measurements={"battery_health_pct": 100}))
    assert outcome(fc.evaluate("mobile", [], [], answers), "battery").measurements == {"battery_health_pct": 100}


def test_location_and_identity_inputs_are_bounded(client):
    body = {"device_type": "mobile", "country": "TH", "area": "Bangkok", "latitude": 200, "longitude": 100}
    assert client.post("/api/services/nearby", json=body, headers=HEADERS).status_code == 422
    assert client.post("/api/services/nearby", json={**body, "latitude": 13.7, "country": "1!"}, headers=HEADERS).status_code == 422
    assert client.post("/api/services/nearby", json={**body, "latitude": 13.7, "area": "x" * 101}, headers=HEADERS).status_code == 422
    identity = {"status": "confirmed", "brand": "A" * 81}
    r = client.post("/api/market/prices", json={"device_type": "mobile", "identity": identity, "country": "TH"}, headers=HEADERS)
    assert r.status_code == 422


def test_device_locked_to_an_account_is_grade_d_with_unlock_advice_and_parts_guidance():
    answers = all_pass(account_lock=CheckResponse(check_id="account_lock", answer="fail", level=4))
    result = recommendations.recommend(snapshot_with([record("buyback_offer", 7000, 8000, grade="A")], answers))
    assert result.grade.grade == "D"
    lock = next(a for a in result.repair_advice if a.issue_id == "check:account_lock")
    assert lock.advice == "unlock_first" and "parts" in lock.reason
    assert any("Locked to an account" in f for f in result.conditional_findings)
    assert any("for parts" in g for g in result.disposal_guidance)
    assert any("Do not remove" in g for g in result.disposal_guidance)  # never tell users to remove the battery


def test_sale_options_ask_to_sign_out_and_reset_first():
    result = recommendations.recommend(snapshot_with([record("buyback_offer", 7000, 8000, "working")], all_pass()))
    resale = next(o for o in result.options if o.action == "resell_as_is")
    assert "sign out of iCloud / Google / Samsung" in resale.prerequisites[0]
    assert not any("for parts" in g for g in result.disposal_guidance)  # parts guidance only for grade D
