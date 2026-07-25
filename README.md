# 🎓 Agentic AI Academic Assistant

> **A Next-Generation AI-Driven Academic Operations & Performance Analytics Platform for Higher Education Institutions.**

![Portfolio Badge](https://img.shields.io/badge/Portfolio-Showcase-6f42c1?style=for-the-badge)
![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)
![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![AI Agents](https://img.shields.io/badge/Agentic_AI-LLM_Orchestration-ff69b4?style=for-the-badge)
![License](https://img.shields.io/badge/License-Proprietary_All_Rights_Reserved-red?style=for-the-badge)

---

## 🌟 Key Features

- **🤖 Agentic AI Intent Resolution**: Autonomous natural language reasoning powered by LLMs to handle complex queries regarding attendance, grades, faculty info, and certificates.
- **🎓 Multi-Portal Architecture**: Dedicated, secure role-based portals for **Students**, **Faculty/HODs**, and **Administrators**.
- **📈 Predictive Attendance & Grade Analytics**: Calculates required attendance thresholds and simulates upcoming academic performance scenarios.
- **✉️ Automated AI Notifications & Triggers**: Generates dynamic email notifications and alerts for attendance warnings and certificate approvals.
- **🔐 Enterprise Security**: JWT-based stateless authentication, bcrypt password hashing, and strict role authorization.
- **✨ Glassmorphism UI Design**: Built with React and modern CSS design tokens featuring dark mode aesthetic and responsive micro-animations.

---

## 🏗️ System Architecture & AI Agent Workflow

```mermaid
graph TD
    A[Student / Faculty Client] -->|JWT Request| B[FastAPI Gateway]
    B -->|Authenticate & Authorize| C[Agent Controller]
    C -->|Query & Intent Dispatch| D[Agentic AI Engine]
    D -->|Context Retrieval| E[(SQLite Database)]
    D -->|LLM Reasoning & Intent Mapping| F[Function Execution]
    F -->|Email Triggers| G[Notification Service]
    F -->|Formatted Response| A
```

---

## 🛠️ Technology Stack

| Category | Technology |
| :--- | :--- |
| **Frontend** | React 18, Vite, React Router v6, Axios, Vanilla Glassmorphism CSS |
| **Backend** | FastAPI, Uvicorn, Python 3.10+ |
| **AI / Agentic Logic** | LLM Function Calling, Custom Prompt Engineering & Reasoning Chains |
| **Database** | SQLite, SQLAlchemy ORM |
| **Auth & Security** | PyJWT, Passlib (Bcrypt), Strict API Route Protection |

---

## 📂 Project Structure Overview

```text
agentic-ai-academic-assistant/
├── backend/                  # FastAPI Application Core
│   ├── main.py               # Application Entry Point
│   ├── config.py             # System Configurations
│   ├── routes/               # API Controllers (Auth, Student, Faculty, Chat)
│   ├── models/               # SQLAlchemy Database Models
│   ├── services/             # Core Business Logic & AI Integrations
│   ├── utils/                # Helper Utilities
│   └── seed_db.py            # Database Seeding Script
└── frontend/                 # React UI Client
    ├── src/
    │   ├── components/       # Reusable UI Elements (Navbar, Sidebar, Modals)
    │   ├── pages/            # View Pages (Dashboard, Chat, Login, Analytics)
    │   └── services/         # Axios API Client Modules
    └── package.json
```

---

## 🚀 Quick Setup & Run Instructions

### 1. Backend Setup
```bash
cd backend
python -m venv venv
venv\Scripts\activate      # On Windows
pip install -r requirements.txt
python seed_db.py          # Initialize database
uvicorn main:app --reload  # Server runs on http://localhost:8000
```

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev                # UI runs on http://localhost:5173
```

---

## 🔒 Copyright & Intellectual Property Notice

> **IMPORTANT**
> This repository is published as a **Public Portfolio Showcase**.
> All source code, designs, and architectural concepts contained within this project are protected by proprietary copyright law.

- **Viewing & Inspection**: Permission is granted to view, inspect, and evaluate this repository for **recruitment, evaluation, and portfolio demonstration purposes**.
- **No Copying or Redistribution**: You may **not** copy, clone, distribute, modify, publish, or deploy this project or any of its component files without prior explicit written permission.

For full legal terms, see the [LICENSE](LICENSE) file.
