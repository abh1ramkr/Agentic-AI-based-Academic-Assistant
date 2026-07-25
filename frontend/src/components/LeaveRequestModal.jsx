import { useState } from 'react';
import { submitLeaveRequest } from '../services/api';
import SuccessModal from './SuccessModal';
import './LeaveRequestModal.css';

const LeaveRequestModal = ({ isOpen, onClose, onSuccess }) => {
    const [formData, setFormData] = useState({
        leave_type: 'Leave Early',
        date: new Date().toISOString().split('T')[0],
        reason: ''
    });
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');
    const [showSuccess, setShowSuccess] = useState(false);

    const handleChange = (e) => {
        setFormData({
            ...formData,
            [e.target.name]: e.target.value
        });
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        setLoading(true);
        setError('');

        try {
            await submitLeaveRequest(formData);
            // Reset form
            setFormData({
                leave_type: 'Leave Early',
                date: new Date().toISOString().split('T')[0],
                reason: ''
            });
            setShowSuccess(true);
        } catch (err) {
            setError(err.response?.data?.detail || 'Failed to submit request');
        } finally {
            setLoading(false);
        }
    };

    const handleSuccessClose = () => {
        setShowSuccess(false);
        if (onSuccess) onSuccess();
        onClose();
    };

    if (!isOpen && !showSuccess) return null;

    if (showSuccess) {
        return (
            <SuccessModal 
                isOpen={true}
                title="Request Submitted"
                message="Your leave request has been sent for approval successfully."
                onClose={handleSuccessClose}
            />
        );
    }

    return (
        <div className="modal-overlay">
            <div className="modal-content glass-card">
                <div className="modal-header">
                    <h2>Request Leave</h2>
                    <button className="close-btn" onClick={onClose}>&times;</button>
                </div>

                <form onSubmit={handleSubmit} className="leave-form">
                    <div className="form-group">
                        <label>Leave Type</label>
                        <select
                            name="leave_type"
                            value={formData.leave_type}
                            onChange={handleChange}
                            className="form-input"
                        >
                            <option value="Leave Early">Leave Early</option>
                            <option value="Sick Leave">Sick Leave</option>
                            <option value="On Duty">On Duty</option>
                            <option value="Other">Other</option>
                        </select>
                    </div>

                    <div className="form-group">
                        <label>Date</label>
                        <input
                            type="date"
                            name="date"
                            value={formData.date}
                            onChange={handleChange}
                            required
                            className="form-input"
                        />
                    </div>

                    <div className="form-group">
                        <label>Reason</label>
                        <textarea
                            name="reason"
                            value={formData.reason}
                            onChange={handleChange}
                            required
                            placeholder="Please explain why you need to leave..."
                            className="form-input textarea"
                            rows="4"
                        />
                    </div>

                    {error && <div className="error-message">{error}</div>}

                    <div className="form-actions">
                        <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
                        <button type="submit" className="btn-primary" disabled={loading}>
                            {loading ? 'Submitting...' : 'Submit Request'}
                        </button>
                    </div>
                </form>
            </div>
        </div>
    );
};

export default LeaveRequestModal;
