import { useEffect, useRef, useState } from "react";
import { api } from "../services/api";
import Icon from "./Icon";
import AnswerVisuals from "./AnswerVisuals";
import Publication from "./Publication";

function createChat() {
  return {
    id: globalThis.crypto?.randomUUID?.()
      || `${Date.now()}-${Math.random().toString(36).slice(2)}`,
    title: "New chat",
    updatedAt: new Date().toISOString(),
    messages: [],
  };
}

function loadChatState(storageKey) {
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey) || "null");
    if (
      saved?.version === 1
      && Array.isArray(saved.chats)
      && saved.chats.every((chat) => (
        typeof chat.id === "string"
        && typeof chat.title === "string"
        && Array.isArray(chat.messages)
      ))
    ) {
      const chats = saved.chats;
      const activeChatId = chats.some((chat) => chat.id === saved.activeChatId)
        ? saved.activeChatId
        : chats[0]?.id;
      if (chats.length) return { chats, activeChatId };
      const initialChat = createChat();
      return { chats: [initialChat], activeChatId: initialChat.id };
    }
  } catch (error) {
    console.warn("Could not restore saved chats:", error);
  }
  const initialChat = createChat();
  return { chats: [initialChat], activeChatId: initialChat.id };
}

function titleFromMessage(text) {
  const title = text.replace(/\s+/g, " ").trim();
  return title.length > 42 ? `${title.slice(0, 39)}...` : title;
}

