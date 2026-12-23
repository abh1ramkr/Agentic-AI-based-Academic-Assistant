# AcadAssist — Agentic AI-Based Academic Assistant for Faculty and Students

**AcadAssist brings academic records, conversations and approvals into one application.** Students can check their progress and submit requests. Faculty can record attendance, publish coursework and review applications. Both roles can move between chat and dashboard forms without losing track of the underlying academic records.

[Download the walkthrough (MP4, 54 seconds, 0.95 MB)](https://github.com/abh1ramkr/Agentic-AI-based-Academic-Assistant/raw/refs/heads/main/docs/media/acadassist.mp4) · [Technical guide](docs/technical-guide.md) · [Testing guide](TESTING.md)

## See AcadAssist in action

Amal checks his attendance, asks a follow-up question about marks and requests a bonafide certificate. Rajesh reviews the request, confirms approval and opens the attendance roster for his class. Back in Amal’s chat, the approval message includes a button to download the certificate as a PDF.

![Approved certificate with a PDF download button in Amal’s student chat](docs/media/certificate.png)

The silent [screen recording](docs/media/acadassist.mp4) and screenshots show the React app connected to FastAPI with fictional accounts in a temporary SQLite database.

<details>
<summary>View the login screen, both dashboards and attendance form</summary>

### Sign in as a student or faculty member

![Login screen with the student role selected](docs/media/login.png)

### Student dashboard

![Student chat and academic shortcuts](docs/media/student-dashboard.png)

### Faculty dashboard

![Faculty chat and request management shortcuts](docs/media/faculty-dashboard.png)

### Mark attendance

![Attendance form with the enrolled students for AIML501](docs/media/attendance.png)

</details>

## The problem AcadAssist addresses

A student who sees **70% attendance** still needs to know how many classes to attend to reach the required percentage. A faculty member who receives a leave request needs to identify the student, check the pending application, record a decision and tell the student what happened.

AcadAssist connects those steps. It calculates attendance from class counts, remembers the subject during follow-up questions and guides users through decisions that change academic records. A student can start a request in chat, a faculty member can review it on the dashboard, and the student can receive the result in the same conversation.

## What students and faculty can do

| Academic task | Student portal | Faculty portal |
|---|---|---|
| Attendance | Check subject percentages, classes attended and classes needed to reach 75% | Load an assigned roster, mark a session, correct counts and identify students below 75% |
| Academic performance | Review marks, grades and subject-specific study suggestions | Review examination results for students in assigned classes |
| Assignments | Read instructions, check deadlines and download attachments | Publish through guided chat or attach files using the assignment form |
| Announcements | Receive course updates and event reminders | Choose an assigned subject and publish to enrolled students |
| Leave applications | Submit a date and reason, then track the decision | Review pending departmental requests and approve or reject them |
| Certificates | Request a certificate and download the approved PDF directly from chat | Review applications and manage approval, rejection and issuance |
| Communication | Receive decisions in chat and the notification bell | Receive student requests, prepare email drafts and trigger attendance alerts |

Both portals support typed questions, quick actions, chat history, light and dark themes, and voice input in supported browsers.

## A student conversation

The following example uses the sample records for Amal Nair. Responses are shortened for clarity.

> **Amal** — What is my attendance in Machine Learning?
>
> **AcadAssist** — You attended 7 of 10 classes. Your attendance is 70%. Attend the next two classes to reach 75%.
>
> **Amal** — What about my marks in that subject?
>
> **AcadAssist** — You scored 40 out of 50 in Series 1, or 80%.

The assistant resolves “that subject” to Machine Learning. The attendance forecast accounts for the increase in total classes. Attending two more classes changes the ratio from 7/10 to 9/12, exactly 75%.

## A faculty workflow

Rajesh Nair can publish an assignment without remembering a subject code.

| Step | Assistant | Faculty response |
|---|---|---|
| 1 | Which subject? **1. Machine Learning** or **2. Deep Learning** | 1 |
| 2 | What is the assignment title? | Comparing classification models |
| 3 | What should students do? | Compare two classifiers and explain one error made by each. |
| 4 | What is the deadline? | Tomorrow |
| 5 | Review the subject, title, instructions, deadline and six enrolled recipients. | Confirm |

The backend checks the current roster again before publishing. If the intended recipients have changed, the faculty member must review a fresh proposal. On success, enrolled students receive the assignment in their dashboard, chat and notification bell.

Announcements follow a shorter sequence with a message and an optional event date. Typing **cancel** before confirmation discards the proposed action.

## How the assistant makes decisions

AcadAssist uses one role-aware workflow. The same chat endpoint supports simple questions, requests that need several tools and actions that require explicit approval.

~~~mermaid
flowchart TD
    UI[React student and faculty portals] --> API[FastAPI authenticates the request]
    API --> G[LangGraph loads the conversation and selects a route]
    G --> R[Academic question]
    G --> W[Proposed change]
    G --> Q[General question]
    R --> T[Authorized LangChain tools]
    T --> S[Academic services]
    W --> C[Collect missing details]
    C --> P[Show preview and wait]
    P -->|Cancel| X[Discard proposal]
    P -->|Confirm| V[Recheck permissions and current records]
    V --> S
    S --> DB[(Academic SQLite database)]
    DB --> A[Return the result and notify affected users]
    Q --> M[Gemini]
    M --> A
    A --> UI
    G <--> CP[(Workflow checkpoints)]
~~~

- **Intent and tool selection.** Rules handle familiar requests. For less predictable wording, Gemini can propose up to three permitted read tools through a structured response. The backend validates the selection.
- **Academic calculations.** Python services calculate percentages, attendance forecasts and marks from database records. Common reports remain available without a model connection.
- **Multi-turn workflows.** LangGraph tracks the selected subject, missing fields and pending decisions. It pauses for confirmation before a sensitive chat operation proceeds.
- **Human approval.** Confirming a leave application submits it for review. A separate faculty decision determines its outcome. The same distinction applies to certificate requests.
- **Recovery.** A saved operation receipt protects a confirmed chat action from being applied twice during replay. A newly submitted request is a separate operation.

## Technology and code map

| Component | Responsibility | Source |
|---|---|---|
| React, Vite and Axios | Login, dashboards, forms, voice input and chat | [Pages](frontend/src/pages) · [Components](frontend/src/components) |
| FastAPI and Pydantic | HTTP endpoints, request validation and response formats | [API routes](backend/routes) |
| LangChain and Google Gemini | Model prompts, structured selection and academic tools | [Model integration](backend/ai/model.py) · [Tools](backend/ai/tools.py) |
| LangGraph | Conversation routing, checkpoints, review and execution | [Graph](backend/ai/graph.py) · [Workflows](backend/ai/workflows.py) · [Faculty posts](backend/ai/posts.py) |
| SQLAlchemy and SQLite | Academic records, message history and operation receipts | [Database models](backend/models/database.py) |
| JWT and resource checks | Account identity, departmental approval and subject enrollment | [Authentication](backend/routes/auth.py) · [Access rules](backend/services/access.py) |
| Server-sent events and APScheduler | Live chat alerts, notification delivery and scheduled reminders | [Alerts](backend/services/alerts.py) · [Reminders](backend/agents/reminder_agent.py) |

## Sample academic environment

The [sample data generator](backend/demo_data.py) creates **12 students, two faculty members and four subjects** across two departments. The sample roster makes it possible to test both successful interactions and access restrictions.

| Department | Faculty | Subjects | Students |
|---|---|---|---|
| Artificial Intelligence | Rajesh Nair | AIML501 Machine Learning · AIML502 Deep Learning | S1–S6 |
| Data Science | Meera Menon | AIML503 Data Science · AIML504 Python Programming | S7–S12 |

For a walkthrough, sign in as Amal in one browser profile and Rajesh in another. Submit a certificate request as Amal, approve it as Rajesh, then download the PDF from Amal’s chat. Sign in as Meera to verify that the request stays within Amal’s department. The [testing guide](TESTING.md) contains the account list and isolated setup.

## Privacy and deployment considerations

The backend derives identity from the authenticated session. Students can access their own academic records. Faculty attendance and posting permissions depend on subject assignments and enrollment. Leave and certificate reviews use department membership. The language model has no unrestricted SQL tool.

Chat history belongs to the account. Active workflows are separated by login session, with checkpoints stored apart from academic records. Both stores can contain sensitive information. When Gemini is enabled, some free text and assignment excerpts may be sent to Google for processing.

This repository is a **portfolio and evaluation project**. Before using real institutional data, replace plaintext password verification, secure notification stream authentication and define retention policies for chat and checkpoints. Attendance currently uses aggregate counts and a student’s subject attendance row as the enrollment link. A dedicated enrollment table and dated session history would support more detailed audits.

## Running and evaluating the project

- [Installation and configuration](docs/technical-guide.md#run-locally) covers dependencies, environment variables and starting both services.
- [Technical guide](docs/technical-guide.md) explains the AI implementation, conversation memory, authorization and operational limits.
- [Testing guide](TESTING.md) covers disposable data, automated checks, browser walkthroughs, failure recovery and optional live Gemini testing.
- [Automated tests](backend/tests) and the [Chrome regression script](backend/browser_demo.py) exercise the application with synthetic records.

## License

Copyright © 2026. All rights reserved. This project is provided for portfolio review and educational inspection under the [proprietary license](LICENSE). See the license for restrictions on copying, modification, redistribution and commercial use.
