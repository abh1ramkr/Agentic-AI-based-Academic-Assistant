import { useEffect, useState } from 'react';
import { getAssignedSubjects } from '../services/api';

export default function AssignedSubjectSelect({ value, onChange, disabled }) {
    const [subjects, setSubjects] = useState([]);
    const [placeholder, setPlaceholder] = useState('Loading subjects…');

    useEffect(() => {
        let active = true;
        getAssignedSubjects()
            .then(rows => {
                if (!active) return;
                setSubjects(rows);
                setPlaceholder(rows.length ? 'Select a subject' : 'No subjects assigned');
            })
            .catch(() => {
                if (active) setPlaceholder('Could not load subjects. Reopen this form to retry.');
            });
        return () => { active = false; };
    }, []);

    return (
        <div className="form-group">
            <label htmlFor="assigned-subject" style={{ color: 'var(--text-secondary)' }}>Subject *</label>
            <select id="assigned-subject" className="chat-input" required disabled={disabled}
                value={subjects.some(s => s.code === value) ? value : ''}
                onChange={event => onChange(event.target.value)}>
                <option value="" disabled>{placeholder}</option>
                {subjects.map(s => (
                    <option key={s.code} value={s.code} style={{ color: 'CanvasText', background: 'Canvas' }}>
                        {s.name} ({s.code})
                    </option>
                ))}
            </select>
        </div>
    );
}
