"""Severity levels (0–4), standard measurements, AI follow-up questions, device grade,
grade-based prices, deductions and repair advice."""

from datetime import datetime, timezone

from conftest import HEADERS
from test_market_and_recommendations import KNOWN, VIEWS

from app.providers import mock_provider, openai_provider
from app.providers.openai_provider import split_candidates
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


def test_missing_deduction_for_an_issue_falls_back_to_the_app_estimate_marked_rough():
    answers = all_pass(sound=CheckResponse(check_id="sound", answer="fail", level=3),
                       display=CheckResponse(check_id="display", answer="fail", level=2))
    records = [record("buyback_offer", 8000, 9000, "working"),
               record("deduction", 1000, 1500, applies_to="check:sound")]  # nothing for the display
    option = as_is(recommendations.recommend(snapshot_with(records, answers)))
    # No page prices this exact condition, so the as-is value is the app's buyback estimate, never "solid".
    assert option.net_proceeds is not None and option.net_proceeds.max < 8500
    assert option.financial_status == "conditional" and "buyback estimate" in option.financial_note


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


# ---- Chat about one check (scripted questions + local text model, no API) ----


def chat_body(check_id="battery", answer="fail", replies=(), scenario_obs="normal", finish=False):
    """Builds the message list the browser would send after the given replies."""
    from app.services.check_chat import _questions

    messages = []
    for q, r in zip(_questions(check_id, answer), replies):
        messages += [{"role": "assistant", "text": q.question}, {"role": "user", "text": r}]
    return {"device_type": "mobile", "check_id": check_id, "answer": answer, "messages": messages, "finish": finish,
            "observations": [o.model_dump() for o in phys(scenario_obs).observations]}


def ask(client, **kw):
    r = client.post("/api/checks/chat", json=chat_body(**kw))
    assert r.status_code == 200, r.text
    return r.json()


def test_scripted_chat_asks_each_question_then_summarises(client):
    first = ask(client)
    assert first["source"] == "local" and first["quick_replies"][3] == "A few hours" and not first["done"]
    second = ask(client, replies=["A few hours"])
    assert "percentage" in second["reply"] and not second["done"]
    done = ask(client, replies=["A few hours", "Often"])
    s = done["summary"]
    assert done["done"] and s["suggested_level"] == 3 and s["confidence"] == "high"
    assert any("A few hours" in d for d in s["details"]) and s["likely_causes"]


def test_after_a_pass_every_level_question_is_asked_but_no_cause_question(client):
    second = ask(client, answer="pass", replies=["A full day or more"])
    assert not second["done"] and "percentage" in second["reply"]
    done = ask(client, answer="pass", replies=["A full day or more", "Never"])
    assert done["done"] and done["summary"]["suggested_level"] == 0
    # Sound has one level question and one cause question: after a Pass only the first is asked.
    assert ask(client, check_id="sound", answer="pass", replies=["Clear"])["done"]


