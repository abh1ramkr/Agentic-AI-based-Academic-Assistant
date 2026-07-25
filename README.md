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

The **Agentic AI Academic Assistant** is an intelligent, full-stack platform designed to modernize academic operations and administrative workflows for higher education institutions. 

Replacing traditional static portals, the platform provides a conversational Reason-Act-Observe (ReAct) framework where students and faculty interact with institutional data through natural language.

---

## Key Capabilities

- **Natural Language Intent Resolution**: Interprets natural language queries using a three-layer pipeline combining keyword heuristics, fuzzy string matching, and LLM fallback.
- **Role-Based Portal Access**: Provides secure, role-restricted portals for Students, Faculty Members, Department Heads (HODs), and Administrators.
- **Academic Performance & Attendance Tracking**: Automates attendance percentage tracking, minimum threshold predictions, and grade analytics.
- **Conversational Workflow Execution**: Supports multi-turn conversational state management for student leave submissions, duty leave (OD), and certificate approval workflows.
- **Automated Alerts & PDF Document Generation**: Dispatches low-attendance notifications and generates downloadable PDF certificates upon approval.
- **Enterprise Security**: Enforces JWT stateless authentication, bcrypt password hashing, and role-based access control.

---

## Multi-Agent System Architecture

The core of the system relies on a streamlined 4-Agent Orchestration Framework designed for modularity and efficient execution without unnecessary complexity:

```mermaid
graph TD
    UserClient[Presentation Layer: Student / Faculty Interface] -->|Natural Language Request| Gateway[FastAPI Backend Gateway]
    
    subgraph Agentic Orchestration Layer
        Gateway -->|Raw Prompt| IntentAgent[1. Intent Classifier Agent]
        IntentAgent -->|Classified Intent & Parameters| ServiceAgent[2. Service Execution Agent]
        
        ServiceAgent -->|Queries / Updates| Database[(Data Layer: SQLite Database)]
        ServiceAgent -->|Raw Execution Result & DB Context| ResponseAgent[3. Response Generation Agent]
        
        ServiceAgent -->|Triggers Warnings & Alerts| NotifAgent[4. Notification Agent]
    end

    ResponseAgent -->|Grounded Natural Language Response| UserClient
    NotifAgent -->|In-App & Email Alerts| UserClient
```

---

## Core Agents Overview

| Core Agent | Primary Responsibility | Functional Description |
| :--- | :--- | :--- |
| **1. Intent Classifier Agent** | Natural Language Interpretation | Classifies raw user queries into predefined intent categories using a hybrid mechanism of keyword matching, fuzzy logic, and LLM fallback. |
| **2. Service Execution Agent** | Task Dispatch & Database Operations | Determines which academic service is required (Attendance, Grades, Leave, Certificate, Assignments, Faculty Directory) and executes real-time database operations. |
| **3. Response Generation Agent** | Natural Language Synthesis | Synthesizes database results and conversation history into context-aware, database-grounded natural language responses using Google Gemini 1.5 Flash. |
| **4. Notification Agent** | Alert & Dispatch Management | Manages real-time in-app alerts, low-attendance warning triggers, and automated email dispatches for academic events and deadline reminders. |

---

## Technology Stack

| Category | Component / Library |
| :--- | :--- |
| **Frontend Framework** | React 18, Vite, React Router v6 |
| **UI Component Styling** | Vanilla CSS, Design Tokens, Glassmorphism Aesthetics |
| **Backend Framework** | FastAPI, Uvicorn (ASGI Web Server) |
| **Programming Language** | Python 3.10+ |
| **Agentic AI & Orchestration** | Google Gemini SDK, Custom ReAct Function Execution Engine |
| **Database & ORM** | SQLite, SQLAlchemy ORM |
| **Task Scheduling** | Advanced Python Scheduler (APScheduler) |
| **Security & Auth** | PyJWT, Passlib (Bcrypt Password Hashing) |

---

## Repository Structure

```text
agentic-ai-academic-assistant/
├── backend/
│   ├── agents/
│   │   ├── agent_executor.py       # Core multi-agent routing & execution engine
│   │   ├── intent_classifier.py    # Intent classification module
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
