import { Check, Loader2, MessageCircle, SendHorizontal, Sparkles } from 'lucide-react'
import { useState } from 'react'
import { levelNames, levelTone } from '../../content/labels'
import { useAssessment } from '../../state/AssessmentContext'
import { idleChat } from '../../state/assessmentReducer'
import type { CheckDefinition } from '../../types/api'
import { Button } from '../ui/Button'
import { StatusPill } from '../ui/StatusPill'

const MAX_TURNS = 4

/**
 * A short chat with the AI about one check: one question at a time, quick replies or free text,
 * then a summary (level, what you said, possible causes) that the user chooses to apply.
 */
export function CheckChat({ check }: { check: CheckDefinition }) {
  const { state, actions } = useAssessment()
  const chat = state.checkChats[check.id] ?? idleChat
  const answer = state.checkAnswers[check.id]
  const [draft, setDraft] = useState('')
  const busy = chat.status === 'processing'
  const started = chat.messages.length > 0 || busy
  const hasProblem = answer?.answer === 'fail' || answer?.answer === 'unsure' || answer?.answer === 'unable'
  const aiTurns = chat.messages.filter((m) => m.role === 'assistant').length
  const userTurns = chat.messages.filter((m) => m.role === 'user').length
  const applied =
    !!chat.summary && answer?.details === chat.summary.details && (chat.summary.suggested_level === null || answer?.level === chat.summary.suggested_level)

  function send(text: string) {
    const t = text.trim()
    if (!t || busy) return
    actions.sendChat(check.id, t)
    setDraft('')
  }

  if (!started) {
    return hasProblem ? (
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-faint p-4">
        <p className="flex items-start gap-2 text-[14px] text-ink">
          <MessageCircle aria-hidden className="mt-0.5 size-4 shrink-0 text-accent" />
          Tell the AI what happens — a few quick questions make the level and price more accurate.
        </p>
        <Button variant="secondary" onClick={() => actions.sendChat(check.id, null)}>
          <Sparkles aria-hidden className="size-4" /> Tell the AI more
        </Button>
      </div>
    ) : answer?.answer === 'pass' ? (
      <Button variant="quiet" className="-ml-3" onClick={() => actions.sendChat(check.id, null)}>
        <MessageCircle aria-hidden className="size-4" /> Any small issues? Tell the AI
      </Button>
    ) : null
  }

  return (
    <section aria-label={`Chat about ${check.label}`} className="space-y-3 rounded-lg border border-line p-4">
      <p className="flex items-center justify-between gap-2 text-[13px] text-muted">
        <span className="flex items-center gap-1.5">
          <Sparkles aria-hidden className="size-3.5 text-accent" /> Chat about {check.label.toLowerCase()}
          {chat.source === 'simulated' && ' · simulated'}
        </span>
        {!chat.done && <span>Question {Math.min(aiTurns + (busy ? 1 : 0), MAX_TURNS)} of up to {MAX_TURNS}</span>}
      </p>

      <ol className="space-y-2" aria-live="polite">
        {chat.messages.map((m, i) => (
          <li key={i} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <span
              className={`max-w-[85%] rounded-2xl px-3.5 py-2 text-[14px] ${
                m.role === 'user' ? 'rounded-br-sm bg-ink text-white' : 'rounded-bl-sm bg-faint text-ink'
              }`}
            >
              {m.text}
            </span>
          </li>
        ))}
        {busy && (
          <li className="flex">
            <span className="flex items-center gap-2 rounded-2xl rounded-bl-sm bg-faint px-3.5 py-2 text-[14px] text-muted">
              <Loader2 aria-hidden className="size-3.5 animate-spin motion-reduce:animate-none" /> Thinking…
            </span>
          </li>
        )}
      </ol>

      {!chat.done && !busy && chat.quickReplies.length > 0 && (
        <div className="flex flex-wrap gap-1.5" aria-label="Quick replies">
          {chat.quickReplies.map((q) => (
            <button
              key={q}
              type="button"
              onClick={() => send(q)}
              className="min-h-9 rounded-full border border-line bg-white px-3 text-[13px] text-ink transition-colors hover:border-ink"
            >
              {q}
            </button>
          ))}
        </div>
      )}

      {!chat.done && (
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            send(draft)
          }}
        >
          <input
            value={draft}
            maxLength={500}
            disabled={busy}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="Or type in your own words…"
            aria-label={`Your answer about ${check.label}`}
            className="min-h-11 min-w-0 flex-1 rounded-full border border-line px-4 text-[14px] text-ink"
          />
          <button
            type="submit"
            disabled={busy || !draft.trim()}
            aria-label="Send"
            className="flex size-11 shrink-0 items-center justify-center rounded-full bg-ink text-white disabled:opacity-40"
          >
            <SendHorizontal aria-hidden className="size-4" />
          </button>
        </form>
      )}
      {!chat.done && userTurns > 0 && !busy && (
        <Button variant="quiet" className="-ml-3" onClick={() => actions.sendChat(check.id, null, true)}>
          That’s all — summarise
        </Button>
      )}

      {chat.summary && (
        <div className="space-y-2 rounded-md bg-faint p-4 text-[14px]">
          <p className="flex flex-wrap items-center gap-2 font-medium text-ink">
            Summary
            {chat.summary.suggested_level !== null ? (
              <StatusPill tone={levelTone(chat.summary.suggested_level)}>
                Level {chat.summary.suggested_level} · {levelNames[chat.summary.suggested_level]}
              </StatusPill>
            ) : (
              <StatusPill tone="neutral">Level not clear</StatusPill>
            )}
          </p>
          {chat.summary.suggested_level !== null && <p className="text-muted">{check.anchors[chat.summary.suggested_level]}</p>}
          {chat.summary.details.length > 0 && (
            <ul className="space-y-0.5 text-ink">
              {chat.summary.details.map((d) => (
                <li key={d} className="flex gap-2">
                  <Check aria-hidden className="mt-0.5 size-3.5 shrink-0 text-muted" /> {d}
                </li>
              ))}
            </ul>
          )}
          {chat.summary.likely_causes.length > 0 && (
            <p className="text-muted">Possible causes (not a diagnosis): {chat.summary.likely_causes.join('; ')}</p>
          )}
          <Button className="mt-1" disabled={applied} onClick={() => actions.applyChatSummary(check.id)}>
            {applied ? 'Added to your results' : 'Use this in my results'}
          </Button>
        </div>
      )}

      {chat.status === 'failed' && (
        <p role="alert" className="text-[14px] text-danger">
          {chat.error}
        </p>
      )}
    </section>
  )
}
