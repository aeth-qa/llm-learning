import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import './App.css';

interface Note {
  id: number; title: string; text: string; tags: string[];
  created_at: string; updated_at: string;
}
interface ToolCall { tool: string; args: Record<string, unknown>; result: string; }
interface AgentResponse { answer: string; tool_calls: ToolCall[]; iterations: number; }
interface PendingConfirmation { action: string; args: Record<string, unknown>; message: string; }
interface DailyNote { note: Note | null; comment: string; date: string; }
interface MetricsSummary {
  total: {
    calls: number; cost_usd: number; tokens: number;
    avg_latency_ms: number; errors: number; error_rate: number; cache_hits: number;
  };
  by_endpoint: { endpoint: string; c: number; cost: number; avg_lat: number; errors: number }[];
}

type Tab = 'create' | 'history' | 'stats';

const commentStyle: React.CSSProperties = {
  marginTop: 8,
  padding: '10px 12px',
  background: '#fff3cd',
  borderLeft: '4px solid #e6a817',
  borderRadius: 6,
  fontSize: 15,
  color: '#2a2a2a',
  lineHeight: 1.45,
};

export default function App() {
  const [tab, setTab] = useState<Tab>('create');
  const [wifeMode, setWifeMode] = useState(false);

  const [notes, setNotes] = useState<Note[]>([]);
  const [daily, setDaily] = useState<DailyNote | null>(null);
  const [dailyLoading, setDailyLoading] = useState(false);
  const [comments, setComments] = useState<Record<number, string>>({});
  const [metrics, setMetrics] = useState<MetricsSummary | null>(null);
  const [noteCount, setNoteCount] = useState(0);

  const [newTitle, setNewTitle] = useState('');
  const [newText, setNewText] = useState('');
  const [newTags, setNewTags] = useState('');

  const [question, setQuestion] = useState('');
  const [agentAnswer, setAgentAnswer] = useState('');
  const [agentLoading, setAgentLoading] = useState(false);
  const [toolCalls, setToolCalls] = useState<ToolCall[]>([]);
  const [pending, setPending] = useState<PendingConfirmation | null>(null);

  const [error, setError] = useState('');

  async function loadNotes() {
    try {
      const res = await fetch('/api/notes');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data: Note[] = await res.json();
      setNotes(data);
      setNoteCount(data.length);
    } catch (e: unknown) { setError(e instanceof Error ? e.message : String(e)); }
  }

  async function loadDaily() {
    setDailyLoading(true);
    try {
      const res = await fetch('/api/notes/daily');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setDaily(await res.json());
    } catch (e: unknown) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setDailyLoading(false); }
  }

  async function loadMetrics() {
    try {
      const res = await fetch('/api/metrics/summary');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setMetrics(await res.json());
    } catch (e: unknown) { setError(e instanceof Error ? e.message : String(e)); }
  }

  async function loadComments(ids: number[]) {
    if (ids.length === 0) { setComments({}); return; }
    try {
      const res = await fetch('/api/notes/comments', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ids }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setComments(data.comments || {});
    } catch (e: unknown) { setError(e instanceof Error ? e.message : String(e)); }
  }

  useEffect(() => { loadNotes(); loadDaily(); }, []);
  useEffect(() => { if (tab === 'stats') loadMetrics(); }, [tab]);

  useEffect(() => {
    if (wifeMode && tab === 'history' && notes.length > 0) {
      loadComments(notes.map((n) => n.id));
    }
    if (!wifeMode) setComments({});
  }, [wifeMode, tab, notes.length]);

  async function createNote(e: FormEvent) {
    e.preventDefault();
    if (!newTitle.trim() || !newText.trim()) return;
    setError('');
    try {
      const tags = newTags.split(',').map((t) => t.trim()).filter(Boolean);
      const res = await fetch('/api/notes', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: newTitle, text: newText, tags }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setNewTitle(''); setNewText(''); setNewTags('');
      await loadNotes(); await loadDaily();
    } catch (e: unknown) { setError(e instanceof Error ? e.message : String(e)); }
  }

  async function askAgent(e: FormEvent) {
    e.preventDefault();
    if (!question.trim()) return;
    setAgentLoading(true); setError('');
    setAgentAnswer(''); setToolCalls([]); setPending(null);
    try {
      const res = await fetch('/api/agent', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: question }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data: AgentResponse = await res.json();
      setAgentAnswer(data.answer);
      setToolCalls(data.tool_calls);
      for (const tc of data.tool_calls) {
        try {
          const parsed = JSON.parse(tc.result);
          if (parsed?.needs_confirmation) {
            setPending({ action: parsed.action, args: parsed.args,
                         message: parsed.message || 'Требуется подтверждение' });
            break;
          }
        } catch { /* ignore */ }
      }
      await loadNotes(); await loadDaily();
    } catch (e: unknown) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setAgentLoading(false); }
  }

  async function confirmPending() {
    if (!pending) return;
    setAgentLoading(true); setError('');
    try {
      const res = await fetch('/api/agent/confirm', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: pending.action, args: pending.args }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setAgentAnswer(`Подтверждено: ${data.action}. ${data.result}`);
      setPending(null);
      await loadNotes(); await loadDaily();
    } catch (e: unknown) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setAgentLoading(false); }
  }

  const tabStyle = (t: Tab): React.CSSProperties => ({
    padding: '8px 16px', cursor: 'pointer',
    borderBottom: tab === t ? '2px solid #007bff' : '2px solid transparent',
    fontWeight: tab === t ? 600 : 400,
    background: 'none', border: 'none', fontSize: 16,
  });

  const sectionStyle: React.CSSProperties = {
    width: '100%',
    boxSizing: 'border-box',
    padding: 16,
    border: '1px solid #ddd',
    borderRadius: 8,
    marginBottom: 16,
  };

  return (
    <div style={{ width: '100%', maxWidth: 900, margin: '20px auto', padding: 20,
                  boxSizing: 'border-box', fontFamily: 'system-ui', textAlign: 'left' }}>
      <h1>AI Notes</h1>

      <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 8 }}>
        <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer' }}>
          <span>Режим жены</span>
          <input type="checkbox" checked={wifeMode}
                 onChange={(e) => setWifeMode(e.target.checked)} />
        </label>
      </div>

      <div style={{ display: 'flex', gap: 4, borderBottom: '1px solid #ddd', marginBottom: 16 }}>
        <button style={tabStyle('create')} onClick={() => setTab('create')}>Создать</button>
        <button style={tabStyle('history')} onClick={() => setTab('history')}>История ({noteCount})</button>
        <button style={tabStyle('stats')} onClick={() => setTab('stats')}>Статистика</button>
      </div>

      {error && <p style={{ color: '#c00' }}>Ошибка: {error}</p>}

      {/* ─── TAB: create ─── */}
      {tab === 'create' && (
        <>
          {daily && (
            <section style={{ ...sectionStyle, background: '#fafafa', color: '#1a1a1a' }}>
              <h2 style={{ color: '#1a1a1a' }}>Заметка дня</h2>
              {dailyLoading && <p>Загружаю…</p>}
              {daily.note ? (
                <>
                  <div style={{ marginBottom: 8 }}>
                    <strong>#{daily.note.id} {daily.note.title}</strong>
                    <div style={{ whiteSpace: 'pre-wrap', marginTop: 4 }}>{daily.note.text}</div>
                  </div>
                  {wifeMode && <div style={commentStyle}>{daily.comment}</div>}
                </>
              ) : (
                <p style={{ color: '#1a1a1a' }}>Заметок пока нет. Создайте первую!</p>
              )}
            </section>
          )}

          <section style={sectionStyle}>
            <h2>Новая заметка</h2>
            <form onSubmit={createNote}>
              <input type="text" value={newTitle} onChange={(e) => setNewTitle(e.target.value)}
                     placeholder="Заголовок"
                     style={{ width: '100%', boxSizing: 'border-box', padding: 10,
                              marginBottom: 8, fontSize: 16 }} />
              <textarea value={newText} onChange={(e) => setNewText(e.target.value)}
                        placeholder="Текст заметки" rows={4}
                        style={{ width: '100%', boxSizing: 'border-box', padding: 10,
                                 marginBottom: 8, fontSize: 16 }} />
              <input type="text" value={newTags} onChange={(e) => setNewTags(e.target.value)}
                     placeholder="Теги через запятую (опционально)"
                     style={{ width: '100%', boxSizing: 'border-box', padding: 10,
                              marginBottom: 8, fontSize: 16 }} />
              <button type="submit" style={{ padding: '10px 20px', fontSize: 16 }}>Создать</button>
            </form>
          </section>

          <section style={sectionStyle}>
            <h2>AI-помощник</h2>
            <form onSubmit={askAgent} style={{ display: 'flex', gap: 8 }}>
              <input type="text" value={question} onChange={(e) => setQuestion(e.target.value)}
                     placeholder="Например: создай заметку 'Купить хлеб' или найди про Docker"
                     style={{ flex: 1, padding: 10, fontSize: 16 }} disabled={agentLoading} />
              <button type="submit" disabled={agentLoading}>{agentLoading ? '...' : 'Спросить'}</button>
            </form>
            {agentAnswer && (
              <div style={{ marginTop: 12, padding: 12, background: '#f5f5f5', borderRadius: 8 }}>
                <strong>Агент:</strong> {agentAnswer}
              </div>
            )}
            {pending && (
              <div style={{ marginTop: 12, padding: 12, background: '#fff3cd',
                            border: '1px solid #ffc107', borderRadius: 8 }}>
                <strong>Требуется подтверждение:</strong> {pending.message}
                <div style={{ marginTop: 8 }}>
                  <button onClick={confirmPending} disabled={agentLoading} style={{ marginRight: 8 }}>
                    Подтвердить
                  </button>
                  <button onClick={() => setPending(null)} disabled={agentLoading}>Отмена</button>
                </div>
              </div>
            )}
            {toolCalls.length > 0 && (
              <details style={{ marginTop: 12 }}>
                <summary>Инструменты ({toolCalls.length})</summary>
                <pre style={{ fontSize: 12, overflow: 'auto', maxHeight: 300 }}>
                  {JSON.stringify(toolCalls, null, 2)}
                </pre>
              </details>
            )}
          </section>
        </>
      )}

      {/* ─── TAB: history ─── */}
      {tab === 'history' && (
        <section style={{ width: '100%', boxSizing: 'border-box' }}>
          <button onClick={loadNotes} style={{ marginBottom: 12 }}>Обновить</button>
          {notes.length === 0 ? (
            <p>Пока нет заметок.</p>
          ) : (
            notes.map((n) => (
              <div key={n.id} style={{ width: '100%', boxSizing: 'border-box',
                                        padding: 12, border: '1px solid #eee',
                                        borderRadius: 8, marginBottom: 8 }}>
                <strong>#{n.id} {n.title}</strong>
                <div style={{ marginTop: 4, whiteSpace: 'pre-wrap' }}>{n.text}</div>
                {n.tags.length > 0 && (
                  <div style={{ marginTop: 4 }}>
                    {n.tags.map((t) => (
                      <span key={t} style={{ background: '#e3f2fd', padding: '2px 6px',
                                             borderRadius: 4, marginRight: 4, fontSize: 12 }}>
                        #{t}
                      </span>
                    ))}
                  </div>
                )}
                {wifeMode && comments[n.id] && (
                  <div style={commentStyle}>{comments[n.id]}</div>
                )}
              </div>
            ))
          )}
        </section>
      )}

      {/* ─── TAB: stats ─── */}
      {tab === 'stats' && (
        <section style={{ width: '100%', boxSizing: 'border-box' }}>
          <h2>Статистика</h2>
          {!metrics ? <p>Загружаю…</p> : (
            <>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr',
                            gap: 12, marginBottom: 16, width: '100%' }}>
                <div style={{ padding: 16, border: '1px solid #ddd', borderRadius: 8,
                              boxSizing: 'border-box' }}>
                  <div style={{ fontSize: 32, fontWeight: 600 }}>{noteCount}</div>
                  <div style={{ color: '#666' }}>заметок</div>
                </div>
                <div style={{ padding: 16, border: '1px solid #ddd', borderRadius: 8,
                              boxSizing: 'border-box' }}>
                  <div style={{ fontSize: 32, fontWeight: 600 }}>${metrics.total.cost_usd.toFixed(4)}</div>
                  <div style={{ color: '#666' }}>расход на API</div>
                </div>
                <div style={{ padding: 16, border: '1px solid #ddd', borderRadius: 8,
                              boxSizing: 'border-box' }}>
                  <div style={{ fontSize: 32, fontWeight: 600 }}>{metrics.total.calls}</div>
                  <div style={{ color: '#666' }}>вызовов LLM</div>
                </div>
                <div style={{ padding: 16, border: '1px solid #ddd', borderRadius: 8,
                              boxSizing: 'border-box' }}>
                  <div style={{ fontSize: 32, fontWeight: 600 }}>{metrics.total.cache_hits}</div>
                  <div style={{ color: '#666' }}>кэш-хитов</div>
                </div>
              </div>
              <h3>По эндпоинтам</h3>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 14 }}>
                <thead>
                  <tr style={{ textAlign: 'left', borderBottom: '1px solid #ddd' }}>
                    <th>Endpoint</th><th>Calls</th><th>Cost ($)</th><th>Avg lat (ms)</th><th>Errors</th>
                  </tr>
                </thead>
                <tbody>
                  {metrics.by_endpoint.map((e) => (
                    <tr key={e.endpoint} style={{ borderBottom: '1px solid #eee' }}>
                      <td><code>{e.endpoint}</code></td>
                      <td>{e.c}</td>
                      <td>{e.cost.toFixed(6)}</td>
                      <td>{e.avg_lat.toFixed(1)}</td>
                      <td>{e.errors}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <button onClick={loadMetrics} style={{ marginTop: 16 }}>Обновить</button>
            </>
          )}
        </section>
      )}
    </div>
  );
}