def _chat(client, check_id, turns, answer="fail"):
    """turns: (assistant text, user text) pairs exactly as the browser would hold them."""
    messages = []
    for a, u in turns:
        messages += [{"role": "assistant", "text": a}, {"role": "user", "text": u}]
    body = {**chat_body(check_id=check_id, answer=answer), "messages": messages}
    r = client.post("/api/checks/chat", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_a_question_from_the_user_gets_the_how_to_and_the_same_question_again(client):
    q = "How do the ports work?"
    back = _chat(client, "ports", [(q, "how do i check it")])
    assert not back["done"] and back["summary"] is None
    assert "Use the ports you can reach" in back["reply"] and q in back["reply"]
    assert "One doesn't work" in back["quick_replies"]
    done = _chat(client, "ports", [(q, "how do i check it"), (back["reply"], "One doesn't work")])
    s = done["summary"]
    assert done["done"] and s["suggested_level"] == 3
    assert s["details"] == ["How do the ports work: One doesn't work"]  # the question is not noted as an answer


def test_an_unclear_typed_answer_is_asked_again_with_the_choices(client, monkeypatch):
    from app.services import text_model

    monkeypatch.setattr(text_model, "classify", lambda text, examples: (None, 0.001))
    q = "How does the touchscreen respond?"
    again = _chat(client, "touch", [(q, "it is a bit odd")])
    assert not again["done"] and "closest" in again["reply"] and again["quick_replies"]
    # Still unclear after the re-asks: the chat stops asking and leaves the level to the user.
    turns = [(q, "it is a bit odd"), (again["reply"], "odd"), (again["reply"], "odd again")]
    done = _chat(client, "touch", turns)
    assert done["done"] and done["summary"]["suggested_level"] is None


def test_thai_question_is_recognised(client):
    back = _chat(client, "ports", [("How do the ports work?", "ตรวจยังไง")])
    assert not back["done"] and "Here is how to check" in back["reply"]


def test_context_question_adds_a_cause_not_a_level(client):
    done = ask(client, check_id="sound", replies=["Crackles when the volume is high", "Headphones have the same problem"])
    s = done["summary"]
    assert s["suggested_level"] == 2
    assert s["likely_causes"] == ["Audio circuit or software, not the speaker"]


def test_typed_answer_uses_the_local_text_model(client, monkeypatch):
    from app.services import text_model

    monkeypatch.setattr(text_model, "classify", lambda text, examples: (3, 0.05))
    monkeypatch.setattr(text_model, "classify", lambda text, examples: (2, 0.05))
    s = ask(client, check_id="touch", replies=["บางจุดกดไม่ค่อยติด"])["summary"]
    assert s["suggested_level"] == 2 and s["confidence"] == "medium"
    monkeypatch.setattr(text_model, "classify", lambda text, examples: (None, 0.001))
    s = ask(client, check_id="touch", replies=["hmm not sure, it is odd"], finish=True)["summary"]
    assert s["suggested_level"] is None and s["confidence"] == "low" and "pick it yourself" in s["explanation"]


def test_chat_can_be_finished_early(client):
    done = ask(client, replies=["Half a day"], finish=True)
    assert done["done"] and done["summary"]["suggested_level"] == 2


def test_chat_never_calls_a_provider(configure, monkeypatch):
    configure(app_mode="live")  # no keys: any provider call would fail with 503
    monkeypatch.setattr(openai_provider, "create", lambda: (_ for _ in ()).throw(AssertionError("provider called")))
    from fastapi.testclient import TestClient

    from app.main import app

    r = TestClient(app).post("/api/checks/chat", json=chat_body(replies=["A few hours", "Often"]))
    assert r.status_code == 200 and r.json()["summary"]["suggested_level"] == 3


def test_chat_is_skipped_while_a_safety_risk_is_open(client):
    done = ask(client, scenario_obs="suspected_risk")
    assert done["done"] and done["summary"] is None


def test_chat_rejects_unknown_check_and_long_messages(client):
    assert client.post("/api/checks/chat", json={**chat_body(), "check_id": "teleport"}).status_code == 422
    body = {**chat_body(), "messages": [{"role": "user", "text": "x" * 501}]}
    assert client.post("/api/checks/chat", json=body).status_code == 422


def test_missing_text_model_leaves_typed_answers_unclear(monkeypatch, tmp_path):
    from app.services import text_model

    monkeypatch.setattr(text_model, "MODEL_DIR", tmp_path)
    text_model._load.cache_clear()
    try:
        assert text_model.classify("no sound", [("No sound", 4), ("Clear", 0)]) == (None, 0.0)
    finally:
        text_model._load.cache_clear()


def test_real_text_model_reads_thai_and_english_when_installed():
    from app.services import text_model

    if not text_model.available():
        pytest.skip("Text model not downloaded (ml/get_text_model.sh)")
    from app.services.check_chat import _read
    from app.services.standards import CHAT_SCRIPTS

    sound = next(c for c in fc.CHECKS["mobile"] if c.id == "sound")
    assert _read(CHAT_SCRIPTS["sound"][0], "ไม่มีเสียงออกเลย", sound.anchors)[0] == 4
    assert _read(CHAT_SCRIPTS["sound"][0], "it crackles when I turn it up", sound.anchors)[0] == 2


def test_chat_details_reach_the_outcome_and_the_price_issue():
    answers = all_pass(sound=CheckResponse(check_id="sound", answer="fail", level=2, level_source="follow_up",
                                           details=["Crackles above half volume", "Started after a drop"]))
    p = phys("normal")
    func = fc.evaluate("mobile", p.observations, [], answers)
    assert outcome(func, "sound").details == ["Crackles above half volume", "Started after a drop"]
    graded = recommendations.grade_for(GradeRequest(device_type="mobile", physical=p, functional=func))
    sound = next(i for i in graded.issues if i.id == "check:sound")
    assert "Crackles above half volume" in sound.detail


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


def test_an_option_that_loses_money_is_never_the_best_for_money():
    # Screen repair (6,000) costs more than the working device sells for (1,000).
    answers = all_pass(display=CheckResponse(check_id="display", answer="fail", level=3))
    records = [record("buyback_offer", 1000, 1000, "working"),
               record("repair_quote", 6000, 6000, "not_applicable").model_copy(update={"scenario_id": "display_panel"})]
    rec = recommendations.recommend(snapshot_with(records, answers))
    fin = rec.financial_ranking
    assert "repair_then_resell" in fin.loses_money
    assert "repair_then_resell" not in fin.order + fin.conditional + fin.unranked
    assert (fin.order + fin.conditional)[0] == "resell_as_is"


def test_sell_as_is_says_where_its_price_comes_from():
    # Priced from the app estimate: the starting price and its page are named.
    answers = all_pass(display=CheckResponse(check_id="display", answer="fail", level=2))
    option = as_is(recommendations.recommend(snapshot_with([record("buyback_offer", 8000, 9000, "working")], answers)))
    assert "buyback estimate" in option.price_basis and "8,500" in option.price_basis
    assert [s.url for s in option.price_sources] == ["https://example.com/x"]
    # Priced from pages for this exact condition: the channel and its pages are named.
    option = as_is(recommendations.recommend(snapshot_with([record("buyback_offer", 8000, 9000, "working")], all_pass())))
    assert option.price_basis.startswith("Buyback offers for a working device") and option.price_sources


def test_keep_using_it_is_hidden_when_a_check_fails_at_level_3_or_4():
    records = [record("buyback_offer", 8000, 9000, "working")]
    def actions(level):
        answers = all_pass(display=CheckResponse(check_id="display", answer="fail", level=level))
        return [o.action for o in recommendations.recommend(snapshot_with(records, answers)).options]
    assert "reuse" in actions(2)
    assert "reuse" not in actions(3) and "repair_then_reuse" in actions(3)
    assert "reuse" not in actions(4)


def test_where_the_display_problem_is_does_not_raise_the_level(client):
    # A mild answer followed by "Across the whole screen" used to become level 4.
    done = _chat(client, "display", [("What do you see on the screen?", "A few dots or slightly uneven brightness"),
                                     ("Where is the problem?", "Across the whole screen")])
    assert done["summary"]["suggested_level"] == 1
    assert any("Across the whole screen" in d for d in done["summary"]["details"])


def test_typed_severe_answer_must_be_confirmed_with_a_tap(client, monkeypatch):
    from app.services import text_model

    monkeypatch.setattr(text_model, "classify", lambda text, examples: (4, 0.05))
    q = "What do you see on the screen?"
    back = _chat(client, "display", [(q, "it shows nothing at all")])
    assert not back["done"] and "No image" in back["reply"] and "confirm" in back["reply"]
    # Confirmed with a tap: level 4.
    done = _chat(client, "display", [(q, "it shows nothing at all"), (back["reply"], "No image"), ("Where is the problem?", "Across the whole screen")])
    assert done["summary"]["suggested_level"] == 4
    # Never confirmed: no level is suggested, so the grade and price treat it as unconfirmed.
    body = {**chat_body(check_id="display", answer="fail"), "finish": True,
            "messages": [{"role": "assistant", "text": q}, {"role": "user", "text": "it shows nothing at all"}]}
    s = client.post("/api/checks/chat", json=body).json()["summary"]
    assert s["suggested_level"] is None and "needing confirmation" in s["explanation"]


def ranked(result):
    return {r.action: r for r in result.ranked}


def test_four_options_are_ranked_with_reasons_and_labelled_amounts():
    # Working device, nothing to repair: keep first, sell second, the repair options are unsuitable and unranked.
    r = ranked(recommendations.recommend(snapshot_with([record("buyback_offer", 8000, 9000, "working")], all_pass())))
    assert (r["reuse"].rank, r["resell_as_is"].rank) == (1, 2)
    assert r["reuse"].keeps_in_use and r["resell_as_is"].best_for_money
    assert r["resell_as_is"].amount_label == "Shop buyback offer"
    assert r["repair_then_reuse"].status == r["repair_then_resell"].status == "unsuitable"
    assert r["repair_then_resell"].rank is None and r["repair_then_resell"].amount is None

    # Screen fails at level 3 and the repair costs more than a working one sells for.
    answers = all_pass(display=CheckResponse(check_id="display", answer="fail", level=3))
    records = [record("buyback_offer", 1000, 1000, "working"),
               record("repair_quote", 6000, 6000, "not_applicable").model_copy(update={"scenario_id": "display_panel"})]
    result = recommendations.recommend(snapshot_with(records, answers))
    r = ranked(result)
    assert r["reuse"].status == "unsuitable" and "display" in r["reuse"].reason
    assert result.ranked[0].action == "resell_as_is" and r["resell_as_is"].amount_label == "Rough shop buyback estimate"
    assert "No repair needed" not in r["resell_as_is"].reason and "unlikely to pay off" in r["resell_as_is"].reason
    loss = r["repair_then_resell"]
    assert loss.amount_label == "Estimated loss" and loss.amount_kind == "loss" and (loss.amount.min, loss.amount.max) == (5000, 5000)
    assert loss.rank == max(x.rank for x in result.ranked if x.rank)


def test_asking_price_is_labelled_as_a_reference_and_pending_checks_are_named():
    answers = [a for a in all_pass() if a.check_id != "touch"]
    r = ranked(recommendations.recommend(snapshot_with([record("asking_price", 9000, 9000, "working")], all_pass())))
    assert r["resell_as_is"].amount_label in ("Reference asking price", "Rough shop buyback estimate")
    top = recommendations.recommend(snapshot_with([record("buyback_offer", 8000, 9000, "working")], answers)).ranked[0]
    assert "not done yet" in top.reason and "Touch" in top.next_step


def test_trade_in_credit_is_not_used_as_the_buyback_baseline():
    credit = record("buyback_offer", 1500, 1500, "working").model_copy(update={
        "source_title": "Trade-in", "limitations": "Trade-in credit only, as a discount toward a new iPhone.", "source_url": "https://a.example/t"})
    assert price_research.offer_kind(credit) == "trade_in_credit"
    cash = record("buyback_offer", 8000, 8000, "working").model_copy(update={"source_title": "รับซื้อมือถือ เงินสด"})
    assert price_research.offer_kind(cash) == "cash"
    credit = credit.model_copy(update={"offer_kind": "trade_in_credit"})
    est = recommendations.recommend(snapshot_with([credit, cash], all_pass())).buyback
    assert est.base.min == 8000  # not the average of 1,500 and 8,000
    assert recommendations.recommend(snapshot_with([credit], all_pass())).buyback.status == "no_base"


def test_a_business_is_a_buyback_shop_only_with_supporting_evidence():
    from app.services.local_services import category_evidence
    assert category_evidence("ร้านรับซื้อมือถือมือสอง", "buyback")
    assert category_evidence("Sunshine Primary School", "buyback") is None


def scen(rec, scenario, level="close"):
    return rec.model_copy(update={"scenario_id": scenario, "match_level": level})


def test_a_severe_fault_in_one_function_limits_the_device_but_does_not_make_it_unusable():
    sound = CheckResponse(check_id="sound", answer="fail", level=4, details=["Is it the same with headphones: Headphones sound fine"])
    r = ranked(recommendations.recommend(snapshot_with([record("buyback_offer", 8000, 9000, "working")], all_pass(sound=sound))))
    assert r["reuse"].status == "ranked" and "built-in speaker fails, but headphones work" in r["reuse"].reason
    assert "Sold with its faults (sound)" in r["resell_as_is"].reason


def test_repair_breakdown_lists_each_evaluated_scenario_and_what_has_no_price():
    # Sound fault: the speaker itself (no price) or the board (priced). Alternatives, never added together.
    answers = all_pass(sound=CheckResponse(check_id="sound", answer="fail", level=3))
    records = [record("buyback_offer", 8000, 8000, "working"),
               scen(record("repair_quote", 1500, 3000, "not_applicable"), "board_level")]
    result = recommendations.recommend(snapshot_with(records, answers))
    b = result.repair_breakdown
    assert (b.total.min, b.total.max) == (1500, 3000) and not b.complete
    by_work = {tuple(sc.work): sc for sc in b.scenarios}
    assert by_work[("Internal board repair",)].subtotal.max == 3000 and "the sound fault needs internal board repair" in by_work[("Internal board repair",)].condition
    assert by_work[("Speaker repair",)].subtotal is None and by_work[("Speaker repair",)].unpriced == ["Speaker repair"]
    assert "may be higher if a separate speaker repair is needed" in b.caveat and "not a guaranteed maximum" in b.caveat
    assert all(p.alternative for p in b.parts)
    fix = ranked(result)["repair_then_reuse"]
    assert fix.amount_rough and "worse" not in (fix.amount_note + ranked(result)["repair_then_resell"].amount_note)


def test_one_confirmed_repair_and_independent_repairs_add_up():
    one = recommendations.recommend(snapshot_with(
        [record("buyback_offer", 8000, 8000, "working"), scen(record("repair_quote", 1000, 1500, "not_applicable"), "battery", "exact")],
        all_pass(battery=CheckResponse(check_id="battery", answer="fail", level=3)))).repair_breakdown
    assert len(one.scenarios) == 1 and one.complete and one.caveat == "" and one.parts[0].evidence == "Prices for this exact model."
    two = recommendations.recommend(snapshot_with(
        [record("buyback_offer", 8000, 8000, "working"), scen(record("repair_quote", 1000, 1500, "not_applicable"), "battery"),
         scen(record("repair_quote", 500, 700, "not_applicable"), "port_repair")],
        all_pass(battery=CheckResponse(check_id="battery", answer="fail", level=3),
                 ports=CheckResponse(check_id="ports", answer="fail", level=3)))).repair_breakdown
    assert (two.total.min, two.total.max) == (1500, 2200) and len(two.scenarios) == 1


def test_a_similar_model_reference_is_shown_but_not_used():
    answers = all_pass(battery=CheckResponse(check_id="battery", answer="fail", level=3))
    records = [record("buyback_offer", 8000, 8000, "working"), scen(record("repair_quote", 900, 900, "not_applicable"), "battery", "indicative")]
    result = recommendations.recommend(snapshot_with(records, answers))
    assert result.repair_breakdown.total is None and "similar-model reference" in result.repair_breakdown.parts[0].evidence
    assert ranked(result)["repair_then_reuse"].status == "not_evaluated" and ranked(result)["repair_then_resell"].amount is None


def test_a_single_asking_price_is_a_reference_with_its_source_count_and_a_rounded_amount():
    r = ranked(recommendations.recommend(snapshot_with([record("asking_price", 1480, 1480, "working")], all_pass())))["resell_as_is"]
    assert r.amount_rough and r.amount.min == round(r.amount.min, -2)
    if r.amount_label == "Reference asking price":
        assert "From 1 listing" in r.amount_note and "not a market average" in r.amount_note


def test_repair_then_sell_gain_loss_and_a_range_that_crosses_zero():
    answers = all_pass(battery=CheckResponse(check_id="battery", answer="fail", level=3))
    def fix_sell(lo, hi):
        records = [record("buyback_offer", 8000, 8000, "working"), scen(record("repair_quote", lo, hi, "not_applicable"), "battery")]
        return ranked(recommendations.recommend(snapshot_with(records, answers)))["repair_then_resell"]
    assert fix_sell(1000, 1500).amount_kind == "gain" and fix_sell(1000, 1500).amount_label == "Estimated net after repair"
    assert fix_sell(9000, 9500).amount_label == "Estimated loss" and fix_sell(9000, 9500).amount.min == 1000
    crossing = fix_sell(7000, 9000)
    assert crossing.amount_kind == "mixed" and crossing.amount is None and "either way" in crossing.reason
    assert "loss of THB 1,000" in crossing.amount_note and "gain of THB 1,000" in crossing.amount_note


def test_recycling_is_recommended_only_when_no_option_is_workable():
    # High repair cost, but selling as it is still works: recycling is not recommended.
    answers = all_pass(battery=CheckResponse(check_id="battery", answer="fail", level=3))
    records = [record("buyback_offer", 8000, 8000, "working"), scen(record("repair_quote", 20000, 20000, "not_applicable"), "battery")]
    advice = recommendations.recommend(snapshot_with(records, answers)).recycling
    assert not advice.recommended and "high repair cost alone" in advice.reason.lower()
    # Does not power on and nothing can be priced: recycling is the remaining route.
    dead = recommendations.recommend(snapshot_with([], all_pass(power_on=CheckResponse(check_id="power_on", answer="fail", level=4)))).recycling
    assert dead.recommended and dead.action


# ---- Small parts that came off are priced as a part to buy ----


def test_a_small_part_is_recognised_only_when_it_is_the_part_or_is_missing():
    assert recommendations.small_part("Rubber feet") == "rubber feet"
    assert recommendations.small_part("Underside", "One rubber foot is missing at the rear left corner.") == "rubber feet"
    assert recommendations.small_part("Bottom cover", "Two screws are missing.") == "screws"
    assert recommendations.small_part("Keyboard", "The keycap for F5 has come off.") == "keycaps"
    assert recommendations.small_part("Underside", "A crack runs next to the rubber foot.") is None
    assert recommendations.small_part("Back panel", "Deep scratches.") is None


def test_a_missing_rubber_foot_becomes_a_part_to_buy_not_a_casing_repair():
    from app.schemas.market import PartFinding
    foot = PartFinding(part="Underside", description="One rubber foot is missing.", kind="cosmetic_wear")
    crack = PartFinding(part="Outer lid", description="A crack across the corner.", kind="physical_damage")
    scuff = PartFinding(part="Palm rest", description="Light scuffs.", kind="cosmetic_wear")
    scenarios = recommendations.derive_repair_scenarios("laptop", [], [], findings=[foot, crack, scuff])
    assert [s.id for s in scenarios] == ["small_part:rubber_feet", "casing"]
    assert scenarios[0].title == "Replacement rubber feet" and scenarios[0].needs == ["Missing or loose part: rubber feet"]
    # A part price alone is the full cost: no labour is expected, so the estimate is complete.
    price = scen(record("part_price", 150, 300, "not_applicable"), "small_part:rubber_feet")
    est = recommendations.repair_cost(scenarios[:1], [price], "THB")
    assert (est.cost.min, est.cost.max) == (150, 300) and est.complete
    assert est.parts[0].basis == "price of the part, fitted yourself"
    # Without descriptions (older callers) a part named as the small part still works.
    assert [s.id for s in recommendations.derive_repair_scenarios("laptop", ["Rubber feet"], [])] == ["small_part:rubber_feet"]


def test_a_missing_rubber_foot_seen_as_wear_gives_a_repair_option_with_its_price():
    p = phys("normal")
    wear = next(o for o in p.observations if o.kind == "cosmetic_wear")
    p = p.model_copy(update={"observations": [wear.model_copy(update={"part": "Underside", "description": "One rubber foot is missing."})]})
    func = fc.evaluate("mobile", p.observations, [], all_pass())
    records = [record("buyback_offer", 8000, 8000, "working"),
               scen(record("part_price", 150, 300, "not_applicable"), "small_part:rubber_feet")]
    research = price_research.PriceResearch(
        source="simulated", model=None, country="TH", identity_label="x", status="complete",
        retrieved_at=datetime.now(timezone.utc), records=records, channels=[], repair_scenarios=[], issues=[])
    snap = AssessmentSnapshot(device_type="mobile", physical=p, functional=func, identity=KNOWN,
                              location=LocationChoice(country="TH"), prices=research)
    result = recommendations.recommend(snap)
    assert result.repair_breakdown.parts[0].title == "Replacement rubber feet"
    assert (result.repair_breakdown.total.min, result.repair_breakdown.total.max) == (150, 300)
    fix = ranked(result)["repair_then_reuse"]
    assert fix.status == "ranked" and "rubber feet" in fix.reason
    advice = next(a for a in result.repair_advice if a.repair_cost)
    assert advice.advice == "optional" and "buy and fit yourself" in advice.reason


def test_a_device_that_does_not_power_on_is_not_told_to_finish_the_checks():
    answers = [CheckResponse(check_id="power_on", answer="fail", level=4), CheckResponse(check_id="charging", answer="fail", level=4)]
    result = recommendations.recommend(snapshot_with([], answers))
    assert not any(r.rank for r in result.ranked)
    assert "does not power on" in result.headline_note and "Finish the functional checks" not in result.headline_note
    assert result.recycling.recommended