export default function Chat({ papers, selectedIds, onCitations, storageKey = "local" }) {
  const persistenceKey = `researchiq.chats.v1.${encodeURIComponent(storageKey)}`;
  const [chatState, setChatState] = useState(() => loadChatState(persistenceKey));
  const [question, setQuestion] = useState("");
  const [busyChatId, setBusyChatId] = useState(null);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyError, setHistoryError] = useState("");
  const messagesEndRef = useRef(null);
  const historyQueueRef = useRef(Promise.resolve());
  const activeChatIdRef = useRef(chatState.activeChatId);
  activeChatIdRef.current = chatState.activeChatId;

  const activeChat = chatState.chats.find((chat) => chat.id === chatState.activeChatId)
    || chatState.chats[0];
  const savedChats = [...chatState.chats]
    .filter((chat) => chat.messages.length > 0)
    .sort((left, right) => right.updatedAt.localeCompare(left.updatedAt));
  const availablePaperIds = new Set(papers.map((paper) => paper.id));

  useEffect(() => {
    let active = true;
    setHistoryLoading(true);
    setHistoryError("");
    api.chats()
      .then(async (response) => {
        const remoteChats = response.chats.map((chat) => ({
          ...chat,
          updatedAt: chat.updated_at,
        }));
        const remoteIds = new Set(remoteChats.map((chat) => chat.id));
        const legacyState = loadChatState(persistenceKey);
        const localOnlyChats = legacyState.chats.filter((chat) => (
          chat.messages.length > 0 && !remoteIds.has(chat.id)
        ));
        if (active) {
          const chats = [...localOnlyChats, ...remoteChats];
          const activeChatId = chats.some((chat) => chat.id === legacyState.activeChatId)
            ? legacyState.activeChatId
            : chats[0]?.id;
          setChatState(chats.length
            ? { chats, activeChatId }
            : (() => {
                const chat = createChat();
                return { chats: [chat], activeChatId: chat.id };
              })());
        }
        for (const chat of localOnlyChats) {
          await api.saveChat(chat);
        }
        try {
          localStorage.removeItem(persistenceKey);
        } catch (error) {
          console.error("Could not remove migrated local chat history:", error);
        }
      })
      .catch((error) => {
        if (active) {
          setHistoryError(`Could not load or migrate chat history: ${error.message}`);
          console.error("Could not load chat history:", error);
        }
      })
      .finally(() => {
        if (active) setHistoryLoading(false);
      });
    return () => { active = false; };
  }, [persistenceKey]);

  useEffect(() => {
    if (historyLoading) return;
    const chatsToSave = chatState.chats.filter((chat) => chat.messages.length > 0);
    if (!chatsToSave.length) return;
    historyQueueRef.current = historyQueueRef.current
      .then(async () => {
        for (const chat of chatsToSave) {
          await api.saveChat(chat);
        }
      })
      .catch((error) => {
        setHistoryError(`Could not save chat history: ${error.message}`);
        console.error("Could not save chat history:", error);
      });
  }, [chatState, historyLoading]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [activeChat?.messages, busyChatId]);

  useEffect(() => {
    const latestAnswer = [...(activeChat?.messages || [])]
      .reverse()
      .find((message) => message.role === "assistant");
    onCitations?.(latestAnswer?.citations || []);
  }, [activeChat?.id, onCitations]);

  function updateChat(chatId, update) {
    setChatState((current) => ({
      ...current,
      chats: current.chats.map((chat) => chat.id === chatId
        ? { ...update(chat), updatedAt: new Date().toISOString() }
        : chat),
    }));
  }

  function startNewChat() {
    const chat = createChat();
    setChatState((current) => ({
      chats: [chat, ...current.chats],
      activeChatId: chat.id,
    }));
    setQuestion("");
    onCitations?.([]);
  }

  function selectChat(chatId) {
    setChatState((current) => ({ ...current, activeChatId: chatId }));
    setQuestion("");
    const selected = chatState.chats.find((chat) => chat.id === chatId);
    const latestAnswer = [...(selected?.messages || [])]
      .reverse()
      .find((message) => message.role === "assistant");
    onCitations?.(latestAnswer?.citations || []);
  }

  function deleteChat(chatId) {
    const deletingActiveChat = chatState.activeChatId === chatId;
    historyQueueRef.current = historyQueueRef.current
      .then(() => api.deleteChat(chatId))
      .catch((error) => {
        setHistoryError(`Could not delete chat: ${error.message}`);
        console.error("Could not delete chat:", error);
      });
    setChatState((current) => {
      const chats = current.chats.filter((chat) => chat.id !== chatId);
      if (!chats.length) {
        const chat = createChat();
        return { chats: [chat], activeChatId: chat.id };
      }
      return {
        ...current,
        chats,
        activeChatId: deletingActiveChat ? chats[0].id : current.activeChatId,
      };
    });
    if (deletingActiveChat) {
      setQuestion("");
      onCitations?.([]);
    }
  }

  function clearChatHistory() {
    if (!window.confirm("Delete all saved chats? This cannot be undone.")) return;
    historyQueueRef.current = historyQueueRef.current
      .then(() => api.clearChats())
      .catch((error) => {
        setHistoryError(`Could not clear chat history: ${error.message}`);
        console.error("Could not clear chat history:", error);
      });
    const chat = createChat();
    setChatState({ chats: [chat], activeChatId: chat.id });
    setQuestion("");
    onCitations?.([]);
  }

  async function submit(event) {
    event.preventDefault();
    if (!question.trim() || busyChatId) return;
    const text = question.trim();
    const submittedChatId = activeChat.id;
    updateChat(submittedChatId, (chat) => {
      const messages = [...chat.messages, { role: "user", text }];
      return {
        ...chat,
        messages,
        title: chat.title === "New chat" ? titleFromMessage(text) : chat.title,
      };
    });
    setQuestion("");
    setBusyChatId(submittedChatId);
    try {
      const result = await api.question(text, selectedIds);
      const answer = {
        role: "assistant",
        text: result.answer,
        citations: result.citations || [],
        figures: result.figures || [],
        tables: result.tables || [],
        chart: result.chart || null,
        diagram: result.diagram || null,
        visualNotice: result.visual_notice || null,
        mode: result.mode,
        retrievalWarning: result.retrieval_warning,
      };
      updateChat(submittedChatId, (chat) => ({
        ...chat,
        messages: [...chat.messages, answer],
      }));
      if (activeChatIdRef.current === submittedChatId) {
        onCitations?.(answer.citations);
      }
    } catch (err) {
      const answer = { role: "assistant", text: err.message };
      updateChat(submittedChatId, (chat) => ({
        ...chat,
        messages: [...chat.messages, answer],
      }));
      if (activeChatIdRef.current === submittedChatId) onCitations?.([]);
    } finally {
      setBusyChatId(null);
    }
  }

  return (
    <section className="panel chat-panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">AI ASSISTANT</span>
          <h2>{activeChat.title === "New chat" ? "Ask ResearchIQ" : activeChat.title}</h2>
        </div>
        <button className="new-chat-button" onClick={startNewChat} type="button" disabled={historyLoading}>
          <Icon name="plus" size={14} />
          <span>New chat</span>
        </button>
      </div>
      <div className="chat-history" aria-label="Saved chats">
        <span className="chat-history-label">Previous chats</span>
        {historyLoading
          ? <span className="chat-history-empty">Loading chats...</span>
          : savedChats.length === 0
          ? <span className="chat-history-empty">Your chats will be saved here</span>
          : savedChats.map((chat) => (
            <div
              className={`chat-history-entry${chat.id === activeChat.id ? " active" : ""}`}
              key={chat.id}
            >
              <button
                className="chat-history-item"
                onClick={() => selectChat(chat.id)}
                type="button"
                title={chat.title}
                aria-current={chat.id === activeChat.id ? "page" : undefined}
              >
                {chat.title}
              </button>
              <button
                className="chat-history-delete"
                onClick={() => deleteChat(chat.id)}
                type="button"
                title={`Delete ${chat.title}`}
                aria-label={`Delete chat: ${chat.title}`}
                disabled={chat.id === busyChatId}
              >
                <Icon name="trash" size={13} />
              </button>
            </div>
          ))}
        {savedChats.length > 0 && (
          <button className="chat-history-clear" onClick={clearChatHistory} type="button" disabled={historyLoading}>
            Clear history
          </button>
        )}
      </div>
      {historyError && <p className="chat-history-error" role="alert">{historyError}</p>}
      <div className="chat-messages">
        {activeChat.messages.length === 0 && (
          <div className="chat-empty">
            <div className="chat-orb"><Icon name="chat" size={24} /></div>
            <h3>What would you like to know?</h3>
            <p>Ask about methods, findings, limitations, or comparisons across your papers.</p>
            <div className="suggestions">
              {["Summarize the main findings", "Compare the methodologies", "What are the limitations?"].map((text) =>
                <button key={text} onClick={() => setQuestion(text)}>{text}</button>
              )}
            </div>
          </div>
        )}
        {activeChat.messages.map((message, index) => (
          <div className={`message ${message.role}`} key={`${activeChat.id}-${index}`}>
            <div className="message-avatar">{message.role === "user" ? "Y" : "R"}</div>
            <div className="message-body">
              <span className="message-label">{message.role === "user" ? "You" : "ResearchIQ"}</span>
              <p>{message.text}</p>
              {message.mode && (
                <span className="answer-mode">
                  {message.mode === "gemini" ? "Gemini · grounded answer" : "Local mode · evidence excerpts"}
                </span>
              )}
              {message.retrievalWarning && (
                <span className="retrieval-warning">{message.retrievalWarning}</span>
              )}
              {message.citations?.length > 0 && (
                <div className="citation-list">
                  {message.citations.map((citation, citationIndex) => (
                    <div className="citation" key={citationIndex}>
                      <span>[{citation.source_id || citationIndex + 1}]</span>
                      <div>
                        <strong>{papers.find(p => p.id === citation.paper_id)?.title || citation.title}</strong>
                        <small>{[citation.authors?.join("; "), citation.year].filter(Boolean).join(" · ")}</small>
                        {availablePaperIds.has(citation.paper_id) && <Publication id={citation.paper_id} page={citation.page} />}
                        <small>Page {citation.page}</small>
                        {citation.excerpt && <small>{citation.excerpt}</small>}
                      </div>
                    </div>
                  ))}
                </div>
              )}
              <AnswerVisuals
                figures={message.figures?.filter((figure) => availablePaperIds.has(figure.paper_id))}
                tables={message.tables}
                chart={message.chart}
                diagram={message.diagram}
                notice={message.visualNotice}
              />
            </div>
          </div>
        ))}
        {busyChatId === activeChat.id && <div className="typing">ResearchIQ is thinking...</div>}
        <div ref={messagesEndRef} aria-hidden="true" />
      </div>
      <form className="chat-input" onSubmit={submit}>
        <input value={question} onChange={(event) => setQuestion(event.target.value)}
          placeholder={historyLoading ? "Loading your chat history..." : papers.length ? "Ask a question about your papers..." : "Upload a paper to begin..."}
          disabled={historyLoading} />
        <button type="submit" disabled={historyLoading || Boolean(busyChatId) || !question.trim()}><Icon name="send" size={18} /></button>
      </form>
    </section>
  );
}
