import { useId, useRef, useState } from 'react'
import { NOTES_MAX, appendReference, rangeText, readMaterial, referenceText, type ImportedMaterial } from '../lib/materials'
import { inputClass } from '../lib/styles'
import { Button } from './Button'

type Props = {
  notes: string
  onAdd: (notes: string) => void
}

export function MaterialImport({ notes, onAdd }: Props) {
  const fileId = useId()
  const inputRef = useRef<HTMLInputElement>(null)
  const reading = useRef(false)
  const [materials, setMaterials] = useState<ImportedMaterial[]>([])
  const [progress, setProgress] = useState('')
  const [errors, setErrors] = useState<string[]>([])
  const [dragging, setDragging] = useState(false)
  const [notice, setNotice] = useState('')

  async function importFiles(files: File[]) {
    if (!files.length || reading.current) return
    reading.current = true
    setErrors([])
    setNotice('')
    const imported: ImportedMaterial[] = []
    const failed: string[] = []
    for (const [index, file] of files.entries()) {
      setProgress(`Reading ${index + 1} of ${files.length}: ${file.name}`)
      try {
        imported.push(await readMaterial(file))
      } catch (error) {
        failed.push(`${file.name}: ${error instanceof Error ? error.message : 'Could not read this file.'}`)
      }
    }
    setMaterials((previous) => [...previous, ...imported])
    setErrors(failed)
    setProgress('')
    reading.current = false
  }

  function addReference(reference: string, sourceName: string) {
    const combined = appendReference(notes, reference)
    if (combined.length > NOTES_MAX) return
    onAdd(combined)
    setNotice(`Added the selected text from ${sourceName} to your notes.`)
  }

  return (
    <section aria-labelledby={`${fileId}-heading`} className="space-y-4">
      <div>
        <h2 id={`${fileId}-heading`} className="text-base font-semibold text-[#173e3c]">Import references</h2>
        <p className="mt-1 text-sm text-slate-600">Choose the pages or sections you need for this lesson.</p>
      </div>
      <div
        className={`flex min-h-44 flex-col items-center justify-center gap-3 rounded-xl border border-dashed px-5 py-6 text-center transition-colors ${dragging ? 'border-[#0d746c] bg-[#d8eeea]' : 'border-[#b4c6be] bg-[#f4f8f5]'}`}
        onDragOver={(event) => {
          event.preventDefault()
          if (!progress) setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault()
          setDragging(false)
          void importFiles(Array.from(event.dataTransfer.files))
        }}
      >
        <span className="grid size-11 place-items-center rounded-xl bg-white text-[#166b63] shadow-sm" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" className="size-6">
            <path strokeLinecap="round" strokeLinejoin="round" d="M12 16V4m-4 4 4-4 4 4M4 16v4h16v-4" />
          </svg>
        </span>
        <div>
          <p className="font-medium text-[#173e3c]">Drop your study files here</p>
          <p className="mt-1 text-xs text-slate-600">PDF, DOCX, TXT or MD · up to 20 MB per file</p>
        </div>
        <input
          id={fileId}
          ref={inputRef}
          type="file"
          multiple
          accept=".pdf,.docx,.txt,.md"
          className="sr-only"
          tabIndex={-1}
          aria-label="Choose reference files"
          disabled={!!progress}
          onChange={(event) => {
            void importFiles(Array.from(event.target.files ?? []))
            event.target.value = ''
          }}
        />
        <Button variant="secondary" disabled={!!progress} onClick={() => inputRef.current?.click()}>
          {progress ? 'Reading files…' : 'Browse files'}
        </Button>
      </div>

      {progress && <p role="status" className="text-sm text-slate-600">{progress}</p>}
      {!!errors.length && (
        <ul role="alert" className="space-y-1 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
          {errors.map((error, index) => <li key={index} className="break-words">{error}</li>)}
        </ul>
      )}
      {materials.map((material) => (
        <MaterialCard
          key={material.id}
          material={material}
          notes={notes}
          onAdd={(reference) => addReference(reference, material.name)}
          onRemove={() => setMaterials((items) => items.filter((item) => item.id !== material.id))}
        />
      ))}
      {notice && <p role="status" className="rounded-lg bg-[#e7f3ec] p-3 text-sm text-[#173e3c]">{notice}</p>}
      <p className="text-xs leading-relaxed text-slate-600">
        Files are read on your device. Only the text you select and save becomes part of your lesson. It is sent to the configured AI provider when you generate a study pack.
      </p>
    </section>
  )
}

