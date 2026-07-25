# Agentic AI-Based Academic Assistant for Faculty and Students

> **An Agentic AI-Based Multi-Agent Operations & Performance Analytics Platform.**

![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React_18-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![Python](https://img.shields.io/badge/Python_3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Google Gemini](https://img.shields.io/badge/Google_Gemini_1.5-8E24AA?style=for-the-badge&logo=googlegemini&logoColor=white)
![Agentic AI](https://img.shields.io/badge/Agentic_AI-ReAct_Framework-673AB7?style=for-the-badge)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![License](https://img.shields.io/badge/License-Proprietary-D32F2F?style=for-the-badge)

---

## Executive Overview

The **Agentic AI-Based Academic Assistant for Faculty and Students** is an intelligent, full-stack platform designed to modernize academic operations, administrative workflows, and performance tracking for higher education institutions. 

Built on an **agentic conversational framework**, the system replaces static portals with an action-oriented virtual assistant following the **Reason-Act-Observe (ReAct)** execution pattern, allowing students and faculty to perform database-grounded actions through natural language.

---

## Key Agentic Capabilities

- **Agentic Intent Resolution**: Interprets natural language queries using a three-layer classification pipeline combining keyword heuristics, fuzzy string matching, and LLM-based fallback.
- **Agentic Multi-Turn Conversational Workflows**: Maintains per-user conversational states to guide multi-step workflows such as bulk attendance marking, leave requests, duty leave (OD), and certificate approvals.
- **Autonomous Task Execution**: Autonomously performs academic operations including attendance percentage calculation, threshold analysis, grade analytics, and personalized study recommendations.
- **Automated Alerts & Document Generation**: Dispatches automated low-attendance warning alerts, triggers real-time notifications, and creates downloadable PDF certificates upon approval.
- **Multi-Role Portal Access & Security**: Enforces role-based access for Students, Faculty Members, Department Heads (HODs), and Administrators using JWT-based stateless authentication and bcrypt password encryption.

---

## Agentic AI System Architecture

The system is powered by an **Agentic AI Orchestration Framework** consisting of four primary specialized agents:

```mermaid
graph TD
    UserClient[Presentation Layer: Student / Faculty Interface] -->|Natural Language Request| Gateway[FastAPI Backend Gateway]
    
    subgraph Agentic AI Orchestration Layer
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

## Core Agentic AI Agents

| Core Agent | Primary Responsibility | Agentic Functional Description |
| :--- | :--- | :--- |
| **1. Intent Classifier Agent** | Natural Language Understanding | Classifies raw user queries into predefined intent categories using a hybrid agentic mechanism of keyword matching, fuzzy logic, and LLM fallback. |
| **2. Service Execution Agent** | Autonomous Task Dispatch | Determines which academic service domain is required (Attendance, Grades, Leave, Certificate, Assignments, Faculty Directory) and executes database operations. |
| **3. Response Generation Agent** | Database-Grounded Synthesis | Synthesizes execution results into context-aware, database-grounded natural language responses using Google Gemini 1.5 Flash. |
| **4. Notification Agent** | Proactive Alert Dispatch | Manages real-time in-app notifications, automated low-attendance warnings, and email alerts for academic deadlines and events. |

---

## Technology Stack

| Category | Component / Library |
| :--- | :--- |
| **Frontend Framework** | React 18, Vite, React Router v6 |
| **UI Component Styling** | Vanilla CSS, Design Tokens, Glassmorphism Aesthetics |
| **Backend Framework** | FastAPI, Uvicorn (ASGI Web Server) |
| **Programming Language** | Python 3.10+ |
| **Agentic AI & LLM** | Google Gemini 1.5 Flash SDK, Custom ReAct Execution Engine |
| **Database & ORM** | SQLite, SQLAlchemy ORM |
| **Task Scheduling** | Advanced Python Scheduler (APScheduler) |
| **Security & Auth** | PyJWT, Passlib (Bcrypt Password Hashing) |

---

## Repository Structure

```text
agentic-ai-academic-assistant/
├── backend/
│   ├── agents/
│   │   ├── agent_executor.py       # Agentic routing & execution engine
│   │   ├── intent_classifier.py    # Intent classification module
│   │   └── reminder_agent.py       # Asynchronous background scheduler
│   ├── models/
│   │   └── database.py             # SQLAlchemy ORM models & schema
│   ├── routes/
│   │   ├── auth.py                 # Authentication API
│   │   ├── student.py              # Student dashboard API
│   │   ├── faculty.py              # Faculty dashboard API
│   │   ├── chat.py                 # Agentic conversation API
│   │   ├── certificates.py         # Certificate workflow API
│   │   ├── leaves.py               # Leave request API
│   │   ├── assignments.py          # Assignment management API
│   │   └── announcements.py        # Announcement management API
│   ├── services/                   # Business logic layer
│   ├── utils/                      # Helper utilities (JWT, PDF, email)
│   ├── main.py                     # FastAPI application setup
│   └── seed_db.py                  # Database seeding script
└── frontend/
    ├── src/
    │   ├── components/             # Reusable UI components
    │   ├── pages/                  # Page views (Dashboard, Chat, Portals)
    │   ├── services/               # API service client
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
