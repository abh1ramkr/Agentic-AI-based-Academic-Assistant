import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { deleteCertificate } from '../services/api';
import ConfirmModal from './ConfirmModal';
import './CertificateList.css';

const CertificateList = () => {
    const token = localStorage.getItem('access_token');
    const user = JSON.parse(localStorage.getItem('user') || '{}');
    const role = user.role;
    const [certificates, setCertificates] = useState([]);
    const [loading, setLoading] = useState(true);
    const [message, setMessage] = useState({ type: '', text: '' });
    const [deletingId, setDeletingId] = useState(null);
    const [confirmDeleteId, setConfirmDeleteId] = useState(null);

    const fetchCertificates = async () => {
        try {
            const response = await axios.get('http://localhost:8000/certificates/', {
                headers: { Authorization: `Bearer ${token}` }
            });
            setCertificates(response.data);
        } catch (error) {
            console.error(error);
            setMessage({ type: 'error', text: 'Failed to load certificates.' });
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchCertificates();
    }, []);

    const showMessage = (type, text) => {
        setMessage({ type, text });
        setTimeout(() => setMessage({ type: '', text: '' }), 3500);
    };

    const handleStatusUpdate = async (certId, newStatus) => {
        try {
            await axios.put(`http://localhost:8000/certificates/${certId}/status`, {
                status: newStatus
            }, {
                headers: { Authorization: `Bearer ${token}` }
            });
            showMessage('success', `Certificate ${newStatus} successfully!`);
            fetchCertificates();
        } catch (error) {
            console.error(error);
            showMessage('error', 'Failed to update status.');
        }
    };

    const handleDeleteInitiate = (certId) => {
        setConfirmDeleteId(certId);
    };

    const handleConfirmDelete = async () => {
        if (!confirmDeleteId) return;
        const certId = confirmDeleteId;
        setConfirmDeleteId(null);
        setDeletingId(certId);
        try {
            await deleteCertificate(certId);
            // Optimistic: remove from local state immediately
            setCertificates(prev => prev.filter(c => c.id !== certId));
            showMessage('success', 'Request deleted.');
        } catch (error) {
            console.error(error);
            showMessage('error', error?.response?.data?.detail || 'Failed to delete request.');
        } finally {
            setDeletingId(null);
        }
    };

    const handleDownload = async (certId) => {
        try {
            setMessage({ type: 'info', text: 'Generating certificate PDF...' });
            const response = await fetch(`http://localhost:8000/certificates/${certId}/download`, {
                headers: { Authorization: `Bearer ${token}` }
            });

            if (!response.ok) {
                const errData = await response.json().catch(() => ({}));
                throw new Error(errData.detail || `HTTP error: ${response.status}`);
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `Certificate_${certId}.pdf`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
            showMessage('success', 'Certificate downloaded successfully!');
        } catch (error) {
            console.error('Download failed:', error);
            showMessage('error', `Download failed: ${error.message}`);
        }
    };

    const getStatusBadge = (status) => {
        const statusClasses = {
            pending: 'status-badge pending',
            approved: 'status-badge approved',
            issued: 'status-badge issued',
            rejected: 'status-badge rejected'
        };
        return <span className={statusClasses[status] || 'status-badge'}>{status.toUpperCase()}</span>;
    };

    if (loading) {
        return <div className="certificate-list-container"><div className="loading-spinner">Loading...</div></div>;
    }

    return (
        <div className="certificate-list-container">
            <ConfirmModal 
                isOpen={!!confirmDeleteId}
                title="Delete Certificate Request"
                message="Are you sure you want to permanently delete this request? This action cannot be undone."
                confirmText="Delete"
                cancelText="Cancel"
                onConfirm={handleConfirmDelete}
                onCancel={() => setConfirmDeleteId(null)}
            />
            <h2>Certificate Requests</h2>

            {message.text && (
                <div className={`message ${message.type}`}>
                    {message.text}
                </div>
            )}

            {certificates.length === 0 ? (
                <p className="no-data">No certificate requests found.</p>
            ) : (
                <div className="certificate-grid">
                    {certificates.map((cert) => (
                        <div key={cert.id} className={`certificate-card ${cert.status}`}>
                            <div className="cert-header">
                                <h3>{cert.certificate_name}</h3>
                                {getStatusBadge(cert.status)}
                            </div>
                            <div className="cert-details">
                                <p><strong>Student ID:</strong> {cert.student_id}</p>
                                <p><strong>Type:</strong> {cert.certificate_type}</p>
                                <p><strong>Requested:</strong> {new Date(cert.issue_date).toLocaleDateString()}</p>
                            </div>

                            <div className="cert-actions">
                                {(cert.status === 'approved' || cert.status === 'issued') && (
                                    <button
                                        className="download-btn"
                                        onClick={() => handleDownload(cert.id)}
                                    >
                                        Download PDF
                                    </button>
                                )}

                                {role === 'faculty' && cert.status === 'pending' && (
                                    <>
                                        <button className="btn-approve" onClick={() => handleStatusUpdate(cert.id, 'approved')}>Approve</button>
                                        <button className="btn-reject" onClick={() => handleStatusUpdate(cert.id, 'rejected')}>Reject</button>
                                    </>
                                )}

                                {role === 'faculty' && cert.status === 'approved' && (
                                    <button className="btn-issue" onClick={() => handleStatusUpdate(cert.id, 'issued')}>Mark as Issued</button>
                                )}

                                {/* Delete button for approved / rejected / issued */}
                                {(cert.status === 'approved' || cert.status === 'rejected' || cert.status === 'issued') && (
                                    <button
                                        className="btn-delete"
                                        onClick={() => handleDeleteInitiate(cert.id)}
                                        disabled={deletingId === cert.id}
                                        title="Permanently delete this request"
                                    >
                                        {deletingId === cert.id ? 'Deleting...' : 'Delete'}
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

export default CertificateList;
