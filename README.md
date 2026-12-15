# Skyline CRM — v2.0

A responsive, full-stack customer relationship management (CRM) application for a small sales team to manage customers, track opportunities, organize follow-ups and monitor sales performance in a single workspace.

![Python](https://img.shields.io/badge/Python-3.13-blue)
![Django](https://img.shields.io/badge/Django-5.2-092e20)
![MySQL](https://img.shields.io/badge/MySQL-8.0-4479a1)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-4.3-06b6d4)
![Tests](https://img.shields.io/badge/tests-29%20passed-brightgreen)

> Portfolio reconstruction of an internship CRM project. This is an independently rebuilt demonstration application, not the original internship source code. It is intended for local development and portfolio review, not production deployment.

## Screenshots

### Sales overview

![Skyline CRM desktop dashboard](docs/screenshots/dashboard.png)

### Interactive sales pipeline

![Skyline CRM Kanban board](docs/screenshots/kanban.png)

### Responsive mobile experience

<img src="docs/screenshots/mobile-login.png" alt="Mobile login" width="235"> <img src="docs/screenshots/mobile-dashboard.png" alt="Mobile dashboard" width="235"> <img src="docs/screenshots/mobile-related.png" alt="Mobile related follow-ups" width="235">

Screenshots show a local demonstration dataset, not actual business performance.

## Key features

- **Authentication:** Django login and logout, protected workspace pages, password validation and staff access to Django administration.
- **Customer directory:** create, view, edit and delete customer records; store contact and company details; inspect related leads.
- **Sales management:** track opportunities, acquisition sources, estimated values and six sales stages: New, Contacted, Qualified, Proposal, Won and Lost.
- **Interactive Kanban:** drag and drop opportunities or use a stage selector; persist stage changes to the database and update board metrics.
- **Follow-up management:** track due dates, priority, status and related leads; mark tasks as completed.
- **Dashboard analytics:** customer and lead counts, won deal value, win rate, active pipeline value, sales stage distribution, lead sources, overdue activities and recent records.
- **Record discovery:** search, status filtering, pagination, empty states and filtered lead CSV export with spreadsheet formula-prefix protection.
- **Responsive design:** Royal Indigo, Graphite and Gold theme, system/light/dark appearance, mobile navigation drawer and record cards.
- **Data integrity:** unique customer email addresses, nonnegative deal values, validated forms and protected deletion of linked records.

## Technology stack

| Layer | Technologies |
| --- | --- |
| Backend | Python 3.13, Django 5.2 |
| Database | MySQL 8.0 via mysql-connector-python; SQLite fallback |
| Frontend | HTML, CSS, JavaScript, Bootstrap, jQuery, Tailwind CSS 4.3 |
| Visualization | CSS and SVG charts, Django ORM aggregations |
| Testing | Django TestCase and test client, isolated in-memory SQLite |
| Tooling | VS Code, npm, Tailwind CLI, python-dotenv |

## Application architecture

```mermaid
flowchart LR
    A[Browser: HTML, CSS, JavaScript] --> B[Django URLs and views]
    B --> C[Forms and validation]
    B --> D[Django ORM]
    C --> D
    D --> E[(MySQL or SQLite)]
    B --> F[Templates and JSON responses]
    F --> A
```

The application uses Django's model-template-view architecture. The browser sends HTTP requests to Django views; forms validate input, models and the ORM manage persistence, and templates render the workspace. The Kanban status endpoint returns JSON for asynchronous updates.

### Data model

```mermaid
erDiagram
    CUSTOMER ||--o{ LEAD : has
    LEAD ||--o{ TASK : has
    CUSTOMER {
        int id PK
        string name
        string company
        string email UK
        string phone
        string city
        text notes
        datetime created_at
    }
    LEAD {
        int id PK
        int customer_id FK
        string title
        string source
        string status
        decimal value
        text notes
        datetime created_at
        datetime updated_at
    }
    TASK {
        int id PK
        int lead_id FK
        string title
        date due_date
        string priority
        string status
        text notes
        datetime created_at
    }
```

Customer-to-lead and lead-to-task relationships are one-to-many. Both foreign keys use `PROTECT` to prevent accidental deletion of parent records while related records exist.

## Dashboard metrics

| KPI | Definition |
| --- | --- |
| Total customers | Count of customer records |
| Active leads | Opportunities excluding Won and Lost |
| Won deal value | Sum of estimated values of Won opportunities |
| Active pipeline value | Sum of estimated values of active opportunities |
| Win rate | Won opportunities / (Won + Lost) × 100 |
| Overdue follow-ups | Open tasks with a due date before today |

The dashboard returns zero for win rate when no opportunities are closed. Monetary values are **estimated deal values in INR**, not verified revenue. The application calculates metrics from current records rather than hardcoding the screenshot figures.

## Local setup (Windows PowerShell)

### Prerequisites

- Python 3.13 (the version used in development)
- Node.js and npm if rebuilding Tailwind CSS
- MySQL Server 8.0 only if choosing the MySQL setup

Download or clone the repository and open its root folder (containing `manage.py`) in VS Code.

### Option A — SQLite (quick portfolio review)

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Use `Copy-Item` only on a fresh checkout without an existing `.env`. The example defaults to SQLite. Generate a unique local Django secret key without printing it:

```powershell
.\.venv\Scripts\python.exe -c "from dotenv import set_key; from django.core.management.utils import get_random_secret_key; set_key('.env', 'DJANGO_SECRET_KEY', get_random_secret_key())"
```

Then initialize the database and create a local login:

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
```

Optionally populate a fresh database with fictional records using the demo command (if included in your checkout):

```powershell
.\.venv\Scripts\python.exe manage.py help seed_demo
.\.venv\Scripts\python.exe manage.py seed_demo
```

If the demo command is unavailable, create a customer, lead and follow-up from the UI instead. Start the server:

```powershell
.\.venv\Scripts\python.exe manage.py runserver
```

Open <http://127.0.0.1:8000/> and sign in with the account you created. To use an alternative local port, run `manage.py runserver 127.0.0.1:8001` with the same Python executable. Django administration is available at `/admin/` for authorized staff.

### Option B — MySQL (local development)

On a fresh MySQL installation, connect as a database administrator and create the database and dedicated account. Replace the placeholder password with a strong unique password.

```sql
CREATE DATABASE skyline_crm CHARACTER SET utf8mb4;
CREATE USER 'skyline_user'@'localhost' IDENTIFIED BY 'REPLACE_WITH_A_STRONG_PASSWORD';
GRANT ALL PRIVILEGES ON skyline_crm.* TO 'skyline_user'@'localhost';
```

For existing databases/accounts, reuse them instead of recreating them. Follow the virtual environment and `.env` creation steps from Option A if not already done, then install the MySQL requirements:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-mysql.txt
```

Edit your private `.env` with the appropriate database values, leaving your unique secret key unchanged:

```ini
DB_ENGINE=mysql
DB_NAME=skyline_crm
DB_USER=skyline_user
DB_PASSWORD='REPLACE_WITH_YOUR_PASSWORD'
DB_HOST=localhost
DB_PORT=3306
```

Run `migrate`, `createsuperuser` (if an account does not already exist), and `runserver` using the commands from Option A. SQLite and MySQL hold separate records; changing engines does not transfer data.

### Rebuild frontend CSS (optional)

The compiled Tailwind stylesheet is included with the source. After editing Tailwind utilities in templates, rebuild with:

```powershell
npm ci
npm run build:css
```

For continuous compilation during development:

```powershell
npm run watch:css
```

## Automated testing

```powershell
.\.venv\Scripts\python.exe manage.py test crm --settings=skyline.test_settings --verbosity=2
```

Always use the dedicated test settings to isolate the tests from the normal MySQL database. The suite creates and destroys a temporary in-memory SQLite database.

**Verified on December 15, 2026: 29/29 automated tests passed.**

| Category | Tests passed |
| --- | ---: |
| Authentication and CSRF protection | 6 |
| CRUD, form validation, search, pagination and protected deletion | 15 |
| Dashboard, Kanban and CSV export | 8 |
| Total | 29 |

The local MySQL application was also manually verified after reconnecting, including successful login, dashboard rendering and preserved dashboard totals. Additional manual checks covered desktop/mobile layouts and unauthorized access. Automated tests do not establish MySQL-specific coverage or a complete security audit.

Useful diagnostic commands:

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe -m pip check
```

## Project structure

```text
skyline_crm/
├── crm/
│   ├── migrations/
│   ├── management/
│   ├── admin.py
│   ├── forms.py
│   ├── models.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
├── skyline/
│   ├── settings.py
│   ├── test_settings.py
│   ├── urls.py
│   └── wsgi.py
├── templates/
│   ├── crm/
│   └── registration/
├── static/
│   ├── crm/
│   └── vendor/
├── docs/screenshots/
├── .env.example
├── .gitignore
├── manage.py
├── package.json
├── package-lock.json
├── requirements.txt
├── requirements-mysql.txt
└── README.md
```

## Security and project scope

- Real credentials, `.env`, local databases, SQL backups, virtual environments and Node dependencies should never be committed.
- Authenticated users share a single workspace; this is not a multi-tenant CRM and does not implement per-record ownership or granular role-based authorization.
- The project is configured for local HTTP development. Before deployment, disable DEBUG, configure a strong secret key, set appropriate allowed hosts, use HTTPS and configure secure cookies and HSTS appropriately. Five deployment-check warnings were intentionally left for future production configuration.
- Demo data and screenshots are illustrative. Do not publish actual customer records or database dumps.

## Author

Siddesh Laxman Kharbude — Python, Django and data analytics portfolio project.
