def format_attendance_response(data: dict) -> str:
    """Format attendance data into a clean, structured response."""
    if "message" in data:
        return data["message"]

    subjects = data.get("subjects", [])
    student_name = data.get("student_name", "Student")
    semester = data.get("semester", "")
    is_filtered = data.get("filtered", False)

    def subject_card(s):
        pct = s.get("percentage", 0)
        attended = s.get("attended", 0)
        total = s.get("total", 0)
        needed = s.get("classes_needed_for_75", 0)

        if pct >= 85:
            status = "🟢 Excellent"
        elif pct >= 75:
            status = "✅ Safe"
        elif pct >= 60:
            status = f"⚠️ Low — attend **{needed}** more class(es) to reach 75%"
        else:
            status = f"🔴 Critical — attend **{needed}** more class(es) to reach 75%"

        return (
            f"**{s['name']}** `{s['code']}`\n"
            f"   📊 {pct:.1f}%  ({attended}/{total} classes)  |  {status}"
        )

    # ── Single / filtered subject response ──
    if is_filtered:
        lines = [f"📋 **Attendance for {student_name}** — Sem {semester}\n"]
        for s in subjects:
            lines.append(subject_card(s))
        return "\n\n".join(lines)

    # ── Full attendance report ──
    overall = data.get("overall_percentage", 0)
    if overall >= 85:
        overall_status = "🟢 Great overall standing!"
    elif overall >= 75:
        overall_status = "✅ You're above the 75% threshold."
    else:
        overall_status = "⚠️ Your overall attendance is below 75% — take action!"

    lines = [
        f"📋 **Attendance Report — {student_name}** (Sem {semester})",
        f"📊 **Overall: {overall:.1f}%** — {overall_status}",
        "═══════════════════════════════"
    ]
    for s in subjects:
        lines.append(subject_card(s))

    return "\n\n".join(lines)


def format_performance_response(data: dict) -> str:
    """Format performance data into a rich, emoji-enhanced response."""
    if "message" in data:
        return data["message"]

    overall = data.get("overall_percentage", 0)

    if overall >= 85:
        overall_status = "🟢 Outstanding! Keep it up!"
    elif overall >= 70:
        overall_status = "✅ Good performance — a little more effort and you'll excel!"
    elif overall >= 55:
        overall_status = "⚠️ Average performance — there's room to improve."
    else:
        overall_status = "🔴 Below average — consider seeking extra help."

    lines = [
        f"📈 **Academic Performance Report**",
        f"🎯 **Overall: {overall:.1f}%** — {overall_status}",
        "═══════════════════════════════",
    ]

    def grade_icon(grade: str) -> str:
        g = (grade or "").upper()
        if g in ("O", "A+"):  return "🌟"
        if g == "A":           return "🟢"
        if g in ("B+", "B"):   return "🔵"
        if g in ("C", "C+"):   return "🟡"
        return "🔴"

    for subj in data.get("subjects", []):
        pct   = subj.get("percentage", 0)
        grade = subj.get("grade", "N/A")
        icon  = grade_icon(grade)
        lines.append(
            f"**{subj['name']}** `{subj['code']}`\n"
            f"   {icon} **{pct:.1f}%**  |  Grade: **{grade}**  "
            f"({subj.get('obtained', '?')}/{subj.get('total', '?')} marks)"
        )

    if not data.get("subjects"):
        lines.append("No subject-wise data available yet.")

    return "\n\n".join(lines)

def format_student_info(data: dict) -> str:
    """Format student profile data into a string response"""
    if "message" in data:
        return data["message"]
        
    response = f"Student Information:\n"
    response += f"Name: {data['name']}\n"
    response += f"Student ID: {data['student_id']}\n"
    response += f"Department: {data['department']}\n"
    response += f"Semester: {data['semester']}\n"
    response += f"Year: {data['year']}\n"
    
    return response

def format_faculty_info(data: dict) -> str:
    """Format faculty profile data into a string response"""
    if "message" in data:
        return data["message"]
        
    response = f"Faculty Information:\n"
    response += f"Name: {data['name']}\n"
    response += f"Faculty ID: {data['faculty_id']}\n"
    response += f"Department: {data['department']}\n"
    response += f"Designation: {data['designation']}\n"
    
    return response

def format_faculty_subjects(data: dict) -> str:
    """Format faculty subjects data into a string response"""
    if "message" in data:
        return data["message"]
        
    response = "Subjects you teach:\n"
    for subject in data.get("subjects", []):
        response += f"- {subject['name']} ({subject['code']}) - {subject['semester']}th Sem\n"
        
    return response

