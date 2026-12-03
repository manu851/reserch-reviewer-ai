import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import {
  ArrowDownToLine, ArrowRight, BookOpenCheck, Check, CircleAlert, FileText,
  Files, FlaskConical, History, Layers3, LoaderCircle, Microscope, Plus, RefreshCw, ShieldCheck,
  Sparkles, UploadCloud,
} from 'lucide-react'
import api, { apiMessage } from '../services/api'
import { useAuth } from '../context/AuthContext'

const providers = [
  ['auto', 'Automatic fallback'],
  ['openai', 'OpenAI'],
  ['gemini', 'Google Gemini'],
  ['groq', 'Groq'],
]

function PageHeader({ eyebrow, title, description, action }) {
  return <div className="page-heading"><div><div className="section-eyebrow">{eyebrow}</div><h1>{title}</h1><p>{description}</p></div>{action && <div className="heading-action">{action}</div>}</div>
}

function Notice({ type = 'error', children }) {
  if (!children) return null
  return <div className={`notice notice-${type}`}><span>{type === 'error' ? <CircleAlert size={16} /> : <Check size={16} />}</span><p>{children}</p></div>
}

function Loading({ label = 'Loading' }) {
  return <div className="inline-loading"><LoaderCircle size={17} className="spin" />{label}</div>
}

function ProviderSelect({ value, onChange }) {
  return <label className="field provider-field"><span>AI provider</span><select value={value} onChange={(event) => onChange(event.target.value)}>{providers.map(([id, label]) => <option value={id} key={id}>{label}</option>)}</select></label>
}

function EmptyState({ icon: Icon = FileText, title, description, action }) {
  return <div className="empty-state"><span className="empty-icon"><Icon size={22} /></span><h3>{title}</h3><p>{description}</p>{action}</div>
}

function displayDate(value) {
  if (!value) return '—'
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
}

function displayBytes(value = 0) {
  if (value < 1024 * 1024) return `${Math.max(1, Math.round(value / 1024))} KB`
  return `${(value / 1024 / 1024).toFixed(1)} MB`
}

export function AuthPage({ mode }) {
  const isRegister = mode === 'register'
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const { signIn, register } = useAuth()
  const navigate = useNavigate()

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      if (isRegister) await register(email, password)
      else await signIn(email, password)
      navigate('/', { replace: true })
    } catch (requestError) {
      setError(apiMessage(requestError))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-art">
        <a className="brand auth-brand" href="/"><span className="brand-mark"><BookOpenCheck size={19} /></span><span>ResearchMate <strong>AI</strong></span></a>
        <div className="auth-art-copy"><div className="section-eyebrow">A calmer way to research</div><h1>Turn papers into <span>clearer thinking.</span></h1><p>Keep your research library organized and every AI finding tied back to source pages.</p>
          <div className="auth-art-card"><span><Sparkles size={17} /></span><div><strong>Evidence stays close</strong><small>Paper pages travel with your analysis and citations.</small></div></div>
        </div>
        <span className="auth-art-footer">ResearchMate AI · Academic research companion</span>
      </div>
      <div className="auth-form-wrap"><div className="auth-form-card"><div className="auth-mobile-brand"><BookOpenCheck size={18} /> ResearchMate AI</div><div className="section-eyebrow">Your private research workspace</div><h2>{isRegister ? 'Create your account' : 'Welcome back'}</h2><p className="auth-subtitle">{isRegister ? 'Start organizing your papers and ideas.' : 'Sign in to continue your research.'}</p>
        <Notice>{error}</Notice>
        <form onSubmit={submit} className="form-stack">
          <label className="field"><span>Email address</span><input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@university.edu" required /></label>
          <label className="field"><span>Password</span><input type="password" autoComplete={isRegister ? 'new-password' : 'current-password'} minLength={isRegister ? 12 : 1} maxLength={128} value={password} onChange={(event) => setPassword(event.target.value)} placeholder={isRegister ? 'At least 12 characters' : 'Your password'} required /></label>
          {isRegister && <p className="field-hint">Use at least 12 characters. Your password is stored as a one-way hash.</p>}
          <button className="button button-primary button-wide" type="submit" disabled={busy}>{busy ? <><LoaderCircle size={16} className="spin" /> Working…</> : isRegister ? 'Create account' : 'Sign in'}<ArrowRight size={16} /></button>
        </form>
        <p className="auth-switch">{isRegister ? 'Already have an account?' : 'New to ResearchMate?'} <Link to={isRegister ? '/login' : '/register'}>{isRegister ? 'Sign in' : 'Create an account'}</Link></p>
        <p className="auth-security"><span className="secure-dot" /> API keys stay on the backend, never in your browser.</p>
      </div></div>
    </div>
  )
}

