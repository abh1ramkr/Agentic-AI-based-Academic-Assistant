from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, date, timedelta
import re

from config import settings
from utils.sse_manager import sse_manager
from agents.intent_classifier import classify_intent
from services.student_service import get_attendance, analyze_performance, get_student_info, search_students
from services.faculty_service import (
    get_faculty_info, get_faculty_subjects,
    get_pending_requests, process_request_status, trigger_attendance_alerts,
    get_request_by_student_name, get_students_by_faculty
)
from services.department_service import (
    get_faculty_by_subject, get_subjects_by_semester,
    get_hod_info, get_all_faculty, search_faculty
)
from models.database import StudentProfile, Attendance, FacultySubjectMapping, Subject, ChatHistory, Assignment, Announcement
from utils.logger import log_agent_action
from utils.formatters import (
    format_attendance_response,
    format_performance_response,
    format_student_info,
    format_faculty_info,
    format_faculty_subjects,
    format_student_info_response,
    format_attendance_update_response,
    format_simple_message_response,
    format_pending_requests_response,
    format_subjects_response
)

import google.generativeai as genai

def strip_emojis(text: str) -> str:
    """Removes all standard emojis from a string."""
    if not isinstance(text, str):
        return text
    # Match standard emoji ranges
    emoji_pattern = re.compile(
        "["
        "\U0001f600-\U0001f64f"  # emoticons
        "\U0001f300-\U0001f5ff"  # symbols & pictographs
        "\U0001f680-\U0001f6ff"  # transport & map symbols
        "\U0001f1e0-\U0001f1ff"  # flags (iOS)
        "\U00002702-\U000027b0"
        "\U000024c2-\U0001f251"
        "]+", flags=re.UNICODE)
    return emoji_pattern.sub(r'', text).strip()

def get_recent_chat_history(db: Session, user_id: int, limit: int = 5) -> str:
    """Fetches the most recent chat history for a user and formats it as a conversation transcript."""
    if not db or not user_id:
        return ""
    try:
        messages = db.query(ChatHistory).filter(ChatHistory.user_id == user_id).order_by(ChatHistory.timestamp.desc()).limit(limit).all()
        if not messages:
            return ""
        messages.reverse()
        history_text = "\n".join([f"{'User' if msg.role == 'user' else 'Assistant'}: {msg.message}" for msg in messages])
        return f"\nPrevious conversation:\n{history_text}\n"
    except Exception as e:
        print(f"Error fetching chat history: {e}")
        return ""

# ── Multi-turn conversation state (per user) ────────────────────────────────
# Keyed by user_id (int). Stores the current attendance-marking conversation step.
_attend_state: dict[int, dict] = {}

# Keyed by user_id (int). Stores partial state for single-student attendance update.
_update_state: dict[int, dict] = {}

# Keyed by user_id (int). Stores the last shown pending-request list
_req_state: dict[int, list] = {}

# Keyed by user_id (int). Leave request conversational state.
_leave_state: dict[int, dict] = {}

# Keyed by user_id (int). Certificate request conversational state.
_cert_state: dict[int, dict] = {}


def resolve_subject_code(db: Session, queried_code: str) -> str:
    """Helper to fuzzy match a user-provided subject code against available subjects in the DB
    to handle typos (e.g., AMIL502 -> AIML502)."""
    if not queried_code:
        return None
        
    queried_code = queried_code.upper().replace(' ', '')
    
    # 1. Exact Match
    exact_match = db.query(Subject).filter(Subject.subject_code == queried_code).first()
    if exact_match:
        return exact_match.subject_code
        
    # 2. Fuzzy Match
    all_subjects = db.query(Subject.subject_code).all()
    all_codes = [s[0].upper() for s in all_subjects]
    
    import difflib
    matches = difflib.get_close_matches(queried_code, all_codes, n=1, cutoff=0.7)
    if matches:
        return matches[0]
        
    return queried_code # fallback to user's input if no close match


def _resolve_req_shorthand(query: str, req_list: list):
    """
    If the query contains a bare number / ordinal word that refers to a request
    in req_list, return that request dict.  Otherwise return None.

    Supports: '1', '2', 'first', 'second', 'third', '1st', '2nd', '3rd', '4th' …
    """
    import re as _re
    ORDINALS = {
        'first': 1, '1st': 1,
        'second': 2, '2nd': 2,
        'third': 3, '3rd': 3,
        'fourth': 4, '4th': 4,
        'fifth': 5, '5th': 5,
    }
    ql = query.lower()
    # check ordinal words first
    for word, idx in ORDINALS.items():
        if word in ql:
            if 1 <= idx <= len(req_list):
                return req_list[idx - 1]
            return None
    # check bare number (not preceded by '#' to avoid matching full IDs like #3)
    m = _re.search(r'(?<!#)\b([1-9]\d*)\b', ql)
    if m:
        idx = int(m.group(1))
        if 1 <= idx <= len(req_list):
            return req_list[idx - 1]
    return None

async def generate_llm_response(query: str, data: dict, context: str, db: Session | None = None, user_id: int | None = None) -> str | None:
    """Generate a natural language response using Groq LLM, grounded in provided data"""
    try:
        from groq import AsyncGroq
        from config import settings as _settings
        if not _settings.GROQ_API_KEY:
            return None
        
        client = AsyncGroq(api_key=_settings.GROQ_API_KEY)

        system_prompt = f"""
        You are an academic assistant. Your task is to answer the user's query based strictly on the provided data.
        
        Use the previous conversation only if it is relevant to the current question.
        If the question is unrelated, answer independently.

        Context: {context}
        Data: {str(data)}

        Guidelines:
        - Be concise, friendly, and professional.
        - You are an Academic Administration Assistant. Only reference the provided database data.
        - STRICTLY answer ONLY based on the provided Data. Do not use any outside knowledge.
        - If the user asks for a summary, give a brief summary. For specific details, give only that detail.
        - Do not hallucinate information not present in the Data.
        - If the data contains warnings about low attendance (classes needed for 75%), mention them prominently.
        - If the data represents a successful action (like an update), confirm it clearly to the user.
        """
        chat_history_str = get_recent_chat_history(db, user_id) if (db and user_id) else ""
        chat_completion = await client.chat.completions.create(
            messages=[{"role": "user", "content": f"{system_prompt}\n{chat_history_str}\nCurrent question: {query}"}],
            model="llama-3.1-8b-instant"
        )
        return strip_emojis(chat_completion.choices[0].message.content.strip())
    except Exception as e:
        print(f"LLM Generation failed: {e}")
        return None

async def generate_general_llm_response(query: str, role: str, db: Session | None = None, user_id: int | None = None) -> str | None:
    """Generate a friendly Gemini response for general / conversational queries."""
    try:
        from groq import AsyncGroq
        from config import settings as _settings
        if not _settings.GROQ_API_KEY:
            return None
        client = AsyncGroq(api_key=_settings.GROQ_API_KEY)
        prompt = f"""You are AcadAssist, a friendly and intelligent AI-powered academic assistant for a college management system.
A {role} is talking to you.

You can help with: attendance tracking, academic grades/performance, subjects & faculty info, 
leave requests, certificate requests, email drafting, study recommendations, assignments, 
announcements, and for faculty: marking attendance, approving requests, sending alerts, managing assignments/announcements.

Guidelines:
- If this is a greeting (hi, hello, hey, how are you), respond warmly and briefly introduce yourself.
- If the question seems academic (e.g. "how did I do this term?", "am I doing okay?"), respond conversationally 
  AND gently note that you can fetch the actual data if they ask you directly.
- If the question is off-topic or unclear, gently and helpfully redirect them to ask about their academics.
- Do NOT invent or make up any specific academic data (marks, attendance numbers etc.).
- Keep responses under 3 sentences. Be warm and concise.
- Suggest typing 'help' to see all features if relevant.
"""
        chat_history_str = get_recent_chat_history(db, user_id) if (db and user_id) else ""
        chat_completion = await client.chat.completions.create(
            messages=[{"role": "user", "content": f"{prompt}\n{chat_history_str}\nUser: {query}"}],
            model="llama-3.1-8b-instant",
            temperature=0.7
        )
        return chat_completion.choices[0].message.content.strip()
    except Exception as e:
        print(f"General LLM response failed: {e}")
        return None



