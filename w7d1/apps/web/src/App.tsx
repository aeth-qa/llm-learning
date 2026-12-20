import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import './App.css';

interface Note {
  id: number;
  title: string;
  text: string;
  tags: string[];
  created_at: string;
  updated_at: string;
}

interface ToolCall {
  tool: string;
  args: Record<string, unknown>;
  result: string;
}

interface AgentResponse {
  answer: string;
  tool_calls: ToolCall[];
  iterations: number;
}

interface PendingConfirmation {
  action: string;
  args: Record<string, unknown>;
  message: string;
}

interface DailyNote {
  note: Note | null;
  comment: string;
  date: string;
}

export default function App() {
  const [notes, setNotes] = useState<Note[]>([]);
  const [daily, setDaily] = useState<DailyNote | null>(null);
  const [dailyLoading, setDailyLoading] = useState(false);
  const [question, setQuestion] = useState('');
  const [agentAnswer, setAgentAnswer] = useState('');
  const [agentLoading, setAgentLoading] = useState(false);
  const [toolCalls, setToolCalls] = useState<ToolCall[]>([]);
  const [error, setError] = useState('');
  const [pending, setPending] = useState<PendingConfirmation | null>(null);

  async function loadNotes() {
    try {
      const res = await fetch('/api/notes');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setNotes(await res.json());
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function loadDaily() {
    setDailyLoading(true);
    try {
      const res = await fetch('/api/notes/daily');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setDaily(await res.json());
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setDailyLoading(false);
    }
  }

  useEffect(() => {
    loadNotes();
    loadDaily();
  }, []);

  async function askAgent(e: FormEvent) {
    e.preventDefault();
    if (!question.trim()) return;
    setAgentLoading(true);
    setError('');
    setAgentAnswer('');
    setToolCalls([]);
    setPending(null);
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
            setPending({
              action: parsed.action,
              args: parsed.args,
              message: parsed.message || 'Требуется подтверждение',
            });
            break;
          }
        } catch {
          // ignore
        }
      }
      await loadNotes();
      await loadDaily();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setAgentLoading(false);
    }
  }

  async function confirmPending() {
    if (!pending) return;
    setAgentLoading(true);
    setError('');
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
      await loadNotes();
      await loadDaily();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setAgentLoading(false);
    }
  }

  return (
    <div className="app" style={{ maxWidth: 900, margin: '20px auto', padding: 20, fontFamily: 'system-ui' }}>
      <h1>AI Notes</h1>

      {/* ─── Заметка дня ─── */}
      <section style={{ marginBottom: 24, padding: 16, border: '1px solid #ddd', borderRadius: 8, background: '#fafafa' }}>
        <h2>Заметка дня</h2>
        {dailyLoading && <p>Загружаю…</p>}
        {daily && (
          <>
            {daily.note ? (
              <div style={{ marginBottom: 8 }}>
                <strong>#{daily.note.id} {daily.note.title}</strong>
                <div style={{ whiteSpace: 'pre-wrap', marginTop: 4 }}>{daily.note.text}</div>
              </div>
            ) : (
              <p>Заметок пока нет.</p>
            )}
            <div style={{ padding: 10, background: '#fff8e1', borderRadius: 6, fontStyle: 'italic' }}>
              {daily.comment}
            </div>
          </>
        )}
      </section>

      {/* ─── Agent chat ─── */}
      <section style={{ marginBottom: 32, padding: 16, border: '1px solid #ddd', borderRadius: 8 }}>
        <h2>AI-помощник</h2>
        <form onSubmit={askAgent} style={{ display: 'flex', gap: 8 }}>
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Например: создай заметку 'Купить хлеб' или найди что-нибудь про Docker"
            style={{ flex: 1, padding: 10, fontSize: 16 }}
            disabled={agentLoading}
          />
          <button type="submit" disabled={agentLoading}>
            {agentLoading ? '...' : 'Спросить'}
          </button>
        </form>

        {error && <p style={{ color: '#c00' }}>Ошибка: {error}</p>}

        {agentAnswer && (
          <div style={{ marginTop: 12, padding: 12, background: '#f5f5f5', borderRadius: 8 }}>
            <strong>Агент:</strong> {agentAnswer}
          </div>
        )}

        {pending && (
          <div style={{ marginTop: 12, padding: 12, background: '#fff3cd', border: '1px solid #ffc107', borderRadius: 8 }}>
            <strong>Требуется подтверждение:</strong> {pending.message}
            <div style={{ marginTop: 8 }}>
              <button onClick={confirmPending} disabled={agentLoading} style={{ marginRight: 8 }}>
                Подтвердить
              </button>
              <button onClick={() => setPending(null)} disabled={agentLoading}>
                Отмена
              </button>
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

      {/* ─── Notes list ─── */}
      <section>
        <h2>Заметки ({notes.length})</h2>
        <button onClick={loadNotes} style={{ marginBottom: 12 }}>
          Обновить
        </button>
        {notes.length === 0 ? (
          <p>Пока нет заметок.</p>
        ) : (
          notes.map((n) => (
            <div key={n.id} style={{ padding: 12, border: '1px solid #eee', borderRadius: 8, marginBottom: 8 }}>
              <strong>#{n.id} {n.title}</strong>
              <div style={{ marginTop: 4, whiteSpace: 'pre-wrap' }}>{n.text}</div>
              {n.tags.length > 0 && (
                <div style={{ marginTop: 4 }}>
                  {n.tags.map((t) => (
                    <span key={t} style={{ background: '#e3f2fd', padding: '2px 6px', borderRadius: 4, marginRight: 4, fontSize: 12 }}>
                      #{t}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))
        )}
      </section>
    </div>
  );
}