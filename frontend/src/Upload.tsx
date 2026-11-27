import { useState } from 'react'
import { DuplicateError, uploadInvoice } from './api'

/** Pick one or more invoices and upload them one at a time (keeps within the model's rate limit). */
export default function Upload({ onUploaded }: { onUploaded: () => void }) {
  const [files, setFiles] = useState<File[]>([])
  const [progress, setProgress] = useState<string | null>(null)
  const [errors, setErrors] = useState<string[]>([])

  async function upload() {
    setErrors([])
    for (const [i, file] of files.entries()) {
      setProgress(`Reading ${i + 1} of ${files.length}: ${file.name}…`)
      try {
        try {
          await uploadInvoice(file)
        } catch (e) {
          if (!(e instanceof DuplicateError)) throw e
          const when = new Date(e.earlier.created_at).toLocaleString()
          if (!window.confirm(`${file.name} is the same file as ${e.earlier.filename}, uploaded ${when}. Upload it again anyway?`)) {
            setErrors((prev) => [...prev, `${file.name}: skipped, already uploaded as ${e.earlier.filename}`])
            continue
          }
          await uploadInvoice(file, true)
        }
      } catch (e) {
        setErrors((prev) => [...prev, `${file.name}: ${(e as Error).message}`])
      }
      onUploaded()
    }
    setProgress(null)
    setFiles([])
  }

  return (
    <section className="card" aria-labelledby="upload-heading">
      <h2 id="upload-heading">Upload invoices</h2>
      <form
        className="inline"
        onSubmit={(e) => {
          e.preventDefault()
          const form = e.currentTarget
          void upload().then(() => form.reset()) // clear the picker so the same file can be chosen again
        }}
      >
        <label htmlFor="files">PDF or image files (JPG, PNG)</label>
        <input
          id="files"
          type="file"
          multiple
          accept=".pdf,image/*"
          disabled={progress !== null}
          onChange={(e) => setFiles(Array.from(e.target.files ?? []))}
        />
        <button type="submit" disabled={files.length === 0 || progress !== null}>
          {files.length > 1 ? `Upload ${files.length} files` : 'Upload'}
        </button>
      </form>
      <p role="status" aria-live="polite">
        {progress}
      </p>
      {errors.length > 0 && (
        <ul className="errors" role="alert">
          {errors.map((msg) => (
            <li key={msg}>{msg}</li>
          ))}
        </ul>
      )}
    </section>
  )
}