export function DashboardPage() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(true)
  useEffect(() => { api.get('/api/v1/dashboard').then(({ data: result }) => setData(result)).catch((err) => setError(apiMessage(err))).finally(() => setBusy(false)) }, [])
  const cards = [
    ['Papers in library', data?.total_papers ?? 0, Files],
    ['Completed analyses', data?.completed_analyses ?? 0, FileText],
    ['Summaries', data?.generated_summaries ?? 0, Sparkles],
    ['Comparisons', data?.comparisons ?? 0, FlaskConical],
  ]
  return <>
    <PageHeader eyebrow="Your workspace" title="Good research starts with a clear view." description="Your papers, findings, and recent work in one place." action={<Link className="button button-primary" to="/upload"><Plus size={16} /> Upload papers</Link>} />
    <Notice>{error}</Notice>
    {busy ? <Loading label="Loading your dashboard" /> : <>
      <div className="stats-grid">{cards.map(([label, value, Icon]) => <article className="stat-card" key={label}><span className="stat-icon"><Icon size={18} /></span><span className="stat-value">{value}</span><span className="stat-label">{label}</span></article>)}</div>
      <div className="dashboard-grid">
        <section className="panel activity-panel"><div className="panel-heading"><div><h2>Recent activity</h2><p>Updates from your research workspace</p></div><Link to="/history" className="text-link">View history <ArrowRight size={14} /></Link></div>
          {data?.recent_activities?.length ? <div className="activity-list">{data.recent_activities.map((item, index) => <div className="activity-row" key={`${item.event_type}-${index}`}><span className="activity-mark"><Sparkles size={14} /></span><div><strong>{item.event_type.replaceAll('.', ' ').replaceAll('_', ' ')}</strong><small>{item.resource_type || 'Workspace'} · {displayDate(item.created_at)}</small></div></div>)}</div> : <EmptyState icon={History} title="Your activity will appear here" description="Upload a paper to start your research history." action={<Link className="button button-quiet" to="/upload">Upload a paper <ArrowRight size={14} /></Link>} />}
        </section>
        <section className="panel usage-panel"><div className="panel-heading"><div><h2>AI usage</h2><p>Estimated model activity and cost</p></div><span className="panel-icon"><Sparkles size={17} /></span></div>
          {data?.model_usage?.length ? <><div className="usage-total">${data.model_usage.reduce((sum, item) => sum + item.estimated_cost_usd, 0).toFixed(4)}<small>estimated total</small></div><div className="usage-rows">{data.model_usage.map((item) => <div className="usage-row" key={`${item.provider}-${item.model}`}><span><strong>{item.provider}</strong><small>{item.model}</small></span><span className="usage-right">{item.requests} calls<small>${item.estimated_cost_usd.toFixed(4)}</small></span></div>)}</div></> : <div className="usage-empty"><span><Sparkles size={19} /></span><strong>No model calls yet</strong><p>Provider calls and estimated costs appear after analysis.</p></div>}
        </section>
      </div>
      <section className="welcome-strip"><div><span className="welcome-icon"><BookOpenCheck size={18} /></span><div><strong>Keep the evidence in view</strong><p>Analyses show which quotes matched the uploaded paper pages.</p></div></div><Link className="text-link" to="/ask">Ask your papers <ArrowRight size={14} /></Link></section>
    </>}
  </>
}

