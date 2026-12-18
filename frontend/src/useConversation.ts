import { useCallback, useRef, useState } from 'react'
import { ask, type Source } from './api'

export type AnswerStatus = 'searching' | 'answering' | 'done' | 'error' | 'stopped'

export interface Answer {
  id: number
  question: string
  sources: Source[]
  text: string
  status: AnswerStatus
  error: string
}

// Holds the list of answers, newest first. One question runs at a time.
export function useConversation() {
  const [answers, setAnswers] = useState<Answer[]>([])
  const abort = useRef<AbortController | null>(null)
  const nextId = useRef(1)

  const patch = useCallback((id: number, change: (a: Answer) => Partial<Answer>) => {
    setAnswers((list) => list.map((a) => (a.id === id ? { ...a, ...change(a) } : a)))
  }, [])

  const busy = answers.some((a) => a.status === 'searching' || a.status === 'answering')

  const start = useCallback(
    async (question: string) => {
      const id = nextId.current++
      const controller = new AbortController()
      abort.current = controller
      setAnswers((list) => [{ id, question, sources: [], text: '', status: 'searching', error: '' }, ...list])

      try {
        await ask(question, controller.signal, {
          onSources: (sources) => patch(id, () => ({ sources, status: 'answering' })),
          onToken: (t) => patch(id, (a) => ({ text: a.text + t })),
          onDone: () => patch(id, () => ({ status: 'done' })),
          onError: (message) => patch(id, () => ({ status: 'error', error: message })),
        })
      } catch (e) {
        if (e instanceof DOMException && e.name === 'AbortError') {
          patch(id, () => ({ status: 'stopped' }))
        } else {
          patch(id, () => ({ status: 'error', error: e instanceof Error ? e.message : 'The question failed.' }))
        }
      } finally {
        if (abort.current === controller) abort.current = null
      }
    },
    [patch],
  )

  const stop = useCallback(() => abort.current?.abort(), [])

  return { answers, busy, start, stop }
}