def handle_help_response(role: str) -> str:
    """Return a rich feature guide for the given role."""
    if role == "student":
        return (
            "**Hi! Here's everything I can help you with:**\n\n"
            "**Attendance**\n"
            "   • *'What is my attendance?'*\n"
            "   • *'Show my attendance in AIML502'*\n"
            "   • *'How many classes do I need to attend to reach 75%?'*\n\n"
            "**Academic Performance**\n"
            "   • *'Show my marks'*\n"
            "   • *'How am I performing?'*\n"
            "   • *'What is my grade in CS501?'*\n\n"
            "**Subjects & Faculty**\n"
            "   • *'What subjects do I have this semester?'*\n"
            "   • *'Who teaches AIML502?'*\n"
            "   • *'Who is the HOD?'*\n\n"
            "**My Profile**\n"
            "   • *'Show my profile'*\n"
            "   • *'What is my student ID?'*\n\n"
            "**Certificates**\n"
            "   • *'I need a bonafide certificate'*\n"
            "   • *'Request a certificate'*\n\n"
            "**Leave Requests**\n"
            "   • *'I want to take a leave tomorrow'*\n"
            "   • *'Apply for sick leave'*\n\n"
            "**Email Faculty**\n"
            "   • *'Send an email to my teacher about attendance'*\n"
            "   • *'Write an email to faculty about leave'*\n\n"
            "**Study Recommendations**\n"
            "   • *'Give me study recommendations'*\n"
            "   • *'How can I improve my performance?'*"
        )
    else:  # faculty
        return (
            "**Hi! Here's everything I can help you with:**\n\n"
            "**Mark / Update Attendance**\n"
            "   • *'Mark attendance'* → guided step-by-step flow\n"
            "   • One-liner: *'Mark AIML501 today — everyone present except Rahul'*\n"
            "   • *'Update attendance of Rahul in AIML502 to 75%'*\n"
            "   • *'Set Rahul AIML502 38/50'*\n\n"
            "**Pending Requests**\n"
            "   • *'Show pending requests'*\n"
            "   • *'Any pending approvals?'*\n\n"
            "**Approve / Reject Requests**\n"
            "   • *'Approve 1'* (after seeing the list)\n"
            "   • *'Reject Rahul\\'s leave'*\n"
            "   • *'Approve leave #3'*\n\n"
            "**Low Attendance Alerts**\n"
            "   • *'Send low attendance alerts'*\n"
            "   • *'Notify students with attendance below 75%'*\n\n"
            "**My Students**\n"
            "   • *'Show my students'*\n"
            "   • *'List students I teach'*\n\n"
            "**Subjects & Profile**\n"
            "   • *'What subjects do I teach?'*\n"
            "   • *'Show my profile'*\n\n"
            "**Email a Student**\n"
            "   • *'Send an email to Rahul about attendance'*\n"
            "   • *'Write a mail to Priya'*"
        )

async def handle_query(db: Session, user_id: int, query: str, role: str, profile_id: str):
    """
    Main agent executor that processes user queries.
    """
    # Classify the intent (also needed by chat.py for the response envelope)
    intent = classify_intent(query)

    data = {}
    context = ""
    formatter = None

    # Route to appropriate service based on intent and role
    try:
        # ── Early-exit: if faculty is mid-attendance-marking flow, bypass the
        # intent router entirely so messages like 'today' or a date string are
        # handled by the state machine instead of being misclassified.
        if role == "faculty" and user_id in _attend_state:
            result = await handle_mark_attendance_flow(db, query, profile_id, user_id)
            log_agent_action(user_id, query, "update_attendance", result)
            return result

        # ── Early-exit: if faculty is mid single-student update flow, route back.
        if role == "faculty" and user_id in _update_state:
            result = await handle_student_update_flow(db, query, profile_id, user_id)
            log_agent_action(user_id, query, "update_attendance", result)
            return result

        # ── Early-exit: if student is mid leave-request flow.
        if role == "student" and user_id in _leave_state:
            result = await handle_leave_flow(db, query, user_id)
            log_agent_action(user_id, query, "leave_request", str(result))
            return result

        # ── Early-exit: if student is mid certificate-request flow.
        if role == "student" and user_id in _cert_state:
            result = await handle_certificate_flow(db, query, user_id)
            log_agent_action(user_id, query, "certificate", str(result))
            return result

        if role == "student":
            if intent == "attendance":
                data = get_attendance(db, profile_id)
                context = "Student's attendance records"
                formatter = format_attendance_response

                # ── Filter to specific subjects if the query mentions them ──
                if "subjects" in data and isinstance(data["subjects"], list):
                    query_lower = query.lower()
                    # Strip common filler words so we can match subject names/codes
                    filler_words = {
                        "what", "is", "my", "attendance", "in", "for", "of",
                        "the", "show", "me", "tell", "about", "how", "much",
                        "i", "have", "a", "an", "and", "or", "check", "get"
                    }
                    tokens = [w.strip("?.,!") for w in query_lower.split()
                              if w.strip("?.,!") not in filler_words and len(w.strip("?.,!")) > 1]

                    if tokens:
                        matched = [
                            subj for subj in data["subjects"]
                            if any(
                                tok in subj["name"].lower() or
                                tok in subj["code"].lower()
                                for tok in tokens
                            )
                        ]
                        # Only filter if we got a confident hit (1-2 subjects)
                        if 1 <= len(matched) <= 3:
                            data = dict(data)
                            data["subjects"] = matched
                            data["filtered"] = True   # flag for formatter

            elif intent == "performance":
                data = analyze_performance(db, profile_id)
                context = "Student's academic performance and grades"
                formatter = format_performance_response
            elif intent == "profile":
                data = get_student_info(db, profile_id)
                context = "Student's personal profile"
                formatter = format_student_info
            elif intent == "subjects":
                # Extract semester number from query if present
                semester_match = re.search(r'semester\s+(\d+)|sem\s+(\d+)|(\d+)\s*(?:st|nd|rd|th)?\s*sem', query.lower())
                if semester_match:
                    sem = int(semester_match.group(1) or semester_match.group(2) or semester_match.group(3))
                    data = get_subjects_by_semester(db, sem)
                    context = f"Subjects in semester {sem}"
                else:
                    # Get current semester subjects
                    profile = db.query(StudentProfile).filter(StudentProfile.student_id == profile_id).first()
                    if profile:
                        data = get_subjects_by_semester(db, profile.semester)
                        context = f"Subjects in your current semester ({profile.semester})"
                    else:
                        return "Please specify which semester you want to know about."
                formatter = format_subjects_response
            elif intent == "faculty":
                # Extract subject name from query
                # Remove common words to get subject name
                words_to_remove = ['who', 'teaches', 'teaching', 'is', 'the', 'faculty', 'for', 'of', 'professor', 'teacher', 'in']
                subject_query = query.lower()
                for word in words_to_remove:
                    subject_query = subject_query.replace(word, '')
                subject_query = subject_query.strip()
                
                if subject_query:
                    data = get_faculty_by_subject(db, subject_query)
                    context = "Faculty information for the subject"
                else:
                    data = get_all_faculty(db)
                    context = "All faculty members in the department"
            elif intent == "hod":
                data = get_hod_info(db)
                context = "HOD information for AI & Data Science department"
            elif intent == "recommendation":
                return await generate_recommendation(db, profile_id, query)
            elif intent == "assignments":
                student_prof = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
                if student_prof:
                    subjects = db.query(Subject).filter(Subject.semester == student_prof.semester).all()
                    subject_codes = [s.subject_code for s in subjects]
                    results = db.query(Assignment).filter(Assignment.subject_code.in_(subject_codes)).all()
                    data = [{"title": a.title, "subject": a.subject_code, "deadline": str(a.deadline)} for a in results]
                    context = "Upcoming assignments for the student's subjects."
            elif intent == "announcements":
                student_prof = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
                if student_prof:
                    subjects = db.query(Subject).filter(Subject.semester == student_prof.semester).all()
                    subject_codes = [s.subject_code for s in subjects]
                    results = db.query(Announcement).filter(Announcement.subject_code.in_(subject_codes)).all()
                    data = [{"message": a.message, "subject": a.subject_code, "event_date": str(a.event_date)} for a in results]
                    context = "Announcements/upcoming tests for the student's subjects."
            elif intent == "certificate":
                result = await handle_certificate_flow(db, query, user_id)
                log_agent_action(user_id, query, "certificate", str(result))
                return result

            elif intent == "leave_request":
                result = await handle_leave_flow(db, query, user_id)
                log_agent_action(user_id, query, "leave_request", str(result))
                return result
            elif intent == "compose_email":
                from utils.mailto_utils import prepare_mailto_response
                return await prepare_mailto_response(db, query, profile_id)
            elif intent == "help":
                return handle_help_response(role)
            else:
                # General / unrecognised — let Gemini give a conversational answer
                llm_reply = await generate_general_llm_response(query, role, db, user_id)
                if llm_reply:
                    return llm_reply
                return (
                    "Hello! I'm your AcadAssist. Try asking about your **attendance**, "
                    "**performance**, **subjects**, or type *'help'* to see everything I can do!"
                )
        
        elif role == "faculty":
            if intent == "profile":
                data = get_faculty_info(db, profile_id)
                context = "Faculty's personal profile"
                formatter = format_faculty_info
            elif intent == "subjects":
                data = get_faculty_subjects(db, profile_id)
                context = "Subjects taught by the faculty's department"
                formatter = format_faculty_subjects
            elif intent == "update_attendance":
                # Decide: bulk/session marking or single-student percentage update?
                _is_bulk_keywords = bool(re.search(
                    r'\b(everyone|all\s+students?|mark\s+attendance|mark\s+all|'
                    r'present|absent|session)\b',
                    query, re.IGNORECASE
                ))
                _has_pct_or_frac = bool(re.search(r'\d+\s*%|\d+\s*/\s*\d+', query))

                if _is_bulk_keywords and not _has_pct_or_frac:
                    # Bulk/session path (everyone present except ...)
                    result = await handle_mark_attendance_flow(db, query, profile_id, user_id)
                else:
                    # Single-student percentage/fraction update path
                    result = await handle_student_update_flow(db, query, profile_id, user_id)
                return result
            elif intent == "pending_requests":
                data = get_pending_requests(db)
                context = "List of pending leave and certificate requests needing approval"
                formatter = format_pending_requests_response
                # Store list so faculty can approve/reject by number in next turn
                _req_state[user_id] = {'requests': data if isinstance(data, list) else []}
            elif intent == "approve_request":
                # ── Resolve shorthand (e.g. 'approve 1') using stored request list ──
                stored = _req_state.get(user_id, {})
                req_list = stored.get('requests', [])
                resolved = _resolve_req_shorthand(query, req_list) if req_list else None
                if resolved:
                    # Rewrite query into full form: 'approve leave #<id>'
                    action_word = 'approve' if any(w in query.lower() for w in ['approve', 'grant', 'accept', 'issue']) else 'reject'
                    query = f"{action_word} {resolved['type']} #{resolved['id']}"
                action_result = handle_request_processing(db, query, user_id)
                # Clear state after processing (success or not)
                _req_state.pop(user_id, None)
                data = action_result
                context = "Result of the request approval/rejection operation"
                formatter = format_simple_message_response
            elif intent == "student_info":
                # Extract optional student name from query for targeted lookup
                # Remove common words to extract a name if present
                name_query = query.lower()
                for word in ['show', 'list', 'get', 'my', 'students', 'student', 'info',
                             'details', 'of', 'for', 'who', 'are', 'i', 'teach', 'class',
                             'attendance', 'performance', 'in']:
                    name_query = name_query.replace(word, ' ')
                name_query = re.sub(r'\s+', ' ', name_query).strip()
                search_name = name_query if len(name_query) > 1 else None
                data = get_students_by_faculty(db, profile_id, search_name)
                context = f"Students taught by this faculty" + (f" matching '{search_name}'" if search_name else "")
                formatter = format_student_info_response
            elif intent == "send_alerts":
                result = trigger_attendance_alerts(db)
                data = result
                context = "Result of sending low attendance alerts"
                formatter = format_simple_message_response
            elif intent == "create_announcement" or (intent == "announcements" and any(word in query.lower() for word in ['make', 'create', 'publish', 'notify', 'announce', 'test on', 'no classes', 'test'])):
                from services.faculty_service import handle_create_announcement_from_query
                announcement_result = await handle_create_announcement_from_query(db, query, profile_id, user_id)
                log_agent_action(user_id, query, intent, str(announcement_result))
                return strip_emojis(announcement_result) if isinstance(announcement_result, str) else str(announcement_result)
            elif intent == "create_assignment" or (intent == "assignments" and any(word in query.lower() for word in ['make', 'create', 'publish', 'notify', 'post', 'give', 'assign', 'homework', 'tutorial', 'project', 'new'])):
                from services.faculty_service import handle_create_assignment_from_query
                assignment_result = await handle_create_assignment_from_query(db, query, profile_id, user_id)
                log_agent_action(user_id, query, intent, str(assignment_result))
                return assignment_result
            elif intent == "assignments":
                results = db.query(Assignment).filter(Assignment.faculty_id == user_id).all()
                data = [{"title": a.title, "subject": a.subject_code, "deadline": str(a.deadline)} for a in results]
                context = "Assignments created by the faculty."
            elif intent == "announcements":
                results = db.query(Announcement).filter(Announcement.faculty_id == user_id).all()
                data = [{"message": a.message, "subject": a.subject_code, "event_date": str(a.event_date)} for a in results]
                context = "Announcements created by the faculty."
            elif intent == "attendance":
                # Faculty typed something attendance-related but it wasn't caught as update_attendance.
                # If the query contains a percentage or fraction, treat it as an update.
                _has_value = bool(re.search(r'\d+\s*%|\d+\s*/\s*\d+', query))
                if _has_value:
                    action_result = handle_attendance_update(db, query)
                    data = action_result
                    context = "Result of attendance update"
                    formatter = format_attendance_update_response
                else:
                    # No numeric value — treat as a read/info query
                    return (
                        "I can help you with attendance! Try:\n"
                        "- *'update attendance of Rahul in AIML502 to 75%'*\n"
                        "- *'set Rahul AIML502 38/50'*\n"
                        "- *'mark attendance'* (to start bulk marking)"
                    )
            elif intent == "compose_email":
                from utils.mailto_utils import prepare_faculty_mailto_response
                return await prepare_faculty_mailto_response(db, query, profile_id)
            elif intent == "help":
                return handle_help_response(role)
            else:
                # General / unrecognised — let Gemini give a conversational answer
                llm_reply = await generate_general_llm_response(query, role, db, user_id)
                if llm_reply:
                    return llm_reply
                return (
                    "Hello! I'm your AcadAssist. Try asking about **pending requests**, "
                    "**attendance**, **students**, or type *'help'* to see everything I can do!"
                )
        
        else:
            return "I'm not sure how to help with that. Please try asking about attendance, performance, or your profile."
        
        # Action intents: skip Gemini, always use the formatter directly
        # (Gemini tends to echo raw dicts for these transactional responses)
        ACTION_INTENTS = {
            "update_attendance", "attendance", "send_alerts",
            "approve_request", "pending_requests",
            "subjects", "performance", "create_announcement" # these formatters are reliable; skip Gemini
        }

        # Check if we have data to process
        if data:
            if intent in ACTION_INTENTS and formatter:
                # Directly format the action result — reliable, no LLM echo
                result = formatter(data)
            else:
                # 1. Try to generate LLM response for data-query intents
                llm_response = await generate_llm_response(query, data, context, db, user_id)
                if llm_response:
                    result = llm_response
                else:
                    # 2. Fallback to formatter
                    result = formatter(data) if formatter else str(data)
        else:
            result = "I couldn't retrieve the requested information."

        # Log the interaction
        log_agent_action(user_id, query, intent, result)
        
        if isinstance(result, str):
            return strip_emojis(result)
        elif isinstance(result, dict) and 'bot_message' in result:
            result['bot_message'] = strip_emojis(result['bot_message'])
            
        return result
        
    except Exception as e:
        import traceback
        error_msg = f"I encountered an error processing your request. Please try again later."
        log_agent_action(user_id, query, intent, f"Error: {str(e)}")
        # Temporary explicit file write for debugging
        try:
            with open('backend_error_dump.log', 'w') as f:
                f.write(traceback.format_exc())
        except:
            pass
        traceback.print_exc()
        return error_msg