export function UploadPage() {
  const [files, setFiles] = useState([])
  const [dragging, setDragging] = useState(false)
  const [busy, setBusy] = useState(false)
  const [results, setResults] = useState([])
  const [error, setError] = useState('')
  function acceptFiles(incoming) {
    const accepted = Array.from(incoming).filter((file) => file.name.toLowerCase().endsWith('.pdf'))
    setFiles((current) => [...current, ...accepted].slice(0, 10))
    if (accepted.length !== incoming.length) setError('Choose PDF files only. Files above the 10-file limit are not added.')
    else setError('')
  }
  async function upload(event) {
    event.preventDefault()
    if (!files.length) return setError('Choose at least one PDF to upload.')
    setBusy(true); setError(''); setResults([])
    try {
      const body = new FormData()
      files.forEach((file) => body.append('files', file))
      const { data } = await api.post('/api/v1/papers/upload', body)
      setResults(data)
      if (data.some((item) => item.status === 'uploaded')) setFiles([])
    } catch (err) { setError(apiMessage(err)) } finally { setBusy(false) }
  }
  return <>
    <PageHeader eyebrow="Research library" title="Bring your papers together." description="Upload up to 10 PDFs at once. Text is extracted page by page so later answers can point to the source." />
    <Notice>{error}</Notice>
    <form onSubmit={upload}>
      <div className={`dropzone ${dragging ? 'dropzone-active' : ''}`} onDragOver={(event) => { event.preventDefault(); setDragging(true) }} onDragLeave={() => setDragging(false)} onDrop={(event) => { event.preventDefault(); setDragging(false); acceptFiles(event.dataTransfer.files) }}>
        <input id="pdf-picker" type="file" accept="application/pdf,.pdf" multiple onChange={(event) => acceptFiles(event.target.files)} />
        <label htmlFor="pdf-picker" className="dropzone-content"><span className="upload-icon"><UploadCloud size={23} /></span><strong>Drop your PDFs here or <em>browse files</em></strong><small>PDF only · Up to 25 MB and 600 pages each · 10 files per upload</small></label>
      </div>
      {files.length > 0 && <div className="selected-files"><div className="selected-heading"><strong>{files.length} file{files.length === 1 ? '' : 's'} selected</strong><button type="button" className="text-link" onClick={() => setFiles([])}>Clear all</button></div>{files.map((file, index) => <div className="selected-file" key={`${file.name}-${index}`}><span className="file-icon"><FileText size={16} /></span><span className="file-details"><strong>{file.name}</strong><small>{displayBytes(file.size)}</small></span><button type="button" className="remove-file" aria-label={`Remove ${file.name}`} onClick={() => setFiles((all) => all.filter((_, current) => index !== current))}>×</button></div>)}</div>}
      <div className="upload-actions"><div className="privacy-inline"><ShieldCheck size={16} /> Your original papers are stored in a private backend folder.</div><button className="button button-primary" type="submit" disabled={busy || !files.length}>{busy ? <><LoaderCircle size={16} className="spin" /> Extracting text…</> : <><UploadCloud size={16} /> Upload and extract</>}</button></div>
    </form>
    {results.length > 0 && <section className="panel results-panel"><div className="panel-heading"><div><h2>Upload results</h2><p>Each file is handled separately</p></div><Link className="text-link" to="/library">Open library <ArrowRight size={14} /></Link></div><div className="result-list">{results.map((item, index) => <div className="upload-result" key={`${item.filename}-${index}`}><span className={`result-status ${item.status === 'uploaded' ? 'result-ok' : 'result-error'}`}>{item.status === 'uploaded' ? <Check size={15} /> : <CircleAlert size={15} />}</span><div><strong>{item.filename}</strong><small>{item.status === 'uploaded' ? `${item.page_count} pages · ${item.chunk_count} page-linked chunks` : item.error}</small></div></div>)}</div></section>}
  </>
}

export function LibraryPage() {
  const [papers, setPapers] = useState([])
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const navigate = useNavigate()
  async function load() { setBusy(true); setError(''); try { const { data } = await api.get('/api/v1/papers'); setPapers(data) } catch (err) { setError(apiMessage(err)) } finally { setBusy(false) } }
  useEffect(() => { load() }, [])
  async function remove(paper) {
    if (!window.confirm(`Delete “${paper.original_filename}” and its stored analysis?`)) return
    try { await api.delete(`/api/v1/papers/${paper.id}`); setPapers((items) => items.filter((item) => item.id !== paper.id)) } catch (err) { setError(apiMessage(err)) }
  }
  return <>
    <PageHeader eyebrow="Your collection" title="My research papers" description="Only papers uploaded to your account appear in this library." action={<Link className="button button-primary" to="/upload"><Plus size={16} /> Add papers</Link>} />
    <Notice>{error}</Notice>
    {busy ? <Loading label="Loading your library" /> : papers.length ? <div className="paper-grid">{papers.map((paper) => <article className="paper-card" key={paper.id}><div className="paper-card-top"><span className="paper-art"><FileText size={19} /></span><span className={`status-pill ${paper.processing_status === 'ready' ? 'status-ready' : ''}`}>{paper.processing_status}</span></div><h2>{paper.title || paper.original_filename}</h2><p className="paper-filename">{paper.title ? paper.original_filename : 'Title will be available after analysis'}</p><div className="paper-meta"><span>{displayBytes(paper.file_size_bytes)}</span><span>Added {displayDate(paper.created_at)}</span></div><div className="paper-actions"><button className="button button-soft" onClick={() => navigate(`/analysis?paperId=${paper.id}`)}>Analyze <ArrowRight size={14} /></button><button className="button button-quiet" onClick={() => remove(paper)}>Delete</button></div></article>)}</div> : <EmptyState icon={Files} title="Your library is ready" description="Upload a research paper to create your first entry." action={<Link className="button button-primary" to="/upload">Upload a PDF <ArrowRight size={15} /></Link>} />}
  </>
}

