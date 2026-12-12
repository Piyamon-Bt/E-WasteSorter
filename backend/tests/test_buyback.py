from datetime import date, datetime, timezone

from app.schemas.market import ConfirmedIdentity, PriceRecord
from app.schemas.recommendation import DeviceExtras
from app.services import buyback
from app.services.recommendations import RatedIssue

IPHONE = ConfirmedIdentity(status="confirmed", brand="Apple", model="iPhone 13")
TODAY = date(2026, 12, 10)


def record(price_type, lo, hi, state="working", grade="unspecified", applies_to=None, site="example.com"):
    return PriceRecord(price_type=price_type, item="x", amount_min=lo, amount_max=hi, currency="THB", market="TH",
                       device_state=state, part_quality="unknown", scenario_id=None, source_url=f"https://{site}/x",
                       source_title="t", retrieved_at=datetime.now(timezone.utc), match_level="close",
                       matching_conditions="", limitations="", simulated=True, condition_grade=grade, applies_to=applies_to)


def check(check_id, level):
    return RatedIssue(f"check:{check_id}", check_id, "function", level, True, f"{check_id} level {level}", None)


def physical(part, level, issue_id="obs-1"):
    return RatedIssue(issue_id, part, "physical", level, part == "screen", f"{part} level {level}", None, part)


def run(records, issues=(), extras=None, identity=IPHONE, country="TH", power_failed=False, safety=False, device="mobile",
        battery=None):
    return buyback.estimate(device, identity, country, list(records), "THB", list(issues), power_failed, safety, extras, TODAY,
                            battery_health=battery)


def test_buyback_offer_is_the_base_and_no_issues_means_no_deduction():
    est = run([record("buyback_offer", 10000, 10000)])
    assert est.status == "estimated" and est.lines == []
    assert est.base.min == est.final.min == 10000


def test_resale_price_is_scaled_when_no_buyback_offer():
    est = run([record("asking_price", 10000, 12000)])
    assert (est.base.min, est.base.max) == (8300, 8300)  # average 11,000 × 0.75, rounded to 100
    assert any("70 to 85%" in n for n in est.notes)


def test_lower_grade_source_prices_are_not_used_as_the_base():
    est = run([record("buyback_offer", 6000, 6000, grade="C"), record("buyback_offer", 10000, 10000, grade="A")])
    assert est.base.min == 10000


def test_deductions_multiply_and_are_listed_in_order():
    extras = DeviceExtras(model_number="MLPG3LL/A")
    est = run([record("buyback_offer", 10000, 10000)], [check("battery", 2)], extras)
    assert [(line.label, line.percent) for line in est.lines] == [("Battery", 10), ("Imported model", 10)]
    assert est.final.min == 8100  # 10,000 × 0.9 × 0.9
    assert all(line.basis == "rule" for line in est.lines)


def test_one_screen_replacement_is_counted_once():
    est = run([record("buyback_offer", 10000, 10000)], [physical("screen", 3), check("touch", 3)])
    assert [line.label for line in est.lines] == ["Screen"]
    assert est.final.min == 7000


def test_body_uses_the_worst_part_only():
    est = run([record("buyback_offer", 10000, 10000)], [physical("back", 1, "o1"), physical("frame", 3, "o2")])
    assert [(line.label, line.percent) for line in est.lines] == [("Body and casing", 12)]


def test_shop_published_deduction_replaces_the_rule():
    recs = [record("buyback_offer", 10000, 10000), record("deduction", 2000, 2500, state="not_applicable", applies_to="obs-1")]
    est = run(recs, [physical("screen", 3)])
    assert est.lines[0].basis == "shop" and est.lines[0].percent is None
    assert (est.final.min, est.final.max) == (7500, 8000)


def test_gates_give_zero():
    base = [record("buyback_offer", 10000, 10000)]
    assert run(base, [check("account_lock", 4)]).status == "not_bought"
    assert run(base, power_failed=True).final.max == 0
    assert "safety" in run(base, safety=True).gate_reason


def test_total_deduction_is_capped():
    issues = [check("battery", 4), physical("screen", 4), physical("frame", 4, "o2"), check("microphone_camera", 4),
              check("charging", 4), check("ports", 4), check("sound", 3)]
    extras = DeviceExtras(parts_history="has_issue", parts={"logic_board": "unknown", "display": "unknown"})
    est = run([record("buyback_offer", 10000, 10000)], issues, extras)
    assert est.final.min == 2000
    assert any("capped" in n for n in est.notes)


def test_region_code_rules():
    assert buyback.region_code("MTP03TH/A") == "TH"
    assert buyback.region_code("mlpg3ll/a") == "LL"
    assert buyback.region_code("MTP03J/A") == "J"
    assert buyback.region_code("A2633") is None
    assert buyback.region_finding("MLPG3LL/A", "TH")[0] is True
    assert buyback.region_finding("MTP03ZP/A", "TH")[0] is False  # shared code: not clearly foreign
    assert buyback.region_finding("MTP03ZP/A", "US")[0] is True
    assert buyback.region_finding("MTP03QQ/A", "TH")[0] is False  # unknown code: no change
    assert buyback.region_finding("", "TH") is None


def test_region_rule_only_applies_to_iphones():
    android = ConfirmedIdentity(status="confirmed", brand="Samsung", model="Galaxy S24")
    est = run([record("buyback_offer", 10000, 10000)], extras=DeviceExtras(model_number="MLPG3LL/A"), identity=android)
    assert est.lines == []


