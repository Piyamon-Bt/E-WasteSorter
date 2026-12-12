"""Chat about one functional check, run locally: no AI provider and no cost.

Scripted questions (services/standards.py CHAT_SCRIPTS) are asked one at a time. A tapped answer maps
straight to a level. A typed answer is read by the local text model (services/text_model.py). When the
user asks a question back ("how do I check it?") the chat explains how to do the check and asks again;
when a typed answer is unclear it asks again with the choices. After that the level stays unknown and
the user picks it from the level guide. The summary is applied only when the user accepts it.
"""

import re

from ..schemas.functional import MAX_CHAT_MESSAGES, MAX_CHAT_TURNS, CheckChatRequest, CheckChatResult, CheckSummary
from ..schemas.standards import ScriptQuestion
from . import text_model
from .functional_checks import CHECKS, safety_state
from .recommendations import CHECK_NEEDS, SCENARIOS
from .standards import CHAT_SCRIPTS, CHECK_SCALE


class UnknownCheck(ValueError):
    pass


MAX_REASKS = 2  # per question: after this the chat moves on instead of looping

_ASKING = re.compile(
    r"\?|^\s*(how|what|where|why|which|when|can i|do i|should i|is it|help)\b"
    r"|ยังไง|อย่างไร|ทำไง|คืออะไร|ตรงไหน|ที่ไหน|หมายถึง|ไม่เข้าใจ|ไม่รู้วิธี", re.IGNORECASE)


def _is_asking(reply: str) -> bool:
    """The user asked something back instead of answering."""
    return bool(_ASKING.search(reply))


def _questions(check_id: str, answer: str | None) -> list[ScriptQuestion]:
    script = CHAT_SCRIPTS[check_id][: MAX_CHAT_TURNS - 1]
    # After a Pass there is no fault to explain, so only the questions that set a level are asked.
    return [q for q in script if q.role == "level"] if answer == "pass" else script


def _replies_to(question: ScriptQuestion, messages) -> list[str]:
    """Every user reply given right after the chat asked this question (first ask and re-asks)."""
    out, current = [], None
    for m in messages:
        if m.role == "assistant":
            current = m.text
        elif current is not None and question.question in current:
            out.append(m.text)
    return out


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
    out_of_room = asked >= MAX_CHAT_TURNS + 3 or len(req.messages) + 2 > MAX_CHAT_MESSAGES
    levels, details, causes, ways = [], [], [], set()
    for q in questions:
        replies = _replies_to(q, req.messages)
        options = [o.text for o in q.options]
        can_ask = not req.finish and not out_of_room
        if not replies:
            if can_ask:
                return result(q.question, options)
            continue
        reply = replies[-1]
        tapped = any(o.text.casefold() == reply.strip().casefold() for o in q.options)
        level, way, cause = _read(q, reply, check.anchors)
        if not tapped and _is_asking(reply):
            if can_ask and len(replies) <= MAX_REASKS:
                return result(f"Here is how to check: {check.instructions} Then tell me: {q.question}", options)
            continue  # still a question, not an answer: leave it out of the notes
        if way == "unclear" and can_ask and len(replies) <= MAX_REASKS:
            return result(f"I couldn't tell from that. Which of these is closest? {q.question}", options)
        if way == "text" and level is not None and level >= 3:
            # Typed words read as a major or severe fault are never taken on trust: the user confirms with a tap.
            if can_ask and len(replies) <= MAX_REASKS:
                return result(f"I read that as “{CHECK_SCALE[check.id].anchors[level].rstrip('.')}”. "
                              f"Tap the answer that matches to confirm. {q.question}", options)
            level, way = None, "unconfirmed"
        ways.add(way)
        if level is not None:
            levels.append(level)
        details.append(f"{q.question.rstrip('?')}: {reply.strip()}"[:200])
        if cause:
            causes.append(cause)
    suggested = max(levels) if levels and "unconfirmed" not in ways else None
    if suggested and check.id in CHECK_NEEDS and not causes:
        causes = [SCENARIOS[s][0] for s in CHECK_NEEDS[check.id][1]]
    if "unconfirmed" in ways:
        explanation = ("What you typed sounds like a serious fault, but it was not confirmed. It is recorded as needing "
                       "confirmation: pick the level yourself in the level guide.")
    elif suggested is None and "unclear" in ways:
        explanation = "We couldn't tell the level from your words. Please pick it yourself in the level guide."
    elif suggested is None:
        explanation = "Not enough answers to suggest a level."
    else:
        explanation = f"Based on your answers: {CHECK_SCALE[check.id].anchors[suggested]}"
    confidence = "low" if "unclear" in ways or "unconfirmed" in ways else "medium" if "text" in ways else "high"
    summary = CheckSummary(suggested_level=suggested, details=details[:10], likely_causes=causes[:5],
                           explanation=explanation, confidence=confidence)
    return result("Thanks, here is what I noted.", summary=summary)
