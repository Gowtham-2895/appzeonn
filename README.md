# ΖΞΟΝ Project & Team Management

A full-stack assessment implementation for project, task, team, comments, activity, and analytics workflows.

## Stack
Next.js 14 / React 18 / plain CSS, FastAPI / SQLAlchemy 2 / JWT / bcrypt, and SQLite by default with PostgreSQL compatibility.

## Quick start
1. Install Python 3.11+, Node 18+, and npm.
2. Run `chmod +x start.sh stop.sh && ./start.sh`.
3. Open `http://localhost:3000`; Swagger is at `http://localhost:8000/docs`.
4. Demo accounts: `admin@example.com / Admin@123`, `pm@example.com / Manager@123`, `rhea@example.com / Dev@12345`.
5. Stop with `./stop.sh`.

The first run creates `.env` files from examples and seeds an SQLite database. Set `DATABASE_URL=postgresql+psycopg2://user:password@localhost/zeon` in `backend/.env` for PostgreSQL.

## RBAC
| Capability | Admin | PM | Developer |
|---|---:|---:|---:|
| Manage users | Yes | No | No |
| Create projects | Yes | No | No |
| Manage tasks in scope | Yes | Own projects | Assigned tasks/status |
| Complete tasks | Yes | Yes | No |
| Comments/activity | Yes | Own projects | Assigned tasks |
| Dashboard | Global | Assigned scope | Personal scope |

## Data model and indexes
Users relate to projects through `project_members`; projects own tasks; tasks own comments and activity. Indexed columns cover email, project name/status/manager, task project/assignee/status/priority/due date, and activity task/time, matching the most frequent authorization and list filters. Overdue is computed from `due_date < today AND status != Completed`, never stored.

```mermaid
erDiagram
 USERS ||--o{ PROJECTS : manages
 USERS }o--o{ PROJECTS : joins
 PROJECTS ||--o{ TASKS : contains
 USERS ||--o{ TASKS : assigned
 TASKS ||--o{ COMMENTS : has
 TASKS ||--o{ ACTIVITY_LOGS : records
```

## Tests
From the repo root: `cd backend && PYTHONPATH=. pytest -v`. The suite covers health, login success/failure, protected access, admin access, developer denial, and database-backed dashboard output.

## API
All application routes are under `/api/v1`; `/health`, `/docs`, and `/redoc` are public.

## Troubleshooting
If port 8000 or 3000 is busy, set `BACKEND_PORT` or `FRONTEND_PORT` before starting. If bcrypt reports a version conflict, recreate `backend/venv`; the pinned `bcrypt==4.0.1` is compatible with passlib 1.7.4.