# ──────────────────────────────────────────────────────────────────────────────
# Conversational Leave-Request Flow
# ──────────────────────────────────────────────────────────────────────────────

_LEAVE_TYPES = ["Leave Early", "Sick Leave", "On Duty", "Casual Leave", "Medical Leave"]

def _extract_leave_fields_deterministically(query: str) -> dict:
    """Uses regex and simple logic to extract leave fields without LLM."""
    query = query.lower()
    res: dict[str, str | None] = {"leave_type": None, "date": None, "reason": None}
    today = date.today()

    # 1. Type Detection
    if 'sick' in query: res['leave_type'] = "Sick Leave"
    elif 'casual' in query: res['leave_type'] = "Casual Leave"
    elif 'duty' in query or 'od' in query: res['leave_type'] = "On Duty"
    elif 'medical' in query: res['leave_type'] = "Medical Leave"
    elif 'early' in query: res['leave_type'] = "Leave Early"

    # 2. Date Detection (Relative)
    if 'today' in query: res['date'] = today.isoformat()
    elif 'tomorrow' in query: res['date'] = (today + timedelta(days=1)).isoformat()
    
    # Weekdays: "this Friday", "next Monday"
    days = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    for i, day in enumerate(days):
        if day in query:
            target_weekday = i
            current_weekday = today.weekday() # 0=Mon, 6=Sun
            days_ahead = target_weekday - current_weekday
            if 'next' in query:
                days_ahead += 7
            elif days_ahead < 0:
                days_ahead += 7
            res['date'] = (today + timedelta(days=days_ahead)).isoformat()
            break

    # Month/Day: "Jan 15", "15th Oct"
    months = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
    for i, m in enumerate(months):
        if m in query:
            day_match = re.search(r'\b(\d{1,2})(?:st|nd|rd|th)?\b', query)
            if day_match:
                day_val = int(day_match.group(1))
                try:
                    res['date'] = date(today.year, i + 1, day_val).isoformat()
                except: pass
            break

    return res