function EvidenceList({ items = [] }) {
  if (!items.length) return <div className="muted-copy">No direct evidence quotes were returned for this result.</div>
  return <div className="evidence-list">{items.map((item, index) => <article className="evidence-item" key={`${item.paper_id}-${item.page_number}-${index}`}><div className="evidence-top"><span className={`verified-pill ${item.verified ? 'verified-yes' : 'verified-no'}`}>{item.verified ? <Check size={12} /> : <CircleAlert size={12} />}{item.verified ? 'Matched source' : 'Needs review'}</span><span>Page {item.page_number}</span></div><blockquote>“{item.quote}”</blockquote><small>{item.claim}</small><code>{item.paper_id}</code></article>)}</div>
}

function VerificationCard({ verification }) {
  if (!verification) return null
  const issues = [...(verification.disagreements || []), ...(verification.unsupported_claims || [])]
  return <section className="verification-card"><div className="verification-heading"><span><ShieldCheck size={17} /></span><div><strong>{verification.status === 'checked' ? 'Independent review completed' : 'Evidence review'}</strong><small>{verification.note || 'Source matching is a useful check, not a guarantee of correctness.'}</small></div></div>{issues.length > 0 && <ul className="issue-list">{issues.map((item, index) => <li key={index}>{item}</li>)}</ul>}{verification.evidence && <div className="evidence-summary">Quotes matched: <strong>{verification.evidence.verified} / {verification.evidence.checked}</strong></div>}</section>
}

function JsonPanel({ data }) {
  return <pre className="json-panel">{JSON.stringify(data, null, 2)}</pre>
}

