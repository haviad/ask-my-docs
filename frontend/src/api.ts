export interface Doc {
  id: number
  filename: string
  chunks: number
  createdAt: string
}

export interface Source {
  n: number
  chunkId: number
  filename: string
  page: number | null
  text: string
  score: number
}

export interface UploadResult {
  filename: string
  chunks?: number
  pages?: number
  error?: string
}

export interface AppConfig {
  llmProvider: string
  llmModel: string
  llmConfigured: boolean
  embeddingModel: string
  maxUploadMb: number
}

// Data from the server crosses a trust boundary, so check its shape before use.
const obj = (x: unknown): Record<string, unknown> => {
  if (typeof x !== 'object' || x === null) throw new Error('Expected an object')
  return x as Record<string, unknown>
}
const str = (x: unknown, name: string): string => {
  if (typeof x !== 'string') throw new Error(`Expected "${name}" to be text`)
  return x
}
const num = (x: unknown, name: string): number => {
  if (typeof x !== 'number') throw new Error(`Expected "${name}" to be a number`)
  return x
}

const parseDoc = (x: unknown): Doc => {
  const o = obj(x)
  return { id: num(o.id, 'id'), filename: str(o.filename, 'filename'), chunks: num(o.chunks, 'chunks'), createdAt: str(o.createdAt, 'createdAt') }
}

export const parseSource = (x: unknown): Source => {
  const o = obj(x)
  return {
    n: num(o.n, 'n'),
    chunkId: num(o.chunkId, 'chunkId'),
    filename: str(o.filename, 'filename'),
    page: o.page == null ? null : num(o.page, 'page'),
    text: str(o.text, 'text'),
    score: num(o.score, 'score'),
  }
}

async function request(path: string, init?: RequestInit): Promise<Response> {
  let res: Response
  try {
    res = await fetch(path, init)
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') throw e
    throw new Error('Cannot reach the server.')
  }
  if (!res.ok) throw new Error(await detailOf(res))
  return res
}

async function detailOf(res: Response): Promise<string> {
  try {
    const body = obj(await res.json())
    if (typeof body.detail === 'string') return body.detail
    if (Array.isArray(body.detail) && body.detail.length > 0) {
      const first = obj(body.detail[0])
      if (typeof first.msg === 'string') return first.msg
    }
  } catch {
    // The body was not JSON. Use the generic message.
  }
  return `The server answered ${res.status}.`
}

export async function listDocs(): Promise<Doc[]> {
  const data: unknown = await (await request('/api/documents')).json()
  if (!Array.isArray(data)) throw new Error('Unexpected response from the server.')
  return data.map(parseDoc)
}

export async function uploadDocs(files: File[]): Promise<UploadResult[]> {
  const form = new FormData()
  for (const f of files) form.append('files', f)
  const o = obj(await (await request('/api/documents', { method: 'POST', body: form })).json())
  if (!Array.isArray(o.results)) throw new Error('Unexpected response from the server.')
  return o.results.map((r): UploadResult => {
    const x = obj(r)
    return {
      filename: str(x.filename, 'filename'),
      chunks: typeof x.chunks === 'number' ? x.chunks : undefined,
      pages: typeof x.pages === 'number' ? x.pages : undefined,
      error: typeof x.error === 'string' ? x.error : undefined,
    }
  })
}

export async function deleteDoc(id: number): Promise<void> {
  await request(`/api/documents/${id}`, { method: 'DELETE' })
}

export async function getConfig(): Promise<AppConfig> {
  const o = obj(await (await request('/api/config')).json())
  return {
    llmProvider: str(o.llmProvider, 'llmProvider'),
    llmModel: str(o.llmModel, 'llmModel'),
    llmConfigured: o.llmConfigured === true,
    embeddingModel: str(o.embeddingModel, 'embeddingModel'),
    maxUploadMb: num(o.maxUploadMb, 'maxUploadMb'),
  }
}

export interface AskHandlers {
  onSources: (sources: Source[]) => void
  onToken: (text: string) => void
  onDone: () => void
  onError: (message: string) => void
}

/** One parsed Server-Sent Event frame. */
export interface Frame {
  event: string
  data: string
}

/** Split a growing text buffer into complete SSE frames. Returns the frames and the unfinished rest. */
export function splitFrames(buffer: string): { frames: Frame[]; rest: string } {
  const parts = buffer.split(/\r?\n\r?\n/)
  const rest = parts.pop() ?? ''
  const frames: Frame[] = []
  for (const part of parts) {
    let event = 'message'
    const data: string[] = []
    for (const line of part.split(/\r?\n/)) {
      if (line.startsWith('event:')) event = line.slice(6).trim()
      else if (line.startsWith('data:')) data.push(line.slice(5).replace(/^ /, ''))
    }
    if (data.length > 0) frames.push({ event, data: data.join('\n') })
  }
  return { frames, rest }
}

/**
 * Ask a question and stream the answer. EventSource cannot send a POST body, so this reads
 * the response stream by hand. Abort the signal to stop.
 */
export async function ask(question: string, signal: AbortSignal, h: AskHandlers): Promise<void> {
  const res = await request('/api/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
    signal,
  })
  if (!res.body) throw new Error('The browser cannot read streamed responses.')

  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  let finished = false
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += value
    const { frames, rest } = splitFrames(buffer)
    buffer = rest
    for (const f of frames) {
      const data = obj(JSON.parse(f.data))
      if (f.event === 'sources') {
        if (!Array.isArray(data.sources)) throw new Error('Unexpected sources from the server.')
        h.onSources(data.sources.map(parseSource))
      } else if (f.event === 'token') {
        h.onToken(str(data.text, 'text'))
      } else if (f.event === 'done') {
        finished = true
        h.onDone()
      } else if (f.event === 'error') {
        finished = true
        h.onError(str(data.message, 'message'))
      }
    }
  }
  if (!finished) h.onError('The answer stopped early. Try again.')
}
