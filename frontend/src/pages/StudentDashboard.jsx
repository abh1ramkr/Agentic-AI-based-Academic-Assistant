import { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import ChatBox from '../components/ChatBox';
import NotificationCenter from '../components/NotificationCenter';
import LeaveRequestModal from '../components/LeaveRequestModal';
import CertificateRequest from '../components/CertificateRequest';
import HelpModal from '../components/HelpModal';
import { getPendingCounts, clearChatHistory } from '../services/api';
import { useTheme } from '../context/ThemeContext';
import AlertModal from '../components/AlertModal';
import './Dashboard.css';

function StudentDashboard() {
    const navigate = useNavigate();
    const { theme, toggleTheme } = useTheme();
    const user = JSON.parse(localStorage.getItem('user') || '{}');

    const [isLeaveModalOpen, setIsLeaveModalOpen] = useState(false);
    const [isCertModalOpen, setIsCertModalOpen] = useState(false);
    const [sidebarOpen, setSidebarOpen] = useState(false);
    const [showProfilePopup, setShowProfilePopup] = useState(false);
    const [isHelpOpen, setIsHelpOpen] = useState(false);
    const [pendingCounts, setPendingCounts] = useState({ certificates: 0, leaves: 0, assignments: 0, announcements: 0 });
    const [chatKey, setChatKey] = useState(0);
    const [showClearChatModal, setShowClearChatModal] = useState(false);
    const [alertMessage, setAlertMessage] = useState('');

    const profileRef = useRef(null);

    const refreshPendingCounts = async () => {
        try {
            const counts = await getPendingCounts();
            setPendingCounts(counts);
        } catch (_) { }
    };

    useEffect(() => {
        refreshPendingCounts();
        const interval = setInterval(refreshPendingCounts, 30000);
        return () => clearInterval(interval);
    }, []);

    useEffect(() => {
        const handleClick = (e) => {
            if (profileRef.current && !profileRef.current.contains(e.target)) {
                setShowProfilePopup(false);
            }
        };
        document.addEventListener('mousedown', handleClick);
        return () => document.removeEventListener('mousedown', handleClick);
    }, []);

    const handleLogout = () => {
        localStorage.removeItem('access_token');
        localStorage.removeItem('user');
        navigate('/');
    };

    const handleClearChatClick = () => {
        closeSidebar();
        setShowClearChatModal(true);
    };

    const confirmClearChat = async () => {
        try {
            await clearChatHistory();
            setChatKey(prev => prev + 1);
            setShowClearChatModal(false);
        } catch (err) {
            console.error("Failed to clear chat", err);
            setAlertMessage("Failed to clear chat");
        }
    };

    const handleLeaveModalClose = () => {
        setIsLeaveModalOpen(false);
        refreshPendingCounts();
    };
    const handleCertModalClose = () => {
        setIsCertModalOpen(false);
        refreshPendingCounts();
    };

    const closeSidebar = () => setSidebarOpen(false);

    const initials = (user.full_name || 'S')
        .split(' ')
        .map(w => w[0])
        .join('')
        .toUpperCase()
        .slice(0, 2);

    return (
        <div className="dashboard-container">
            <AlertModal 
                isOpen={!!alertMessage}
                title="Error"
                message={alertMessage}
                onClose={() => setAlertMessage('')}
            />

            {/* Sidebar backdrop */}
            {sidebarOpen && (
                <div className="sidebar-backdrop" onClick={closeSidebar} />
            )}

            {/* Sidebar */}
            <aside className={`sidebar ${sidebarOpen ? 'sidebar--open' : ''}`}>
                <div className="sidebar-header">
                    <span className="sidebar-brand">AcadAssist</span>
                    <button className="sidebar-close-btn" onClick={closeSidebar} aria-label="Close sidebar">✕</button>
                </div>

                <nav className="sidebar-nav">
                    <button
                        className="sidebar-nav-item"
                        onClick={() => { navigate('/certificates'); closeSidebar(); }}
                    >
                        <span className="sidebar-nav-icon">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" /><polyline points="14 2 14 8 20 8" /></svg>
                        </span>
                        Certificates
                        {pendingCounts.certificates > 0 && (
                            <span className="sidebar-badge">{pendingCounts.certificates}</span>
                        )}
                    </button>
                    <button
                        className="sidebar-nav-item"
                        onClick={() => { navigate('/leaves'); closeSidebar(); }}
                    >
                        <span className="sidebar-nav-icon">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="3" y="4" width="18" height="18" rx="2" ry="2" /><line x1="16" y1="2" x2="16" y2="6" /><line x1="8" y1="2" x2="8" y2="6" /><line x1="3" y1="10" x2="21" y2="10" /></svg>
                        </span>
                        Leave Status
                        {pendingCounts.leaves > 0 && (
                            <span className="sidebar-badge">{pendingCounts.leaves}</span>
                        )}
                    </button>
                    <button
                        className="sidebar-nav-item"
                        onClick={() => { navigate('/assignments'); closeSidebar(); }}
                    >
                        <span className="sidebar-nav-icon">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><polyline points="10 9 9 9 8 9"/></svg>
                        </span>
                        Assignments
                        {pendingCounts.assignments > 0 && (
                            <span className="sidebar-badge">{pendingCounts.assignments}</span>
                        )}
                    </button>
                    <button
                        className="sidebar-nav-item"
                        onClick={() => { navigate('/announcements'); closeSidebar(); }}
                    >
                        <span className="sidebar-nav-icon">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M22 17H2a3 3 0 0 0 3-3V9a7 7 0 0 1 14 0v5a3 3 0 0 0 3 3zm-8.27 4a2 2 0 0 1-3.46 0"/></svg>
                        </span>
                        Announcements
                        {pendingCounts.announcements > 0 && (
                            <span className="sidebar-badge">{pendingCounts.announcements}</span>
                        )}
                    </button>
                    <button
                        className="sidebar-nav-item"
                        onClick={() => { setIsLeaveModalOpen(true); closeSidebar(); }}
                    >
                        <span className="sidebar-nav-icon">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" /></svg>
                        </span>
                        Request Leave
                    </button>
                </nav>

                <div style={{ padding: '0 12px 8px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
                    <button
                        className="sidebar-help-btn"
                        onClick={handleClearChatClick}
                    >
                        <span className="sidebar-nav-icon">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>
                        </span>
                        Clear Chat
                    </button>
                    <button
                        className="sidebar-help-btn"
                        onClick={() => { setIsHelpOpen(true); closeSidebar(); }}
                    >
                        <span className="sidebar-nav-icon">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10" /><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3" /><line x1="12" y1="17" x2="12.01" y2="17" /></svg>
                        </span>
                        Help &amp; Feature Guide
                    </button>
                </div>

                {/* Profile section */}
                <div className="sidebar-profile" ref={profileRef}>
                    {showProfilePopup && (
                        <div className="profile-popup">
                            <div className="profile-popup-info">
                                <div className="profile-popup-avatar">{initials}</div>
                                <div>
                                    <div className="profile-popup-name">{user.full_name}</div>
                                    <div className="profile-popup-role">Student · {user.profile_id}</div>
                                </div>
                            </div>
                            <hr className="profile-popup-divider" />
                            <button className="profile-popup-logout" onClick={handleLogout}>
                                Logout
                            </button>
                        </div>
                    )}

                    <button
                        className="sidebar-profile-btn"
                        onClick={() => setShowProfilePopup(p => !p)}
                        aria-label="Profile menu"
                    >
                        <div className="sidebar-avatar">{initials}</div>
                        <div className="sidebar-profile-info">
                            <span className="sidebar-profile-name">{user.full_name}</span>
                            <span className="sidebar-profile-id">{user.profile_id}</span>
                        </div>
                        <span className="sidebar-chevron">
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><polyline points="18 15 12 9 6 15" /></svg>
                        </span>
                    </button>
                </div>
            </aside>

            {/* Top header */}
            <div className="dashboard-header glass-card">
                <div className="header-content">
                    <div className="header-left">
                        <button
                            className="hamburger-btn"
                            onClick={() => setSidebarOpen(o => !o)}
                            aria-label="Open menu"
                        >
                            <span /><span /><span />
                        </button>
                        <div>
                            <h1 className="dashboard-title">Welcome, {user.full_name}</h1>
                            <p className="dashboard-subtitle">Student ID: {user.profile_id}</p>
                        </div>
                    </div>
                    <div className="header-right">
                        <button
                            className="theme-toggle-btn"
                            onClick={toggleTheme}
                            title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
                            aria-label="Toggle theme"
                        >
                            {theme === 'dark' ? (
                                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="5" /><line x1="12" y1="1" x2="12" y2="3" /><line x1="12" y1="21" x2="12" y2="23" /><line x1="4.22" y1="4.22" x2="5.64" y2="5.64" /><line x1="18.36" y1="18.36" x2="19.78" y2="19.78" /><line x1="1" y1="12" x2="3" y2="12" /><line x1="21" y1="12" x2="23" y2="12" /><line x1="4.22" y1="19.78" x2="5.64" y2="18.36" /><line x1="18.36" y1="5.64" x2="19.78" y2="4.22" /></svg>
                            ) : (
                                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" /></svg>
                            )}
                        </button>
                        <NotificationCenter />
                    </div>
                </div>
            </div>

            {/* Main content */}
            <div className="dashboard-main">
                <div className="chat-section glass-card">
                    <div className="chat-header">
                        <h2>Academic Assistant</h2>
                        <p>Ask me anything about your academics</p>
                    </div>
                    <ChatBox key={chatKey} />
                </div>
            </div>

            <LeaveRequestModal
                isOpen={isLeaveModalOpen}
                onClose={handleLeaveModalClose}
            />

            {isCertModalOpen && (
                <div className="modal-overlay" onClick={handleCertModalClose}>
                    <div className="modal-content" onClick={e => e.stopPropagation()}>
                        <button className="modal-close-btn" onClick={handleCertModalClose}>✕</button>
                        <CertificateRequest onSuccess={handleCertModalClose} />
                    </div>
                </div>
            )}

            {isHelpOpen && (
                <HelpModal role="student" onClose={() => setIsHelpOpen(false)} />
            )}

            {/* Clear Chat Confirmation Modal */}
            {showClearChatModal && (
                <div className="clear-chat-modal-overlay" onClick={() => setShowClearChatModal(false)}>
                    <div className="clear-chat-modal" onClick={e => e.stopPropagation()}>
                        <div className="clear-chat-icon">
                            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path><line x1="10" y1="11" x2="10" y2="17"></line><line x1="14" y1="11" x2="14" y2="17"></line></svg>
                        </div>
                        <h3>Clear Chat History</h3>
                        <p>Are you sure you want to delete your entire conversation history? This action cannot be undone.</p>
                        <div className="clear-chat-actions">
                            <button className="clear-chat-cancel" onClick={() => setShowClearChatModal(false)}>Cancel</button>
                            <button className="clear-chat-confirm" onClick={confirmClearChat}>Delete All</button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}

export default StudentDashboard;
