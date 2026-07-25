import { useState, useRef, useEffect, useLayoutEffect } from 'react';
import { sendChatMessage, getAlertMessages, markNotificationAsRead, getChatHistory, deleteChatMessages, API_BASE_URL } from '../services/api';
import VoiceInput from './VoiceInput';
import './ChatBox.css';

// Lightweight markdown → HTML converter (no extra packages needed)
function parseMarkdown(text) {
    return text
        // **bold**
        .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
        // *italic*
        .replace(/\*(.+?)\*/g, '<em>$1</em>')
        // === divider lines
        .replace(/={5,}/g, '<hr style="border:none;border-top:1px solid rgba(255,255,255,0.15);margin:6px 0">')
        // newlines → <br>
        .replace(/\n/g, '<br>');
}

// Helper to format the dividing date line
function getDateLabel(date) {
    if (!date) return '';
    const today = new Date();
    const yesterday = new Date(today);
    yesterday.setDate(yesterday.getDate() - 1);

    if (date.toDateString() === today.toDateString()) {
        return 'Today';
    } else if (date.toDateString() === yesterday.toDateString()) {
        return 'Yesterday';
    } else {
        return date.toLocaleDateString(undefined, {
            weekday: 'long',
            year: 'numeric',
            month: 'long',
            day: 'numeric'
        });
    }
}

