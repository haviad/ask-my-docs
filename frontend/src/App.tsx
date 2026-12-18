import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { getConfig, listDocs, type AppConfig, type Doc } from './api'
import { AnswerCard } from './AnswerCard'
import { Documents } from './Documents'
import { ThemeToggle } from './ThemeToggle'
import { useConversation } from './useConversation'

export function App() {
  const [docs, setDocs] = useState<Doc[] | null>(null)
  const [loadError, setLoadError] = useState('')
  const [config, setConfig] = useState<AppConfig | null>(null)
  const [question, setQuestion] = useState('')
  const { answers, busy, start, stop } = useConversation()

  const refresh = useCallback(() => {
    listDocs().then(
      (d) => {
        setDocs(d)
        setLoadError('')
      },
      (e: unknown) => setLoadError(e instanceof Error ? e.message : 'Could not load documents.'),
    )
  }, [])

  useEffect(() => {
    refresh()
    getConfig().then(setConfig, () => undefined)
  }, [refresh])

  const noDocs = docs !== null && docs.length === 0
  const blocked = docs === null ? 'Waiting for the document list.' : noDocs ? 'Upload a document first.' : ''

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const q = question.trim()
    if (!q || busy || blocked) return
    setQuestion('')
    void start(q)
  }

  return (
    <>
      <header className="top frame">
        <div className="wrap">
          <h1>Ask My Docs</h1>
          <ThemeToggle />
        </div>
      </header>

      <main className="wrap">
        <aside>
          <Documents docs={docs} loadError={loadError} maxUploadMb={config?.maxUploadMb ?? null} onChanged={refresh} />
        </aside>

        <section className="chat" aria-label="Questions and answers">
          {config && !config.llmConfigured && (
            <p className="banner" role="status">
              The language model is not set up, so questions cannot be answered yet. Set the API key for provider{' '}
              <span className="mono">{config.llmProvider}</span> and restart the API.
            </p>
          )}

          <form className="ask" onSubmit={submit}>
            <label htmlFor="question">Question</label>
            <div className="ask-row">
              <input
                id="question"
                type="text"
                autoComplete="off"
                placeholder="Ask about your documents"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                aria-describedby={blocked ? 'ask-why' : undefined}
              />
              {busy ? (
                <button type="button" className="btn" onClick={stop}>
                  Stop
                </button>
              ) : (
                <button type="submit" className="btn btn-primary" disabled={question.trim() === '' || blocked !== ''}>
                  Ask
                </button>
              )}
            </div>
            {blocked && (
              <p id="ask-why" className="hint">
                {blocked}
              </p>
            )}
          </form>

          {answers.length === 0 ? (
            <p className="headline">Ask something. Every answer brings its receipts.</p>
          ) : (
            answers.map((a) => <AnswerCard key={a.id} answer={a} />)
          )}
        </section>
      </main>

      <footer className="wrap">
        {config
          ? `Answers by ${config.llmProvider}${config.llmModel ? ` (${config.llmModel})` : ''}. Search by ${config.embeddingModel}, on the server.`
          : 'Answers use only the passages that the search finds in your documents.'}
      </footer>
    </>
  )
}
