import { useEffect, useState } from 'react';
import {
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';

const API = 'https://aeth.space/api';

type Tab = 'create' | 'history' | 'stats';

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

export default function App() {
  const [tab, setTab] = useState<Tab>('create');
  const [wifeMode, setWifeMode] = useState(false);

  const [notes, setNotes] = useState<Note[]>([]);
  const [daily, setDaily] = useState<DailyNote | null>(null);
  const [comments, setComments] = useState<Record<number, string>>({});
  const [metrics, setMetrics] = useState<MetricsSummary | null>(null);

  const [newTitle, setNewTitle] = useState('');
  const [newText, setNewText] = useState('');
  const [newTags, setNewTags] = useState('');

  const [question, setQuestion] = useState('');
  const [agentAnswer, setAgentAnswer] = useState('');
  const [agentLoading, setAgentLoading] = useState(false);
  const [pending, setPending] = useState<PendingConfirmation | null>(null);

  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function loadNotes() {
    try {
      const r = await fetch(`${API}/notes`);
      setNotes(await r.json());
    } catch (e: unknown) { setError(e instanceof Error ? e.message : String(e)); }
  }

  async function loadDaily() {
    try {
      const r = await fetch(`${API}/notes/daily`);
      setDaily(await r.json());
    } catch { /* ignore */ }
  }

  async function loadMetrics() {
    try {
      const r = await fetch(`${API}/metrics/summary`);
      setMetrics(await r.json());
    } catch (e: unknown) { setError(e instanceof Error ? e.message : String(e)); }
  }

  async function loadComments(ids: number[]) {
    if (ids.length === 0) { setComments({}); return; }
    try {
      const r = await fetch(`${API}/notes/comments`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ids }),
      });
      const data = await r.json();
      setComments(data.comments || {});
    } catch { /* ignore */ }
  }

  useEffect(() => { loadNotes(); loadDaily(); }, []);
  useEffect(() => { if (tab === 'stats') loadMetrics(); }, [tab]);
  useEffect(() => {
    if (wifeMode && tab === 'history' && notes.length > 0) {
      loadComments(notes.map((n) => n.id));
    }
    if (!wifeMode) setComments({});
  }, [wifeMode, tab, notes.length]);

  async function createNote() {
    if (!newTitle.trim() || !newText.trim()) return;
    setLoading(true); setError('');
    try {
      const tags = newTags.split(',').map((t) => t.trim()).filter(Boolean);
      const r = await fetch(`${API}/notes`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: newTitle, text: newText, tags }),
      });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      setNewTitle(''); setNewText(''); setNewTags('');
      await loadNotes(); await loadDaily();
    } catch (e: unknown) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setLoading(false); }
  }

  async function askAgent() {
    if (!question.trim()) return;
    setAgentLoading(true); setError('');
    setAgentAnswer(''); setPending(null);
    try {
      const r = await fetch(`${API}/agent`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: question }),
      });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const data: AgentResponse = await r.json();
      setAgentAnswer(data.answer);
      for (const tc of data.tool_calls) {
        try {
          const p = JSON.parse(tc.result);
          if (p?.needs_confirmation) {
            setPending({ action: p.action, args: p.args, message: p.message || '' });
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
      const r = await fetch(`${API}/agent/confirm`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: pending.action, args: pending.args }),
      });
      const data = await r.json();
      setAgentAnswer(`Подтверждено: ${data.action}. ${data.result}`);
      setPending(null);
      await loadNotes(); await loadDaily();
    } catch (e: unknown) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setAgentLoading(false); }
  }

  return (
    <View style={styles.root}>
      <View style={styles.header}>
        <Text style={styles.h1}>AI Notes</Text>
        <TouchableOpacity style={styles.toggle} onPress={() => setWifeMode(!wifeMode)}>
          <View style={[styles.checkbox, wifeMode && styles.checkboxOn]} />
          <Text style={styles.toggleLabel}>Режим жены</Text>
        </TouchableOpacity>
      </View>

      <View style={styles.tabs}>
        {(['create', 'history', 'stats'] as Tab[]).map((t) => (
          <TouchableOpacity key={t} onPress={() => setTab(t)}
            style={[styles.tab, tab === t && styles.tabActive]}>
            <Text style={[styles.tabText, tab === t && styles.tabTextActive]}>
              {t === 'create' ? 'Создать'
                : t === 'history' ? `История (${notes.length})`
                : 'Статистика'}
            </Text>
          </TouchableOpacity>
        ))}
      </View>

      <ScrollView contentContainerStyle={styles.scroll}>
        {error ? <Text style={styles.error}>{error}</Text> : null}

        {/* ─── Создать ─── */}
        {tab === 'create' && (
          <>
            {daily?.note && (
              <View style={styles.card}>
                <Text style={styles.cardTitle}>Заметка дня</Text>
                <Text style={styles.noteTitle}>#{daily.note.id} {daily.note.title}</Text>
                <Text style={styles.noteText}>{daily.note.text}</Text>
                {wifeMode ? <Text style={styles.comment}>{daily.comment}</Text> : null}
              </View>
            )}

            <View style={styles.card}>
              <Text style={styles.cardTitle}>Новая заметка</Text>
              <TextInput style={styles.input} placeholder="Заголовок"
                value={newTitle} onChangeText={setNewTitle} />
              <TextInput style={[styles.input, styles.multiline]} placeholder="Текст"
                value={newText} onChangeText={setNewText} multiline numberOfLines={4} />
              <TextInput style={styles.input} placeholder="Теги через запятую"
                value={newTags} onChangeText={setNewTags} />
              <TouchableOpacity style={styles.button} onPress={createNote} disabled={loading}>
                <Text style={styles.buttonText}>{loading ? '…' : 'Создать'}</Text>
              </TouchableOpacity>
            </View>

            <View style={styles.card}>
              <Text style={styles.cardTitle}>AI-помощник</Text>
              <TextInput style={styles.input}
                placeholder="Создай заметку 'Купить хлеб'…"
                value={question} onChangeText={setQuestion}
                editable={!agentLoading} />
              <TouchableOpacity style={styles.button} onPress={askAgent} disabled={agentLoading}>
                <Text style={styles.buttonText}>{agentLoading ? '…' : 'Спросить'}</Text>
              </TouchableOpacity>

              {agentAnswer ? (
                <View style={styles.answer}>
                  <Text style={styles.answerText}>
                    <Text style={{ fontWeight: '700' }}>Агент: </Text>{agentAnswer}
                  </Text>
                </View>
              ) : null}

              {pending ? (
                <View style={styles.pending}>
                  <Text style={{ fontWeight: '700' }}>Требуется подтверждение:</Text>
                  <Text>{pending.message}</Text>
                  <View style={styles.row}>
                    <TouchableOpacity style={styles.button} onPress={confirmPending}>
                      <Text style={styles.buttonText}>Подтвердить</Text>
                    </TouchableOpacity>
                    <TouchableOpacity style={[styles.button, styles.cancelBtn]}
                      onPress={() => setPending(null)}>
                      <Text style={styles.buttonText}>Отмена</Text>
                    </TouchableOpacity>
                  </View>
                </View>
              ) : null}
            </View>
          </>
        )}

        {/* ─── История ─── */}
        {tab === 'history' && (
          <>
            <TouchableOpacity onPress={loadNotes} style={styles.secondaryBtn}>
              <Text style={styles.secondaryBtnText}>Обновить</Text>
            </TouchableOpacity>
            {notes.length === 0 ? (
              <Text style={styles.muted}>Пока нет заметок.</Text>
            ) : (
              notes.map((n) => (
                <View key={n.id} style={styles.card}>
                  <Text style={styles.noteTitle}>#{n.id} {n.title}</Text>
                  <Text style={styles.noteText}>{n.text}</Text>
                  {n.tags.length > 0 && (
                    <Text style={styles.tags}>{n.tags.map((t) => `#${t}`).join(' ')}</Text>
                  )}
                  {wifeMode && comments[n.id] ? (
                    <Text style={styles.comment}>{comments[n.id]}</Text>
                  ) : null}
                </View>
              ))
            )}
          </>
        )}

        {/* ─── Статистика ─── */}
        {tab === 'stats' && (
          <>
            {!metrics ? (
              <Text style={styles.muted}>Загружаю…</Text>
            ) : (
              <>
                <View style={styles.statGrid}>
                  <View style={styles.statCell}>
                    <Text style={styles.statValue}>{notes.length}</Text>
                    <Text style={styles.statLabel}>заметок</Text>
                  </View>
                  <View style={styles.statCell}>
                    <Text style={styles.statValue}>${metrics.total.cost_usd.toFixed(4)}</Text>
                    <Text style={styles.statLabel}>расход на API</Text>
                  </View>
                  <View style={styles.statCell}>
                    <Text style={styles.statValue}>{metrics.total.calls}</Text>
                    <Text style={styles.statLabel}>вызовов LLM</Text>
                  </View>
                  <View style={styles.statCell}>
                    <Text style={styles.statValue}>{metrics.total.cache_hits}</Text>
                    <Text style={styles.statLabel}>кэш-хитов</Text>
                  </View>
                </View>

                <View style={styles.card}>
                  <Text style={styles.cardTitle}>По эндпоинтам</Text>
                  {metrics.by_endpoint.map((e) => (
                    <View key={e.endpoint} style={styles.endpointRow}>
                      <Text style={styles.endpointName}>{e.endpoint}</Text>
                      <Text style={styles.endpointMeta}>
                        {e.c} выз. · ${e.cost.toFixed(6)} · {e.avg_lat.toFixed(0)} ms
                      </Text>
                    </View>
                  ))}
                </View>

                <TouchableOpacity onPress={loadMetrics} style={styles.secondaryBtn}>
                  <Text style={styles.secondaryBtnText}>Обновить</Text>
                </TouchableOpacity>
              </>
            )}
          </>
        )}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: '#fff', paddingTop: 50 },
  header: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center',
            paddingHorizontal: 16, paddingBottom: 10 },
  h1: { fontSize: 22, fontWeight: '700' },
  toggle: { flexDirection: 'row', alignItems: 'center' },
  toggleLabel: { fontSize: 14, marginLeft: 8 },
  checkbox: { width: 18, height: 18, borderRadius: 4, borderWidth: 1,
              borderColor: '#888', backgroundColor: '#fff' },
  checkboxOn: { backgroundColor: '#007bff', borderColor: '#007bff' },
  tabs: { flexDirection: 'row', borderBottomWidth: 1, borderBottomColor: '#ddd' },
  tab: { flex: 1, padding: 12, alignItems: 'center' },
  tabActive: { borderBottomWidth: 2, borderBottomColor: '#007bff' },
  tabText: { fontSize: 14, color: '#666' },
  tabTextActive: { color: '#000', fontWeight: '700' },
  scroll: { padding: 16, paddingBottom: 80 },
  card: { padding: 14, borderWidth: 1, borderColor: '#ddd', borderRadius: 8,
          marginBottom: 12, backgroundColor: '#fff' },
  cardTitle: { fontSize: 16, fontWeight: '700', marginBottom: 10 },
  noteTitle: { fontSize: 15, fontWeight: '700' },
  noteText: { fontSize: 14, marginTop: 4, lineHeight: 20 },
  tags: { fontSize: 12, color: '#007bff', marginTop: 4 },
  comment: { fontSize: 14, backgroundColor: '#fff3cd', borderLeftWidth: 4,
             borderLeftColor: '#e6a817', padding: 10, marginTop: 8, borderRadius: 6,
             color: '#2a2a2a', lineHeight: 20 },
  input: { borderWidth: 1, borderColor: '#ccc', borderRadius: 8, padding: 10,
           fontSize: 15, marginBottom: 8 },
  multiline: { minHeight: 80, textAlignVertical: 'top' },
  button: { backgroundColor: '#007bff', borderRadius: 8, padding: 12,
            alignItems: 'center', marginTop: 4, flex: 1 },
  cancelBtn: { backgroundColor: '#6c757d', marginLeft: 8 },
  buttonText: { color: '#fff', fontWeight: '700', fontSize: 15 },
  secondaryBtn: { padding: 10, alignItems: 'center', marginBottom: 8 },
  secondaryBtnText: { color: '#007bff', fontSize: 15 },
  muted: { color: '#666', textAlign: 'center', marginTop: 20 },
  error: { color: '#c00', marginBottom: 10 },
  answer: { backgroundColor: '#f5f5f5', padding: 12, borderRadius: 8, marginTop: 12 },
  answerText: { fontSize: 14, lineHeight: 20 },
  pending: { backgroundColor: '#fff3cd', borderWidth: 1, borderColor: '#ffc107',
             padding: 12, borderRadius: 8, marginTop: 12 },
  row: { flexDirection: 'row', marginTop: 10 },
  statGrid: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between',
              marginBottom: 12 },
  statCell: { width: '48%', padding: 14, borderWidth: 1, borderColor: '#ddd',
              borderRadius: 8, marginBottom: 8, backgroundColor: '#fff' },
  statValue: { fontSize: 24, fontWeight: '700' },
  statLabel: { fontSize: 13, color: '#666', marginTop: 2 },
  endpointRow: { paddingVertical: 8, borderBottomWidth: 1, borderBottomColor: '#eee' },
  endpointName: { fontSize: 14, fontWeight: '600' },
  endpointMeta: { fontSize: 12, color: '#666', marginTop: 2 },
});