async def _extract_leave_fields_with_llm(query: str) -> dict:
    """Use Gemini to extract leave_type, date, and reason from a user query."""
    today = date.today()
    today_str = today.isoformat()
    day_of_week = today.strftime("%A")
    tomorrow_str = (today + timedelta(days=1)).isoformat()

    try:
        from groq import AsyncGroq
        from config import settings as _settings
        if not _settings.GROQ_API_KEY:
            return {}
        client = AsyncGroq(api_key=_settings.GROQ_API_KEY)
        
        prompt = f"""Extract leave request details from the user message. 
Today is {day_of_week}, {today_str}.

Valid leave types: {', '.join(_LEAVE_TYPES)}
- leave_type: Choose from list. Synonyms: "sick" -> Sick Leave, "personal" -> Casual Leave, "duty/OD" -> On Duty. Default to null if unknown.
- date: resolve relative terms using {today_str} ({day_of_week}). Return YYYY-MM-DD.
- reason: any specific reason mentioned, else null.

User: "{query}"

Format (Plain Text):
leave_type: <value>
date: <YYYY-MM-DD>
reason: <value>"""
        chat_completion = await client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="llama-3.1-8b-instant",
            temperature=0.0
        )
        text = chat_completion.choices[0].message.content.strip()
        if "```" in text:
            text = re.sub(r'```[a-z]*\n|```', '', text).strip()
            
        result = {}
        for line in text.split('\n'):
            if ':' in line:
                k, v = line.split(':', 1)
                v = v.strip().strip('"').strip("'")
                result[k.strip().lower()] = None if v.lower() in ('null', 'none', 'nil', '') else v
        
        if result:
            print(f"DEBUG: Leave Extraction: {result}")
        return result
    except Exception as e:
        print(f"genai leave extraction failed: {e}")
        return {}


async def handle_leave_flow(db: Session, query: str, user_id: int) -> str:
    """
    Multi-turn conversational leave request handler.
    - First turn: try to extract all fields. Ask for missing ones.
    - Subsequent turns: fill in missing fields from user's reply.
    - When all fields gathered: write to DB and notify.
    """
    from datetime import date, datetime
    from models.database import LeaveRequest as LeaveRequestModel, StudentProfile, Notification, User, ChatHistory

    # Allow user to cancel
    if re.search(r'\b(cancel|stop|quit|nevermind|never mind)\b', query, re.IGNORECASE):
        _leave_state.pop(user_id, None)
        return "Leave request cancelled. Let me know if you need anything else!"

    state = _leave_state.get(user_id, {})

    # --- 1. Extract fields (Deterministic First, then LLM Fallback) ---
    extracted = _extract_leave_fields_deterministically(query)
    
    # If any essential field missing, try LLM for context-heavy phrasing
    if not extracted.get('leave_type') or not extracted.get('date'):
        llm_res = await _extract_leave_fields_with_llm(query)
        if not extracted.get('leave_type'): extracted['leave_type'] = llm_res.get('leave_type')
        if not extracted.get('date'): extracted['date'] = llm_res.get('date')
        if not extracted.get('reason'): extracted['reason'] = llm_res.get('reason')

    # --- 2. Merge with accumulated state (Multi-turn logic) ---
    leave_type = state.get('leave_type') or extracted.get('leave_type')
    date_str = state.get('date') or extracted.get('date')
    reason = state.get('reason') or extracted.get('reason')

    # Save merged state
    _leave_state[user_id] = {
        'leave_type': leave_type,
        'date': date_str,
        'reason': reason,
    }

    # --- Check what's missing and ask ---
    if not leave_type:
        return (
            "What type of leave do you need?\n"
            "- *Sick Leave* (unwell/medical)\n"
            "- *Casual Leave* (personal reasons)\n"
            "- *On Duty* (placement, event, etc.)\n"
            "- *Leave Early* (leaving before college ends)\n"
            "- *Medical Leave* (extended medical)"
        )

    if not date_str:
        return f"Got it! **{leave_type}** — which date do you need it for? (e.g., *today*, *tomorrow*, or a specific date)"

    # Reason can be null (fine), just need type + date
    # If reason was never mentioned AND hasn't been asked, ask once
    if 'reason_asked' not in state and reason is None:
        _leave_state[user_id]['reason_asked'] = True
        return f"What is the reason for your leave on **{date_str}**? (Type *nil* if you don't want to specify)"

    # All fields ready — submit!
    _leave_state.pop(user_id, None)

    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
    if not profile:
        return "Sorry, I could not find your student profile. Please contact admin."

    try:
        new_leave = LeaveRequestModel(
            student_id=profile.student_id,
            leave_type=leave_type,
            reason=reason or "",
            date=date_str,
            status="pending"
        )
        db.add(new_leave)

        # Notify faculty
        student_user = db.query(User).filter(User.id == user_id).first()
        student_name = student_user.full_name if student_user else "A student"
        faculty_users = db.query(User).filter(User.role == "faculty").all()
        for faculty in faculty_users:
            notif = Notification(
                user_id=faculty.id,
                title="New Leave Request",
                message=f"**{student_name}** has requested **{leave_type}** on {date_str}." + (f" Reason: {reason}" if reason else ""),
                is_read=0
            )
            db.add(notif)
            
            chat_msg = ChatHistory(
                user_id=faculty.id,
                role='assistant',
                message=f"📢 **Leave Request Alert:**\nStudent **{student_name}** has requested **{leave_type}** for **{date_str}**.\n*Reason:* {reason or 'none'}\n\nYou can reply with *'approve {new_leave.id}'* or *'reject {new_leave.id}'*."
            )
            db.add(chat_msg)
            db.flush()
            
            # Broadcast live via SSE
            sse_manager.push(faculty.id, "new_notification", {
                "title": "New Leave Request",
                "message": f"**{student_name}** has requested **{leave_type}** on {date_str}." + (f" Reason: {reason}" if reason else "")
            })
            
            chat_payload = {
                "id": chat_msg.id,
                "role": "assistant",
                "message": chat_msg.message,
                "timestamp": datetime.utcnow().isoformat(),
                "action": None,
                "mailto_url": None,
                "is_alert": True
            }
            sse_manager.push(faculty.id, "new_chat_message", chat_payload)

        db.commit()
        return (
            f"Your **{leave_type}** request for **{date_str}** has been submitted successfully! "
            f"{'Reason: ' + reason + '. ' if reason else ''}"
            "You will be notified once it is reviewed by the faculty."
        )
    except Exception as e:
        db.rollback()
        print(f"Leave submission error: {e}")
        _leave_state.pop(user_id, None)
        return "Sorry, something went wrong while submitting your leave request. Please try again."


# ──────────────────────────────────────────────────────────────────────────────
# Conversational Certificate-Request Flow
# ──────────────────────────────────────────────────────────────────────────────

_CERT_TYPE_MAP = {
    'bonafide': ('Bonafide Certificate', 'bonafide'),
    'bona fide': ('Bonafide Certificate', 'bonafide'),
    'bonafied': ('Bonafide Certificate', 'bonafide'),
    'attendance': ('Attendance Certificate', 'attendance'),
    'transfer': ('Transfer Certificate', 'transfer'),
    'tc': ('Transfer Certificate', 'transfer'),
    'character': ('Character Certificate', 'character'),
    'conduct': ('Character Certificate', 'conduct'),
    'course completion': ('Course Completion Certificate', 'course_completion'),
    'internship': ('Internship Certificate', 'internship'),
}


def _extract_cert_fields_deterministically(query: str) -> dict:
    """Uses regex and mapping to extract certificate fields without LLM."""
    query = query.lower()
    res = {"certificate_name": None, "certificate_type": None, "purpose": None}
    
    # 1. Type / Name Detection
    for key, (name, slug) in _CERT_TYPE_MAP.items():
        if key in query:
            res["certificate_name"] = name
            res["certificate_type"] = slug
            break
            
    # 2. Purpose Detection
    # Look for purpose patterns, prioritizing "certificate for <purpose>"
    purpose_patterns = [
        r'certificate\s+for\s+(.*)',
        r'purpose\s+(?:is|of|:)?\s*(.*)',
        r'because\s+(?:of)?\s*(.*)',
        r'reason\s+(?:is|:)?\s*(.*)'
    ]
    for pattern in purpose_patterns:
        pm = re.search(pattern, query)
        if pm:
            cand = pm.group(1).strip()
            if cand and len(cand) > 2:
                res["purpose"] = cand
                break
        
    return res


async def _extract_cert_fields_with_llm(query: str) -> dict:
    """Use Gemini to extract certificate_name, certificate_type, and purpose."""
    try:
        from groq import AsyncGroq
        from config import settings as _settings
        if not _settings.GROQ_API_KEY:
            return {}
        client = AsyncGroq(api_key=_settings.GROQ_API_KEY)
        
        prompt = f"""Extract certificate request details from the user message.

Valid certificate types: Bonafide, Attendance, Transfer, Character, Course Completion, Internship.
- certificate_type is the short slug (e.g. "bonafide").
- certificate_name is the formal name (e.g. "Bonafide Certificate").
- purpose: specific reason mentioned, else null.

User message: "{query}"

Format:
certificate_name: <value>
certificate_type: <slug>
purpose: <value>"""
        chat_completion = await client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="llama-3.1-8b-instant",
            temperature=0.0
        )
        text = chat_completion.choices[0].message.content.strip()
        if "```" in text:
            text = re.sub(r'```[a-z]*\n|```', '', text).strip()
            
        result = {}
        for line in text.split('\n'):
            if ':' in line:
                k, v = line.split(':', 1)
                v = v.strip().strip('"').strip("'")
                result[k.strip().lower()] = None if v.lower() in ('null', 'none', 'nil', '') else v
        
        if result:
            print(f"DEBUG: Cert Extraction: {result}")
        return result
    except Exception as e:
        print(f"genai cert extraction failed: {e}")
        return {}


