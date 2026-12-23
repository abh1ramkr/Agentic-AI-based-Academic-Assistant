import axios from 'axios';

export const API_BASE_URL = 'http://localhost:8000';

// Create axios instance
const api = axios.create({
    baseURL: API_BASE_URL,
    headers: {
        'Content-Type': 'application/json',
    },
});

// Add request interceptor to include auth token
api.interceptors.request.use(
    (config) => {
        const token = localStorage.getItem('access_token');
        if (token) {
            config.headers.Authorization = `Bearer ${token}`;
        }
        // Prevent aggressive browser caching of GET requests (fixes stale data bugs)
        if (config.method === 'get') {
            config.headers['Cache-Control'] = 'no-cache';
            config.headers['Pragma'] = 'no-cache';
            config.headers['Expires'] = '0';
        }
        return config;
    },
    (error) => {
        return Promise.reject(error);
    }
);

// API functions
export const login = async (username, password, role) => {
    const response = await api.post('/auth/login', { username, password, role });
    return response.data;
};

export const sendChatMessage = async (query) => {
    const response = await api.post('/chat/query', { query });
    return response.data;
};


export const getNotifications = async () => {
    const response = await api.get('/notifications/');
    return response.data;
};

export const markNotificationAsRead = async (id) => {
    const response = await api.put(`/notifications/${id}/read`);
    return response.data;
};

export const markAllNotificationsRead = async () => {
    const response = await api.put('/notifications/read-all');
    return response.data;
};

export const markNotificationsByType = async (type) => {
    const response = await api.put(`/notifications/read-by-type?type=${encodeURIComponent(type)}`);
    return response.data;
};

// Returns unread attendance-alert notifications to show as chat bot messages
export const getAlertMessages = async () => {
    const response = await api.get('/notifications/?unread_alerts=1');
    // Filter to only attendance alert notifications
    return (response.data || []).filter(
        n => n.title && n.title.includes('Low Attendance') && n.is_read === 0
    );
};


export const submitLeaveRequest = async (requestData) => {
    const response = await api.post('/leaves/request', requestData);
    return response.data;
};

export const deleteCertificate = async (id) => {
    const response = await api.delete(`/certificates/${id}`);
    return response.data;
};

export const deleteLeaveRequest = async (id) => {
    const response = await api.delete(`/leaves/${id}`);
    return response.data;
};

/** Returns { certificates: N, leaves: N } pending counts for the current user */
export const getPendingCounts = async () => {
    try {
        const [certs, leaves, notifications] = await Promise.all([
            api.get('/certificates/'),
            api.get('/leaves/'),
            api.get('/notifications/')
        ]);
        const certsData = certs.data || [];
        const leavesData = leaves.data || [];
        const notifsData = notifications.data || [];

        return {
            certificates: certsData.filter(c => c.status === 'pending').length,
            leaves: leavesData.filter(l => l.status === 'pending').length,
            assignments: notifsData.filter(n => !n.is_read && n.title.toLowerCase().includes('assignment')).length,
            announcements: notifsData.filter(n => !n.is_read && n.title.toLowerCase().includes('announcement')).length,
        };
    } catch (e) {
        // Fallback to 0 if something fails (e.g. not logged in)
        return { certificates: 0, leaves: 0, assignments: 0, announcements: 0 };
    }
};

export const getAssignedSubjects = async () => (await api.get('/faculty/subjects')).data;

export const getSessionRoster = async (subjectCode) => {
    const response = await api.get("/faculty/session-roster", { params: { subject_code: subjectCode } });
    return response.data;
};

export const markAttendanceSession = async (payload) => {
    const response = await api.post('/faculty/mark-session', payload);
    return response.data;
};

export const getChatHistory = async () => {
    const response = await api.get('/chat/history');
    return response.data;
};

export const deleteChatMessages = async (messageIds) => {
    const response = await api.delete('/chat/messages', { data: { message_ids: messageIds } });
    return response.data;
};

export const clearChatHistory = async () => {
    const response = await api.delete('/chat/clear');
    return response.data;
};

// --- Helper Functions ---
const fetchWithAuth = async (url, options = {}) => {
    const token = localStorage.getItem('access_token');
    const headers = {
        'Content-Type': 'application/json',
        ...options.headers,
    };
    if (token) {
        headers['Authorization'] = `Bearer ${token}`;
    }
    const response = await fetch(`${API_BASE_URL}${url}`, {
        ...options,
        headers,
    });
    if (!response.ok) {
        let errorMsg = 'API Error';
        try {
            const errData = await response.json();
            errorMsg = errData.detail || errData.message || errorMsg;
        } catch (e) { }
        throw new Error(errorMsg);
    }
    // Return null for 204 No Content (e.g. DELETE responses with no body)
    if (response.status === 204 || response.headers.get('content-length') === '0') {
        return null;
    }
    return response.json();
};

// --- Assignments ---
export const getStudentAssignments = () => fetchWithAuth('/assignments/student');
export const getFacultyAssignments = () => fetchWithAuth('/assignments/faculty');

export const createAssignment = async (formData) => {
    const token = localStorage.getItem('access_token');
    if (!token) throw new Error('No access token found');

    const response = await fetch(`${API_BASE_URL}/assignments/`, {
        method: 'POST',
        headers: {
            'Authorization': `Bearer ${token}`
        },
        body: formData
    });

    if (!response.ok) {
        let errorMsg = 'Failed to create assignment';
        try {
            const errData = await response.json();
            errorMsg = errData.detail || errData.message || errorMsg;
        } catch (e) { }
        throw new Error(errorMsg);
    }
    return response.json();
};

export const getAssignmentDetails = (id) => fetchWithAuth(`/assignments/${id}/details`);

export const deleteAssignment = (id) => fetchWithAuth(`/assignments/${id}`, { method: 'DELETE' });

export const downloadAssignmentUrl = (id) => `${API_BASE_URL}/assignments/download/${id}`;

// --- Announcements ---
export const getStudentAnnouncements = () => fetchWithAuth('/announcements/student');
export const getFacultyAnnouncements = () => fetchWithAuth('/announcements/faculty');
export const createAnnouncement = (data) => fetchWithAuth('/announcements/', {
    method: 'POST',
    body: JSON.stringify(data)
});
export const deleteAnnouncement = (id) => fetchWithAuth(`/announcements/${id}`, {
    method: 'DELETE'
});

export default api;

export async function downloadCertificate(id) {
    const response = await api.get('/certificates/' + id + '/download', { responseType: 'blob' });
    const url = URL.createObjectURL(response.data);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'Certificate_' + id + '.pdf';
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}
