# Agentic AI Academic Assistant

> **An Enterprise-Grade Multi-Agent Academic Operations & Performance Analytics Platform.**

![Portfolio Badge](https://img.shields.io/badge/Portfolio-Showcase-6f42c1?style=for-the-badge)
![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)
![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![AI Agents](https://img.shields.io/badge/Agentic_AI-Multi_Agent_Architecture-ff69b4?style=for-the-badge)
![License](https://img.shields.io/badge/License-Proprietary_All_Rights_Reserved-red?style=for-the-badge)

---

## Executive Overview

The **Agentic AI Academic Assistant** is an intelligent, multi-agent platform designed to automate academic administration, attendance monitoring, performance analytics, and student-faculty communication for higher education institutions. 

Using a specialized multi-agent orchestration pattern, the platform classifies complex user intents in natural language and routes queries to dedicated task agents.

---

## Key Capabilities

- **Intent Classification & Intelligent Routing**: Uses hybrid keyword matching, fuzzy logic algorithms, and LLM classification fallback to map incoming queries to domain-specific execution agents.
- **Multi-Role Portal Architecture**: Provides secure, role-based access for Students, Faculty Members, Department Heads (HODs), and Administrators.
- **Attendance Analytics & Threshold Calculation**: Tracks class attendance percentages, predicts required attendance to meet target thresholds, and supports bulk/single attendance updates by faculty.
- **Academic Performance & Grade Tracking**: Analyzes subject-wise marks, computes CGPA/GPA metrics, and generates academic progress summaries.
- **Automated Workflow Processing**: Manages student leave applications, duty leave (OD) requests, and certificate requests through multi-turn conversational agents.
- **Asynchronous Task & Reminder Scheduling**: Executes background monitoring jobs to dispatch automated assignment deadline alerts and event notifications.
- **Enterprise Security**: Implements JWT stateless authentication, bcrypt password hashing, and endpoint authorization middleware.

---

## Multi-Agent System Architecture

The core of the system relies on an agentic orchestration layer where user requests are processed by specialized autonomous sub-agents based on context and intent.

```mermaid
graph TD
    Client[Student / Faculty Web Client] -->|HTTP / REST API| Gateway[FastAPI API Gateway]
    Gateway -->|JWT Authentication & Authorization| Controller[Agent Executor Controller]
    
    Controller -->|Raw Query String| IntentClassifier[Intent Classifier Agent]
    IntentClassifier -->|Fuzzy Match & LLM Classification| IntentCategory{Intent Dispatcher}

    IntentCategory -->|attendance / update_attendance| AttendanceAgent[Attendance Analytics & Marking Agent]
    IntentCategory -->|performance / marks / gpa| PerformanceAgent[Performance & Grade Tracking Agent]
    IntentCategory -->|leave_request| LeaveAgent[Leave & Duty Leave Request Agent]
    IntentCategory -->|certificate / pending_requests| CertificateAgent[Certificate & Document Workflow Agent]
    IntentCategory -->|assignments / create_assignment| AssignmentAgent[Assignment Management Agent]
    IntentCategory -->|announcements / create_announcement| AnnouncementAgent[Announcement & Event Agent]
    IntentCategory -->|faculty / hod / student_info| DirectoryAgent[Faculty & Department Directory Agent]
    IntentCategory -->|compose_email / send_alerts| EmailAgent[Automated Email & Communication Agent]

    AttendanceAgent --> Database[(SQLite Database Layer)]
    PerformanceAgent --> Database
    LeaveAgent --> Database
    CertificateAgent --> Database
    AssignmentAgent --> Database
    AnnouncementAgent --> Database
    DirectoryAgent --> Database
    EmailAgent --> NotificationSvc[Notification & SMTP Service]

    subgraph Background Processing
        Scheduler[APScheduler Background Worker] -->|Hourly Interval Jobs| DeadlineAgent[Assignment & Event Reminder Agent]
        DeadlineAgent --> Database
        DeadlineAgent --> NotificationSvc
    end
```

---

## Specialized Agent Definitions

| Agent Module | Responsibility | Key Functions |
| :--- | :--- | :--- |
| **Intent Classifier Agent** (`intent_classifier.py`) | Natural language understanding & query routing | Fuzzy matching, regex patterns, LLM fallback classification |
| **Attendance Analytics & Marking Agent** | Student attendance evaluation & management | Calculates percentage, calculates missed class allowance, updates attendance records |
| **Performance & Grade Tracking Agent** | Academic progress evaluation | Computes subject marks, CGPA trends, and academic performance reports |
| **Leave & Duty Leave Request Agent** | Conversational leave workflow | Multi-turn stateful leave application submission and faculty approval tracking |
| **Certificate & Document Workflow Agent** | Academic document requests | Processes Bonafide and Conduct certificate requests; triggers PDF document generation |
| **Assignment Management Agent** | Assignment lifecycle handling | Creates assignments, checks due dates, lists pending submissions |
| **Announcement & Event Agent** | Departmental communications | Posts announcements, alerts students of upcoming tests and department events |
| **Faculty & Department Directory Agent** | Information retrieval | Resolves queries on faculty subjects, HOD information, and class rosters |
| **Automated Email & Communication Agent** | Communication dispatch | Generates low-attendance warning emails and composes teacher-student messages |
| **Assignment & Event Reminder Agent** (`reminder_agent.py`) | Proactive background reminders | Hourly scheduled worker sending 3-day and 24-hour deadline notifications |

---

## Technology Stack

| Category | Component / Library |
| :--- | :--- |
| **Frontend Framework** | React 18, Vite, React Router v6 |
| **UI Component Styling** | Vanilla CSS, Design Tokens, Glassmorphism Aesthetics |
| **Backend Framework** | FastAPI, Uvicorn (ASGI Web Server) |
| **Programming Language** | Python 3.10+ |
| **Agentic AI & Orchestration** | Google Gemini SDK, Custom Function Execution Engine |
| **Database & ORM** | SQLite, SQLAlchemy ORM |
| **Task Scheduling** | Advanced Python Scheduler (APScheduler) |
| **Security & Auth** | PyJWT, Passlib (Bcrypt Password Hashing) |

---

## Repository Structure

```text
agentic-ai-academic-assistant/
├── backend/
│   ├── agents/
│   │   ├── agent_executor.py       # Multi-agent routing & execution engine
│   │   ├── intent_classifier.py    # Intent classification logic
│   │   └── reminder_agent.py       # Asynchronous background scheduler
│   ├── models/
│   │   └── database.py             # SQLAlchemy ORM models & database schema
│   ├── routes/
│   │   ├── auth.py                 # Authentication endpoints
│   │   ├── student.py              # Student dashboard API
│   │   ├── faculty.py              # Faculty dashboard API
│   │   ├── chat.py                 # Agent conversation API
│   │   ├── certificates.py         # Certificate workflow API
│   │   ├── leaves.py               # Leave request API
│   │   ├── assignments.py          # Assignment management API
│   │   └── announcements.py        # Announcement management API
│   ├── services/                   # Business logic layer
│   ├── utils/                      # Helper tools (JWT, PDF generation, email)
│   ├── main.py                     # FastAPI application setup
│   └── seed_db.py                  # Database initialization script
└── frontend/
    ├── src/
    │   ├── components/             # Reusable UI components
    │   ├── pages/                  # Page views (Dashboard, Chat, Portals)
    │   ├── services/               # API service integration
    │   └── App.jsx                 # Main application root
    └── package.json
```

---

## Installation & Setup

### Prerequisites
- Python 3.10 or higher
- Node.js 18 or higher

### 1. Backend Service Configuration
```bash
cd backend
python -m venv venv
venv\Scripts\activate      # On Windows
pip install -r requirements.txt
python seed_db.py          # Initialize database tables & seed initial data
uvicorn main:app --reload  # Server starts at http://localhost:8000
```

### 2. Frontend Application Setup
```bash
cd frontend
npm install
npm run dev                # Application runs at http://localhost:5173
```

---

## Copyright & Proprietary Notice

> **NOTICE**
> This repository is published strictly as a **Public Portfolio Showcase**.
> All source code, architectural concepts, system designs, and documentation contained herein are protected by proprietary copyright law.

- **Inspection & Evaluation**: Viewing and evaluation permissions are granted solely for hiring, portfolio review, and educational inspection purposes.
- **Restriction**: Unauthorized copying, cloning, modification, redistribution, or commercial deployment of this software is strictly prohibited without prior written consent from the author.

Refer to the [LICENSE](LICENSE) file for complete legal terms.