function ChatBox({ onAction, initialPrompts }) {
    const [messages, setMessages] = useState([]);
    const [input, setInput] = useState('');
    const [loading, setLoading] = useState(false);

    // NEW: Selection mode state for deleting messages
    const [selectionMode, setSelectionMode] = useState(false);
    const [selectedMessages, setSelectedMessages] = useState(new Set());
    const messagesEndRef = useRef(null);

    const isInitialMount = useRef(true);
    const [historyLoaded, setHistoryLoaded] = useState(false);

    const scrollToBottom = (behavior = 'smooth') => {
        messagesEndRef.current?.scrollIntoView({ behavior });
    };

    // useLayoutEffect fires before the browser paints — perfect for scroll snapping
    useLayoutEffect(() => {
        if (isInitialMount.current && messages.length > 0) {
            scrollToBottom('auto'); // Instant, pre-paint jump on first load
            isInitialMount.current = false;
        }
    }, [messages]);

    useEffect(() => {
        // Smooth scroll only for new messages after initial load
        if (!isInitialMount.current) {
            scrollToBottom('smooth');
        }
    }, [messages]);

    // On mount: load chat history and unread alerts
    useEffect(() => {
        const loadHistoryAndAlerts = async () => {
            try {
                const history = await getChatHistory();
                let initialMessages = [];

                if (history && history.length > 0) {
                    initialMessages = history.map(msg => ({
                        id: msg.id,
                        type: msg.role === 'user' ? 'user' : 'bot',
                        text: msg.message,
                        timestamp: new Date(msg.timestamp),
                        action: msg.action,
                        mailtoUrl: msg.mailto_url,
                        isHistory: true  // skip fadeIn animation
                    }));
                } else {
                    initialMessages = [{
                        id: 'welcome',
                        type: 'bot',
                        text: "Hi! I'm **AcadAssist**, your AI academic assistant.\n\nType **'help'** to see everything I can do, or tap a quick action below!",
                        timestamp: new Date(),
                        isHistory: true
                    }];
                }

                const alerts = await getAlertMessages();
                if (alerts && alerts.length > 0) {
                    const alertMessages = alerts.map(alert => ({
                        id: `alert-${alert.id}`,
                        type: 'bot',
                        text: alert.message,
                        timestamp: new Date(alert.created_at || Date.now()),
                        isAlert: true,
                        alertId: alert.id
                    }));
                    initialMessages = [...initialMessages, ...alertMessages];

                    alerts.forEach(alert => {
                        markNotificationAsRead(alert.id).catch(() => { });
                    });
                }

                setMessages(initialMessages);
                setHistoryLoaded(true);
            } catch (err) {
                console.error("Failed to load chat history:", err);
            }
        };
        loadHistoryAndAlerts();
    }, []);

    // SSE: listen for real-time chat messages pushed by the backend
    // (e.g. when a student submits a leave/cert request the faculty gets a live alert in chat)
    useEffect(() => {
        const token = localStorage.getItem('access_token');
        if (!token) return;

        const eventSource = new EventSource(`${API_BASE_URL}/notifications/stream?token=${token}`);

        eventSource.addEventListener('new_chat_message', (event) => {
            try {
                const msg = JSON.parse(event.data);
                setMessages(prev => {
                    // Avoid duplicates (in case history load already included it)
                    if (prev.some(m => m.id === msg.id)) return prev;
                    return [...prev, {
                        id: msg.id,
                        type: 'bot',
                        text: msg.message,
                        timestamp: msg.timestamp ? new Date(msg.timestamp) : new Date(),
                        isAlert: msg.is_alert || true,
                    }];
                });
            } catch (err) {
                console.error('Failed to parse SSE chat message:', err);
            }
        });

        eventSource.onerror = () => {
            // EventSource auto-reconnects — nothing to do here
        };

        return () => {
            eventSource.close();
        };
    }, []);

    const toggleMessageSelection = (id) => {
        if (!id || id === 'welcome' || String(id).startsWith('alert-')) return;
        const newSet = new Set(selectedMessages);
        if (newSet.has(id)) {
            newSet.delete(id);
        } else {
            newSet.add(id);
        }
        setSelectedMessages(newSet);
    };

    const handleDeleteSelected = async () => {
        if (selectedMessages.size === 0) return;
        const idsToDelete = Array.from(selectedMessages);

        // Optimistic UI update
        setMessages(prev => prev.filter(m => !idsToDelete.includes(m.id)));
        setSelectionMode(false);
        setSelectedMessages(new Set());

        try {
            await deleteChatMessages(idsToDelete);
        } catch (error) {
            console.error("Failed to delete messages:", error);
        }
    };

    // Establish SSE connection for live incoming chat messages
    useEffect(() => {
        const token = localStorage.getItem('access_token');
        if (!token) return;

        const eventSource = new EventSource(`${API_BASE_URL}/notifications/stream?token=${token}`);

        eventSource.addEventListener('new_chat_message', (event) => {
            try {
                const newMsg = JSON.parse(event.data);
                // The newMsg from backend will look like what we usually build: 
                // { id, role: 'assistant', message, timestamp, action, mailto_url }
                
                // Prevent duplicate processing if we already have it (though temp IDs usually prevent this anyway)
                setMessages(prev => {
                    if (prev.find(m => m.id === newMsg.id)) return prev;
                    
                    const incomingMessage = {
                        id: newMsg.id,
                        type: newMsg.role === 'user' ? 'user' : 'bot',
                        text: newMsg.message,
                        timestamp: new Date(newMsg.timestamp || Date.now()),
                        action: newMsg.action,
                        mailtoUrl: newMsg.mailto_url,
                        isAlert: newMsg.is_alert || false
                    };
                    return [...prev, incomingMessage];
                });
                
            } catch (err) {
                console.error("Failed to parse SSE chat message:", err);
            }
        });

        return () => {
            eventSource.close();
        };
    }, []);

    const handleSend = async (e) => {
        e.preventDefault();
        if (!input.trim() || loading) return;

        const tempUserId = `temp-user-${Date.now()}`;
        const userMessage = {
            id: tempUserId,
            type: 'user',
            text: input,
            timestamp: new Date()
        };

        setMessages(prev => [...prev, userMessage]);
        setInput('');
        setLoading(true);

        try {
            const response = await sendChatMessage(input);

            const botMessage = {
                id: response.bot_message_id,
                type: 'bot',
                text: response.response,
                intent: response.intent,
                timestamp: new Date(),
                mailtoUrl: (response.action === 'open_mail' && response.mailto_url)
                    ? response.mailto_url
                    : null,
            };

            setMessages(prev => {
                const updated = prev.map(m => m.id === tempUserId ? { ...m, id: response.user_message_id } : m);
                return [...updated, botMessage];
            });

            if (onAction) {
                if (response.action === 'draft_assignment') {
                    onAction('draft_assignment', response.action_data);
                }
            }

        } catch (error) {
            const errorMessage = {
                id: `temp-err-${Date.now()}`,
                type: 'bot',
                text: 'Sorry, I encountered an error. Please try again.',
                timestamp: new Date()
            };
            setMessages(prev => [...prev, errorMessage]);
        } finally {
            setLoading(false);
        }
    };

    const handleVoiceResult = (text) => {
        setInput(text);
        // Optional: Auto-send if desired, but let's let user confirm for now
        // sendChatMessage(text);
    };

    const defaultActions = [
        { label: 'My Attendance', query: 'What is my attendance?' },
        { label: 'My Performance', query: 'How am I performing?' },
        { label: 'My Subjects', query: 'What subjects do I have this semester?' },
        { label: 'Help', query: 'help' },
    ];

    const quickActions = initialPrompts || defaultActions;

    const handleQuickAction = async (query) => {
        const tempUserId = `temp-user-${Date.now()}`;
        const userMessage = { id: tempUserId, type: 'user', text: query, timestamp: new Date() };
        setMessages(prev => [...prev, userMessage]);
        setLoading(true);
        try {
            const response = await sendChatMessage(query);
            const botMessage = {
                id: response.bot_message_id,
                type: 'bot',
                text: response.response,
                intent: response.intent,
                timestamp: new Date(),
                mailtoUrl: (response.action === 'open_mail' && response.mailto_url)
                    ? response.mailto_url : null,
            };
            setMessages(prev => {
                const updated = prev.map(m => m.id === tempUserId ? { ...m, id: response.user_message_id } : m);
                return [...updated, botMessage];
            });
            if (onAction) {
                if (response.action === 'draft_assignment') onAction('draft_assignment', response.action_data);
            }
        } catch {
            setMessages(prev => [...prev, { id: `temp-err-${Date.now()}`, type: 'bot', text: 'Sorry, I encountered an error. Please try again.', timestamp: new Date() }]);
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="chatbox-container">
            {selectionMode ? (
                <div className="selection-toolbar">
                    <span className="selection-count">{selectedMessages.size} selected</span>
                    <div className="selection-actions">
                        <button
                            className="delete-selected-btn"
                            onClick={handleDeleteSelected}
                            disabled={selectedMessages.size === 0}
                        >
                            Delete
                        </button>
                        <button
                            className="cancel-selection-btn"
                            onClick={() => { setSelectionMode(false); setSelectedMessages(new Set()); }}
                        >
                            Cancel
                        </button>
                    </div>
                </div>
            ) : (
                <div className="chatbox-header-actions">
                    {messages.length > 1 && (
                        <button className="edit-messages-btn" onClick={() => setSelectionMode(true)}>
                            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M17 3a2.828 2.828 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5L17 3z" /></svg>
                            Edit Chat
                        </button>
                    )}
                </div>
            )}

            <div className={`quick-actions ${selectionMode ? 'hidden' : ''}`}>
                {quickActions.map((action, index) => (
                    <button
                        key={index}
                        className="quick-action-btn"
                        onClick={() => handleQuickAction(action.query)}
                    >
                        {action.label}
                    </button>
                ))}
            </div>

            <div
                className={`messages-container ${selectionMode ? 'selection-mode' : ''}`}
                style={{ opacity: historyLoaded ? 1 : 0, transition: 'opacity 0.2s ease' }}
            >
                {messages.map((message, index) => {
                    const isSelectable = message.id && message.id !== 'welcome' && !String(message.id).startsWith('alert-');
                    const isSelected = selectedMessages.has(message.id);

                    // Determine if we need to show a date divider before this message
                    let showDateDivider = false;
                    let dateLabel = '';

                    if (index === 0) {
                        showDateDivider = true;
                        dateLabel = getDateLabel(message.timestamp);
                    } else {
                        const currentMsgDate = message.timestamp?.toDateString();
                        const prevMsgDate = messages[index - 1].timestamp?.toDateString();
                        if (currentMsgDate && prevMsgDate && currentMsgDate !== prevMsgDate) {
                            showDateDivider = true;
                            dateLabel = getDateLabel(message.timestamp);
                        }
                    }

                    return (
                        <div key={message.id || index} style={{ display: 'flex', flexDirection: 'column' }}>
                            {/* Render date divider if it's the first message of a new day */}
                            {showDateDivider && (
                                <div className="chat-date-divider">
                                    <span>{dateLabel}</span>
                                </div>
                            )}

                            <div
                                className={`message ${message.type} ${isSelected ? 'selected' : ''} ${message.isHistory ? 'no-anim' : ''}`}
                                onClick={() => selectionMode && isSelectable && toggleMessageSelection(message.id)}
                            >
                                {selectionMode && isSelectable && (
                                    <div className={`message-checkbox ${isSelected ? 'checked' : ''}`}>
                                        {isSelected && <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg>}
                                    </div>
                                )}
                                <div className="message-content">
                                    <div className="message-avatar">
                                        {message.type === 'user' ? (
                                            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" /><circle cx="12" cy="7" r="4" /></svg>
                                        ) : (
                                            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10" /><path d="M8 14s1.5 2 4 2 4-2 4-2" /><line x1="9" y1="9" x2="9.01" y2="9" /><line x1="15" y1="9" x2="15.01" y2="9" /></svg>
                                        )}
                                    </div>
                                    <div className="message-bubble">
                                        {message.type === 'bot' ? (
                                            <>
                                                <p dangerouslySetInnerHTML={{ __html: parseMarkdown(message.text) }} />
                                                {message.mailtoUrl && (
                                                    <a href={message.mailtoUrl} className="mailto-send-btn" title="Opens your default mail app with the email pre-filled">
                                                        Open Mail App
                                                    </a>
                                                )}
                                            </>
                                        ) : (
                                            <p>{message.text}</p>
                                        )}
                                        <span className="message-time">
                                            {message.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                                        </span>
                                    </div>
                                </div>
                            </div>
                        </div>
                    );
                })}
                {loading && (
                    <div className="message bot">
                        <div className="message-content">
                            <div className="message-avatar">
                                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10" /><path d="M8 14s1.5 2 4 2 4-2 4-2" /><line x1="9" y1="9" x2="9.01" y2="9" /><line x1="15" y1="9" x2="15.01" y2="9" /></svg>
                            </div>
                            <div className="message-bubble">
                                <div className="typing-indicator">
                                    <span></span><span></span><span></span>
                                </div>
                            </div>
                        </div>
                    </div>
                )}
                <div ref={messagesEndRef} />
            </div>

            <form onSubmit={handleSend} className="chat-input-form">
                <VoiceInput onSpeechResult={handleVoiceResult} />
                <input
                    type="text"
                    className="chat-input"
                    placeholder="Ask me anything..."
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    disabled={loading}
                />
                <button type="submit" className="send-btn" disabled={loading || !input.trim()}>
                    <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
                        <path d="M22 2L11 13" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                        <path d="M22 2L15 22L11 13L2 9L22 2Z" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                    </svg>
                </button>
            </form>
        </div>
    );
}

export default ChatBox;
