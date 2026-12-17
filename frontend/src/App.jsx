import React, { useEffect, useRef, useState } from 'react';
import Answer from './Answer.jsx';
import AuthGate from './AuthGate.jsx';
import { csrfToken } from './auth.js';
import { checkReadiness, sendChat } from './api.js';
import {
  accountStorageKey, addThread, appendTurn, chatPayload, deleteThread, DEFAULT_OPTIONS, emptyState,
  loadConversations, MAX_THREADS, saveConversations,
} from './conversations.js';

const PROMPTS = [
  { label: 'Ancient history', question: 'Who was Kubja Vishnuvardhana?', icon: 'history' },
  { label: 'Sacred architecture', question: 'What are the Pancharama Kshetras?', icon: 'temple' },
  { label: 'Art & tradition', question: 'Tell me about the history of Kuchipudi dance.', icon: 'art' },
  { label: 'Travel & nature', question: 'Tell me about Borra Caves.', icon: 'travel' },
];

function Brand() {
  return <div className="brand">
    <div className="brand-mark" aria-hidden="true"><i/><i/><i/><i/></div>
    <div><strong>Heritage<span>GPT</span></strong><small>ANDHRA PRADESH</small></div>
  </div>;
}

function Sidebar({ state, user, busy, open, setOpen, onNew, onSelect, onDelete, onClear, onLogout, logoutBusy }) {
  return <>
    {open && <button type="button" className="sidebar-scrim" aria-label="Close conversation menu" onClick={() => setOpen(false)} />}
    <aside className={'sidebar' + (open ? ' open' : '')} aria-label="Conversations">
      <Brand />
      <button type="button" className="new-chat" disabled={busy} onClick={onNew}><span aria-hidden="true">+</span> New conversation</button>
      <div className="sidebar-label">RECENT CONVERSATIONS</div>
      <nav className="threads" aria-label="Recent conversations">
        {state.threads.map(thread => <div key={thread.id} className={'thread-row' + (thread.id === state.activeId ? ' active' : '')}>
          <button className="thread-select" type="button" title={thread.title} disabled={busy} onClick={() => onSelect(thread.id)}
            aria-label={'Open conversation: ' + thread.title} aria-current={thread.id === state.activeId ? 'true' : undefined}>
            <span className="chat-symbol" aria-hidden="true"/> <span>{thread.title}</span>
          </button>
          <button type="button" className="delete-chat" aria-label={'Delete conversation ' + thread.title}
            title="Delete conversation" disabled={busy} onClick={() => onDelete(thread.id)}>×</button>
        </div>)}
      </nav>
      <div className="sidebar-footer">
        <div className="account-summary">
          <div><strong>{user.displayName}</strong><small>{user.email}</small></div>
          <button type="button" className="logout-button" onClick={onLogout} disabled={busy || logoutBusy}>{logoutBusy ? 'Signing out…' : 'Sign out'}</button>
        </div>
        <p>Conversations are stored only in this browser. Up to {MAX_THREADS} recent conversations.</p>
        <button className="clear-chats" type="button" disabled={busy} onClick={onClear}>Clear all conversations</button>
        <div className="side-divider"/>
        <a href="https://github.com/rajamannar-t/hertiagegpt" target="_blank" rel="noopener noreferrer">Project on GitHub →</a>
      </div>
    </aside>
  </>;
}

const READY_REASON = {
  INDEX_INCOMPLETE: 'The knowledge-base index is incomplete. Re-ingest the corpus and restart FastAPI.',
  CORPUS_INVALID: 'The curated corpus failed validation.',
  INDEX_UNAVAILABLE: 'FastAPI could not access the knowledge-base index.',
  GROQ_NOT_CONFIGURED: 'Configure the Groq API key in the Python .env file and restart FastAPI.',
};