async def handle_certificate_flow(db: Session, query: str, user_id: int) -> str:
    """
    Multi-turn conversational certificate request handler.
    Extracts certificate type and purpose from conversation, then directly submits to DB.
    """
    from datetime import datetime
    from models.database import Certificate, StudentProfile, Notification, User, ChatHistory

    # Allow user to cancel
    if re.search(r'\b(cancel|stop|quit|nevermind|never mind)\b', query, re.IGNORECASE):
        _cert_state.pop(user_id, None)
        return "Certificate request cancelled. Let me know if you need anything else!"

    state = _cert_state.get(user_id, {})
    # --- 1. Extract fields (Deterministic First, then LLM Fallback) ---
    extracted = _extract_cert_fields_deterministically(query)
    
    # If any essential field missing, try LLM
    if not extracted.get('certificate_type') or not extracted.get('certificate_name'):
        llm_res = await _extract_cert_fields_with_llm(query)
        if not extracted.get('certificate_name'): extracted['certificate_name'] = llm_res.get('certificate_name')
        if not extracted.get('certificate_type'): extracted['certificate_type'] = llm_res.get('certificate_type')
        if not extracted.get('purpose'): extracted['purpose'] = llm_res.get('purpose')

    # --- 2. Merge with accumulated state (Multi-turn logic) ---
    cert_name = state.get('certificate_name') or extracted.get('certificate_name')
    cert_type = state.get('certificate_type') or extracted.get('certificate_type')
    purpose = state.get('purpose') or extracted.get('purpose')

    # Save merged state
    _cert_state[user_id] = {
        'certificate_name': cert_name,
        'certificate_type': cert_type,
        'purpose': purpose,
    }

    # --- If type is still missing, ask ---
    if not cert_name or not cert_type:
        return (
            "What type of certificate do you need?\n"
            "- *Bonafide Certificate* (general college proof)\n"
            "- *Attendance Certificate* (attendance proof)\n"
            "- *Transfer Certificate (TC)*\n"
            "- *Character Certificate*\n"
            "- *Course Completion Certificate*\n"
            "- *Internship Certificate*"
        )

    # --- Ask for purpose if not given and not already asked once ---
    if 'purpose_asked' not in state and purpose is None:
        _cert_state[user_id]['purpose_asked'] = True
        return f"What is the purpose for your **{cert_name}**? (Type *nil* if you don't want to specify)"

    # All ready — submit!
    _cert_state.pop(user_id, None)

    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
    if not profile:
        return "Sorry, I could not find your student profile. Please contact admin."

    try:
        new_cert = Certificate(
            student_id=profile.student_id,
            certificate_type=cert_type,
            certificate_name=cert_name,
            status="pending",
            issue_date=datetime.utcnow()
        )
        db.add(new_cert)

        # Notify faculty
        student_user = db.query(User).filter(User.id == user_id).first()
        student_name = student_user.full_name if student_user else "A student"
        faculty_users = db.query(User).filter(User.role == "faculty").all()
        for faculty in faculty_users:
            notif = Notification(
                user_id=faculty.id,
                title="New Certificate Request",
                message=(
                    f"**{student_name}** has requested a **{cert_name}**"
                    + (f" for {purpose}." if purpose else ".")
                ),
                is_read=0
            )
            db.add(notif)
            
            chat_msg = ChatHistory(
                user_id=faculty.id,
                role='assistant',
                message=f"📜 **Certificate Request Alert:**\nStudent **{student_name}** has requested a **{cert_name}**.\n*Purpose:* {purpose or 'none'}\n\nYou can reply with *'approve {new_cert.id}'* or *'reject {new_cert.id}'*."
            )
            db.add(chat_msg)
            db.flush()
            
            # Broadcast live via SSE
            sse_manager.push(faculty.id, "new_notification", {
                "title": "New Certificate Request",
                "message": (
                    f"**{student_name}** has requested a **{cert_name}**"
                    + (f" for {purpose}." if purpose else ".")
                )
            })
            
            chat_payload = {
                "id": chat_msg.id,
                "role": "assistant",
                "message": chat_msg.message,
                "timestamp": datetime.utcnow().isoformat(),
                "action": None,
                "mailto_url": None,
                "is_alert": True
            }
            sse_manager.push(faculty.id, "new_chat_message", chat_payload)

        db.commit()
        return (
            f"Your **{cert_name}** request has been submitted successfully!"
            + (f" Purpose: {purpose}." if purpose else "")
            + " The faculty will review and approve it. You can track the status in the Requests section."
        )
    except Exception as e:
        db.rollback()
        print(f"Certificate submission error: {e}")
        _cert_state.pop(user_id, None)
        return "Sorry, something went wrong while submitting your certificate request. Please try again."


async def generate_recommendation(db: Session, student_id: str, query: str):

    """Generate AI-powered recommendations for students"""
    # Reuse the new service functions which return dicts
    # We might need to adjust this if we want to support recommendations again
    # For now, let's keep it simple or use the new data format logic if we want to fix it properly.
    # Given the complexity, I'll provide a basic implementation using the new dicts.
    
    performance = analyze_performance(db, student_id)
    attendance = get_attendance(db, student_id)
    
    # If we have an API key, we can use it here too
    if settings.OPENAI_API_KEY:
        context = "Student asking for study recommendations"
        data = {"performance": performance, "attendance": attendance}
        return await generate_llm_response(query, data, context) or "Please focus on subjects where your grades or attendance are low."

    # Fallback logic for recommendations
    recommendation = "Based on your academic record:\n\n"
    
    subjects_perf = performance.get("subjects", [])
    for sub in subjects_perf:
        if sub['percentage'] < 60:
             recommendation += f"- Focus more on {sub['name']} (Grade: {sub['grade']})\n"
             
    attendance_sub = attendance.get("subjects", [])
    for sub in attendance_sub:
        if sub['percentage'] < 75:
            recommendation += f"- Your attendance in {sub['name']} is low ({sub['percentage']:.1f}%). Please try to attend more classes.\n"
    
    if recommendation == "Based on your academic record:\n\n":
        recommendation += "You are doing well! Keep up the good work."
        
    return recommendation

# \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500
# Multi-turn attendance marking flow
# \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500

def _get_faculty_subject_list(db: Session, faculty_id: str) -> list:
    """Return list of (subject_code, subject_name) for a faculty."""
    mappings = db.query(FacultySubjectMapping).filter(
        FacultySubjectMapping.faculty_id == faculty_id
    ).all()
    result = []
    for m in mappings:
        subj = db.query(Subject).filter(Subject.subject_code == m.subject_code).first()
        name = subj.subject_name if subj else m.subject_code
        result.append((m.subject_code, name))
    return result


def _resolve_date(text: str) -> str:
    """Resolve 'today'/'tomorrow' to YYYY-MM-DD, or parse existing date."""
    from datetime import date, timedelta
    t = text.lower().strip()
    if 'today' in t or t == '':
        return date.today().isoformat()
    if 'tomorrow' in t:
        return (date.today() + timedelta(days=1)).isoformat()
    # Try to find a YYYY-MM-DD or DD/MM/YYYY pattern
    m = re.search(r'(\d{4}-\d{2}-\d{2})', t)
    if m:
        return m.group(1)
    m = re.search(r'(\d{1,2})[/\-](\d{1,2})[/\-](\d{2,4})', t)
    if m:
        d, mo, y = m.group(1), m.group(2), m.group(3)
        if len(y) == 2:
            y = '20' + y
        return f"{y}-{mo.zfill(2)}-{d.zfill(2)}"
    return date.today().isoformat()


