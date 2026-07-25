import React, { useState } from 'react';
import axios from 'axios';
import './CertificateRequest.css';

const CertificateRequest = ({ onSuccess }) => {
    const token = localStorage.getItem('access_token');
    const [certType, setCertType] = useState('Bonafide Certificate');
    const [purpose, setPurpose] = useState('');
    const [loading, setLoading] = useState(false);
    const [message, setMessage] = useState({ type: '', text: '' });

    const handleSubmit = async (e) => {
        e.preventDefault();
        setLoading(true);
        setMessage({ type: '', text: '' });

        try {
            await axios.post('http://localhost:8000/certificates/request', {
                certificate_type: 'Usage', // Categorization logic could be improved
                certificate_name: certType,
                purpose: purpose
            }, {
                headers: { Authorization: `Bearer ${token}` }
            });

            setMessage({ type: 'success', text: 'Certificate request submitted successfully!' });
            setPurpose('');
            if (onSuccess) onSuccess();
        } catch (error) {
            console.error(error);
            setMessage({ type: 'error', text: 'Failed to submit request. Please try again.' });
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="certificate-request-card">
            <h3>Request New Certificate</h3>
            <form onSubmit={handleSubmit}>
                <div className="form-group">
                    <label>Certificate Type</label>
                    <select
                        value={certType}
                        onChange={(e) => setCertType(e.target.value)}
                        className="form-control"
                    >
                        <option value="Bonafide Certificate">Bonafide Certificate</option>
                        <option value="Transfer Certificate">Transfer Certificate</option>
                        <option value="Course Completion Certificate">Course Completion Certificate</option>
                        <option value="Conduct Certificate">Conduct Certificate</option>
                    </select>
                </div>

                <div className="form-group">
                    <label>Purpose (Optional)</label>
                    <input
                        type="text"
                        value={purpose}
                        onChange={(e) => setPurpose(e.target.value)}
                        placeholder="e.g. For internship application"
                        className="form-control"
                    />
                </div>

                {message.text && (
                    <div className={`message ${message.type}`}>
                        {message.text}
                    </div>
                )}

                <button type="submit" disabled={loading} className="submit-btn" style={{ marginTop: '1rem' }}>
                    {loading ? 'Submitting...' : 'Submit Request'}
                </button>
            </form>
        </div>
    );
};

export default CertificateRequest;