export function AnalysisPage() {
  const [search] = useSearchParams()
  const [papers, setPapers] = useState([])
  const [paperId, setPaperId] = useState(search.get('paperId') || '')
  const [provider, setProvider] = useState('auto')
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [analysis, setAnalysis] = useState(null)
  useEffect(() => { api.get('/api/v1/papers').then(({ data }) => setPapers(data)).catch((err) => setError(apiMessage(err))) }, [])
  async function run(kind) {
    if (!paperId) return setError('Choose a paper first.')
    setBusy(kind); setError(''); setAnalysis(null)
    try { const { data } = await api.post(`/api/v1/papers/${paperId}/${kind}?provider=${provider}`); setAnalysis(data) } catch (err) { setError(apiMessage(err)) } finally { setBusy('') }
  }
  const output = analysis?.result?.data
  return <>
    <PageHeader eyebrow="Understand a study" title="Paper analysis" description="Extract key research details or create a student-friendly summary, with quotes checked against source pages." />
    <Notice>{error}</Notice>
    <section className="panel workflow-panel"><div className="workflow-controls"><label className="field"><span>Research paper</span><select value={paperId} onChange={(event) => setPaperId(event.target.value)}><option value="">Choose a paper…</option>{papers.map((paper) => <option key={paper.id} value={paper.id}>{paper.title || paper.original_filename}</option>)}</select></label><ProviderSelect value={provider} onChange={setProvider} /></div><div className="workflow-buttons"><button className="button button-primary" onClick={() => run('analyze')} disabled={!!busy || !paperId}>{busy === 'analyze' ? <><LoaderCircle size={16} className="spin" /> Analyzing…</> : <><Sparkles size={16} /> Analyze paper</>}</button><button className="button button-secondary" onClick={() => run('summarize')} disabled={!!busy || !paperId}>{busy === 'summarize' ? <><LoaderCircle size={16} className="spin" /> Summarizing…</> : 'Create summary'}</button></div><p className="field-hint">Provider selection uses configured backend keys and falls back to another available provider. No key is sent to the browser.</p></section>
    {analysis && <section className="analysis-result"><div className="result-title-row"><div><span className="section-eyebrow">Saved to research history</span><h2>{analysis.analysis_type === 'summary' ? 'Paper summary' : output?.title || 'Structured paper analysis'}</h2><p>{displayDate(analysis.created_at)}</p></div><span className="status-pill status-ready">{analysis.analysis_type}</span></div><VerificationCard verification={analysis.result?.verification} />
      {analysis.analysis_type === 'analysis' ? <div className="analysis-grid">{[
        ['Authors and year', [...(output?.authors || []), output?.publication_year].filter(Boolean).join(', ') || 'Not specified in the paper'],
        ['Research objectives', output?.research_objectives?.join('\n') || 'Not specified in the paper'],
        ['Problem statement', output?.problem_statement], ['Methodology', output?.methodology],
        ['Algorithms and technologies', output?.algorithms_and_technologies?.join('\n')], ['Dataset', output?.dataset],
        ['Experimental results', output?.experimental_results?.join('\n')], ['Key findings', output?.key_findings?.join('\n')],
        ['Limitations', output?.limitations?.join('\n')], ['Future research', output?.future_research_directions?.join('\n')],
      ].map(([title, value]) => <article className="info-card" key={title}><span>{title}</span><p>{value || 'Not specified in the paper'}</p></article>)}</div> : <div className="summary-grid"><article className="info-card"><span>Short summary</span><p>{output?.short_summary}</p></article><article className="info-card"><span>Main research problem</span><p>{output?.main_research_problem || 'Not specified in the paper'}</p></article><article className="info-card"><span>Methodology</span><p>{output?.methodology_explanation || 'Not specified in the paper'}</p></article><article className="info-card"><span>Important findings</span><p>{output?.important_findings?.join('\n')}</p></article><article className="info-card"><span>Detailed summary</span><p>{output?.detailed_summary}</p></article><article className="info-card"><span>Conclusion</span><p>{output?.conclusion || 'Not specified in the paper'}</p></article></div>}
      <div className="panel inner-panel"><div className="panel-heading"><div><h2>Source evidence</h2><p>Quotes matched to the extracted page text</p></div></div><EvidenceList items={output?.evidence} /></div>
    </section>}
    {!analysis && <EmptyState icon={FileText} title="Choose a paper to begin" description="Run a structured analysis or create a clear summary. Your result will be saved in Research History." action={<Link className="text-link" to="/library">Browse your papers <ArrowRight size={14} /></Link>} />}
  </>
}

function usePaperChoices(minimum = 1) {
  const [papers, setPapers] = useState([])
  const [selected, setSelected] = useState([])
  const [error, setError] = useState('')
  useEffect(() => { api.get('/api/v1/papers').then(({ data }) => setPapers(data)).catch((err) => setError(apiMessage(err))) }, [])
  function toggle(id) { setSelected((items) => items.includes(id) ? items.filter((item) => item !== id) : [...items, id]) }
  const valid = selected.length >= minimum && selected.length <= 8
  return { papers, selected, toggle, valid, error, setError }
}

function PaperPicker({ papers, selected, toggle, minimum = 2 }) {
  return <div className="paper-picker">{papers.map((paper) => <label className={`picker-row ${selected.includes(paper.id) ? 'picker-selected' : ''}`} key={paper.id}><input type="checkbox" checked={selected.includes(paper.id)} onChange={() => toggle(paper.id)} /><span className="file-icon"><FileText size={15} /></span><span className="picker-name"><strong>{paper.title || paper.original_filename}</strong><small>{displayBytes(paper.file_size_bytes)} · {displayDate(paper.created_at)}</small></span><span className="check-indicator">{selected.includes(paper.id) && <Check size={13} />}</span></label>)}{!papers.length && <EmptyState icon={Files} title="No papers yet" description="Upload papers before creating a comparison." action={<Link className="text-link" to="/upload">Upload a PDF <ArrowRight size={14} /></Link>} />}<p className="field-hint">Select {minimum === 2 ? '2–8 papers' : 'at least 1 paper'}{selected.length ? ` · ${selected.length} selected` : ''}.</p></div>
}

