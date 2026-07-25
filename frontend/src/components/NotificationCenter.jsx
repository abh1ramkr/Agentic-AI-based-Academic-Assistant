import { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { getNotifications, markNotificationAsRead, markAllNotificationsRead, API_BASE_URL } from '../services/api';
import './NotificationCenter.css';

// Lightweight markdown → HTML
function parseMarkdown(text) {
    if (!text) return '';
    return text
        .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
        .replace(/\*(.+?)\*/g, '<em>$1</em>')
        .replace(/\n/g, '<br>');
}

/** Derive page route from a notification title/message */
function getNotificationRoute(notification) {
    const title = (notification.title || '').toLowerCase();
    const msg = (notification.message || '').toLowerCase();
    if (title.includes('assignment') || msg.includes('assignment')) return '/assignments';
    if (title.includes('announcement') || msg.includes('announcement')) return '/announcements';
    if (title.includes('certificate') || msg.includes('certificate')) return '/certificates';
    if (title.includes('leave') || msg.includes('leave')) return '/leaves';
    return null;
}

function NotificationCenter() {
    const navigate = useNavigate();
    const [notifications, setNotifications] = useState([]);
    const [isOpen, setIsOpen] = useState(false);
    const dropdownRef = useRef(null);
    const [unreadCount, setUnreadCount] = useState(0);
    const [error, setError] = useState(null);
    const [markingAll, setMarkingAll] = useState(false);

    const fetchNotifications = async () => {
        try {
            const data = await getNotifications();
            setNotifications(data);
            setUnreadCount(data.filter(n => !n.is_read).length);
            setError(null);
        } catch (err) {
            console.error("Failed to fetch notifications:", err);
            setError("Could not load notifications.");
        }
    };

    // Initial fetch + SSE connection for real-time notifications
    useEffect(() => {
        // Fetch existing first
        fetchNotifications();

        const token = localStorage.getItem('access_token');
        if (!token) return;

        // Establish SSE connection
        const eventSource = new EventSource(`${API_BASE_URL}/notifications/stream?token=${token}`);

        eventSource.addEventListener('new_notification', (event) => {
            try {
                const newNotif = JSON.parse(event.data);
                // The newNotif has id, title, message. We add is_read=0 and current time
                const fullNotif = {
                    ...newNotif,
                    created_at: new Date().toISOString(),
                    is_read: 0
                };
                
                // Add to start of list and bump count
                setNotifications(prev => [fullNotif, ...prev]);
                setUnreadCount(prev => prev + 1);
            } catch (err) {
                console.error("Failed to parse SSE notification:", err);
            }
        });

        eventSource.onerror = (err) => {
            console.error("SSE connection error", err);
            // EventSource will automatically try to reconnect. We could manage that manually if needed.
        };

        return () => {
            eventSource.close();
        };
    }, []);

    // Close on outside click
    useEffect(() => {
        const handleClickOutside = (event) => {
            if (dropdownRef.current && !dropdownRef.current.contains(event.target)) {
                setIsOpen(false);
            }
        };
        document.addEventListener('mousedown', handleClickOutside);
        return () => document.removeEventListener('mousedown', handleClickOutside);
    }, []);

    const toggleDropdown = () => setIsOpen(!isOpen);

    const handleMarkAsRead = async (e, id) => {
        e.stopPropagation();
        try {
            await markNotificationAsRead(id);
            setNotifications(prev => prev.map(n => n.id === id ? { ...n, is_read: 1 } : n));
            setUnreadCount(prev => Math.max(0, prev - 1));
        } catch (error) {
            console.error("Failed to mark notification as read:", error);
        }
    };

    const handleMarkAllRead = async () => {
        if (unreadCount === 0) return;
        setMarkingAll(true);
        try {
            await markAllNotificationsRead();
            setNotifications(prev => prev.map(n => ({ ...n, is_read: 1 })));
            setUnreadCount(0);
        } catch (error) {
            console.error("Failed to mark all as read:", error);
        } finally {
            setMarkingAll(false);
        }
    };

    const handleNotificationClick = async (notification) => {
        // Always mark as read on click (regardless of navigability)
        if (!notification.is_read) {
            try {
                await markNotificationAsRead(notification.id);
                setNotifications(prev => prev.map(n => n.id === notification.id ? { ...n, is_read: 1 } : n));
                setUnreadCount(prev => Math.max(0, prev - 1));
            } catch (_) { }
        }

        // Redirect to the relevant page if applicable
        const route = getNotificationRoute(notification);
        if (route) {
            setIsOpen(false);
            navigate(route);
        }
    };

    const formatDate = (dateString) => {
        const date = new Date(dateString);
        return date.toLocaleDateString() + ' ' + date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    };

    return (
        <div className="notification-center" ref={dropdownRef}>
            <div className="notification-bell" onClick={toggleDropdown} title="Notifications">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" /><path d="M13.73 21a2 2 0 0 1-3.46 0" /></svg>
                {unreadCount > 0 && (
                    <span className="notification-badge">
                        {unreadCount > 9 ? '9+' : unreadCount}
                    </span>
                )}
            </div>

            {isOpen && (
                <div className="notifications-dropdown">
                    <div className="notifications-header">
                        <span>Notifications</span>
                        {unreadCount > 0 && (
                            <button
                                className="mark-all-read-btn"
                                onClick={handleMarkAllRead}
                                disabled={markingAll}
                                title="Mark all as read"
                            >
                                {markingAll ? 'Marking...' : 'Mark all read'}
                            </button>
                        )}
                    </div>
                    {error ? (
                        <div className="notification-empty" style={{ color: '#ef4444' }}>
                            {error}
                        </div>
                    ) : notifications.length === 0 ? (
                        <div className="notification-empty">
                            No notifications
                        </div>
                    ) : (
                        <ul className="notifications-list">
                            {notifications.map(notification => {
                                const isNavigable = !!getNotificationRoute(notification);
                                return (
                                    <li
                                        key={notification.id}
                                        className={`notification-item ${!notification.is_read ? 'unread' : ''} clickable`}
                                        onClick={() => handleNotificationClick(notification)}
                                        title={isNavigable ? 'Click to view related page' : 'Click to mark as read'}
                                    >
                                        <div className="notification-title">
                                            <span>{notification.title}</span>
                                            <div className="notification-title-actions">
                                                {isNavigable && (
                                                    <span className="notification-go-icon" title="Go to page">↗</span>
                                                )}
                                            </div>
                                        </div>
                                        <div
                                            className="notification-message"
                                            dangerouslySetInnerHTML={{ __html: parseMarkdown(notification.message) }}
                                        />
                                        <div className="notification-time">
                                            {formatDate(notification.created_at)}
                                        </div>
                                    </li>
                                );
                            })}
                        </ul>
                    )}
                </div>
            )}
        </div>
    );
}

export default NotificationCenter;
