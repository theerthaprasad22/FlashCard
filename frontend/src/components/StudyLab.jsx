import { useEffect, useRef, useState } from 'react'
import api from '../api/axios'
import './StudyLab.css'

const PROMPTS = ['What are the key ideas?', 'Explain a difficult concept with an example.']
const AI_TIMEOUT = 90_000

function errorMessage(error, fallback) {
  const message = error.response?.data?.message
  if (typeof message === 'string') return message
  if (error.code === 'ECONNABORTED') return 'The AI took too long to respond. Try again.'
  return fallback
}

export default function StudyLab({ deckId, active }) {
  const [view, setView] = useState('tutor')
  const [threads, setThreads] = useState({ tutor: [], practice: [] })
  const [draft, setDraft] = useState('')
  const [pending, setPending] = useState(false)
  const [chatError, setChatError] = useState('')
  const [notesData, setNotesData] = useState(null)
  const [notesBusy, setNotesBusy] = useState(false)
  const [notesError, setNotesError] = useState('')
  const transcript = useRef(null)
  const endpoint = `/api/decks/${deckId}`
  const messages = threads[view]
  const notes = notesData?.notes
  const source = notesData?.source

  useEffect(() => {
    if (!active || notesData) return
    const controller = new AbortController()
    api.get(`${endpoint}/study-notes`, { signal: controller.signal, timeout: 10_000 })
      .then(({ data }) => setNotesData(data))
      .catch(error => {
        if (!controller.signal.aborted) {
          setNotesError(errorMessage(error, 'Could not load saved notes.'))
        }
      })
    return () => controller.abort()
  }, [active, endpoint, notesData])

  useEffect(() => {
    const log = transcript.current
    if (active && log) log.scrollTop = log.scrollHeight
  }, [active, messages, pending])

  async function send(text) {
    const message = text.trim()
    if (!message || pending) return

    const next = [...messages, { role: 'user', text: message }]
    setThreads(current => ({ ...current, [view]: next }))
    setDraft('')
    setChatError('')
    setPending(true)
    try {
      const { data } = await api.post(`${endpoint}/study-chat`, {
        message,
        history: messages.slice(-8).map(turn => ({ ...turn, text: turn.text.slice(0, 8000) })),
        mode: view,
      }, { timeout: AI_TIMEOUT })
      setThreads(current => ({ ...current, [view]: [...next, { role: 'assistant', text: data.answer }] }))
    } catch (error) {
      setThreads(current => ({ ...current, [view]: messages }))
      setDraft(message)
      setChatError(errorMessage(error, 'Could not reach the tutor. Try sending your message again.'))
    } finally {
      setPending(false)
    }
  }

  async function generateNotes() {
    setNotesError('')
    setNotesBusy(true)
    try {
      const { data } = await api.post(`${endpoint}/study-notes`, null, { timeout: AI_TIMEOUT })
      setNotesData(data)
    } catch (error) {
      setNotesError(errorMessage(error, 'Could not generate notes. Please try again.'))
    } finally {
      setNotesBusy(false)
    }
  }

  function downloadNotes() {
    const url = URL.createObjectURL(new Blob([notes], { type: 'text/plain;charset=utf-8' }))
    const link = document.createElement('a')
    link.href = url
    link.download = 'flashcard-revision-notes.txt'
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  function changeView(nextView) {
    setView(nextView)
    setDraft('')
    setChatError('')
  }

  return (
    <section className="study-lab" hidden={!active} aria-labelledby="study-lab-title">
      <header className="study-lab-header">
        <span className="study-lab-icon" aria-hidden="true">✦</span>
        <div>
          <h2 id="study-lab-title">Study Lab</h2>
          <p>Ask about your material, practise recall, or make revision notes.</p>
        </div>
      </header>

      <div className="study-lab-body">
        <div className="study-lab-toolbar">
          <div className="study-lab-modes" role="group" aria-label="Study mode">
            {[
              ['tutor', 'AI Tutor'],
              ['practice', 'Practice'],
              ['notes', 'Revision Notes'],
            ].map(([key, label]) => (
              <button key={key} type="button" aria-pressed={view === key} disabled={pending}
                onClick={() => changeView(key)}>
                {label}
              </button>
            ))}
          </div>
          {source && (
            <span className="study-lab-source">
              {source === 'pdf' ? 'Source: PDF text' : 'Source: deck flashcards'}
            </span>
          )}
        </div>

        {view === 'notes' ? (
          <div className="study-lab-notes">
            <h3>{source === 'pdf' ? 'PDF summary' : 'Revision notes'}</h3>
            {notes ? (
              <>
                <p className="study-lab-note-text">{notes}</p>
                <button type="button" className="btn btn-secondary" onClick={downloadNotes}>Download notes</button>
              </>
            ) : (
              <>
                <p>Get a saved overview, key concepts, and questions to check your understanding.</p>
                <button type="button" className="btn btn-primary" disabled={notesBusy || (!notesData && !notesError)}
                  onClick={generateNotes}>
                  {notesBusy ? 'Generating notes…' : !notesData && !notesError ? 'Checking saved notes…' : 'Generate notes'}
                </button>
              </>
            )}
            {notesError && <p className="study-lab-error" role="alert">{notesError}</p>}
          </div>
        ) : (
          <>
            {messages.length === 0 && (
              <div className="study-lab-intro">
                <h3>{view === 'practice' ? 'Test your recall' : 'What would you like to understand?'}</h3>
                {view === 'practice' && <p>Answer one question at a time and get feedback as you go.</p>}
                <div className="study-lab-prompts">
                  {view === 'practice' ? (
                    <button type="button" className="btn btn-secondary" onClick={() => send('Start a practice round.')}>
                      Start practice
                    </button>
                  ) : PROMPTS.map(prompt => (
                    <button type="button" key={prompt} className="btn btn-secondary" onClick={() => send(prompt)}>
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            )}
            <div className="study-lab-transcript" ref={transcript} role="log" aria-label="Conversation">
              {messages.map((message, index) => (
                <article key={index} className={`study-lab-message study-lab-${message.role}`}>
                  <h4>{message.role === 'user' ? 'You' : view === 'practice' ? 'Practice coach' : 'AI Tutor'}</h4>
                  <p>{message.text}</p>
                </article>
              ))}
              {pending && <p className="study-lab-waiting">Thinking…</p>}
            </div>
            <form className="study-lab-form" onSubmit={event => { event.preventDefault(); send(draft) }}>
              <input aria-label={view === 'practice' ? 'Your answer' : 'Your question'}
                placeholder={view === 'practice' ? 'Type your answer…' : 'Ask a question…'}
                maxLength={2000} value={draft} onChange={event => setDraft(event.target.value)} readOnly={pending} />
              <button type="submit" className="btn btn-primary" disabled={pending || !draft.trim()}>Send</button>
            </form>
            {chatError && <p className="study-lab-error" role="alert">{chatError}</p>}
          </>
        )}
        <p className="study-lab-caption">Study material and prompts are sent to Gemini. Check important details against your source.</p>
      </div>
    </section>
  )
}
