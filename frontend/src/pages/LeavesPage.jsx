import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { markNotificationsByType } from '../services/api';
import LeaveRequestModal from '../components/LeaveRequestModal';
import LeaveList from '../components/LeaveList';
import './Leaves.css';

function LeavesPage() {
    const navigate = useNavigate();
    const user = JSON.parse(localStorage.getItem('user') || '{}');
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [refreshList, setRefreshList] = useState(0);

    // Auto-mark leave-related notifications as read when this page is opened
    useEffect(() => {
        markNotificationsByType('Leave').catch(() => {});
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
        <div className="leaves-page">
            <div className="leaves-header glass-card">
                <div className="header-content">
                    <div>
                        <h1 className="page-title">Leave Management</h1>
                        <p className="page-subtitle">{user.full_name} - {user.role}</p>
                    </div>
                    <div className="header-actions">
                        {user.role === 'student' && (
                            <button className="primary-btn" onClick={() => setIsModalOpen(true)}>
                                + Request Leave
                            </button>
                        )}
                        <button className="back-btn" onClick={() => navigate(user.role === 'student' ? '/student/dashboard' : '/faculty/dashboard')}>
                            ← Back to Dashboard
                        </button>
                        <button className="logout-btn" onClick={handleLogout}>
                            Logout
                        </button>
                    </div>
                </div>
            </div>

            <div className="leaves-main">
                <LeaveList key={refreshList} />
            </div>

            <LeaveRequestModal
                isOpen={isModalOpen}
                onClose={() => setIsModalOpen(false)}
                onSuccess={handleRequestSuccess}
            />
        </div>
    );
}

export default LeavesPage;
