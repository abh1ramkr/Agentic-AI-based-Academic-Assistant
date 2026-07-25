import './ConfirmModal.css';

const AlertModal = ({ isOpen, title, message, onClose, closeText = "OK" }) => {
    if (!isOpen) return null;

    return (
        <div className="modal-overlay" style={{ zIndex: 10000 }}>
            <div className="modal-content confirm-modal glass-card">
                <div style={{color: '#ef4444', marginBottom: '16px', display: 'flex', justifyContent: 'center'}}>
                    <div style={{ background: 'rgba(239, 68, 68, 0.1)', padding: '16px', borderRadius: '50%' }}>
                        <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                            <circle cx="12" cy="12" r="10"></circle>
                            <line x1="12" y1="8" x2="12" y2="12"></line>
                            <line x1="12" y1="16" x2="12.01" y2="16"></line>
                        </svg>
                    </div>
                </div>
                <h3>{title || "Alert"}</h3>
                <p>{message}</p>
                <div className="confirm-actions">
                    <button className="btn-secondary" onClick={onClose}>{closeText}</button>
                </div>
            </div>
        </div>
    );
};

export default AlertModal;
