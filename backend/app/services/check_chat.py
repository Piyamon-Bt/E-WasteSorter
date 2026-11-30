"""Chat with the AI about one functional check, so the user can describe details beyond Pass / Fail.

The AI asks one question at a time and ends with a summary (level on the shared 0–4 scale, the details the user
gave, possible causes). The user decides whether to apply it; the rules use the applied level and details,
never the AI's wording.
"""

from ..config import Settings
from ..providers import mock_provider, openai_provider
from ..schemas.functional import MAX_CHAT_TURNS, CheckChatRequest, CheckChatResult, CheckSummary
from .functional_checks import CHECKS, safety_state

MAX_QUICK_REPLIES = 5


class UnknownCheck(ValueError):
    pass


def chat(settings: Settings, assessment_id: str, req: CheckChatRequest, scenario: str | None) -> CheckChatResult:
    check = next((c for c in CHECKS[req.device_type] if c.id == req.check_id), None)
    if check is None:
        raise UnknownCheck(f"Unknown check “{req.check_id}”.")
    source = "simulated" if settings.is_mock else "live"
    model = mock_provider.MOCK_MODEL if settings.is_mock else settings.openai_model
    turn = sum(m.role == "assistant" for m in req.messages) + 1

    # Never chat about using a device with an open safety risk: its checks are stopped.
    if safety_state(req.observations, req.reviews).blocked:
        return CheckChatResult(reply="Checks are stopped for safety on this device, so there is nothing to ask.",
                               quick_replies=[], done=True, summary=None, turn=turn, source=source, model=model)
    if turn > MAX_CHAT_TURNS:
        return CheckChatResult(reply="This chat is complete.", quick_replies=[], done=True, summary=None,
                               turn=turn, source=source, model=model)

    final = req.finish or turn == MAX_CHAT_TURNS
    if settings.is_mock:
        reply, quick, summary = mock_provider.check_chat(req, check.id, turn, final)
    else:
        parsed = openai_provider.create().check_chat(assessment_id, req, check, final)
        reply, quick = parsed.reply, parsed.quick_replies
        summary = CheckSummary(**parsed.summary.model_dump()) if parsed.summary else None
        if summary is None and (final or parsed.done):
            summary = CheckSummary(suggested_level=None, details=[], likely_causes=[],
                                   explanation="The chat ended before the level was clear.", confidence="high")
    if summary is not None:
        summary = summary.model_copy(update={"details": [d[:200] for d in summary.details[:10]],
                                             "likely_causes": [c[:200] for c in summary.likely_causes[:5]]})
    done = summary is not None
    return CheckChatResult(
        reply=reply[:500],
        quick_replies=[] if done else [q[:80] for q in quick[:MAX_QUICK_REPLIES]],
        done=done, summary=summary, turn=turn, source=source, model=model,
    )
