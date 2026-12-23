import re


def classify_intent(query: str) -> str:
    """
    Classify user query into one of the predefined intents.
    Prioritizes keyword and fuzzy matching for speed and robustness against typos.
    Unrecognized requests are handled by the graph.
    
    Intents:
    - attendance: Questions about class attendance
    - performance: Questions about grades, marks, exam results
    - profile: Questions about personal information
    - subjects: Questions about subjects/courses
    - recommendation: Requests for study recommendations or advice
    - certificate: Questions about certificates
    - general: General queries or greetings
    """
    
    # Define keywords for each intent
    # ── IMPORTANT: Specific/multi-word intents MUST come before generic single-word ones
    # so that e.g. "update attendance" doesn't get stolen by the generic 'attendance' intent.
    intent_keywords = {
        # ── High-priority action intents (checked first) ──────────────────
        'update_attendance': [
            # Explicit action verbs + attendance
            'update attendance', 'set attendance', 'change attendance', 'modify attendance',
            'mark attendance', 'record attendance', 'enter attendance', 'put attendance',
            'give attendance', 'make attendance',
            # "of / for" preposition patterns (action-specific — requires action verb before)
            'attendance of', 'attendance for',
            'update attendance in', 'set attendance in', 'change attendance in',
            # percentage / fraction patterns
            'attendance to',
            # natural language variants
            'set the attendance', 'update the attendance', 'change the attendance',
            'make present', 'mark present', 'make absent',
        ],
        'pending_requests': ['pending requests', 'pending approvals', 'pending applications',
                             'show requests', 'view requests', 'list requests', 'pending'],
        'approve_request': ['approve', 'reject', 'grant', 'issue', 'deny', 'accept'],
        'send_alerts': ['send alerts', 'attendance warning', 'notify students of low attendance',
                        'low attendance alert', 'warning emails', 'send low attendance'],
        'help': [
            'what can you do', 'help', 'features', 'what features', 'show features',
            'what do you support', 'how to use', 'guide', 'commands', 'options',
            'what can i ask', 'capabilities', 'list features', 'show me what you can do',
        ],
        'student_info': [
            'my students', 'list students', 'show students', 'student list', 'students i teach',
            'who are my students', 'student details', 'student info', 'students in my class',
            'show me students'
        ],

        # ── Generic / informational intents (checked after actions) ──────
        'attendance': ['attendance', 'present', 'absent', 'attend'],
        'create_assignment': [
            'post assignment', 'create assignment', 'give assignment', 'new assignment',
            'upload assignment', 'assign homework', 'assign project', 'give a project',
            'post an assignment', 'create an assignment', 'give an assignment',
            'post homework', 'create homework', 'give homework', 'make assignment', 'give students assignment'
        ],
        'assignments': ['assignments', 'assignment', 'homework', 'tutorial', 'deadline', 'due date', 'submissions'],
        'create_announcement': ['announce that', 'make an announcement', 'notify students that', 'notify that', 'module test', 'surprise test', 'no classes', 'schedule test', 'create announcement', 'publish announcement', 'send announcement'],
        'announcements': ['announcements', 'announcement', 'notice', 'upcoming test', 'events', 'tests scheduled'],
        'performance': ['marks', 'grade', 'grades', 'score', 'performance', 'performing',
                         'how am i doing', 'academic', 'exam', 'result', 'cgpa', 'gpa',
                         'how am i', 'how well'],
        'profile': ['profile', 'information', 'details', 'who am i', 'name', 'id'],
        'subjects': ['subject', 'course', 'syllabus', 'curriculum', 'semester'],
        'faculty': ['faculty', 'teacher', 'professor', 'teaches', 'teaching', 'instructor', 'who teaches'],
        'hod': ['hod', 'head of department', 'department head', 'head'],
        'recommendation': ['recommend', 'suggest', 'advice', 'help', 'improve', 'better'],
        'certificate': ['certificate', 'certification', 'document'],
        'leave_request': ['leave', 'sick', 'vacation', 'day off', 'permission', 'holiday', 'going home', 'absent tomorrow', 'duty leave', 'on duty', 'od'],
        'compose_email': [
            # Only trigger on explicit mail/email words — NOT on leave-only words
            'send email', 'compose email', 'write email', 'send mail', 'mail my teacher',
            'email my faculty', 'send a mail', 'send a message to teacher',
            'want to email', 'want to mail', 'need to send email',
            'i want to send an email', 'i want to send a mail',
            'mail the faculty', 'draft email', 'draft a mail',
            'prepare email', 'write a mail', 'email my advisor',
            'mail to faculty', 'mail to teacher', 'mail to my teacher',
            'send mail to', 'write a mail to', 'email to faculty', 'send an email to',
            'write an email', 'compose a mail', 'compose a message',
        ],
    }

    # ── PRIORITY PRE-CHECK: mail/email intent takes precedence over other intents ──
    # IMPORTANT: Only match explicit mail/email words. Leave requests must NOT be here.
    MAIL_TRIGGERS = [
        'send mail', 'send email', 'send a mail', 'send an email',
        'write mail', 'write email', 'write a mail', 'write an email',
        'compose mail', 'compose email', 'compose a mail', 'compose a message',
        'mail to', 'email to', 'draft mail', 'draft email',
        'want to mail', 'want to email', 'need to send email',
        'i want to send an email', 'i want to send a mail',
    ]

    # Helper function for keyword matching
    def get_keyword_match(text):
        text_lower = text.lower()
        
        # 0. General conversational pre-check. 
        # Instantly trap basic AI greetings/chit-chat so it doesn't try to fuzzy-match into "helpful" actions
        GENERAL_TRIGGERS = [
            'hi', 'hello', 'hey', 'how are you', 'how are u', 'what is today', 'whats today', 
            'whats up', 'what\'s up', 'good morning', 'good evening', 'good afternoon',
            'who are you', 'what are you', 'tell me a joke', 'who created you'
        ]
        
        # Exact match or starts-with for greetings
        for trigger in GENERAL_TRIGGERS:
            # If the entire message is basically just the trigger, or starts with it strongly
            if text_lower == trigger or text_lower.startswith(f"{trigger} ") or text_lower.startswith(f"{trigger},"):
                # If there is no specific academic keyword following it, it's just general chat
                if not any(acad_word in text_lower for acad_word in ['attendance', 'mark', 'leave', 'request', 'subject', 'profile']):
                    return 'general'

        # 0a. Mail intent pre-check — must run BEFORE any other keyword scan
        if any(trigger in text_lower for trigger in MAIL_TRIGGERS):
            return 'compose_email'

        # 0b. Structural attendance-update pre-check
        _subj_pct = re.search(
            r'(?:set|update|change|modify|mark|give|put|record|enter)?\s*'
            r'\b[a-z]{2,6}\s*\d{3,4}[a-z]?\b.{0,30}(?:\d+\s*%|\d+\s*/\s*\d+)',
            text_lower
        )
        if _subj_pct:
            return 'update_attendance'

        # 1. Exact keyword matching with word boundaries to prevent substring bugs (like 'id' in 'friday')
        for intent, keywords in intent_keywords.items():
            for word in keywords:
                if re.search(r'\b' + re.escape(word) + r'\b', text_lower):
                    return intent
        
        # 2. Fuzzy matching removed: LLM semantic fallback handles typos infinitely better.
        return None

    # Try keyword matching first
    matched_intent = get_keyword_match(query)
    if matched_intent:
        return matched_intent

    return "general"