function ComparisonTable({ comparison }) {
  const rows = comparison?.papers || []
  const columns = [['Objectives', 'research_objectives'], ['Methodology', 'methodology'], ['Dataset', 'dataset'], ['Algorithms', 'algorithms_and_technologies'], ['Results', 'results'], ['Strengths', 'strengths'], ['Limitations', 'limitations']]
  return <div className="comparison-wrap"><table className="comparison-table"><thead><tr><th>Research area</th>{rows.map((paper) => <th key={paper.paper_id}>{paper.title}</th>)}</tr></thead><tbody>{columns.map(([label, key]) => <tr key={key}><th>{label}</th>{rows.map((paper) => <td key={paper.paper_id}>{Array.isArray(paper[key]) ? paper[key].join('\n') || 'Not specified' : paper[key] || 'Not specified'}</td>)}</tr>)}</tbody></table></div>
}

export function ComparePage() {
  const state = usePaperChoices(2)
  const [provider, setProvider] = useState('auto')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [artifact, setArtifact] = useState(null)
  async function create() { if (!state.valid) return setError('Select between 2 and 8 papers.'); setBusy(true); setError(''); setArtifact(null); try { const { data } = await api.post(`/api/v1/papers/compare?provider=${provider}`, { paper_ids: state.selected }); setArtifact(data) } catch (err) { setError(apiMessage(err)) } finally { setBusy(false) } }
  return <><PageHeader eyebrow="Across studies" title="Compare research papers" description="Place objectives, methods, datasets, results, strengths, and limitations side by side." /><Notice>{state.error || error}</Notice><section className="panel workflow-panel"><div className="panel-heading"><div><h2>Select papers to compare</h2><p>Only papers in your account can be selected.</p></div></div><PaperPicker papers={state.papers} selected={state.selected} toggle={state.toggle} /><div className="workflow-footer"><ProviderSelect value={provider} onChange={setProvider} /><button className="button button-primary" disabled={busy || !state.valid} onClick={create}>{busy ? <><LoaderCircle size={16} className="spin" /> Comparing…</> : <><Layers3 size={16} /> Compare papers</>}</button></div></section>{artifact && <section className="panel output-panel"><div className="panel-heading"><div><h2>Comparison</h2><p>Saved in research history</p></div></div><VerificationCard verification={artifact.result.verification} /><ComparisonTable comparison={artifact.result.data} /><div className="observation-list"><h3>Cross-paper observations</h3><ul>{artifact.result.data.cross_paper_observations?.map((item, index) => <li key={index}>{item}</li>)}</ul></div><EvidenceList items={artifact.result.data.papers?.flatMap((paper) => paper.evidence || [])} /></section>}</>
}

function ArtifactBuilder({ kind, title, eyebrow, description, actionLabel, icon: Icon }) {
  const state = usePaperChoices(2)
  const [provider, setProvider] = useState('auto')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [artifact, setArtifact] = useState(null)
  async function create() { if (!state.valid) return setError('Select between 2 and 8 papers.'); setBusy(true); setError(''); setArtifact(null); try { const endpoint = kind === 'research_gaps' ? '/api/v1/research/gaps' : '/api/v1/research/literature-review'; const { data } = await api.post(`${endpoint}?provider=${provider}`, { paper_ids: state.selected }); setArtifact(data) } catch (err) { setError(apiMessage(err)) } finally { setBusy(false) } }
  const output = artifact?.result?.data
  return <><PageHeader eyebrow={eyebrow} title={title} description={description} /><Notice>{state.error || error}</Notice><section className="panel workflow-panel"><div className="panel-heading"><div><h2>Choose source papers</h2><p>Use only papers that support the claims and citations.</p></div></div><PaperPicker papers={state.papers} selected={state.selected} toggle={state.toggle} /><div className="workflow-footer"><ProviderSelect value={provider} onChange={setProvider} /><button className="button button-primary" disabled={busy || !state.valid} onClick={create}>{busy ? <><LoaderCircle size={16} className="spin" /> Working…</> : <><Icon size={16} /> {actionLabel}</>}</button></div></section>{artifact && <section className="panel output-panel"><div className="panel-heading"><div><h2>{kind === 'research_gaps' ? 'Potential gaps to explore' : 'Literature review draft'}</h2><p>Saved in Research History · Review every claim before using it.</p></div></div><VerificationCard verification={artifact.result.verification} />{kind === 'research_gaps' ? <div className="gap-list">{output.gaps?.length ? output.gaps.map((gap, index) => <article className="gap-card" key={index}><div className="gap-title-row"><span className="gap-number">{String(index + 1).padStart(2, '0')}</span><span className="suggestion-pill">Suggestion · not a proven fact</span></div><h3>{gap.description}</h3><p>{gap.why_further_research_may_help}</p><div className="future-direction"><strong>Possible direction</strong><span>{gap.possible_future_direction}</span></div><EvidenceList items={gap.evidence} /></article>) : <EmptyState icon={Microscope} title="No source-supported suggestions returned" description="Try a different set of papers or check the selected documents' extracted text." />}</div> : <div className="review-sections">{[['Introduction', output.introduction], ['Existing research', output.overview_of_existing_research], ['Methodology comparison', output.methodology_comparison], ['Findings from previous studies', output.findings_from_previous_studies], ['Limitations', output.limitations], ['Potential research gaps', output.potential_research_gaps], ['Conclusion', output.conclusion]].map(([heading, body]) => <article className="review-section" key={heading}><h3>{heading}</h3><p>{body}</p></article>)}<article className="review-section"><h3>References</h3><ol className="reference-list">{output.references?.map((reference) => <li key={reference.paper_id}><strong>{reference.title}</strong>{reference.authors?.length ? ` — ${reference.authors.join(', ')}` : ''}{reference.publication_year ? ` (${reference.publication_year})` : ''}{reference.cited_pages?.length ? `, pp. ${reference.cited_pages.join(', ')}` : ' (page not identified)'}</li>)}</ol><p className="field-hint">References point to uploaded files; author and year remain blank unless verified source metadata is available.</p></article><div className="review-section"><h3>Evidence passages</h3><EvidenceList items={output.evidence} /></div></div>}</section>}</>
}

