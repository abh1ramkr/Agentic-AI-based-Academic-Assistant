import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { markNotificationsByType } from '../services/api';
import CertificateRequest from '../components/CertificateRequest';
import CertificateList from '../components/CertificateList';
import './Certificates.css';

function CertificatesPage() {
    const navigate = useNavigate();
    const user = JSON.parse(localStorage.getItem('user') || '{}');
    const [refreshList, setRefreshList] = useState(0);

    // Auto-mark certificate-related notifications as read when this page is opened
    useEffect(() => {
        markNotificationsByType('Certificate').catch(() => {});
    }, []);

    const handleLogout = () => {
        localStorage.removeItem('access_token');
        localStorage.removeItem('user');
        navigate('/');
    };

    const handleRequestSuccess = () => {
        setRefreshList(prev => prev + 1); // Trigger list refresh
    };

    return (
        <div className="certificates-page">
            <div className="certificates-header glass-card">
                <div className="header-content">
                    <div>
                        <h1 className="page-title">Certificate Management</h1>
                        <p className="page-subtitle">{user.full_name} - {user.role}</p>
                    </div>
                    <div className="header-actions">
                        <button className="back-btn" onClick={() => navigate(user.role === 'student' ? '/student/dashboard' : '/faculty/dashboard')}>
                            ← Back to Dashboard
                        </button>
                        <button className="logout-btn" onClick={handleLogout}>
                            Logout
                        </button>
                    </div>
                </div>
            </div>

            <div className="certificates-main">
                {user.role === 'student' && (
                    <div className="request-section">
                        <CertificateRequest onSuccess={handleRequestSuccess} />
                    </div>
                )}

                <div className="list-section">
                    <CertificateList key={refreshList} />
                </div>
            </div>
        </div>
    );
}

export default CertificatesPage;