function MaterialCard({ material, notes, onAdd, onRemove }: {
  material: ImportedMaterial
  notes: string
  onAdd: (reference: string) => void
  onRemove: () => void
}) {
  const id = useId()
  const firstReadable = material.sections.findIndex(Boolean) + 1
  const [from, setFrom] = useState(firstReadable)
  const [to, setTo] = useState(firstReadable)
  const [preview, setPreview] = useState(() => rangeText(material, firstReadable, firstReadable))

  const location = material.kind === 'page' ? 'page' : 'section'
  const reference = referenceText(material, from, to, preview)
  const combinedLength = appendReference(notes, reference).length
  const tooLong = combinedLength > NOTES_MAX

  function updateRange(start: number, end: number) {
    setFrom(start)
    setTo(end)
    setPreview(rangeText(material, start, end))
  }

  return (
    <article className="space-y-3 rounded-xl border border-[#d9e1d9] bg-white p-4">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <p className="break-words font-semibold text-[#173e3c]">{material.name}</p>
          <p className="mt-1 text-xs text-slate-600">{material.sections.length} {location}{material.sections.length !== 1 ? 's' : ''}</p>
        </div>
        <Button variant="secondary" onClick={onRemove} aria-label={`Remove ${material.name} from import`}>Remove</Button>
      </div>
      {material.warning && <p className="text-xs text-amber-900">{material.warning}</p>}
      {material.sections.length > 1 && (
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="text-xs font-medium text-slate-700" htmlFor={`${id}-from`}>From {location}</label>
            <select
              id={`${id}-from`}
              className={`${inputClass} mt-1`}
              value={from}
              onChange={(event) => {
                const start = Number(event.target.value)
                updateRange(start, Math.max(start, to))
              }}
            >
              {material.sections.map((_, index) => <option key={index} value={index + 1}>{index + 1}</option>)}
            </select>
          </div>
          <div>
            <label className="text-xs font-medium text-slate-700" htmlFor={`${id}-to`}>To {location}</label>
            <select
              id={`${id}-to`}
              className={`${inputClass} mt-1`}
              value={to}
              onChange={(event) => updateRange(from, Number(event.target.value))}
            >
              {material.sections.map((_, index) => <option key={index} value={index + 1} disabled={index + 1 < from}>{index + 1}</option>)}
            </select>
          </div>
        </div>
      )}
      <label htmlFor={`${id}-preview`} className="block text-xs font-medium text-slate-700">Selected excerpt</label>
      <textarea
        id={`${id}-preview`}
        className={`${inputClass} resize-y text-sm leading-relaxed`}
        rows={5}
        value={preview}
        onChange={(event) => setPreview(event.target.value)}
        aria-label={`Selected excerpt from ${material.name}`}
        placeholder="This range has no readable text. Select a different page or section."
      />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className={`text-xs ${tooLong ? 'font-medium text-red-700' : 'text-slate-600'}`}>
          {combinedLength.toLocaleString()} / {NOTES_MAX.toLocaleString()} characters after adding
        </p>
        <Button disabled={tooLong || !preview.trim()} onClick={() => onAdd(reference)}>
          Add to notes
        </Button>
      </div>
      {tooLong && <p className="text-xs text-red-700">Choose fewer {location}s or shorten the selected excerpt in the preview to fit your lesson. Existing notes will be retained.</p>}
    </article>
  )
}
