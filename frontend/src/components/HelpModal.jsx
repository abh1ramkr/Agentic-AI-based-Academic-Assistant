import './HelpModal.css';

// ── Data ─────────────────────────────────────────────────────────────
const STUDENT_SECTIONS = [
    {
        title: '🎓 Attendance Tracking',
        desc: 'Checks your real-time attendance across all enrolled subjects. Calculates how many classes you need to attend to cross the mandatory 75% threshold, and warns you if you are close to falling short.',
        examples: [
            'What is my attendance?',
            'Show my attendance in AIML502.',
            'How many classes do I need to reach 75% in CS501?',
            'Am I at risk of being short in attendance?'
        ]
    },
    {
        title: '📊 Academic Performance & Grades',
        desc: 'Retrieves your latest test scores, mid-term marks, internal assessments, and provides a breakdown of your academic standing subject-wise.',
        examples: [
            'Show my marks.',
            'How am I performing this semester?',
            'What is my grade in CS501?',
            'Give me a summary of my mid-term results.'
        ]
    },
    {
        title: '📋 Assignments',
        desc: 'View all assignments assigned to your semester. Click on any assignment card to expand it and see detailed information. If the faculty did not provide details, our AI Agent automatically reads the uploaded question file and generates a concise 2–3 line summary for you. Download attached files directly from the list.',
        examples: [
            'Show my assignments.',
            'What assignments do I have?',
            '(Click any assignment card to expand it for AI-generated details)',
            '(Click "Download File" to securely download the question paper)'
        ]
    },
    {
        title: '📣 Announcements & Events',
        desc: 'Stay updated with the latest announcements and events posted by your faculty. The page auto-refreshes every 20 seconds to ensure you never miss an update.',
        examples: [
            'Show my announcements.',
            'Are there any upcoming events?',
            '(Navigate to the Announcements page via the sidebar)'
        ]
    },
    {
        title: '🔔 Smart Notifications',
        desc: 'The notification bell in the top-right corner of your dashboard shows real-time alerts for new assignments, upcoming deadlines (1 day and 3 hours prior), new announcements, and events coming up in less than a day. Click a notification to be taken directly to the relevant page.',
        examples: [
            '(Click the bell icon to view all notifications)',
            '(Click an assignment notification to go to the Assignments page)',
            '(Click an announcement notification to go to the Announcements page)'
        ]
    },
    {
        title: '📝 Administrative Requests (Leaves & Certificates)',
        desc: 'Submit official leave requests or certificate applications directly through the chatbot. The AI opens the correct form for you, and you can track the status of all your past requests.',
        examples: [
            'I need a bonafide certificate.',
            'I want to apply for sick leave tomorrow.',
            'Request an attendance certificate.',
            'Submit a leave for next Monday.'
        ]
    },
    {
        title: '✉️ Smart Email Composition',
        desc: 'Generates a professional, contextual email draft and instantly opens your default email client with the "To", "Subject", and "Body" pre-filled. Great for reaching out to faculty about low marks or attendance.',
        examples: [
            'Send an email to my teacher about my low attendance.',
            'Write an email to my faculty requesting leave for next week.',
            'Email my professor about my grade in CS501.'
        ]
    },
    {
        title: '🧠 AI Study Recommendations',
        desc: 'Analyzes your current grades and attendance to give personalized, actionable advice on what subjects to prioritize, which areas to improve, and how to balance your workload.',
        examples: [
            'Give me study recommendations.',
            'How can I improve my performance this semester?',
            'Which subject should I focus on most?'
        ]
    },
    {
        title: '📚 Subject & Faculty Information',
        desc: 'Quickly look up the full list of subjects for your semester, who is teaching each subject, and general department information.',
        examples: [
            'What subjects do I have this semester?',
            'Who teaches AIML502?',
            'Who is the HOD of the AI department?',
            'List all subjects in semester 5.'
        ]
    }
];