async def handle_mark_attendance_flow(db: Session, query: str, faculty_id: str, user_id: int) -> str:
    """
    Smart multi-turn handler for attendance marking.

    Supports:
      1. One-shot: "Mark attendance AIML502 today, everyone present except Rahul"
      2. Multi-turn:
           Turn 1: "mark attendance"         -> bot lists subjects
           Turn 2: "AIML502"                 -> bot asks for date
           Turn 3: "today, everyone present except Rahul" -> processes

    Also fixes common typos: 'expect' -> 'except'.
    """
    from datetime import date as _date

    # Fix common typo "expect" -> "except" before any processing
    normalized = re.sub(r'\bexpect\b', 'except', query, flags=re.IGNORECASE)

    # ── Extract subject code if present in query ──────────────────────────────
    subj_match = re.search(r'\b([A-Za-z]{2,6}\s*\d{3,4}[A-Za-z]?)\b', normalized)
    has_subject = bool(subj_match)
    extracted_subj = subj_match.group(1) if subj_match else None
    resolved_subject_code = resolve_subject_code(db, extracted_subj) if extracted_subj else None

    # ── Detect attendance info in query (present/absent mentions or percentages) ──
    has_att_info = bool(re.search(
        r'\b(everyone|all|present|absent|except|\d+%|\d+/\d+)\b',
        normalized, re.IGNORECASE
    ))

    # \u2500\u2500 Check existing conversation state for this user \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500
    state = _attend_state.get(user_id, {})

    # If the user says "cancel" or "stop", clear the state
    if re.search(r'\b(cancel|stop|quit|nevermind|never mind)\b', normalized, re.IGNORECASE):
        _attend_state.pop(user_id, None)
        return "Attendance marking cancelled. Let me know if you need anything else!"

    # ── One-shot: has subject + attendance info ──────────────────────────────
    if has_subject and has_att_info:
        _attend_state.pop(user_id, None)  # clear any pending state

        # If query has a percentage/fraction AND doesn't look like bulk/session marking,
        # it's a single-student update (e.g. "set Rahul AIML502 to 75%").
        _has_pct_or_frac = bool(re.search(r'\d+\s*%|\d+\s*/\s*\d+', normalized))
        _is_bulk = bool(re.search(
            r'\b(everyone|all students?|mark all|everyone present|everyone absent)\b',
            normalized, re.IGNORECASE
        ))

        if _has_pct_or_frac and not _is_bulk:
            # Single-student percentage/fraction update
            action_result = handle_attendance_update(db, normalized)
            from utils.formatters import format_attendance_update_response
            return format_attendance_update_response(action_result)

        # Otherwise try session/bulk marking
        result = handle_session_attendance(db, normalized, faculty_id)
        if result:
            return result
        # Fall back to single-student update
        action_result = handle_attendance_update(db, normalized)
        from utils.formatters import format_attendance_update_response
        return format_attendance_update_response(action_result)

    # ── Multi-turn: state machine ─────────────────────────────────────────────
    step = state.get('step', 'start')

    if step == 'start' or (not state and not has_subject):
        # If the user already named a subject code in their initial message,
        # skip the listing step and jump straight to asking who is present.
        subjects = _get_faculty_subject_list(db, faculty_id)
        if not subjects:
            return "You don't have any subjects assigned. Please contact the admin."

        subj_codes = [c for c, _ in subjects]

        # Try to match subject code from the query
        picked = None
        for code in subj_codes:
            if code.upper() in normalized.upper():
                picked = code.upper()
                break
        if not picked and subj_match:
            candidate = subj_match.group(1).upper()
            if candidate in subj_codes:
                picked = candidate

        if picked:
            # Subject was given in the initial message — go straight to attendance
            today = _date.today().isoformat()
            _attend_state[user_id] = {
                'step': 'waiting_attendance',
                'subject': picked,
                'date': today,
            }
            return (
                f"📋 **Marking attendance for {picked}** — 📅 {today}\n\n"
                "**Who was present today?**\n"
                "- *Everyone present except Rahul*\n"
                "- *Everyone absent except Priya and Arjun*\n"
                "- *Rahul present, Priya absent, Arjun present*"
            )

        # No subject in message — list subjects and ask
        lines = ["**Which subject do you want to mark attendance for?**\n"]
        for code, name in subjects:
            lines.append(f"- **{code}** — {name}")
        lines.append("\n*Reply with the subject code (e.g., AIML502)*")

        _attend_state[user_id] = {'step': 'waiting_subject', 'subjects': subj_codes}
        return "\n".join(lines)

    elif step == 'waiting_subject':
        # Step 2: user replied with a subject code — skip date, default to today
        subj_codes = state.get('subjects', [])
        picked = None
        for code in subj_codes:
            if code.upper() in normalized.upper():
                picked = code.upper()
                break
        if not picked and subj_match:
            picked = subj_match.group(1).upper()

        if not picked:
            return (
                "I didn't catch the subject code. Please reply with the subject code "
                "from the list above (e.g., **AIML502**)."
            )

        today = _date.today().isoformat()
        _attend_state[user_id] = {
            'step': 'waiting_attendance',
            'subject': picked,
            'date': today,
        }
        return (
            f"📋 **Marking attendance for {picked}** — 📅 {today}\n\n"
            "**Who was present today?**\n"
            "- *Everyone present except Rahul*\n"
            "- *Everyone absent except Priya and Arjun*\n"
            "- *Rahul present, Priya absent, Arjun present*"
        )

    elif step == 'waiting_attendance':
        # Step 3: process the attendance info
        subject = state.get('subject', '')
        att_date = state.get('date', _date.today().isoformat())

        enriched = f"{normalized} for {subject} on {att_date}"
        _attend_state.pop(user_id, None)  # done — clear state

        result = handle_session_attendance(db, enriched, faculty_id, override_date=att_date)
        if result:
            return result
        return (
            "Couldn't parse the attendance info. Try:\n"
            "*'Everyone present except Rahul'* or *'Rahul present, Priya absent'*"
        )

    # Fallback: restart
    _attend_state.pop(user_id, None)
    return await handle_mark_attendance_flow(db, query, faculty_id, user_id)


def _parse_subject_values(db: Session, text: str) -> list:
    """
    Parse one or more 'SUBJECT to VALUE' pairs from text.
    Examples:
      'AIML502 to 80%, AIML501 to 75%'  → [('AIML502', 80.0, -1, -1), ('AIML501', 75.0, -1, -1)]
      'AIML502 38/50'                    → [('AIML502', -1, 38, 50)]
      'AIML502 80%'                      → [('AIML502', 80.0, -1, -1)]
    Returns a list of (subject_code, pct, attended, total) tuples.
    pct=-1 means no percentage; attended=-1 means no fraction.
    """
    import re
    results = []
    # Split on comma/semicolon boundaries but keep subject + value together
    segments = re.split(r'[,;]', text)
    for seg in segments:
        seg = seg.strip()
        subj = re.search(r'\b([A-Za-z]{2,6}\s*\d{3,4}[A-Za-z]?)\b', seg)
        if not subj:
            continue
        extracted_code = subj.group(1).upper().replace(' ', '')
        code = resolve_subject_code(db, extracted_code)
        if not code:
            continue
            
        # Fraction first (38/50)
        frac = re.search(r'(\d+)\s*/\s*(\d+)', seg)
        if frac:
            results.append((code, -1.0, int(frac.group(1)), int(frac.group(2))))
            continue
        # Percentage
        pct = re.search(r'(\d+(?:\.\d+)?)\s*%', seg)
        if pct:
            results.append((code, float(pct.group(1)), -1, -1))
            continue
        # Subject mentioned but no value — noted as needing value
        results.append((code, -1.0, -1, -1))
    return results


def _apply_single_update(db: Session, student: dict, code: str, pct: float, attended: int, total: int) -> dict:
    """Update one student's attendance record and return a result dict."""
    from models.database import Attendance as _Att
    att = db.query(_Att).filter(
        _Att.student_id == student['student_id'],
        _Att.subject_code == code
    ).first()
    action = "Updated"
    if att is None:
        action = "Created"
        default_total = total if total > 0 else 100
        new_attended = attended if attended >= 0 else (round((pct / 100.0) * default_total) if pct >= 0 else 0)
        att = _Att(
            student_id=student['student_id'],
            subject_code=code,
            total_classes=default_total,
            attended_classes=new_attended,
            percentage=0.0
        )
        db.add(att)
    else:
        if total > 0:
            att.total_classes = total
            att.attended_classes = attended
        elif pct >= 0:
            if att.total_classes == 0:
                att.total_classes = 100
            att.attended_classes = round((pct / 100.0) * att.total_classes)
    att.percentage = round((att.attended_classes / att.total_classes) * 100, 2) if att.total_classes else 0.0
    db.commit()
    db.refresh(att)
    icon = "✅" if att.percentage >= 75 else "⚠️"
    return {
        "action": action,
        "student_name": student['name'],
        "student_id": student['student_id'],
        "subject_code": code,
        "attended": att.attended_classes,
        "total": att.total_classes,
        "percentage": att.percentage,
        "status": f"{icon} {'Good standing' if att.percentage >= 75 else 'Below 75% — at risk'}"
    }


