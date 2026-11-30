"""AI follow-up questions for checks answered Fail, Unsure or Unable to test.

The AI only asks questions and suggests a level on the shared 0–4 scale. The user decides whether to
accept it, and the price rules use the accepted level, never the AI text.
"""

from ..config import Settings
from ..providers import mock_provider, openai_provider
from ..schemas.functional import (
    MAX_FOLLOW_UP_ROUNDS,
    CheckConclusion,
    CheckFollowUpRequest,
    CheckFollowUpResult,
    FollowUpQuestion,
)
from .functional_checks import CHECKS, safety_state

NEEDS_FOLLOW_UP = ("fail", "unsure", "unable")
MAX_QUESTIONS_PER_CHECK = 3
MAX_OPTIONS = 5


def targets(req: CheckFollowUpRequest) -> list[dict]:
    by_id = {c.id: c for c in CHECKS[req.device_type]}
    out = []
    for r in req.responses:
        c = by_id.get(r.check_id)
        if c and r.answer in NEEDS_FOLLOW_UP:
            out.append({"check_id": c.id, "label": c.label, "answer": r.answer, "user_level": r.level,
                        "note": r.note[:300], "anchors": {str(i): a for i, a in enumerate(c.anchors)}})
    return out


def follow_up(settings: Settings, assessment_id: str, req: CheckFollowUpRequest, scenario: str | None) -> CheckFollowUpResult:
    round_no = len(req.rounds) + 1
    found = targets(req)
    # Never ask about a device with an open safety risk: checks are stopped for it.
    if safety_state(req.observations, req.reviews).blocked:
        found = []
    source = "simulated" if settings.is_mock else "live"
    model = mock_provider.MOCK_MODEL if settings.is_mock else settings.openai_model
    if not found or len(req.rounds) > MAX_FOLLOW_UP_ROUNDS:
        return CheckFollowUpResult(round=round_no, questions=[], conclusions=[], done=True, source=source, model=model)

    if settings.is_mock:
        questions, conclusions = mock_provider.check_follow_up(req, found, round_no)
    else:
        parsed = openai_provider.create().check_follow_up(assessment_id, req, found, round_no)
        questions = [FollowUpQuestion(id=q.id, check_id=q.check_id, question=q.question, options=q.options) for q in parsed.questions]
        conclusions = [CheckConclusion(**c.model_dump()) for c in parsed.conclusions]

    allowed = {t["check_id"] for t in found}
    final_round = round_no > MAX_FOLLOW_UP_ROUNDS
    kept, per_check, seen = [], {}, set()
    for q in questions:
        if final_round or q.check_id not in allowed or q.id in seen or len(q.options) < 2:
            continue
        if per_check.get(q.check_id, 0) >= MAX_QUESTIONS_PER_CHECK:
            continue
        per_check[q.check_id] = per_check.get(q.check_id, 0) + 1
        seen.add(q.id)
        kept.append(q.model_copy(update={"question": q.question[:300], "options": [o[:120] for o in q.options[:MAX_OPTIONS]]}))
    conclusions = [c for c in conclusions if c.check_id in allowed]
    return CheckFollowUpResult(round=round_no, questions=kept, conclusions=conclusions, done=not kept,
                               source=source, model=model)