def test_apple_parts_page_wins_over_3utools():
    base = [record("buyback_offer", 10000, 10000)]
    only_3u = run(base, extras=DeviceExtras(three_u={"battery": "not_normal", "rear_camera": "na"}))
    assert [(line.label, line.percent) for line in only_3u.lines] == [("Battery part", 2.5)]
    both = run(base, extras=DeviceExtras(parts_history="all_genuine", three_u={"battery": "not_normal"}))
    assert both.lines == [] and any("Apple's page is used" in n for n in both.notes)
    apple = run(base, extras=DeviceExtras(parts_history="has_issue", parts={"display": "unknown", "battery": "used"}))
    assert {(line.label, line.percent) for line in apple.lines} == {("Display part", 15), ("Battery part", 2.5)}


def test_os_support_lookup_and_user_answer():
    assert buyback.os_supported("mobile", IPHONE)[0] == "yes"
    old = ConfirmedIdentity(status="confirmed", brand="Apple", model="iPhone 8 Plus")
    assert buyback.os_supported("mobile", old)[0] == "no"
    assert buyback.os_supported("mobile", ConfirmedIdentity(status="confirmed", brand="Oppo", model="A5"))[0] == "unknown"
    est = run([record("buyback_offer", 10000, 10000)], identity=old)
    assert [(line.label, line.percent) for line in est.lines] == [("System updates ended", 10)]
    told = run([record("buyback_offer", 10000, 10000)], extras=DeviceExtras(os_supported="yes"), identity=old)
    assert told.lines == []


def test_launch_price_fallback_and_no_base():
    assert run([]).status == "no_base"
    est = run([], extras=DeviceExtras(launch_price=30000, release_year=2024))
    # Apple keeps 0.72 after 2 years; × 0.75 buyback ratio = 16,200 ± 10%
    assert (est.base.min, est.base.max) == (14580, 17820)
    assert any("launch price" in n for n in est.notes)


def test_learned_retention_is_used_for_brands_with_enough_data():
    assert buyback.learned_retention("Apple", 1) is None  # too few rows: Apple keeps the rule curve
    one, three, five = (buyback.learned_retention("Samsung", y) for y in (1, 3, 5))
    assert 0 < five < three < one < 1
    assert buyback.learned_retention("samsung", 0) == 1.0
    samsung = ConfirmedIdentity(status="confirmed", brand="Samsung", model="Galaxy A55")
    est = run([], extras=DeviceExtras(launch_price=10000, release_year=2025, os_supported="yes"), identity=samsung)
    assert est.base.min == round(10000 * one * 0.75 * 0.9)
    assert any("model trained" in n for n in est.notes)


def test_assessment_log_skips_mock_and_keeps_no_personal_data(configure, tmp_path, monkeypatch):
    from test_market_and_recommendations import snapshot

    from app.services import assessment_log, recommendations

    settings = configure()
    snap = snapshot(settings)
    snap.extras = DeviceExtras(model_number="MTP03TH/A")
    result = recommendations.recommend(snap)
    monkeypatch.setattr(assessment_log, "LOG_PATH", tmp_path / "log.jsonl")
    assert assessment_log.record(settings, snap, result) is False  # mock mode: simulated data is never logged
    assert not (tmp_path / "log.jsonl").exists()
    line = assessment_log.entry(snap, result)
    text = str(line)
    assert line["extras"]["region_code"] == "TH" and "model_number" not in line["extras"] and "MTP03TH" not in text and "Bangkok" not in text


def test_known_battery_health_is_priced_per_point_around_80():
    base = [record("buyback_offer", 20000, 20000)]
    low = run(base, [check("battery", 2)], battery=75)
    assert (low.final.min, low.final.max) == (19000, 19500)  # 5 points × 100–200 THB
    assert low.lines[0].percent is None and "5 points below 80%" in low.lines[0].detail
    high = run(base, battery=85)
    assert (high.final.min, high.final.max) == (20500, 21000)
    assert run(base, [check("battery", 1)], battery=80).lines == []


def test_battery_without_a_health_number_uses_the_level_table():
    est = run([record("buyback_offer", 10000, 10000)], [check("battery", 2)])
    assert est.lines[0].percent == 10


def test_shop_battery_deduction_replaces_the_per_point_rule_only_below_80():
    recs = [record("buyback_offer", 20000, 20000), record("deduction", 1500, 1500, applies_to="check:battery")]
    assert run(recs, [check("battery", 2)], battery=75).final.min == 18500
    assert run(recs, battery=90).final.max == 22000


def test_base_is_the_average_of_sites_as_a_round_number():
    recs = [record("buyback_offer", 9000, 9000, site="a.example"), record("buyback_offer", 11000, 11000, site="a.example"),
            record("buyback_offer", 13000, 13000, site="b.example"), record("buyback_offer", 14140, 14140, site="www.c.example")]
    est = run(recs)  # sites: 10,000, 13,000 and 14,140 → 12,380
    assert (est.base.min, est.base.max) == (12400, 12400)
    assert "3 sites" in est.base_source and not any("Only one site" in n for n in est.notes)
    assert any("Only one site" in n for n in run([record("buyback_offer", 9000, 9000)]).notes)
