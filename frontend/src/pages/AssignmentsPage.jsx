import { useState, useEffect } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { getStudentAssignments, getFacultyAssignments, createAssignment, getAssignmentDetails, deleteAssignment, markNotificationsByType } from '../services/api';
import ConfirmModal from '../components/ConfirmModal';
import AlertModal from '../components/AlertModal';
import './Leaves.css'; // Reusing existing glass-card and list styles from Leaves page for consistency

function AssignmentsPage() {
    const navigate = useNavigate();
    const location = useLocation();
    const user = JSON.parse(localStorage.getItem('user') || '{}');
    const role = user.role;
    const [assignments, setAssignments] = useState([]);
    const [loading, setLoading] = useState(true);

    // Auto-mark assignment-related notifications as read when this page is opened
    useEffect(() => {
        markNotificationsByType('Assignment').catch(() => {});
    }, []);
    
    // Form state (Faculty only)
    const [showForm, setShowForm] = useState(false);
    const [formData, setFormData] = useState({ subject_code: '', title: '', description: '', deadline: '' });
    const [file, setFile] = useState(null);
    const [submitting, setSubmitting] = useState(false);

    // Expansion state
    const [expandedAssignmentId, setExpandedAssignmentId] = useState(null);
    const [assignmentDetails, setAssignmentDetails] = useState({});
    const [loadingDetails, setLoadingDetails] = useState(false);

    // Delete Confirmation state
    const [assignmentToDelete, setAssignmentToDelete] = useState(null);

    // Generic Alert state
    const [alertMessage, setAlertMessage] = useState('');

    useEffect(() => {
        fetchAssignments();
        
        // If the user was redirected here from the Chatbot with draft data, pre-fill it
        if (role === 'faculty' && location.state?.draftData) {
            const draft = location.state.draftData;
            setFormData({
                subject_code: draft.subject_code || '',
                title: draft.title || '',
                description: draft.description || '',
                deadline: draft.deadline || ''
            });
            setShowForm(true);
            
            // Clear the state from history so refreshing doesn't keep triggering it
            window.history.replaceState({}, document.title);
        }

        // Auto-refresh for students so new assignments appear near-instantly
        if (role === 'student') {
            const interval = setInterval(fetchAssignments, 20000);
            return () => clearInterval(interval);
        }
    }, [role, location.state]);

    const fetchAssignments = async () => {
        setLoading(true);
        try {
            const data = role === 'student' ? await getStudentAssignments() : await getFacultyAssignments();
            setAssignments(data);
        } catch (error) {
            console.error("Failed to load assignments", error);
        }
        setLoading(false);
    };

    const handleFileChange = (e) => {
        setFile(e.target.files[0]);
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        setSubmitting(true);
        try {
            const fd = new FormData();
            fd.append('subject_code', formData.subject_code);
            fd.append('title', formData.title);
            if (formData.description) fd.append('description', formData.description);
            if (formData.deadline) fd.append('deadline', formData.deadline);
            if (file) fd.append('file', file);
            
            await createAssignment(fd);
            setShowForm(false);
            setFormData({ subject_code: '', title: '', description: '', deadline: '' });
            setFile(null);
            fetchAssignments();
        } catch (error) {
            setAlertMessage(error.message);
        }
        setSubmitting(false);
    };

    const downloadFile = async (assignmentId, filename) => {
        const token = localStorage.getItem('access_token');
        try {
            const apiBase = import.meta.env.VITE_API_URL || 'http://localhost:8000';
            const response = await fetch(`${apiBase}/assignments/download/${assignmentId}`, {
                headers: { 'Authorization': `Bearer ${token}` }
            });
            if (!response.ok) throw new Error('Download failed');
            const blob = await response.blob();
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = filename || `assignment_${assignmentId}`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            URL.revokeObjectURL(url);
        } catch (err) {
            setAlertMessage('Failed to download file. Please try again.');
        }
    };

    const handleExpand = async (assignment) => {
        if (expandedAssignmentId === assignment.id) {
            setExpandedAssignmentId(null);
            return;
        }
        
        setExpandedAssignmentId(assignment.id);
        
        // Let faculty see it too, or only students? The user requested: 
        // "when clicked on the assignments list in the student's assignment window it should expand"
        // It makes sense for both, but definitely for students.
        if (assignmentDetails[assignment.id]) return;

        setLoadingDetails(true);
        try {
            const details = await getAssignmentDetails(assignment.id);
            setAssignmentDetails(prev => ({ ...prev, [assignment.id]: details }));
        } catch (error) {
            console.error("Failed to fetch assignment details:", error);
        }
        setLoadingDetails(false);
    };

    const handleDeleteInitiate = (e, id) => {
        e.stopPropagation();
        setAssignmentToDelete(id);
    };

    const handleConfirmDelete = async () => {
        if (!assignmentToDelete) return;
        const id = assignmentToDelete;
        
        try {
            await deleteAssignment(id);
            // Remove from UI
            setAssignments(prev => prev.filter(a => a.id !== id));
            if (expandedAssignmentId === id) setExpandedAssignmentId(null);
            setAssignmentToDelete(null);
        } catch (error) {
            setAlertMessage('Failed to delete assignment: ' + error.message);
            setAssignmentToDelete(null);
        }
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
                isOpen={!!assignmentToDelete}
                title="Delete Assignment"
                message="Are you sure you want to delete this assignment? This action cannot be undone."
                confirmText="Delete"
                cancelText="Cancel"
                onConfirm={handleConfirmDelete}
                onCancel={() => setAssignmentToDelete(null)}
            />
            <div className="leaves-header glass-card">
                <div className="header-content">
                    <div>
                        <h1 className="page-title">Assignments</h1>
                        <p className="page-subtitle">{user.full_name} - {user.role}</p>
                    </div>
                    <div className="header-actions">
                        {role === 'faculty' && (
                            <button className="primary-btn" onClick={() => setShowForm(!showForm)}>
                                {showForm ? 'Cancel Creation' : '+ Create Assignment'}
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
                        <h2 style={{ marginBottom: '16px', color: 'var(--text-primary)' }}>Create New Assignment</h2>
                        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                            <div className="form-group">
                                <label style={{ color: 'var(--text-secondary)' }}>Subject Code *</label>
                                <input type="text" required value={formData.subject_code} onChange={e => setFormData({...formData, subject_code: e.target.value})} className="chat-input" placeholder="e.g. AIML502" />
                            </div>
                            <div className="form-group">
                                <label style={{ color: 'var(--text-secondary)' }}>Title *</label>
                                <input type="text" required value={formData.title} onChange={e => setFormData({...formData, title: e.target.value})} className="chat-input" placeholder="Assignment 1" />
                            </div>
                            <div className="form-group">
                                <label style={{ color: 'var(--text-secondary)' }}>Description <span style={{ fontSize: '12px', opacity: 0.6 }}>(optional)</span></label>
                                <textarea value={formData.description} onChange={e => setFormData({...formData, description: e.target.value})} className="chat-input" placeholder="Solve all 5 questions..." rows={3} />
                            </div>
                            <div className="form-group">
                                <label style={{ color: 'var(--text-secondary)' }}>Deadline <span style={{ fontSize: '12px', opacity: 0.6 }}>(optional)</span></label>
                                <input type="date" value={formData.deadline} onChange={e => setFormData({...formData, deadline: e.target.value})} className="chat-input" />
                            </div>
                            <div className="form-group">
                                <label style={{ color: 'var(--text-secondary)' }}>Question File (PDF/DOCX/PPT/ZIP) <span style={{ fontSize: '12px', opacity: 0.6 }}>(optional)</span></label>
                                <input type="file" onChange={handleFileChange} style={{ color: 'var(--text-primary)' }} />
                            </div>
                            <button className="primary-btn" type="submit" disabled={submitting} style={{ alignSelf: 'flex-start' }}>
                                {submitting ? 'Uploading...' : 'Upload & Create'}
                            </button>
                        </form>
                    </div>
                )}

                <div className="glass-card" style={{ padding: '24px' }}>
                    <h2 style={{ marginBottom: '16px', color: 'var(--text-primary)' }}>{role === 'faculty' ? 'Assignments Created' : 'My Assignments'}</h2>
                    {loading ? (
                        <div style={{ color: 'var(--text-secondary)' }}>Loading...</div>
                    ) : assignments.length === 0 ? (
                        <div style={{ color: 'var(--text-secondary)' }}>No assignments found.</div>
                    ) : (
                        <div style={{ display: 'grid', gap: '16px' }}>
                            {assignments.map(a => (
                                <div key={a.id} className={`leave-card ${expandedAssignmentId === a.id ? 'expanded' : ''}`} style={{ display: 'flex', flexDirection: 'column', padding: '16px', borderRadius: '12px', background: 'var(--bg-tertiary)', border: '1px solid var(--border-color)', cursor: 'pointer', transition: 'all 0.2s ease' }} onClick={() => handleExpand(a)}>
                                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                                        <div>
                                            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
                                                <strong style={{ color: 'var(--text-primary)' }}>{a.subject_code}</strong>
                                                <span style={{ color: 'var(--text-secondary)' }}>— {a.title}</span>
                                            </div>
                                            <p style={{ color: 'var(--text-secondary)', marginBottom: '8px', fontSize: '14px' }}>
                                                {a.description ? a.description : <span style={{ fontStyle: 'italic', opacity: 0.7 }}>Click to view details...</span>}
                                            </p>
                                            <div style={{ fontSize: '13px', color: 'var(--accent-color)' }}>
                                                {a.deadline ? `Deadline: ${new Date(a.deadline).toLocaleDateString()}` : 'No deadline set'}
                                            </div>
                                        </div>
                                        <div style={{ display: 'flex', gap: '12px', alignItems: 'center' }}>
                                            {role === 'student' && a.file_path && (
                                                <button
                                                    className="primary-btn"
                                                    style={{ flexShrink: 0 }}
                                                    onClick={(e) => { e.stopPropagation(); downloadFile(a.id, a.file_path.split('_').slice(1).join('_')); }}
                                                >
                                                    Download File
                                                </button>
                                            )}
                                            {role === 'faculty' && (
                                                <div style={{ display: 'flex', gap: '8px' }}>
                                                    {a.file_path && (
                                                        <button
                                                            className="primary-btn"
                                                            style={{ flexShrink: 0, background: 'var(--bg-secondary)', color: 'var(--text-primary)' }}
                                                            onClick={(e) => { e.stopPropagation(); downloadFile(a.id, a.file_path.split('_').slice(1).join('_')); }}
                                                        >
                                                            View File
                                                        </button>
                                                    )}
                                                    <button
                                                        className="primary-btn"
                                                        style={{ flexShrink: 0, background: 'rgba(239, 68, 68, 0.1)', color: '#ef4444', border: '1px solid rgba(239, 68, 68, 0.3)' }}
                                                        onClick={(e) => handleDeleteInitiate(e, a.id)}
                                                    >
                                                        Delete
                                                    </button>
                                                </div>
                                            )}
                                            <svg 
                                                width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--text-secondary)" strokeWidth="2"
                                                style={{ transform: expandedAssignmentId === a.id ? 'rotate(180deg)' : 'rotate(0deg)', transition: 'transform 0.2s ease' }}
                                            >
                                                <polyline points="6 9 12 15 18 9"></polyline>
                                            </svg>
                                        </div>
                                    </div>
                                    
                                    {/* Expanded Details Section */}
                                    {expandedAssignmentId === a.id && (
                                        <div style={{ marginTop: '16px', paddingTop: '16px', borderTop: '1px solid var(--border-color)', color: 'var(--text-primary)', fontSize: '14px', lineHeight: '1.6' }} onClick={e => e.stopPropagation()}>
                                            {(loadingDetails && !assignmentDetails[a.id]) ? (
                                                <div style={{ color: 'var(--text-secondary)', display: 'flex', alignItems: 'center', gap: '8px' }}>
                                                    <span className="spinner" style={{ width: '16px', height: '16px', border: '2px solid var(--accent-color)', borderTopColor: 'transparent', borderRadius: '50%', animation: 'spin 1s linear infinite' }}></span>
                                                    Generating AI details...
                                                </div>
                                            ) : assignmentDetails[a.id] ? (
                                                <div>
                                                    {assignmentDetails[a.id].is_ai_generated && (
                                                        <div style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', background: 'rgba(138, 43, 226, 0.15)', color: '#b366ff', padding: '4px 10px', borderRadius: '12px', fontSize: '12px', marginBottom: '12px', fontWeight: '500' }}>
                                                            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/></svg>
                                                            AI Generated Details
                                                        </div>
                                                    )}
                                                    <div style={{ whiteSpace: 'pre-wrap' }}>
                                                        {assignmentDetails[a.id].description.replace(/\*\*(.*?)\*\*/g, '$1')} {/* Strip simple markdown if present */}
                                                    </div>
                                                </div>
                                            ) : (
                                                <div style={{ color: 'var(--text-secondary)' }}>Could not load details.</div>
                                            )}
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

export default AssignmentsPage;