function Readiness({ readiness, onRefresh }) {
  const ready = readiness.state === 'ready';
  const label = ({ checking: 'Checking connection', ready: 'AI service ready', notReady: 'AI service not ready', offline: 'Backend unavailable' })[readiness.state];
  return <div className="readiness">
    <button type="button" className={'readiness-button ' + readiness.state} onClick={onRefresh}
      disabled={readiness.state === 'checking'} title="Refresh backend connection">
      <span className="status-dot" aria-hidden="true"/><span>{label}</span><span className="refresh-symbol" aria-hidden="true">↻</span>
    </button>
    {ready && <small className="index-count">{readiness.data.indexedChunks} indexed chunks</small>}
  </div>;
}

function PromptCards({ choose }) {
  return <section className="welcome">
    <div className="welcome-symbol" aria-hidden="true"><i/><i/><i/><i/></div>
    <h1>Explore Andhra Pradesh’s heritage.</h1>
    <p>Ask about the people, places, history and living traditions of Andhra Pradesh, with evidence from the knowledge base.</p>
    <div className="prompt-grid">{PROMPTS.map(prompt => <button key={prompt.label} type="button"
      className="prompt-card" onClick={() => choose(prompt.question)}>
      <span className={'prompt-symbol ' + prompt.icon} aria-hidden="true">{({ history: '◷', temple: '▥', art: '✦', travel: '⌁' })[prompt.icon]}</span>
      <span><strong>{prompt.label}</strong><small>{prompt.question}</small></span>
      <span className="prompt-arrow" aria-hidden="true">→</span>
    </button>)}</div>
  </section>;
}

function Composer({ draft, setDraft, options, setOptions, busy, onSubmit, onCancel, inputRef }) {
  const update = (key, value) => setOptions(prev => ({ ...prev, [key]: value }));
  const [filtersOpen, setFiltersOpen] = useState(false);
  const count = Number(Boolean(options.district.trim())) + Number(Boolean(options.category.trim())) +
    Number(options.topK !== 5) + Number(options.itinerary);
  return <div className="composer-area">
    <form className="composer" onSubmit={onSubmit}>
      <textarea ref={inputRef} id="question" aria-label="Ask a question" value={draft} maxLength={2000}
        disabled={busy} onChange={event => setDraft(event.target.value)}
        placeholder="Ask anything about Andhra Pradesh’s heritage…"
        rows={2} onKeyDown={event => {
          if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
            event.preventDefault(); event.currentTarget.form.requestSubmit();
          }
        }}/>
      <div className="composer-tools">
        <div className="composer-options">
          <label className="language-select"><span className="language-icon" aria-hidden="true">文</span>
            <select aria-label="Answer language" value={options.language} disabled={busy}
              onChange={event => update('language', event.target.value)}>
              <option value="auto">Auto language</option><option value="english">English</option><option value="telugu">తెలుగు — Telugu</option>
            </select>
          </label>
          <button type="button" className={'filter-button' + (filtersOpen ? ' selected' : '')}
            aria-expanded={filtersOpen} aria-controls="search-filters" onClick={() => setFiltersOpen(value => !value)}>
            Filters{count > 0 ? ' (' + count + ')' : ''} <span aria-hidden="true">⌄</span>
          </button>
        </div>
        <div className="composer-submit">
          <small className="char-count">{draft.length}/2000</small>
          {busy ? <button type="button" className="send-button cancel" onClick={onCancel}>Stop <span aria-hidden="true">■</span></button> :
            <button className="send-button" type="submit" disabled={!draft.trim()}>Send <span aria-hidden="true">↑</span></button>}
        </div>
      </div>
      {filtersOpen && <div className="filters" id="search-filters">
        <label>District<input placeholder="Any district" maxLength={100} value={options.district} disabled={busy}
          onChange={event => update('district', event.target.value)}/></label>
        <label>Category<input placeholder="Any category" maxLength={100} value={options.category} disabled={busy}
          onChange={event => update('category', event.target.value)}/></label>
        <label>Retrieved sources<select value={options.topK} disabled={busy}
          onChange={event => update('topK', Number(event.target.value))}>
          {[3, 5, 8, 10].map(n => <option key={n} value={n}>{n}</option>)}
        </select></label>
        <label className="itinerary-option"><input type="checkbox" disabled={busy} checked={options.itinerary}
          onChange={event => update('itinerary', event.target.checked)}/> Travel itinerary</label>
        <button type="button" className="reset-filters" disabled={busy} onClick={() => setOptions(prev => ({ ...DEFAULT_OPTIONS, language: prev.language }))}>Reset filters</button>
      </div>}
    </form>
    <p className="composer-note">AI-generated answers can contain errors. Verify important details using the cited sources.</p>
  </div>;
}

