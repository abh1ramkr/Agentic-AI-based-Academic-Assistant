import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { getStudentAnnouncements, getFacultyAnnouncements, createAnnouncement, deleteAnnouncement, markNotificationsByType } from '../services/api';
import ConfirmModal from '../components/ConfirmModal';
import AlertModal from '../components/AlertModal';
import './Leaves.css';

function AnnouncementsPage() {
    const navigate = useNavigate();
    const user = JSON.parse(localStorage.getItem('user') || '{}');
    const role = user.role;
    const [announcements, setAnnouncements] = useState([]);
    const [loading, setLoading] = useState(true);

    // Auto-mark announcement-related notifications as read when this page is opened
    useEffect(() => {
        markNotificationsByType('Announcement').catch(() => {});
    }, []);
    const [deleting, setDeleting] = useState(null);
    const [confirmDeleteId, setConfirmDeleteId] = useState(null); 
    const [alertMessage, setAlertMessage] = useState('');
    
    // Form state (Faculty only)
    const [showForm, setShowForm] = useState(false);
    const [formData, setFormData] = useState({ subject_code: '', message: '', event_date: '' });
    const [submitting, setSubmitting] = useState(false);

    useEffect(() => {
        fetchAnnouncements();
        // Auto-refresh for students so new announcements appear in near real-time
        if (role === 'student') {
            const interval = setInterval(fetchAnnouncements, 20000);
            return () => clearInterval(interval);
        }
    }, []);

    const fetchAnnouncements = async () => {
        setLoading(true);
        try {
            const data = role === 'student' ? await getStudentAnnouncements() : await getFacultyAnnouncements();
            setAnnouncements(data);
        } catch (error) {
            console.error("Failed to load announcements", error);
        }
        setLoading(false);
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        setSubmitting(true);
        try {
            const payload = {
                subject_code: formData.subject_code,
                message: formData.message,
                event_date: formData.event_date ? new Date(formData.event_date).toISOString() : null
            };
            await createAnnouncement(payload);
            setShowForm(false);
            setFormData({ subject_code: '', message: '', event_date: '' });
            fetchAnnouncements();
        } catch (error) {
            setAlertMessage(error.message || "Failed to create announcement");
        }
        setSubmitting(false);
    };

    const requestDelete = (id) => {
        setConfirmDeleteId(id);
    };

    const handleDelete = async () => {
        if (!confirmDeleteId) return;
        const id = confirmDeleteId;
        setConfirmDeleteId(null);
        setDeleting(id);
        try {
            await deleteAnnouncement(id);
            setAnnouncements(prev => prev.filter(a => a.id !== id));
        } catch (error) {
            setAlertMessage(error.message || 'Failed to delete announcement');
        }
        setDeleting(null);
    };

    return (
        <div className="leaves-page">
            <AlertModal 
                isOpen={!!alertMessage}
                title="Error"
                message={alertMessage}
                onClose={() => setAlertMessage('')}
            />
            <ConfirmModal 
                isOpen={!!confirmDeleteId}
                title="Delete Announcement"
                message="Are you sure you want to permanently delete this announcement? Students who already received notifications will keep them, but this announcement will be removed from the list."
                confirmText="Delete Announcement"
                cancelText="Cancel"
                onConfirm={handleDelete}
                onCancel={() => setConfirmDeleteId(null)}
            />
            <div className="leaves-header glass-card">
                <div className="header-content">
                    <div>
                        <h1 className="page-title">Announcements & Events</h1>
                        <p className="page-subtitle">{user.full_name} - {user.role}</p>
                    </div>
                    <div className="header-actions">
                        {role === 'faculty' && (
                            <button className="primary-btn" onClick={() => setShowForm(!showForm)}>
                                {showForm ? 'Cancel Creation' : '+ New Announcement'}
                            </button>
                        )}
                        <button className="back-btn" onClick={() => navigate(role === 'student' ? '/student/dashboard' : '/faculty/dashboard')}>
                            ← Back to Dashboard
                        </button>
                    </div>
                </div>
            </div>

            <div className="leaves-main">
                {showForm && role === 'faculty' && (
                    <div className="glass-card" style={{ padding: '24px', marginBottom: '24px' }}>
                        <h2 style={{ marginBottom: '16px', color: 'var(--text-primary)' }}>Create Announcement</h2>
                        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                            <div className="form-group">
                                <label style={{ color: 'var(--text-secondary)' }}>Subject Code</label>
                                <input type="text" required value={formData.subject_code} onChange={e => setFormData({...formData, subject_code: e.target.value})} className="chat-input" placeholder="e.g. AIML502" />
                            </div>
                            <div className="form-group">
                                <label style={{ color: 'var(--text-secondary)' }}>Announcement / Message</label>
                                <textarea required value={formData.message} onChange={e => setFormData({...formData, message: e.target.value})} className="chat-input" placeholder="Surprise Test on module 3..." rows={3} />
                            </div>
                            <div className="form-group">
                                <label style={{ color: 'var(--text-secondary)' }}>Event Date (Optional)</label>
                                <input type="date" value={formData.event_date} onChange={e => setFormData({...formData, event_date: e.target.value})} className="chat-input" />
                            </div>
                            <p style={{ fontSize: '13px', color: 'var(--accent-color)' }}>Note: If an event date is added, students will receive an automated notification 1 day and 2 hours prior to the event.</p>
                            <button className="primary-btn" type="submit" disabled={submitting} style={{ alignSelf: 'flex-start' }}>
                                {submitting ? 'Sending...' : 'Publish Announcement'}
                            </button>
                        </form>
                    </div>
                )}

                <div className="glass-card" style={{ padding: '24px' }}>
                    <h2 style={{ marginBottom: '16px', color: 'var(--text-primary)' }}>{role === 'faculty' ? 'Sent Announcements' : 'My Announcements'}</h2>
                    {loading ? (
                        <div style={{ color: 'var(--text-secondary)' }}>Loading...</div>
                    ) : announcements.length === 0 ? (
                        <div style={{ color: 'var(--text-secondary)' }}>No announcements found.</div>
                    ) : (
                        <div style={{ display: 'grid', gap: '16px' }}>
                            {announcements.map(a => (
                                <div key={a.id} className="leave-card" style={{ padding: '16px', borderRadius: '12px', background: 'var(--bg-tertiary)', border: '1px solid var(--border-color)', position: 'relative' }}>
                                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '8px' }}>
                                        <strong style={{ color: 'var(--text-primary)', fontSize: '16px' }}>{a.subject_code}</strong>
                                        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                                            <span style={{ color: 'var(--text-secondary)', fontSize: '12px' }}>
                                                Posted: {new Date(a.created_at).toLocaleDateString()}
                                            </span>
                                            {role === 'faculty' && (
                                                <button
                                                    onClick={() => requestDelete(a.id)}
                                                    disabled={deleting === a.id}
                                                    title="Delete announcement"
                                                    style={{
                                                        background: 'rgba(239,68,68,0.12)',
                                                        border: '1px solid rgba(239,68,68,0.35)',
                                                        color: '#ef4444',
                                                        borderRadius: '8px',
                                                        padding: '4px 10px',
                                                        cursor: deleting === a.id ? 'not-allowed' : 'pointer',
                                                        fontSize: '12px',
                                                        fontWeight: '600',
                                                        display: 'flex',
                                                        alignItems: 'center',
                                                        gap: '4px',
                                                        transition: 'background 0.2s'
                                                    }}
                                                >
                                                    {deleting === a.id ? 'Deleting...' : (
                                                        <>
                                                            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6M14 11v6"/><path d="M9 6V4h6v2"/></svg>
                                                            Delete
                                                        </>
                                                    )}
                                                </button>
                                            )}
                                        </div>
                                    </div>
                                    <p style={{ color: 'var(--text-secondary)', marginBottom: '8px', fontSize: '15px' }}>{a.message}</p>
                                    {a.event_date && (
                                        <div style={{ fontSize: '13px', color: 'var(--accent-color)', fontWeight: '500', display: 'flex', gap: '6px', alignItems: 'center' }}>
                                            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="3" y="4" width="18" height="18" rx="2" ry="2" /><line x1="16" y1="2" x2="16" y2="6" /><line x1="8" y1="2" x2="8" y2="6" /><line x1="3" y1="10" x2="21" y2="10" /></svg>
                                            Scheduled Event: {new Date(a.event_date).toLocaleDateString()}
                                        </div>
                                    )}
                                </div>
                            ))}
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}

export default AnnouncementsPage;