async def handle_student_update_flow(db: Session, query: str, faculty_id: str, user_id: int) -> str:
    """
    Multi-turn state machine for single-student attendance updates.

    Flows:
      One-shot:  'update Rahul AIML502 to 80%'  → updates immediately
      Multi-shot: 'update Rahul to 80%'          → asks which subject(s)
                  (user replies 'AIML502')        → updates
      Multi-subj: 'update Rahul AIML502 80%, AIML501 75%' → updates both
    """
    import re
    from utils.formatters import format_attendance_update_response

    normalized = re.sub(r'\bexpect\b', 'except', query, flags=re.IGNORECASE)
    state = _update_state.get(user_id, {})

    # Cancel
    if re.search(r'\b(cancel|stop|quit|nevermind)\b', normalized, re.IGNORECASE):
        _update_state.pop(user_id, None)
        return "Attendance update cancelled."

    # ── If we're waiting for subject from user ────────────────────────────
    if state.get('step') == 'waiting_subject':
        student   = state['student']
        pct       = state.get('pct', -1.0)
        attended  = state.get('attended', -1)
        total     = state.get('total', -1)

        # Parse subject(s) + optional per-subject values from reply
        pairs = _parse_subject_values(db, normalized)

        if not pairs:
            return (
                f"I didn't catch any subject code. Please reply with subject code(s).\n"
                "Example: *AIML502* or *AIML502 80%, AIML501 75%*"
            )

        _update_state.pop(user_id, None)
        results = []
        for code, p, a, t in pairs:
            eff_pct  = p if p >= 0 else pct
            eff_att  = a if a >= 0 else attended
            eff_tot  = t if t >= 0 else total
            if eff_pct < 0 and eff_att < 0:
                results.append(f"⚠️ No value given for {code} — skipped.")
                continue
            res = _apply_single_update(db, student, code, eff_pct, eff_att, eff_tot)
            results.append(format_attendance_update_response(res))
        return "\n\n".join(results)

    # ── One-shot / initial parse ──────────────────────────────────────────
    # Strip filler to isolate the student name
    filler = ['update', 'attendance', 'for', 'in', 'of', 'mark', 'set',
               'make', 'change', 'modify', 'record', 'enter', 'put',
               'give', 'please', 'the', 'to', 'percent', 'class', 'subject']
    working = normalized

    # Extract all subject+value pairs first
    pairs = _parse_subject_values(db, working)

    # Remove extracted subject codes + values from working so name is what's left
    for code, *_ in pairs:
        working = re.sub(rf'\b{re.escape(code)}\b', ' ', working, flags=re.IGNORECASE)
    working = re.sub(r'\d+\s*%|\d+\s*/\s*\d+', ' ', working)
    name_part = working.lower()
    for w in filler:
        name_part = re.sub(rf'\b{w}\b', ' ', name_part)
    name_part = re.sub(r'[^a-z ]', ' ', name_part)
    name_part = re.sub(r'\s+', ' ', name_part).strip()

    if not name_part:
        return (
            "Please specify the student's name.\n"
            "Example: *'Update attendance of Rahul in AIML502 to 75%'*"
        )

    students = search_students(db, name_part)
    if not students:
        return (
            f"I couldn't find a student matching **'{name_part}'**.\n"
            "Check the name spelling or use the Student ID (e.g., AIML001)."
        )
    if len(students) > 1:
        listing = "\n".join(
            f"- {s['name']} (ID: {s['student_id']}, Dept: {s['department']})"
            for s in students
        )
        return (
            f"Found multiple students matching **'{name_part}'**:\n{listing}\n\n"
            "Please specify the Student ID to proceed."
        )

    student = students[0]

    # Global value (used when no per-subject value)
    global_pct = -1.0
    global_att = -1
    global_tot = -1
    pct_m = re.search(r'(\d+(?:\.\d+)?)\s*%', normalized)
    if pct_m:
        global_pct = float(pct_m.group(1))
    frac_m = re.search(r'(\d+)\s*/\s*(\d+)', normalized)
    if frac_m:
        global_att = int(frac_m.group(1))
        global_tot = int(frac_m.group(2))

    if not pairs:
        # No subject codes at all — ask
        _update_state[user_id] = {
            'step': 'waiting_subject',
            'student': student,
            'pct': global_pct,
            'attended': global_att,
            'total': global_tot,
        }
        return (
            f"Found **{student['name']}** ({student['student_id']}).\n\n"
            "Which subject(s) do you want to update?\n"
            "Reply with one or more subject codes and values, e.g.:\n"
            "*AIML502 80%* or *AIML502 80%, AIML501 75%*"
        )

    # We have subject(s) — apply immediately
    results = []
    for code, p, a, t in pairs:
        eff_pct = p if p >= 0 else global_pct
        eff_att = a if a >= 0 else global_att
        eff_tot = t if t >= 0 else global_tot
        if eff_pct < 0 and eff_att < 0:
            results.append(f"⚠️ No value given for {code} — skipped.")
            continue
        res = _apply_single_update(db, student, code, eff_pct, eff_att, eff_tot)
        results.append(format_attendance_update_response(res))
    return "\n\n".join(results) if results else (
        f"Found **{student['name']}** but no attendance value was provided.\n"
        "Example: *'Update Rahul AIML502 to 80%'*"
    )


def handle_attendance_update(db: Session, query: str):

    """
    Handle attendance update requests from faculty.
    Parses: student name/ID, subject code, and attendance value (X/Y or Z%).
    Updates the Attendance table and commits to the database.
    """
    import re

    original_query = query
    working = query  # we'll progressively remove matched parts

    # ── 1. Extract attended/total (e.g. 38/50) ─────────────────────────
    fraction_match = re.search(r'(\d+)\s*/\s*(\d+)', working)
    attended_classes, total_classes = 0, 0
    if fraction_match:
        attended_classes = int(fraction_match.group(1))
        total_classes = int(fraction_match.group(2))
        start_idx = int(fraction_match.start())
        end_idx = int(fraction_match.end())
        working = working[:start_idx] + working[end_idx:]

    # ── 2. Extract percentage  (e.g. 45% or 45 %) ──────────────────────
    pct_match = re.search(r'(\d+(?:\.\d+)?)\s*%', working)
    target_percentage = -1.0
    if pct_match:
        target_percentage = float(pct_match.group(1))
        start_idx = int(pct_match.start())
        end_idx = int(pct_match.end())
        working = working[:start_idx] + working[end_idx:]

    # ── 3. Extract subject code (supports CS101, AIML501, CS101A …) ────
    #       Pattern: 2-6 letters + 3-4 digits + optional letter
    subj_match = re.search(r'\b([A-Za-z]{2,6}\s*\d{3,4}[A-Za-z]?)\b', working)
    subject_code = ""
    if subj_match:
        extracted = subj_match.group(1).upper().replace(' ', '')
        subject_code = resolve_subject_code(db, extracted)
        start_idx = int(subj_match.start())
        end_idx = int(subj_match.end())
        working = working[:start_idx] + working[end_idx:]

    # ── 4. Extract student name / ID from what's left ──────────────────
    # Strip filler words and punctuation
    filler = ['update', 'attendance', 'for', 'in', 'of', 'mark', 'set',
              'make', 'change', 'modify', 'record', 'enter', 'put',
              'give', 'please', 'the', 'to', 'percent', 'class', 'subject']
    name_part = working.lower()
    for w in filler:
        name_part = re.sub(rf'\b{w}\b', ' ', name_part)
    name_part = re.sub(r'[^a-z0-9 ]', ' ', name_part)
    name_part = re.sub(r'\s+', ' ', name_part).strip()

    if not name_part:
        return (
            "Please specify the student's name or ID.\n"
            "Example: *'Make Rahul's attendance in AIML501 45%'* or "
            "*'Update AIML001 AIML502 38/50'*"
        )

    # ── 5. Look up the student ──────────────────────────────────────────
    students = search_students(db, name_part)

    if not students:
        return (
            f"I couldn't find a student matching **'{name_part}'**.\n"
            "Check the name spelling or use the Student ID (e.g., AIML001)."
        )

    if len(students) > 1:
        listing = "\n".join(
            f"- {s['name']} (ID: {s['student_id']}, Dept: {s['department']})"
            for s in students
        )
        return (
            f"Found multiple students matching '{name_part}':\n{listing}\n\n"
            "Please specify the Student ID to proceed."
        )

    student = students[0]

    # ── 6. Validate we have enough info to update ───────────────────────
    if not subject_code:
        return (
            f"Found **{student['name']}** ({student['student_id']}).\n"
            "Please also specify the subject code.\n"
            "Example: *'Set Rahul AIML502 attendance to 45%'*"
        )

    if attended_classes == 0 and target_percentage < 0:
        return (
            f"Found **{student['name']}** ({student['student_id']}) in **{subject_code}**.\n"
            "Please provide the attendance value.\n"
            "Example: *'38/50'* or *'75%'*"
        )

    # ── 7. Find or create the Attendance record ─────────────────────────
    attendance = db.query(Attendance).filter(
        Attendance.student_id == student['student_id'],
        Attendance.subject_code == subject_code
    ).first()

    if attendance is None:
        # Create a brand-new record
        # Default to 100 total classes — gives a natural 1:1 mapping for percentages (75% → 75/100)
        default_total = total_classes if total_classes > 0 else 100
        new_attended = attended_classes
        if target_percentage >= 0 and attended_classes == 0:
            new_attended = round((target_percentage / 100.0) * default_total)

        attendance = Attendance(
            student_id=student['student_id'],
            subject_code=subject_code,
            total_classes=default_total,
            attended_classes=new_attended,
            percentage=0.0
        )
        db.add(attendance)
        action = "Created"
    else:
        # Update existing record
        if total_classes > 0:
            attendance.total_classes = total_classes
            attendance.attended_classes = attended_classes
        elif target_percentage >= 0:
            if attendance.total_classes == 0:
                attendance.total_classes = 100  # fallback — 1:1 mapping for percentages
            attendance.attended_classes = round(
                (target_percentage / 100.0) * attendance.total_classes
            )
        action = "Updated"

    # ── 8. Recalculate percentage and save ──────────────────────────────
    if attendance.total_classes > 0:
        attendance.percentage = round(
            (attendance.attended_classes / attendance.total_classes) * 100, 2
        )
    else:
        attendance.percentage = 0.0

    db.commit()
    db.refresh(attendance)

    status_icon = "✅" if attendance.percentage >= 75 else "⚠️"
    return {
        "action": action,
        "student_name": student['name'],
        "student_id": student['student_id'],
        "subject_code": subject_code,
        "attended": attendance.attended_classes,
        "total": attendance.total_classes,
        "percentage": attendance.percentage,
        "status": f"{status_icon} {'Good standing' if attendance.percentage >= 75 else 'Below 75% — at risk'}"
    }


