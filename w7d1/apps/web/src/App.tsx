import { useState } from 'react';
import type { FormEvent } from 'react';
import type { AskRequest, AskResponse } from '@monorepo/shared';
import './App.css';

function App() {
  const [question, setQuestion] = useState('');
  const [answer, setAnswer] = useState('');
  const [model, setModel] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!question.trim()) return;
    setLoading(true);
    setError('');
    setAnswer('');
    setModel('');
    try {
      const body: AskRequest = { question };
      const res = await fetch('/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      const data: AskResponse = await res.json();
      setAnswer(data.answer);
      setModel(data.model);
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : String(e);
      setError(msg);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="app">
      <h1>AI Notes v2</h1>
      <form onSubmit={onSubmit}>
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask something..."
          autoFocus
        />
        <button type="submit" disabled={loading}>
          {loading ? '...' : 'Ask'}
        </button>
      </form>
      {error && <p className="error">Error: {error}</p>}
      {answer && (
        <div className="answer">
          <p>{answer}</p>
          {model && <small>model: {model}</small>}
        </div>
      )}
    </div>
  );
}

export default App;