export function GapsPage() { return <ArtifactBuilder kind="research_gaps" title="Find questions worth exploring." eyebrow="Potential research directions" description="Review patterns across selected studies and surface tentative, source-linked research gap suggestions." actionLabel="Find potential gaps" icon={FlaskConical} /> }
export function LiteratureReviewPage() { return <ArtifactBuilder kind="literature_review" title="Draft a literature review." eyebrow="Synthesize the literature" description="Build a structured draft from uploaded papers with methodology comparisons and document-linked references." actionLabel="Generate literature review" icon={BookOpenCheck} /> }

export function AskPage() {
  const state = usePaperChoices(1)
  const [question, setQuestion] = useState('')
  const [provider, setProvider] = useState('auto')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [artifact, setArtifact] = useState(null)
  async function ask(event) { event.preventDefault(); if (!state.valid) return setError('Select at least one paper.'); setBusy(true); setError(''); setArtifact(null); try { const { data } = await api.post(`/api/v1/research/ask?provider=${provider}`, { paper_ids: state.selected, question }); setArtifact(data) } catch (err) { setError(apiMessage(err)) } finally { setBusy(false) } }
  return <><PageHeader eyebrow="Evidence retrieval" title="Ask questions across your papers." description="ResearchMate retrieves relevant page-linked passages before preparing an answer." /><Notice>{state.error || error}</Notice><section className="panel workflow-panel"><PaperPicker papers={state.papers} selected={state.selected} toggle={state.toggle} minimum={1} /><form onSubmit={ask} className="question-form"><label className="field"><span>Your question</span><textarea rows="4" value={question} onChange={(event) => setQuestion(event.target.value)} minLength={5} maxLength={2000} placeholder="What methods were used to measure the model's performance?" required /></label><div className="workflow-footer"><ProviderSelect value={provider} onChange={setProvider} /><button className="button button-primary" disabled={busy || !state.valid || question.length < 5}>{busy ? <><LoaderCircle size={16} className="spin" /> Searching sources…</> : <><Sparkles size={16} /> Ask your papers</>}</button></div></form></section>{artifact && <section className="panel output-panel"><div className="panel-heading"><div><h2>Answer</h2><p>Retrieval method: {artifact.result.verification?.retrieval_method || 'evidence search'}</p></div></div><VerificationCard verification={artifact.result.verification} /><div className="answer-copy">{artifact.result.data.answer}</div><h3 className="subheading">Source passages</h3><EvidenceList items={artifact.result.data.citations} /></section>}</>
}

