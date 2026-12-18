import { Fragment, useMemo, useState } from 'react'
import type { Source } from './api'
import type { Answer } from './useConversation'

// Numbers like [1] or [2][3] in the answer point to numbered source cards.
const CITE = /\[(\d+)\]/g

function citedNumbers(text: string): Set<number> {
  return new Set([...text.matchAll(CITE)].map((m) => Number(m[1])))
}

export function AnswerCard({ answer }: { answer: Answer }) {
  const [active, setActive] = useState<number | null>(null)
  const sources = answer.sources
  const cited = useMemo(() => citedNumbers(answer.text), [answer.text])
  const known = new Set(sources.map((s) => s.n))
  const citedSources = sources.filter((s) => cited.has(s.n))
  const otherSources = sources.filter((s) => !cited.has(s.n))
  const finished = answer.status === 'done' || answer.status === 'stopped' || answer.status === 'error'

  return (
    <article className="frame answer" aria-labelledby={`q-${answer.id}`}>
      <h3 id={`q-${answer.id}`}>{answer.question}</h3>

      {answer.status === 'searching' && (
        <p className="muted" role="status">
          Searching your documents…
        </p>
      )}

      {answer.text && (
        <p className="answer-text" aria-live={answer.status === 'answering' ? 'off' : undefined}>
          {renderWithCites(answer.text, known, answer.id, setActive)}
        </p>
      )}

      {answer.status === 'answering' && !answer.text && (
        <p className="muted" role="status">
          Writing the answer…
        </p>
      )}
      {answer.status === 'stopped' && <p className="muted">Stopped.</p>}
      {answer.status === 'error' && (
        <p className="form-error" role="alert">
          {answer.error}
        </p>
      )}

      {citedSources.length > 0 && (
        <>
          <h4>Sources cited</h4>
          <div className="cards">
            {citedSources.map((s) => (
              <SourceCard key={s.chunkId} source={s} answerId={answer.id} active={active === s.n} cited />
            ))}
          </div>
        </>
      )}

      {otherSources.length > 0 && (
        <details className="others" open={finished && citedSources.length === 0 && answer.status === 'done'}>
          <summary>
            {citedSources.length === 0 ? 'Closest passages' : 'Other retrieved passages'} (not cited){' '}
            <span className="mono">{otherSources.length}</span>
          </summary>
          <div className="cards">
            {otherSources.map((s) => (
              <SourceCard key={s.chunkId} source={s} answerId={answer.id} active={active === s.n} cited={false} />
            ))}
          </div>
        </details>
      )}
    </article>
  )
}

function renderWithCites(text: string, known: Set<number>, answerId: number, setActive: (n: number | null) => void) {
  const out: React.ReactNode[] = []
  let last = 0
  for (const m of text.matchAll(CITE)) {
    const n = Number(m[1])
    const at = m.index ?? 0
    out.push(<Fragment key={`t${at}`}>{text.slice(last, at)}</Fragment>)
    out.push(
      known.has(n) ? (
        <a
          key={`c${at}`}
          className="cite"
          href={`#src-${answerId}-${n}`}
          aria-label={`Source ${n}`}
          onMouseEnter={() => setActive(n)}
          onMouseLeave={() => setActive(null)}
          onFocus={() => setActive(n)}
          onBlur={() => setActive(null)}
        >
          {n}
        </a>
      ) : (
        <Fragment key={`c${at}`}>{m[0]}</Fragment>
      ),
    )
    last = at + m[0].length
  }
  out.push(<Fragment key="end">{text.slice(last)}</Fragment>)
  return out
}

// Source files are often hard-wrapped. Join wrapped lines, but keep paragraphs, list items, and headings apart.
const tidy = (text: string) => text.replace(/\n(?!\n|\s*[-*+] |\s*\d+\. |#)/g, ' ')

function SourceCard({ source: s, answerId, active, cited }: { source: Source; answerId: number; active: boolean; cited: boolean }) {
  const [open, setOpen] = useState(false)
  const long = s.text.length > 320
  return (
    <section
      id={`src-${answerId}-${s.n}`}
      className={`card${cited ? ' card-cited' : ''}${active ? ' card-active' : ''}`}
      aria-label={`Source ${s.n}: ${s.filename}`}
    >
      <header>
        <span className="cite-no">{s.n}</span>
        <span className="mono card-file">{s.filename}</span>
        {s.page !== null && <span className="mono muted">page {s.page}</span>}
        <span className="mono muted" title="Cosine similarity between the question and this passage">
          {s.score.toFixed(2)}
        </span>
      </header>
      <p className={open || !long ? '' : 'clamp'}>{tidy(s.text)}</p>
      {long && (
        <button type="button" className="link" aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? 'Show less' : 'Show full passage'}
        </button>
      )}
    </section>
  )
}
