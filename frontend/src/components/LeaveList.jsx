import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { deleteLeaveRequest } from '../services/api';
import ConfirmModal from './ConfirmModal';
import './LeaveList.css';

const LeaveList = () => {
    const token = localStorage.getItem('access_token');
    const user = JSON.parse(localStorage.getItem('user') || '{}');
    const role = user.role;
    const [leaves, setLeaves] = useState([]);
    const [loading, setLoading] = useState(true);
    const [message, setMessage] = useState({ type: '', text: '' });
    const [deletingId, setDeletingId] = useState(null);
    const [confirmDeleteId, setConfirmDeleteId] = useState(null);

    const fetchLeaves = async () => {
        try {
            const response = await axios.get('http://localhost:8000/leaves/', {
                headers: { Authorization: `Bearer ${token}` }
            });
            setLeaves(response.data);
        } catch (error) {
            console.error(error);
            setMessage({ type: 'error', text: 'Failed to load leave requests.' });
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchLeaves();
    }, []);

    const showMessage = (type, text) => {
        setMessage({ type, text });
        setTimeout(() => setMessage({ type: '', text: '' }), 3500);
    };

    const handleStatusUpdate = async (leaveId, newStatus) => {
        try {
            await axios.put(`http://localhost:8000/leaves/${leaveId}/status`, {
                status: newStatus
            }, {
                headers: { Authorization: `Bearer ${token}` }
            });
            showMessage('success', `Leave request ${newStatus} successfully!`);
            fetchLeaves();
        } catch (error) {
            console.error(error);
            showMessage('error', 'Failed to update status.');
        }
    };

    const handleDeleteInitiate = (leaveId) => {
        setConfirmDeleteId(leaveId);
    };

    const handleConfirmDelete = async () => {
        if (!confirmDeleteId) return;
        const leaveId = confirmDeleteId;
        setConfirmDeleteId(null);
        setDeletingId(leaveId);
        try {
            await deleteLeaveRequest(leaveId);
            // Optimistic: remove from local state immediately
            setLeaves(prev => prev.filter(l => l.id !== leaveId));
            showMessage('success', 'Leave request deleted.');
        } catch (error) {
            console.error(error);
            showMessage('error', error?.response?.data?.detail || 'Failed to delete request.');
        } finally {
            setDeletingId(null);
        }
    };

    const getStatusBadge = (status) => {
        const statusClasses = {
            pending: 'status-badge pending',
            approved: 'status-badge approved',
            rejected: 'status-badge rejected'
        };
        return <span className={statusClasses[status] || 'status-badge'}>{status.toUpperCase()}</span>;
    };

    if (loading) {
        return <div className="leave-list-container"><div className="loading-spinner">Loading...</div></div>;
    }

    return (
        <div className="leave-list-container">
            <ConfirmModal 
                isOpen={!!confirmDeleteId}
                title="Delete Leave Request"
                message="Are you sure you want to permanently delete this leave request? This action cannot be undone."
                confirmText="Delete"
                cancelText="Cancel"
                onConfirm={handleConfirmDelete}
                onCancel={() => setConfirmDeleteId(null)}
            />
            <h2>Leave Requests</h2>

            {message.text && (
                <div className={`message ${message.type}`}>
                    {message.text}
                </div>
            )}

            {leaves.length === 0 ? (
                <p className="no-data">No leave requests found.</p>
            ) : (
                <div className="leave-grid">
                    {leaves.map((leave) => (
                        <div key={leave.id} className={`leave-card ${leave.status}`}>
                            <div className="leave-header">
                                <h3>{leave.leave_type}</h3>
                                {getStatusBadge(leave.status)}
                            </div>
                            <div className="leave-details">
                                <p><strong>Student ID:</strong> {leave.student_id}</p>
                                <p><strong>Date:</strong> {new Date(leave.date).toLocaleDateString()}</p>
                                <p><strong>Reason:</strong> {leave.reason}</p>
                                <p><strong>Requested:</strong> {new Date(leave.created_at).toLocaleString()}</p>
                            </div>

                            <div className="leave-actions">
                                {role === 'faculty' && leave.status === 'pending' && (
                                    <>
                                        <button
                                            className="btn-approve"
                                            onClick={() => handleStatusUpdate(leave.id, 'approved')}
                                        >
                                            Approve
                                        </button>
                                        <button
                                            className="btn-reject"
                                            onClick={() => handleStatusUpdate(leave.id, 'rejected')}
                                        >
                                            Reject
                                        </button>
                                    </>
                                )}

                                {/* Delete button for approved / rejected */}
                                {(leave.status === 'approved' || leave.status === 'rejected') && (
                                    <button
                                        className="btn-delete"
                                        onClick={() => handleDeleteInitiate(leave.id)}
                                        disabled={deletingId === leave.id}
                                        title="Permanently delete this request"
                                    >
                                        {deletingId === leave.id ? 'Deleting...' : 'Delete'}
                                    </button>
                                )}
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
};

export default LeaveList;
