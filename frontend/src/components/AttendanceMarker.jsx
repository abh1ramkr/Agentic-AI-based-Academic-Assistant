import { useState, useEffect } from 'react';
import { getAssignedSubjects, getSessionRoster, markAttendanceSession } from '../services/api';
import './AttendanceMarker.css';

function AttendanceMarker({ onClose }) {
    const [selectedSubject, setSelectedSubject] = useState('');
    const [date, setDate] = useState(new Date().toISOString().split('T')[0]);
    const [roster, setRoster] = useState([]);      // [{student_id, name, percentage}]
    const [attendance, setAttendance] = useState({}); // {student_id: true/false}
    const [loading, setLoading] = useState(false);
    const [submitting, setSubmitting] = useState(false);
    const [result, setResult] = useState(null);
    const [error, setError] = useState('');

    const [subjects, setSubjects] = useState(null);

    useEffect(() => {
        let active = true;
        getAssignedSubjects()
            .then(rows => { if (active) setSubjects(rows); })
            .catch(() => { if (active) setError('Could not load your assigned subjects.'); });
        return () => { active = false; };
    }, []);

    const selectSubject = (code) => {
        setRoster([]);
        setAttendance({});
        setError('');
        setResult(null);
        setLoading(Boolean(code));
        setSelectedSubject(code);
    };

    useEffect(() => {
        if (!selectedSubject) return;
        let active = true;
        getSessionRoster(selectedSubject)
            .then(({ students }) => {
                if (!active) return;
                setRoster(students);
                setAttendance(Object.fromEntries(students.map(s => [s.student_id, true])));
            })
            .catch(() => { if (active) setError('Failed to load student roster.'); })
            .finally(() => { if (active) setLoading(false); });
        return () => { active = false; };
    }, [selectedSubject]);

    const toggle = (student_id) => {
        setAttendance(prev => ({ ...prev, [student_id]: !prev[student_id] }));
    };

    const markAll = (present) => {
        const next = {};
        roster.forEach(s => { next[s.student_id] = present; });
        setAttendance(next);
    };

    const handleSubmit = async () => {
        if (!selectedSubject || roster.length === 0) return;
        setSubmitting(true);
        setError('');
        try {
            const records = roster.map(s => ({
                student_id: s.student_id,
                present: attendance[s.student_id] ?? true,
            }));
            const res = await markAttendanceSession({
                subject_code: selectedSubject,
                date,
                records,
            });
            setResult(res);
        } catch {
            setError('Failed to save attendance. Please try again.');
        } finally {
            setSubmitting(false);
        }
    };

    const presentCount = Object.values(attendance).filter(Boolean).length;
    const absentCount = roster.length - presentCount;

    return (
        <div className="am-overlay" onClick={e => e.target === e.currentTarget && onClose()}>
            <div className="am-modal">
                {/* Header */}
                <div className="am-header">
                    <div>
                        <h2 className="am-title">Mark Attendance</h2>
                        <p className="am-subtitle">Select a subject and toggle each student's status</p>
                    </div>
                    <button className="am-close" onClick={onClose}>✕</button>
                </div>

                {/* Controls */}
                <div className="am-controls">
                    <select
                        className="am-select"
                        value={selectedSubject}
                        disabled={submitting || !subjects?.length}
                        onChange={e => selectSubject(e.target.value)}
                    >
                        <option value="">{!subjects && !error ? 'Loading subjects…' : 'Select subject'}</option>
                        {subjects?.map(s => (
                            <option key={s.code} value={s.code}>{s.code} · {s.name}</option>
                        ))}
                    </select>

                    <input
                        type="date"
                        className="am-date"
                        value={date}
                        onChange={e => setDate(e.target.value)}
                    />
                </div>

                {/* Bulk buttons */}
                {roster.length > 0 && !result && (
                    <div className="am-bulk-row">
                        <button className="am-bulk-btn present" onClick={() => markAll(true)}>
                            All Present
                        </button>
                        <button className="am-bulk-btn absent" onClick={() => markAll(false)}>
                            All Absent
                        </button>
                        <span className="am-summary">
                            {presentCount} present · {absentCount} absent
                        </span>
                    </div>
                )}

                {/* Roster */}
                <div className="am-roster">
                    {subjects?.length === 0 && <p className="am-loading">No subjects assigned.</p>}
                    {selectedSubject && !loading && !error && !roster.length && (
                        <p className="am-loading">No students enrolled in this subject.</p>
                    )}
                    {loading && <p className="am-loading">Loading students…</p>}
                    {error && <p className="am-error">{error}</p>}

                    {!loading && !result && roster.map(student => {
                        const isPresent = attendance[student.student_id] ?? true;
                        return (
                            <div
                                key={student.student_id}
                                className={`am-student-row ${isPresent ? 'present' : 'absent'}`}
                                onClick={() => toggle(student.student_id)}
                            >
                                <div className="am-student-info">
                                    <span className="am-student-name">{student.name}</span>
                                    <span className="am-student-id">{student.student_id}</span>
                                </div>
                                <div className="am-student-right">
                                    <span className={`am-pct ${student.percentage < 75 ? 'low' : ''}`}>
                                        {student.percentage}%
                                    </span>
                                    <div className={`am-toggle ${isPresent ? 'on' : 'off'}`}>
                                        {isPresent ? 'Present' : 'Absent'}
                                    </div>
                                </div>
                            </div>
                        );
                    })}

                    {/* Success result */}
                    {result && (
                        <div className="am-result">
                            <div className="am-result-icon">✅</div>
                            <h3>Attendance Saved!</h3>
                            <p>
                                <strong>{result.present}</strong> present ·{' '}
                                <strong>{result.absent}</strong> absent
                            </p>
                            {result.low_attendance_notified > 0 && (
                                <p className="am-notif-note">
                                    ⚠️ {result.low_attendance_notified} student(s) notified for low attendance
                                </p>
                            )}
                            <button className="am-done-btn" onClick={onClose}>Done</button>
                        </div>
                    )}
                </div>

                {/* Footer */}
                {!result && roster.length > 0 && (
                    <div className="am-footer">
                        <button
                            className="am-submit-btn"
                            onClick={handleSubmit}
                            disabled={submitting || roster.length === 0}
                        >
                            {submitting ? 'Saving...' : 'Submit Attendance'}
                        </button>
                    </div>
                )}
            </div>
        </div>
    );
}

export default AttendanceMarker;