function ChatApp({ user, onLogout, logoutBusy, onExpired }) {
  const storageKey = accountStorageKey(user.id);
  const [state, setState] = useState(() => loadConversations(undefined, storageKey));
  const [draft, setDraft] = useState('');
  const [options, setOptions] = useState(DEFAULT_OPTIONS);
  const [readiness, setReadiness] = useState({ state: 'checking' });
  const [pending, setPending] = useState(null);
  const [error, setError] = useState(null);
  const [storageError, setStorageError] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [copied, setCopied] = useState('');
  const inputRef = useRef(null);
  const bottomRef = useRef(null);
  const requestRef = useRef(null);
  const readinessRef = useRef(null);
  const thread = state.threads.find(t => t.id === state.activeId);
  const busy = Boolean(pending);

  function refresh() {
    readinessRef.current?.abort();
    const controller = new AbortController();
    readinessRef.current = controller;
    setReadiness({ state: 'checking' });
    checkReadiness(controller.signal).then(data => {
      if (!controller.signal.aborted) setReadiness({ state: data.status === 'UP' ? 'ready' : 'notReady', data });
    }).catch(() => {
      if (!controller.signal.aborted) setReadiness({ state: 'offline' });
    });
  }

  useEffect(() => { refresh(); return () => readinessRef.current?.abort(); }, []);
  useEffect(() => { setStorageError(!saveConversations(state, undefined, storageKey)); }, [state, storageKey]);
  useEffect(() => { bottomRef.current?.scrollIntoView({ block: 'end' }); }, [state.activeId, thread.turns.length, pending]);
  useEffect(() => () => requestRef.current?.controller.abort(), []);

  function focusDraft() { requestAnimationFrame(() => inputRef.current?.focus()); }

  function select(id) {
    if (requestRef.current) return;
    setState(old => ({ ...old, activeId: id }));
    setDraft(''); setError(null); setSidebarOpen(false); focusDraft();
  }
  function newChat() {
    if (requestRef.current) return;
    setState(old => thread.turns.length || draft.trim() ? addThread(old) : old);
    setDraft(''); setError(null); setSidebarOpen(false); focusDraft();
  }
  function removeChat(id) {
    if (requestRef.current) return;
    setState(old => deleteThread(old, id));
    if (id === state.activeId) { setDraft(''); setError(null); }
  }
  function clearChats() {
    if (requestRef.current || !window.confirm('Delete all conversations stored in this browser?')) return;
    setState(emptyState()); setDraft(''); setError(null); setSidebarOpen(false); focusDraft();
  }
  function choose(question) { setDraft(question); setError(null); focusDraft(); }

  async function submit(event) {
    event.preventDefault();
    const question = draft.trim();
    if (!question || question.length > 2000 || requestRef.current) return;
    const body = chatPayload(question, options, thread.turns);
    const controller = new AbortController();
    const active = { controller, timedOut: false };
    requestRef.current = active;
    setPending({ question }); setError(null);
    const timeout = setTimeout(() => { active.timedOut = true; controller.abort(); }, 195000);
    try {
      const token = await csrfToken(controller.signal);
      const result = await sendChat(body, controller.signal, token);
      if (controller.signal.aborted) return;
      setState(old => appendTurn(old, thread.id, { id: crypto.randomUUID(), question, result }));
      setDraft('');
    } catch (err) {
      if (controller.signal.aborted) {
        setError({ message: active.timedOut ?
          'The request timed out. The AI service may still be processing it.' :
          'Request stopped in this browser. The AI may still be processing it; wait before retrying.' });
      } else {
        if (err.status === 401) { onExpired(); return; }
        setError({ message: err.message || 'Request failed. Try again.', code: err.code, requestId: err.requestId });
        if (err.status === 503 || err.code === 'NETWORK_ERROR') refresh();
      }
    } finally {
      clearTimeout(timeout);
      if (requestRef.current === active) { requestRef.current = null; setPending(null); focusDraft(); }
    }
  }

  async function copyAnswer(turn) {
    try {
      await navigator.clipboard.writeText(turn.result.answer);
      setCopied(turn.id);
    } catch { setError({ message: 'Could not copy the answer. You can select and copy the text manually.' }); }
  }

  return <div className="app-shell">
    <Sidebar state={state} user={user} busy={busy} open={sidebarOpen} setOpen={setSidebarOpen} onLogout={onLogout} logoutBusy={logoutBusy}
      onNew={newChat} onSelect={select} onDelete={removeChat} onClear={clearChats}/>
    <main className="workspace">
      <header className="top-bar">
        <div className="top-title"><button type="button" className="mobile-menu" aria-label="Open conversation menu"
          aria-expanded={sidebarOpen} onClick={() => setSidebarOpen(true)}>☰</button>
          <div><strong>HeritageGPT</strong><small>Heritage assistant</small></div>
        </div>
        <Readiness readiness={readiness} onRefresh={refresh}/>
      </header>
      {readiness.state === 'offline' && <div className="notice" role="status">Cannot connect to the backend. Start Spring Boot and FastAPI, then refresh the connection status.</div>}
      {readiness.state === 'notReady' && <div className="notice" role="status">{READY_REASON[readiness.data.reason] || 'The RAG service is not ready.'}
        {readiness.data.missingCuratedRecords > 0 && ' Missing curated records: ' + readiness.data.missingCuratedRecords + '.'}</div>}
      {storageError && <div className="notice" role="status">Browser storage is unavailable or full. Your history may not survive a reload.</div>}
      <div className="conversation-scroll">
        <div className={'conversation-inner' + (!thread.turns.length && !pending ? ' empty' : '')}>
          {!thread.turns.length && !pending && <PromptCards choose={choose}/>}
          {thread.turns.map(turn => <section className="turn" key={turn.id}>
            <div className="question"><p>{turn.question}</p></div>
            <Answer turn={turn}/>
            <button className="copy-answer" type="button" onClick={() => copyAnswer(turn)}>{copied === turn.id ? 'Copied ✓' : 'Copy answer'}</button>
          </section>)}
          {pending && <section className="turn">
            <div className="question"><p>{pending.question}</p></div>
            <div className="thinking" role="status"><span className="spinner" aria-hidden="true"/> Searching the knowledge base and preparing your answer…</div>
          </section>}
          {error && <div className="error-message" role="alert"><strong>{error.message}</strong>
            {error.code && <small>{error.code}</small>}{error.requestId && <small>Request ID: {error.requestId}</small>}
            <button type="button" onClick={() => setError(null)} aria-label="Dismiss error">×</button>
          </div>}
          <div ref={bottomRef}/>
        </div>
      </div>
      <Composer draft={draft} setDraft={setDraft} options={options} setOptions={setOptions} busy={busy}
        onSubmit={submit} onCancel={() => requestRef.current?.controller.abort()} inputRef={inputRef}/>
    </main>
  </div>;
}

export default function App() {
  return <AuthGate>{(user, onLogout, logoutBusy, onExpired) =>
    <ChatApp key={user.id} user={user} onLogout={onLogout} logoutBusy={logoutBusy} onExpired={onExpired}/>}</AuthGate>;
}