const FACULTY_SECTIONS = [
    {
        title: '✅ Conversational Attendance Marking',
        desc: 'Mark an entire class\'s attendance in one natural sentence. Uses inclusion/exclusion logic — you can say "Everyone present except..." or "Only these students were absent". The AI figures out who attended and updates the database instantly.',
        examples: [
            'Mark attendance for AIML501 today — everyone present except Rahul and Priya.',
            'Everyone absent except Arjun in CS502.',
            'Mark AIML501 attendance: all present.',
            'Absent students in CS501: Rahul, Anjali, Meera.'
        ]
    },
    {
        title: '🔧 Individual Attendance Adjustments',
        desc: 'Tweak a specific student\'s attendance record by percentage or exact class counts instantly through the chat.',
        examples: [
            'Update attendance of Rahul in AIML502 to 75%.',
            'Set Rahul\'s AIML502 attendance to 38/50.',
            'Update Priya\'s attendance in CS501.'
        ]
    },
    {
        title: '📋 Assignment Management',
        desc: 'Create assignments for specific subjects with optional deadlines and file attachments (PDF, DOCX, ZIP etc.). Students in the relevant semester will see them automatically. Delete any assignment you created — it is removed from the database and file storage instantly.',
        examples: [
            '(Click "+ Create Assignment" button on the Assignments page)',
            '(Fill in subject code, title, optional description, deadline, and upload a file)',
            '(Click "Delete" on any assignment card to permanently remove it)',
            'Draft an assignment for AIML502 due next Friday.'
        ]
    },
    {
        title: '📣 Announcements & Events',
        desc: 'Post announcements to students of a specific subject. Optionally attach an event date. All students enrolled in that subject see the announcement, and they receive an automatic notification. You can also delete announcements you have posted.',
        examples: [
            '(Click "+ New Announcement" on the Announcements page)',
            '(Enter a subject code, message, and optional event date)',
            '(Click "Delete" on any announcement card to remove it)'
        ]
    },
    {
        title: '💬 Conversational Approval Flow',
        desc: 'View all pending leave and certificate requests in the chat, and approve or reject them directly using simple numbered shorthand — no clicking needed.',
        examples: [
            'Show pending requests.',
            'Approve 1.',
            'Reject Rahul\'s leave.',
            'Approve certificate #3.',
            'Reject all leave requests.'
        ]
    },
    {
        title: '⚠️ Low Attendance Alerts',
        desc: 'Triggers a scan of all students. Anyone falling below the 75% threshold across any subject gets a warning notification pushed to their account.',
        examples: [
            'Send low attendance alerts.',
            'Notify students with attendance below 75%.',
            'Check who has dangerously low attendance.'
        ]
    },
    {
        title: '🔔 Smart Notifications',
        desc: 'The notification bell shows incoming leave/certificate requests as they come in. Dashboard counters for pending certificates and leaves are refreshed every 30 seconds automatically. Click a notification to navigate directly to the related section.',
        examples: [
            '(Bell icon top-right shows pending leave / certificate counts)',
            '(Counters are shown on the dashboard cards in real-time)',
            '(Upcoming assignment deadlines trigger auto-alerts 1 day and 3 hours before)'
        ]
    },
    {
        title: '👥 Student & Subject Directory',
        desc: 'Look up the full list of students you teach, their subject mappings, or find out your own teaching load and department details.',
        examples: [
            'Show my students.',
            'List students I teach.',
            'What subjects do I teach?',
            'Show Rahul\'s full profile.'
        ]
    },
    {
        title: '✉️ Faculty-to-Student Email Drafts',
        desc: 'Generate professional warning or notification emails addressed to a specific student and pre-fill your mail client instantly.',
        examples: [
            'Send an email to Rahul about his low attendance.',
            'Write a warning mail to Priya about her assignment submission.',
            'Draft a notice to all students about the upcoming exam.'
        ]
    },
    {
        title: '📊 Attendance Marker UI',
        desc: 'Use the interactive Attendance Marker panel (accessible from the sidebar) to mark attendance visually by clicking student toggles — a faster alternative when you have a roster in front of you.',
        examples: [
            '(Open sidebar → "Mark Attendance" to launch the panel)',
            '(Select subject and date, toggle each student present/absent, then submit)'
        ]
    }
];


// ── Icons ────────────────────────────────────────────────────────────
const CloseIcon = () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <line x1="18" y1="6" x2="6" y2="18"></line>
        <line x1="6" y1="6" x2="18" y2="18"></line>
    </svg>
);

const BookIcon = () => (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"></path>
        <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"></path>
    </svg>
);

const SectionIcon = () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M22 12h-4l-3 9L9 3l-3 9H2"></path>
    </svg>
);

// ── Component ─────────────────────────────────────────────────────────
function HelpModal({ role, onClose }) {
    const isStudent = role === 'student';
    const sections = isStudent ? STUDENT_SECTIONS : FACULTY_SECTIONS;
    const badgeClass = isStudent ? 'badge-student' : 'badge-faculty';
    const badgeLabel = isStudent ? 'Student Profile' : 'Faculty Access';
    const subtitle = isStudent
        ? 'Learn how to interact with your Academic AI Assistant'
        : 'All commands and flows available to Faculty members';

    // Close on backdrop click
    const handleBackdropClick = (e) => {
        if (e.target === e.currentTarget) onClose();
    };

    // Close on Escape key
    const handleKeyDown = (e) => {
        if (e.key === 'Escape') onClose();
    };

    return (
        <div
            className="help-overlay-container"
            onClick={handleBackdropClick}
            onKeyDown={handleKeyDown}
            role="dialog"
            aria-modal="true"
            aria-label="Features Guide"
            tabIndex={-1}
        >
            <div className="help-modal">
                <div className="help-modal-header">
                    <div className="help-modal-icon">
                        <BookIcon />
                    </div>
                    <div className="help-modal-title-group">
                        <h2 className="help-modal-title">
                            Feature Guide
                            <span className={`help-section-badge ${badgeClass}`}>{badgeLabel}</span>
                        </h2>
                        <p className="help-modal-subtitle">{subtitle}</p>
                    </div>
                    <button className="help-close-btn" onClick={onClose} aria-label="Close">
                        <CloseIcon />
                    </button>
                </div>

                <div className="help-modal-body">
                    {sections.map((sec, i) => (
                        <div className="help-section" key={i}>
                            <div className="help-section-header">
                                <span className="help-section-icon"><SectionIcon /></span>
                                <h3 className="help-section-title">{sec.title}</h3>
                            </div>
                            <div className="help-section-card">
                                <p className="help-section-desc">{sec.desc}</p>
                                <div className="help-examples">
                                    {sec.examples.map((ex, j) => (
                                        <span className="help-example" key={j}>
                                            <span className="help-example-dot" />
                                            {ex}
                                        </span>
                                    ))}
                                </div>
                            </div>
                        </div>
                    ))}
                </div>

                <div className="help-modal-footer">
                    <p className="help-footer-text">
                        Type any of the examples above in the chat, or rephrase them naturally.
                        To view this guide again, type <strong>'help'</strong> at any time.
                    </p>
                </div>
            </div>
        </div>
    );
}

export default HelpModal;
