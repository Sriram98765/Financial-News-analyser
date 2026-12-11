import { useEffect, useRef, useState } from 'react';
import { Bot, Copy, Plus, Send, Trash2 } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css';
import { chatAPI } from '../services/api';

const suggestions = ['Explain compound interest.', 'Calculate CAGR from ₹50,000 to ₹75,000 in 3 years.', 'What is the P/E ratio?', 'Solve 2x + 5 = 15.', 'Explain standard deviation.'];

function FinancialAssistant() {
  const [conversations, setConversations] = useState([]);
  const [conversationId, setConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const endRef = useRef(null);
  const loadConversations = () => chatAPI.conversations().then(({ data }) => setConversations(data.items || [])).catch(() => {});
  useEffect(() => { loadConversations(); }, []);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages, loading]);
  const open = async (id) => { setError(''); try { const { data } = await chatAPI.conversation(id); setConversationId(data.id); setMessages(data.messages || []); } catch (err) { setError(err.response?.data?.detail || 'Conversation could not be loaded.'); } };
  const send = async (event) => { event?.preventDefault(); const content = draft.trim(); if (!content || loading) return; setDraft(''); setError(''); setMessages((current) => [...current, { role: 'user', content, created_at: new Date().toISOString() }]); setLoading(true); try { const { data } = await chatAPI.send({ conversation_id: conversationId, message: content }); setConversationId(data.conversation_id); setMessages((current) => [...current, data.message]); loadConversations(); } catch (err) { setError(err.response?.data?.detail || 'The assistant could not answer. Please retry.'); } finally { setLoading(false); } };
  const newConversation = () => { setConversationId(null); setMessages([]); setError(''); setDraft(''); };
  const remove = async (id) => { await chatAPI.remove(id); if (id === conversationId) newConversation(); loadConversations(); };
  return <div className="assistant-page"><aside className="assistant-history"><button className="primary-action assistant-new" onClick={newConversation}><Plus size={16}/> New conversation</button><div className="assistant-history-title">Previous conversations</div>{conversations.map((item) => <div className={`conversation-item ${item.id === conversationId ? 'selected' : ''}`} key={item.id}><button onClick={() => open(item.id)}>{item.title}</button><button aria-label="Delete conversation" onClick={() => remove(item.id)}><Trash2 size={14}/></button></div>)}</aside><section className="assistant-main"><header className="assistant-header"><div><span className="eyebrow">FINPULSE AI</span><h1>Financial Assistant</h1><p>Ask financial and mathematical questions naturally in one conversation.</p></div><Bot size={28}/></header><div className="assistant-messages">{messages.length === 0 && <div className="assistant-welcome"><Bot size={30}/><h2>What would you like to understand?</h2><p>Ask for an explanation, a step-by-step calculation, or both.</p><div className="suggestion-grid">{suggestions.map((item) => <button key={item} onClick={() => setDraft(item)}>{item}</button>)}</div></div>}{messages.map((message, index) => <article className={`chat-message ${message.role}`} key={`${message.created_at}-${index}`}><div className="chat-avatar">{message.role === 'assistant' ? <Bot size={16}/> : 'You'}</div><div className="chat-content"><div className="chat-content-top"><span>{message.role === 'assistant' ? 'Financial Assistant' : 'You'}</span><small>{message.created_at ? new Date(message.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : ''}</small></div><div className="chat-text">{message.role === 'assistant' ? <ReactMarkdown remarkPlugins={[remarkMath]} rehypePlugins={[rehypeKatex]}>{message.content}</ReactMarkdown> : message.content}</div>{message.role === 'assistant' && <button className="copy-button" onClick={() => navigator.clipboard?.writeText(message.content)}><Copy size={13}/> Copy</button>}</div></article>)}{loading && <div className="assistant-thinking"><Bot size={16}/> Checking the calculation and preparing a response…</div>}{error && <div className="error-banner">{error}</div>}<div ref={endRef}/></div><form className="assistant-composer" onSubmit={send}><textarea value={draft} onChange={(event) => setDraft(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); send(event); } }} placeholder="Ask a financial or mathematical question…" rows="2"/><button className="primary-action" disabled={loading || !draft.trim()}><Send size={16}/> Send</button><small>Enter to send · Shift+Enter for a new line</small></form></section></div>;
}

export default FinancialAssistant;
