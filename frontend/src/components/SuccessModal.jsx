import './ConfirmModal.css';

const SuccessModal = ({ isOpen, title, message, onClose, closeText = "OK" }) => {
    if (!isOpen) return null;

    return (
        <div className="modal-overlay" style={{ zIndex: 10000 }}>
            <div className="modal-content confirm-modal glass-card">
                <div style={{color: '#4ade80', marginBottom: '16px', display: 'flex', justifyContent: 'center'}}>
                    <div style={{ background: 'rgba(74, 222, 128, 0.1)', padding: '16px', borderRadius: '50%' }}>
                        <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                            <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path>
                            <polyline points="22 4 12 14.01 9 11.01"></polyline>
                        </svg>
                    </div>
                </div>
                <h3>{title}</h3>
                <p>{message}</p>
                <div className="confirm-actions">
                    <button className="btn-primary" onClick={onClose}>{closeText}</button>
                </div>
            </div>
        </div>
    );
};

export default SuccessModal;
