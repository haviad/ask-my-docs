import { useRef, useState } from 'react'
import { deleteDoc, uploadDocs, type Doc, type UploadResult } from './api'

interface Props {
  docs: Doc[] | null
  loadError: string
  maxUploadMb: number | null
  onChanged: () => void
}

export function Documents({ docs, loadError, maxUploadMb, onChanged }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [results, setResults] = useState<UploadResult[]>([])
  const [error, setError] = useState('')

  const upload = async (files: FileList | null) => {
    if (!files || files.length === 0) return
    setBusy(true)
    setError('')
    setResults([])
    try {
      setResults(await uploadDocs([...files]))
      onChanged()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'The upload failed.')
    } finally {
      setBusy(false)
      if (input.current) input.current.value = ''
    }
  }

  const remove = async (d: Doc) => {
    setError('')
    try {
      await deleteDoc(d.id)
      onChanged()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not remove the document.')
    }
  }

  return (
    <section className="frame panel" aria-labelledby="docs-h">
      <h2 id="docs-h">Documents</h2>

      <div className="upload">
        <input
          ref={input}
          id="files"
          type="file"
          className="file-input"
          multiple
          accept=".pdf,.md,.markdown,application/pdf,text/markdown"
          disabled={busy}
          onChange={(e) => void upload(e.target.files)}
        />
        <label htmlFor="files" className="btn btn-primary">
          {busy ? 'Reading and indexing…' : 'Upload PDF or markdown'}
        </label>
        {maxUploadMb !== null && <p className="hint">Up to {maxUploadMb} MB for each file.</p>}
      </div>

      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      {results.length > 0 && (
        <ul className="results" role="status">
          {results.map((r, i) => (
            <li key={i} className={r.error ? 'bad' : ''}>
              <span className="mono">{r.filename || '(no name)'}</span>
              {': '}
              {r.error ?? `${r.chunks} chunks from ${r.pages} ${r.pages === 1 ? 'page' : 'pages'}`}
            </li>
          ))}
        </ul>
      )}

      {loadError ? (
        <div className="note" role="alert">
          <p>Cannot load the file list. {loadError}</p>
          <button type="button" className="btn btn-quiet" onClick={onChanged}>
            Retry
          </button>
        </div>
      ) : docs === null ? (
        <p className="note" role="status">
          Loading documents…
        </p>
      ) : docs.length === 0 ? (
        <p className="note">No documents yet. Upload a PDF or markdown file to start.</p>
      ) : (
        <ul className="docs">
          {docs.map((d) => (
            <li key={d.id}>
              <div>
                <span className="mono doc-name">{d.filename}</span>
                <span className="hint">
                  {d.chunks} {d.chunks === 1 ? 'chunk' : 'chunks'}
                </span>
              </div>
              <button type="button" className="btn btn-quiet" onClick={() => void remove(d)} aria-label={`Remove ${d.filename}`}>
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
