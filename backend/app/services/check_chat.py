"""Chat about one functional check, run locally: no AI provider and no cost.

Scripted questions (services/standards.py CHAT_SCRIPTS) are asked one at a time. A tapped answer maps
straight to a level. A typed answer is read by the local text model (services/text_model.py); if it is
unclear, the level stays unknown and the user picks it from the level guide. The summary is applied only
when the user accepts it.
"""

from ..schemas.functional import MAX_CHAT_TURNS, CheckChatRequest, CheckChatResult, CheckSummary
from ..schemas.standards import ScriptQuestion
from . import text_model
from .functional_checks import CHECKS, safety_state
from .recommendations import CHECK_NEEDS, SCENARIOS
from .standards import CHAT_SCRIPTS, CHECK_SCALE


class UnknownCheck(ValueError):
    pass


def _questions(check_id: str, answer: str | None) -> list[ScriptQuestion]:
    script = CHAT_SCRIPTS[check_id]
    # After a Pass, one question about small flaws is enough.
    return script[:1] if answer == "pass" else script[: MAX_CHAT_TURNS - 1]


def _read(question: ScriptQuestion, reply: str, anchors: list[str]):
    """(level or None, how it was read, cause) for one user reply."""
    for option in question.options:
        if option.text.casefold() == reply.strip().casefold():
            return (option.level if question.role == "level" else None), "tap", option.cause
    if question.role == "context":
        return None, "text", None
    examples = [(o.text, o.level) for o in question.options] + [(a, i) for i, a in enumerate(anchors)]
    level, _ = text_model.classify(reply, examples)
    return level, "text" if level is not None else "unclear", None


def chat(req: CheckChatRequest) -> CheckChatResult:
    check = next((c for c in CHECKS[req.device_type] if c.id == req.check_id), None)
    if check is None or check.id not in CHAT_SCRIPTS:
        raise UnknownCheck(f"Unknown check “{req.check_id}”.")
    asked = sum(m.role == "assistant" for m in req.messages)
    turn = asked + 1

    def result(reply, quick=(), summary=None):
        return CheckChatResult(reply=reply, quick_replies=list(quick), done=summary is not None or not quick,
                               summary=summary, turn=turn, source="local", model=None)

    if safety_state(req.observations, req.reviews).blocked:
        return result("Checks are stopped for safety on this device, so there is nothing to ask.")

    questions = _questions(check.id, req.answer)
    replies = [m.text for m in req.messages if m.role == "user"]
    if not req.finish and asked < len(questions) and len(replies) >= asked:
        q = questions[asked]
        return result(q.question, [o.text for o in q.options])

    levels, details, causes, ways = [], [], [], set()
    for q, reply in zip(questions, replies):
        level, way, cause = _read(q, reply, check.anchors)
        ways.add(way)
        if level is not None:
            levels.append(level)
        details.append(f"{q.question.rstrip('?')}: {reply.strip()}"[:200])
        if cause:
            causes.append(cause)
    suggested = max(levels) if levels else None
    if suggested and check.id in CHECK_NEEDS and not causes:
        causes = [SCENARIOS[s][0] for s in CHECK_NEEDS[check.id][1]]
    if suggested is None and "unclear" in ways:
        explanation = "We couldn't tell the level from your words. Please pick it yourself in the level guide."
    elif suggested is None:
        explanation = "Not enough answers to suggest a level."
    else:
        explanation = f"Based on your answers: {CHECK_SCALE[check.id].anchors[suggested]}"
    confidence = "low" if "unclear" in ways else "medium" if "text" in ways else "high"
    summary = CheckSummary(suggested_level=suggested, details=details[:10], likely_causes=causes[:5],
                           explanation=explanation, confidence=confidence)
    return result("Thanks, here is what I noted.", summary=summary)