def handle_session_attendance(db: Session, query: str, faculty_id: str, override_date: str = None):
    """
    Handle session-style bulk attendance prompts:
      - "Everyone present except Rahul" [for AIML502]
      - "Everyone absent except Priya and Arjun" [for AIML501]
      - "Mark attendance AIML502: Rahul present, Priya absent, Arjun present"
    Returns a formatted string on success, or None if the query doesn't
    look like a session-style prompt (so the caller can fall back).
    """
    import re
    from datetime import date
    from models.database import StudentProfile, FacultyProfile, User, Notification

    ql = query.lower()

    # ── Detect attendance-style keywords ─────────────────────────────────────
    HAS_EVERYONE  = bool(re.search(r'\b(everyone|all\s+students?|all)\b', ql))
    HAS_PRESENT   = bool(re.search(r'\b(present|came|attended|here)\b', ql))
    HAS_ABSENT    = bool(re.search(r'\b(absent|did\s*not\s*come|not\s*present|away)\b', ql))
    HAS_EXCEPT    = bool(re.search(r'\b(except|except\s+for|excluding|but\s+not)\b', ql))
    # Explicit per-student listing: "Rahul present, Priya absent"
    HAS_PER_STUDENT = bool(re.search(
        r'(?:^|,)\s*\w[\w\s]*\s+(present|absent|came|p\b|a\b)', ql
    ))

    is_session_style = HAS_EVERYONE or HAS_PER_STUDENT

    if not is_session_style:
        return None  # Caller should fall back to single-student update

    # ── Extract subject code ──────────────────────────────────────────────────
    subj_match = re.search(r'\b([A-Za-z]{2,6}\s*\d{3,4}[A-Za-z]?)\b', query)
    extracted = subj_match.group(1).upper().replace(' ', '') if subj_match else None
    subject_code = resolve_subject_code(db, extracted) if extracted else None

    if not subject_code:
        return (
            "Please include the subject code in your command.\n"
            "Example: *'Everyone present except Rahul for AIML502'*"
        )

    today = override_date if override_date else date.today().isoformat()

    # ── Get all students in faculty's department ──────────────────────────────
    fp = db.query(FacultyProfile).filter(FacultyProfile.faculty_id == faculty_id).first()
    department = fp.department if fp else None
    students = (
        db.query(StudentProfile).filter(StudentProfile.department == department).all()
        if department else db.query(StudentProfile).all()
    )
    if not students:
        return "No students found in your department."

    # Build name → student_id map (first name + full name, lowercase)
    name_map = {}
    for sp in students:
        u = db.query(User).filter(User.id == sp.user_id).first()
        if u:
            name_map[u.full_name.lower()] = sp.student_id
            first = u.full_name.split()[0].lower()
            name_map.setdefault(first, sp.student_id)

    def resolve_name(raw: str):
        """Return student_id for a raw name string, or None."""
        raw = raw.strip().lower()
        if raw in name_map:
            return name_map[raw]
        for stored, sid in name_map.items():
            if raw in stored or stored in raw:
                return sid
        return None

    # ── Build records list ────────────────────────────────────────────────────
    records = []
    all_ids = {sp.student_id for sp in students}

    if HAS_EVERYONE:
        # Determine the majority status
        if HAS_PRESENT and not HAS_ABSENT:
            default_present = True
        elif HAS_ABSENT and not HAS_PRESENT:
            default_present = False
        else:
            # "everyone present" wins over absent when both mentioned with except
            default_present = HAS_PRESENT

        exception_ids = set()
        if HAS_EXCEPT:
            after_except = re.split(r'\bexcept(?:\s+for)?\b', ql, maxsplit=1, flags=re.IGNORECASE)[-1]
            # Stop at "for AIML..." or "on <date>"
            after_except = re.split(r'\bfor\s+[A-Za-z]{2,6}\d{3,4}|\bon\s+\d{4}', after_except)[0]
            raw_names = re.split(r'[,&]|\band\b', after_except)
            for raw in raw_names:
                sid = resolve_name(raw.strip('.'))
                if sid:
                    exception_ids.add(sid)

        for sid in all_ids:
            is_present = default_present if sid not in exception_ids else (not default_present)
            records.append({'student_id': sid, 'present': is_present})

    else:
        # Explicit per-student listing: "Rahul present, Priya absent, Arjun P"
        # Strip subject code / date suffix for cleaner parsing
        listing_text = re.sub(r'\bfor\s+[A-Za-z]{2,6}\d{3,4}[A-Za-z]?\b', '', ql)
        listing_text = re.sub(r'\bon\s+[\d\-/]+', '', listing_text)

        entries = re.split(r',|;', listing_text)
        for entry in entries:
            entry = entry.strip()
            if not entry:
                continue
            m = re.search(r'(.+?)\s+(present|absent|came|p\b|a\b)', entry, re.IGNORECASE)
            if not m:
                continue
            raw_name = m.group(1).strip()
            status = m.group(2).lower()
            is_present = status in ('present', 'came', 'p')
            sid = resolve_name(raw_name)
            if sid:
                records.append({'student_id': sid, 'present': is_present})

    if not records:
        return (
            "Couldn't match any student names.\n"
            f"Students in your dept: {', '.join(n.title() for n in list(name_map.keys())[:5])}\n"
            "Try: *'Everyone present except Rahul'* or *'Rahul present, Priya absent'*"
        )

    # ── Apply session marking ─────────────────────────────────────────────
    low_att = []
    for rec in records:
        att = db.query(Attendance).filter(
            Attendance.student_id == rec['student_id'],
            Attendance.subject_code == subject_code
        ).first()
        if not att:
            att = Attendance(
                student_id=rec['student_id'],
                subject_code=subject_code,
                total_classes=0, attended_classes=0, percentage=0.0
            )
            db.add(att)
        att.total_classes += 1
        if rec['present']:
            att.attended_classes += 1
        att.percentage = round((att.attended_classes / att.total_classes) * 100, 1) if att.total_classes else 0.0

        if att.percentage < 75:
            sp = db.query(StudentProfile).filter(
                StudentProfile.student_id == rec['student_id']
            ).first()
            if sp:
                low_att.append(rec['student_id'])
                db.add(Notification(
                    user_id=sp.user_id,
                    title="⚠️ Low Attendance Alert",
                    message=(
                        f"Your attendance in **{subject_code}** is now **{att.percentage}%** "
                        "(below the required 75%). Please attend regularly."
                    )
                ))
    db.commit()

    present_count = sum(1 for r in records if r['present'])
    absent_count = len(records) - present_count
    absent_names = []
    for r in records:
        if not r['present']:
            u = db.query(User).join(StudentProfile, User.id == StudentProfile.user_id).filter(
                StudentProfile.student_id == r['student_id']
            ).first()
            if u:
                absent_names.append(u.full_name)

    msg = (
        f"✅ **Attendance marked for {subject_code}** ({today})\n\n"
        f"👥 **{present_count}** present · **{absent_count}** absent"
    )
    if absent_names:
        msg += f"\n📋 **Absent:** {', '.join(absent_names)}"
    if low_att:
        msg += f"\n⚠️ **{len(low_att)}** student(s) notified for low attendance"
    return msg

def handle_request_processing(db: Session, query: str, user_id: int):
    """Parse and process approval/rejection requests"""
    import re
    
    # 1. Determine Action
    query_lower = query.lower()
    status = ""
    if any(w in query_lower for w in ['approve', 'grant', 'accept', 'issue']):
        status = "approved"
    elif any(w in query_lower for w in ['reject', 'deny']):
        status = "rejected"
    else:
        return "Please specify if you want to 'approve' or 'reject' the request."
        
    # 2. Determine Type
    req_type = ""
    if "leave" in query_lower:
        req_type = "leave"
    elif "certificate" in query_lower:
        req_type = "certificate"
    else:
        return "Please specify if it is a 'leave' or 'certificate' request."
        
    # 3. Extract ID or Student Name
    # Look for number in query
    id_match = re.search(r'\b(\d+)\b', query)
    
    if id_match:
        req_id = int(id_match.group(1))
    else:
        # Try finding a name: "for [Name]"
        name_match = re.search(r'for\s+([A-Za-z\s]+)', query, re.IGNORECASE)
        if name_match:
            student_name = name_match.group(1).strip()
            # Look up request by name
            lookup = get_request_by_student_name(db, student_name)
            if "error" in lookup:
                return lookup["error"]
            
            # Verify type matches if user specified it
            if req_type and lookup["type"] != req_type:
                 return f"Found a {lookup['type']} request for {student_name}, but you asked for {req_type}."
                 
            req_id = lookup["id"]
            req_type = lookup["type"] # update type to match found item
        else:
             return "Please provide the Request ID (e.g., 'Approve leave 123') or Student Name (e.g., 'Approve leave for Arjun')."
    
    # 4. Call Service
    result = process_request_status(db, req_type, req_id, status, user_id)
    
    if "error" in result:
        return f"Error: {result['error']}"
        
    return result["message"]