export function HistoryPage() {
  const [items, setItems] = useState([])
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  useEffect(() => { api.get('/api/v1/history').then(({ data }) => setItems(data)).catch((err) => setError(apiMessage(err))).finally(() => setBusy(false)) }, [])
  return <><PageHeader eyebrow="Your work" title="Research history" description="Previous analyses, summaries, comparisons, gap suggestions, answers, and literature review drafts." /><Notice>{error}</Notice>{busy ? <Loading label="Loading research history" /> : items.length ? <div className="history-list">{items.map((item) => <details className="history-item" key={`${item.kind}-${item.id}`}><summary><span className="history-type">{item.kind.replaceAll('_', ' ')}</span><strong>{item.title}</strong><small>{displayDate(item.created_at)}</small><ArrowDownToLine size={16} /></summary><div className="history-content"><VerificationCard verification={item.result?.verification} /><JsonPanel data={item.result?.data || item.result} /></div></details>)}</div> : <EmptyState icon={History} title="No saved research yet" description="Your completed workflows will appear here." action={<Link className="button button-primary" to="/library">Open your library</Link>} />}</>
}

export function EvaluationPage() {
  const [data, setData] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function run() { setBusy(true); setError(''); try { const { data: result } = await api.post('/api/v1/evaluations/run'); setData(result) } catch (err) { setError(apiMessage(err)) } finally { setBusy(false) } }
  return <><PageHeader eyebrow="Controlled quality checks" title="Evaluation dashboard" description="Run ten local simulations for evidence checks, prompt safety, provider fallback, budgets, and ownership." action={<button className="button button-primary" onClick={run} disabled={busy}>{busy ? <><LoaderCircle size={16} className="spin" /> Running…</> : <><RefreshCw size={15} /> Run evaluations</>}</button>} /><Notice>{error}</Notice>{data && <div className="evaluation-summary"><span className="eval-count eval-pass">{data.passed} passed</span><span className="eval-count eval-fail">{data.failed} failed</span><span className="eval-date">Run {displayDate(data.run_at)}</span></div>}<div className="evaluation-list">{data?.results?.map((item) => <details className="evaluation-item" key={item.test_name}><summary><span className={`eval-dot ${item.status === 'PASS' ? 'eval-dot-pass' : 'eval-dot-fail'}`} /><strong>{item.test_name}</strong><span className={`eval-label ${item.status === 'PASS' ? 'eval-label-pass' : 'eval-label-fail'}`}>{item.status}</span><ArrowDownToLine size={15} /></summary><div className="evaluation-details"><div><span>Input</span><p>{item.input}</p></div><div><span>Expected</span><p>{item.expected_result}</p></div><div><span>Actual</span><p>{item.actual_result}</p></div><div><span>Explanation</span><p>{item.explanation}</p></div><div><span>Evidence</span><ul>{item.relevant_logs_or_evidence.map((line, index) => <li key={index}>{line}</li>)}</ul></div></div></details>)}</div><p className="evaluation-footnote">{data?.note || 'Failure cases use controlled simulations and do not call paid AI APIs.'}</p></>
}

export function SettingsPage() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(true)
  useEffect(() => { api.get('/api/v1/settings').then(({ data: result }) => setData(result)).catch((err) => setError(apiMessage(err))).finally(() => setBusy(false)) }, [])
  return <><PageHeader eyebrow="Account and providers" title="Settings" description="Provider availability, model selection, and account limits. Secret API keys remain in the backend environment." /><Notice>{error}</Notice>{busy ? <Loading label="Loading settings" /> : data && <><section className="panel settings-panel"><div className="panel-heading"><div><h2>AI providers</h2><p>Choose a provider on each analysis workflow. Automatic mode falls back to another configured provider.</p></div></div><div className="provider-list">{data.providers.map((item) => <div className="provider-row" key={item.name}><div className="provider-symbol">{item.name === 'openai' ? 'O' : item.name === 'gemini' ? 'G' : 'g'}</div><div><strong>{item.name === 'gemini' ? 'Google Gemini' : item.name === 'openai' ? 'OpenAI' : 'Groq'}</strong><small>{item.model}</small></div><span className={`status-pill ${item.configured ? 'status-ready' : ''}`}>{item.configured ? 'Configured' : 'API key needed'}</span></div>)}</div><Notice type="success">API keys are read only here. Add or rotate them in backend/.env, then restart the API.</Notice></section><section className="settings-grid"><article className="panel limit-card"><span className="section-eyebrow">Usage protection</span><strong>{data.daily_ai_request_limit} AI workflows per day</strong><p>Estimated daily cost cap: ${Number(data.daily_ai_cost_limit_usd).toFixed(2)} per account.</p></article><article className="panel limit-card"><span className="section-eyebrow">Session security</span><strong>{data.access_token_expire_minutes} minute access tokens</strong><p>Sign out when using a shared computer. Tokens stay in this browser's local storage.</p></article></section></>}</>
}