def format_attendance_update_response(data) -> str:
    """Format the result of an attendance update into a readable message"""
    # data can be a plain string (error/help message) or a dict
    if isinstance(data, str):
        return data
    if "message" in data:
        return data["message"]

    action = data.get("action", "Updated")
    icon = "✅" if data.get("percentage", 0) >= 75 else "⚠️"
    pct = data.get("percentage", 0)
    attended = data.get("attended", 0)
    total = data.get("total", 0)
    status = data.get("status", "")

    return (
        f"{icon} **Attendance {action} Successfully!**\n\n"
        f"**Student :** {data.get('student_name')} ({data.get('student_id')})\n"
        f"**Subject  :** {data.get('subject_code')}\n"
        f"**Attended :** {attended} / {total} classes\n"
        f"**Percentage:** {pct:.1f}%\n"
        f"**Status   :** {status}"
    )


def format_pending_requests_response(data) -> str:
    """Format a list of pending leave/certificate requests into a clean, readable response."""
    if not data:
        return "There are no pending requests at the moment. ✅"

    if isinstance(data, dict) and "message" in data:
        return data["message"]

    leave_requests = [r for r in data if r.get("type") == "leave"]
    cert_requests  = [r for r in data if r.get("type") == "certificate"]

    lines = [f"📋 **Pending Requests** — {len(data)} total\n"]

    if leave_requests:
        lines.append(f"🗓️ **Leave Requests ({len(leave_requests)})**")
        for r in leave_requests:
            lines.append(
                f"  • **{r['student']}** — {r['detail']}\n"
                f"    📝 Reason: {r['reason']}  |  🆔 Request ID: #{r['id']}  |  📅 Submitted: {r['date']}"
            )

    if cert_requests:
        if leave_requests:
            lines.append("")  # spacer
        lines.append(f"📜 **Certificate Requests ({len(cert_requests)})**")
        for r in cert_requests:
            lines.append(
                f"  • **{r['student']}** — {r['detail']}\n"
                f"    🆔 Request ID: #{r['id']}  |  📅 Submitted: {r['date']}"
            )

    lines.append(
        "\n❓ **Would you like to approve or reject any of these?**\n"
        "Reply with the **number** (e.g. *'approve 1'*), a **name** (e.g. *'reject Rahul\\'s leave'*),\n"
        "or a full command (e.g. *'Approve leave #3'* or *'Reject certificate #5'*)."
    )
    return "\n".join(lines)


def format_simple_message_response(data) -> str:
    """Format a simple {message: ...} dict or a plain string"""
    if isinstance(data, str):
        return data
    if isinstance(data, dict):
        return data.get("message", str(data))
    return str(data)


def format_student_info_response(data: dict) -> str:
    """Format the faculty's student list into a structured, readable response"""
    if "message" in data:
        return data["message"]

    subjects_taught = data.get("subjects_taught", [])
    students = data.get("students", [])
    total = data.get("total_students", len(students))

    response = f"📋 **Students You Teach** — {total} student(s) across subjects: {', '.join(subjects_taught)}\n"
    response += "=" * 55 + "\n\n"

    for i, student in enumerate(students, 1):
        response += f"**{i}. {student['name']}**\n"
        response += f"   🆔 Student ID : {student['student_id']}\n"
        response += f"   📚 Semester   : {student['semester']}\n"
        response += f"   🏛️  Department  : {student['department']}\n"

        attendance_list = student.get("attendance", [])
        if attendance_list:
            response += f"   📊 Attendance :\n"
            for att in attendance_list:
                pct = att['percentage']
                status = "✅ Good" if pct >= 75 else "⚠️ Low"
                response += (
                    f"      • {att['subject_name']} ({att['subject_code']}): "
                    f"{att['attended']}/{att['total']} classes — **{pct}%** {status}\n"
                )
        else:
            response += "   📊 Attendance : No records found\n"

        response += "\n"

    return response.strip()


def format_subjects_response(data: dict) -> str:
    """Format subjects list into a clean, emoji-enhanced response."""
    if "message" in data:
        return data["message"]

    semester = data.get("semester", "?")
    department = data.get("department", "")
    subjects = data.get("subjects", [])

    if not subjects:
        return f"No subjects found for Semester {semester}."

    lines = [
        f"📚 **Your Subjects — Semester {semester}**",
        f"🏛️ {department}" if department else "",
        "═══════════════════════════════",
    ]
    lines = [l for l in lines if l]  # drop empty

    credit_icons = {4: "🔴", 3: "🟡", 2: "🟢"}
    for i, s in enumerate(subjects, 1):
        credits = s.get("credits", "?")
        icon = credit_icons.get(credits, "⚪")
        faculty = s.get("faculty", "Not assigned")
        lines.append(
            f"**{i}. {s['name']}**  `{s['code']}`\n"
            f"   {icon} {credits} credits  |  👨‍🏫 {faculty}"
        )

    lines.append(f"\n📌 *{len(subjects)} subject(s) this semester*")
    return "\n\n".join(lines)

