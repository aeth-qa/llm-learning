import { useState } from 'react';
import {
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
  ScrollView,
  ActivityIndicator,
} from 'react-native';
import type { AskRequest, AskResponse } from '@monorepo/shared';

const API_URL = 'https://aeth.space/api/ask';

export default function App() {
  const [question, setQuestion] = useState('');
  const [answer, setAnswer] = useState('');
  const [model, setModel] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function onSubmit() {
    if (!question.trim()) return;
    setLoading(true);
    setError('');
    setAnswer('');
    setModel('');
    try {
      const body: AskRequest = { question };
      const res = await fetch(API_URL, {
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
    <ScrollView contentContainerStyle={styles.container}>
      <Text style={styles.title}>AI Notes</Text>
      <TextInput
        style={styles.input}
        placeholder="Ask something..."
        value={question}
        onChangeText={setQuestion}
        editable={!loading}
      />
      <TouchableOpacity
        style={[styles.button, loading && styles.buttonDisabled]}
        onPress={onSubmit}
        disabled={loading}
      >
        {loading ? (
          <ActivityIndicator color="#fff" />
        ) : (
          <Text style={styles.buttonText}>Ask</Text>
        )}
      </TouchableOpacity>
      {error ? <Text style={styles.error}>Error: {error}</Text> : null}
      {answer ? (
        <View style={styles.answer}>
          <Text style={styles.answerText}>{answer}</Text>
          {model ? <Text style={styles.model}>model: {model}</Text> : null}
        </View>
      ) : null}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: {
    flexGrow: 1,
    padding: 20,
    paddingTop: 60,
    backgroundColor: '#fff',
  },
  title: {
    fontSize: 24,
    fontWeight: '600',
    marginBottom: 20,
  },
  input: {
    borderWidth: 1,
    borderColor: '#ccc',
    borderRadius: 8,
    padding: 12,
    fontSize: 16,
    marginBottom: 12,
  },
  button: {
    backgroundColor: '#007bff',
    borderRadius: 8,
    paddingVertical: 14,
    alignItems: 'center',
    marginBottom: 16,
  },
  buttonDisabled: {
    backgroundColor: '#aaa',
  },
  buttonText: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
  },
  error: {
    color: '#c00',
    marginBottom: 12,
  },
  answer: {
    backgroundColor: '#f5f5f5',
    borderRadius: 8,
    padding: 14,
  },
  answerText: {
    fontSize: 16,
    lineHeight: 22,
  },
  model: {
    fontSize: 12,
    color: '#888',
    marginTop: 8,
  },
});