# Agentic AI-Based Academic Assistant for Faculty and Students

React and Vite provide student and faculty dashboards, voice input, chat, forms and notifications. FastAPI serves the existing REST and SSE endpoints. SQLAlchemy stores academic records in SQLite. APScheduler handles reminders.

[Full testing guide](../TESTING.md) · [Graph](../backend/ai/graph.py) · [Tools](../backend/ai/tools.py) · [Approval workflows](../backend/ai/workflows.py)

## Permanent local roster

Databases, checkpoints and local environment settings are excluded from Git. For a fresh checkout, use the disposable roster in [the testing guide](../TESTING.md), or configure DATABASE_URL and AI_CHECKPOINT_PATH in backend/.env for your own storage. The [account list](../TESTING.md) contains the 12 student and two faculty logins. Use the matching portal. Shared demo passwords are for local demonstration only. The login UI sends the selected role to FastAPI. Legacy login callers may omit it, and permission checks always use the stored role.

## Run locally

Use the top-level checkout, Python 3.12 and a Node version supported by the installed Vite. Run these PowerShell commands from the repository root.

~~~powershell
Set-Location backend
py -3.12 -m venv .ai-env
.\.ai-env\Scripts\python.exe -m pip install -r requirements.txt
.\.ai-env\Scripts\python.exe -m pip check
if (!(Test-Path .env)) { Copy-Item .env.example .env }
~~~

Keep existing settings. Set a private random SECRET_KEY in backend/.env before starting. Generate one locally with Python's secrets.token_urlsafe(48). Changing it invalidates existing tokens. Set GEMINI_API_KEY and GEMINI_MODEL to an enabled Google Gemini key and model supporting structured output. Without both, rules and local academic reports still work. General answers and semantic routing need Gemini.

Stop the app and back up the academic database before first start. Launch from backend so DATABASE_URL defaults to sqlite:///./academic_assistant.db. Startup creates missing tables including ai_operations. Existing tables are retained. No seed or migration script is required for an existing account database. For a new installation use the isolated demo in TESTING.md.

~~~powershell
.\.ai-env\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --no-access-log
~~~

In another terminal from the root run the following.

~~~powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
~~~

Open the local Vite URL. The frontend uses localhost port 8000. API docs are at http://localhost:8000/docs. Keep a single backend worker for in-process SSE, locks and scheduling.

## Execution

Previously the chat route and executor both classified input using keywords and a Groq Llama 3.1 fallback. The executor combined Groq calls, conditional logic and process-local dictionaries. The HTTP application now uses one role-aware LangGraph StateGraph. The old executor remains for shared helpers and historical scripts. Those scripts are outside the supported HTTP path and may need legacy packages.

~~~mermaid
flowchart TD
  Chat[JWT and profile lookup] --> Route[Rules and structured Gemini read selection]
  Route --> Read[Authorized LangChain read tools]
  Read --> Format[Local reports or general Gemini response]
  Route --> Gather[Collect fields]
  Gather -->|missing| Ask[Ask and checkpoint]
  Ask -->|next turn| Gather
  Gather --> Preview[Interrupt for review]
  Preview -->|cancel| End[Clear workflow]
  Preview -->|confirm| Verify[Check scope, expiry and current proposal]
  Verify --> Apply[Reserve receipt and apply shared operation]
  Apply --> History[ChatHistory and existing response envelope]
  Format --> History
~~~

LangChain uses ChatGoogleGenerativeAI, a reusable chat prompt and a Pydantic selection schema for up to three permitted read tools. Request-scoped tools accept no model-supplied identity or database arguments. A validated chat reply preserves message IDs, mailto links, certificate forms and assignment drafts. Sensitive transitions use deterministic parsers. Only an exact confirm resumes the saved preview. Student submission and faculty decision are separate approvals.

| Account | Available operations |
|---|---|
| Both | Help, profile, subjects, attendance, performance, assignments, announcements, notifications, mark all read, request lists, email drafts |
| Student | Personal results, attendance forecasts, study recommendations, faculty directory, HOD, leave and certificate applications |
| Faculty | Assigned roster and marks, low attendance, session marking, individual corrections, departmental decisions, alert checks, assignment drafts, announcements |

Example student turns are “Attendance for AIML501” and “What about my marks in that subject?”. Faculty can ask “Show pending requests”, then “Approve the first one”, then “confirm”. Use cancel to abandon a workflow. Class times require a future timetable source.

## Memory, configuration and security

ChatHistory remains account-wide. A JWT login ID separates active workflows, selected subjects, pending lists and bounded general conversation across logins. Tabs sharing a token share a thread. Clearing or deleting messages invalidates that account's workflow threads. Keep AI_CHECKPOINT_PATH (default workflows.sqlite) separate from the academic DB. Protect both files, including backups and journal files. Use separate paths and signing secrets per deployment. Checkpoints can contain request text and historical snapshots. There is no automatic retention job.

AI_HISTORY_LIMIT defaults to 10 general conversation entries. AI_CONFIRM_SECONDS defaults to 900. AI_REQUEST_TIMEOUT_SECONDS and AI_MAX_RETRIES default to 30 and 2. Optional mail settings are listed in backend/.env.example. Leave tracing disabled. Never commit keys. Avoid logging SSE query strings containing tokens. Model inputs can include free text, email topics and assignment title or PDF excerpts. Redaction is partial. Only enable external processing for approved data.

Faculty rosters use subject assignment plus matching department and semester. Leave and certificate decisions require matching departments. Existing historical messages and notifications are retained. Review old records before deployment. Existing plaintext password verification requires a separate hashing migration before production.

A unique receipt protects replay of a confirmed graph operation. Independent submissions, direct dashboard retries and external email delivery lack exactly-once guarantees. Attendance remains aggregate. The graph does not create a dated attendance ledger. Check the dashboard after uncertain delivery. Mark Attendance, Create Assignment and New Announcement load faculty assignments from /faculty/subjects and use the student’s attendance row for that subject as the enrollment link. Unassigned subjects are denied. Future work includes secure SSE transport, a delivery outbox and checkpoint retention.

In faculty chat, type “Mark attendance” and reply with a subject number or name, a date, and who attended. No subject code is required. Assignment and announcement notifications, chat alerts and reminders use subject enrollment.

## Publish from faculty chat

Choose **Create Assignment** or **New Announcement**. Select a listed subject by number or name. Assignment prompts ask for a title, instructions and deadline. Announcement prompts ask for a message and event date. Type **skip** for optional instructions or dates. Dates accept today, tomorrow or YYYY-MM-DD. Check the preview and enrolled student count, then reply **confirm** to publish or **cancel** to discard. If the roster changes before confirmation, start again. Use the Assignments form for file uploads.

For a local browser test on disposable data, set $env:SKIP_LIVE_AI='1' before running browser_demo.py to skip the live provider question. The regression tests both quick actions, a mid-draft reload and student access after confirmation.

## Validation

From backend run .\.ai-env\Scripts\python.exe -m pytest tests -q. See [TESTING.md](../TESTING.md) for the full matrix, isolated demo, restart and live provider procedures.

## Copyright & Proprietary Notice


> **NOTICE**
> This repository is published strictly as a **Public Portfolio Showcase**.
> All source code, architectural concepts, system designs, and documentation contained herein are protected by proprietary copyright law.

- **Inspection & Evaluation**: Viewing and evaluation permissions are granted solely for hiring, portfolio review, and educational inspection purposes.
- **Restriction**: Unauthorized copying, cloning, modification, redistribution, or commercial deployment of this software is strictly prohibited without prior written consent from the author.

Refer to the [LICENSE](../LICENSE) file for complete legal terms.
