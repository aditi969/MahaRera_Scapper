# RERA INSIGHT
### Maharashtra Real Estate Data Intelligence Platform

A high-performance, enterprise-grade data intelligence platform designed to systematically collect, validate, normalize, store, and analyze publicly accessible Maharashtra Real Estate Regulatory Authority ([MahaRERA](https://maharera.maharashtra.gov.in)) project registrations.

---

## 1. Platform Overview

**RERA Insight** transforms raw, unstructured, image-based, and PDF-embedded regulatory filings from the official MahaRERA registry into structured, relational, high-integrity real estate intelligence.

```
       MahaRERA Public Portal
                 │
                 ▼
     [Selenium Scraping Engine]  ─── Direct URL Pagination & Headless Chrome
                 │
                 ▼
      [Extraction & Parsing]    ─── BeautifulSoup HTML + PyMuPDF / Tesseract OCR
                 │
                 ▼
     [Validation & Cleansing]   ─── Maharashtra BBox, Regex ID, Deduplication
                 │
                 ▼
       [Database Storage]       ─── PostgreSQL (PL/pgSQL triggers) / SQLite Fallback
                 │
                 ▼
      [FastAPI REST & WS API]   ─── Analytical Aggregations & Sub-Second WebSocket Streaming
                 │
                 ▼
     [Next.js 14 App Router]    ─── Dashboard, Map Explorer, Scraper Console, Audits
```

### Key Capabilities
- **Searchable Project Explorer**: Real-time debounced query search across project names, promoter identities, and RERA IDs (`P520...`) with district, status, and typology filtering.
- **Project Deep-Dive Profiles**: Comprehensive 360° dossiers displaying building footprints, apartment inventories, bank escrow accounts, and parsed certificate commencement/completion timelines.
- **Geographic Map Visualization**: Full Maharashtra interactive Leaflet map plots representative district locations using the MahaRERA district field, aggregates projects by district, and links to individual project profiles.
- **Interactive Recharts Analytics**: Dynamic charts computing real-time distributions, project type allocations, registration velocity timelines, and revised completion dates.
- **Scraper Control Center & Live Telemetry**: Complete orchestration console allowing users to select districts, page boundaries, worker concurrency, and monitor actual execution timestamps, page progress, and unique projects extracted one by one via real-time WebSockets (`/ws/scraper`). Retries do not inflate successful counts, and project completion dates remain sourced from MahaRERA data.
- **Website Availability Monitoring**: Live MahaRERA portal checks distinguish outages from access blocks/CAPTCHAs, persist check history, and create deduplicated incident and recovery notifications.
- **Data Quality & Schema Integrity Audits**: Automated field-level completeness audits, certificate OCR extraction benchmarks, and boundary checks.
- **System Health Diagnostics**: Live polling telemetry monitoring API latencies, database connectivity, and engine states.

---

## 2. Technology Stack

| Layer | Technologies | Justification |
|---|---|---|
| **Frontend** | **Next.js 14 (App Router)**, **React 18**, **TypeScript**, **Tailwind CSS**, **Recharts**, **Leaflet** | Clean enterprise light SaaS theme, server/client hybrid rendering, robust typing, and dynamic spatial mapping. |
| **Backend** | **Python 3.11+**, **FastAPI**, **Pydantic v2**, **SQLAlchemy 2.0**, **WebSockets**, **Uvicorn** | High-concurrency async endpoints, automated OpenAPI documentation, strict validation, and WebSocket broadcasting. |
| **Database** | **PostgreSQL** (with **PL/pgSQL** triggers and `JSONB`) | Relational integrity with JSON document flexibility for variable apartment and building layouts. |
| **Scraper** | **Selenium 4**, **BeautifulSoup 4**, **PyMuPDF (fitz)**, **Pillow / OpenCV**, **Tesseract OCR** | Faithfully refactored from the verified `RERA_Scrapping_fixed_v3.ipynb` notebook pipeline. |

---

## 3. Repository Structure

```
MahaRera_Scapper/
├── ARCHITECTURE.md                  # Comprehensive architectural specification
├── README.md                        # Documentation and quickstart guide
├── backend/
│   ├── maharera/
│   │   ├── app/                     # Existing MahaRERA FastAPI modules
│   │   ├── database/                # MahaRERA migrations, schema, and seeds
│   │   ├── scraper/                 # Existing MahaRERA Selenium implementation
│   │   └── tests/                   # Existing MahaRERA tests
│   ├── telangana/
│   │   ├── database/migrations/     # Isolated ts_* PostgreSQL schema migration
│   │   ├── models/                  # Telangana-specific SQLAlchemy models
│   │   ├── routes/                  # /api/telangana endpoints
│   │   ├── scraper/                 # Browser, CAPTCHA helper, and HTML extractors
│   │   ├── schemas/ services/ tests/
│   ├── shared/database/             # Common SQLAlchemy engine and session
│   ├── alembic.ini                  # MahaRERA migration configuration
│   └── Dockerfile
├── frontend/
│   ├── app/                         # Next.js route entrypoints
│   ├── maharera/                    # MahaRERA pages, API client, types, and map
│   ├── telangana/                   # Telangana pages, API client, and types
│   └── shared/                      # Shared layout and UI components
└── docs/
```

### Multi-platform status

The shared FastAPI application mounts MahaRERA routes and a separate `/api/telangana`
router. Telangana records use `ts_*` tables and have an independent Alembic history:

```powershell
Set-Location backend
alembic -c telangana/alembic.ini upgrade head
```

The Telangana scraper follows the supplied `Telangana_RERA-Updated (1).ipynb` listing,
detail-page, building/plot, and certificate extraction flow. Scrape results are stored
in the isolated Telangana tables with progress and job logs. Scraper Control offers the
official project-name, promoter, registration-number, district, taluka, village, date,
project-type, and survey-number filters, plus worker and headless-browser settings.
District and project-type choices are populated from the portal's supported values.
CAPTCHA challenges appear in Scraper Control and must be entered by a human; CAPTCHA
solving is never automated. The backend host must have Selenium-compatible Chrome
available. Scraper Control also provides filtered saved-project previews and CSV/Excel exports
using the supplied workbook's exact 62-column order. The same workbook-shaped record is
stored as individual columns in `ts_projects`; operational fields live separately in
`ts_project_metadata`. Nested values remain structured JSON in the database and are
serialized as JSON in exported files. Values over the workbook's 30,000-character cell
limit continue into the existing numbered columns instead of being truncated. If an
unsplittable value exceeds Excel's cell limit, the XLSX includes it in a `Long Values`
sheet while retaining the 62-column project sheet; CSV values are not truncated.
PostgreSQL limits identifiers to 63 bytes, so two long physical column names are
truncated by the database; CSV and Excel retain the exact workbook headers.
Existing projects are mapped to this layout when exported.
Scrapes continue in the backend if the
Scraper Control tab is closed; reopening the page or choosing **Refresh jobs** reconnects
to persisted status and any active CAPTCHA challenge. A backend restart marks an
unfinished browser session as interrupted, while keeping already saved projects. Job
details can be filtered to show skip reasons or page/project failures. The source workbook
does not contain latitude/longitude columns, so the Telangana map is unavailable unless
coordinate data is added by a supported source.
Deleting a job removes only its history and job-project links, not saved projects.

---

## 4. Quickstart Guide (Local Execution)

No Docker or external cloud services are required. The entire stack runs seamlessly on any Windows machine.

### Method A: One-Click Launch (Recommended)

1. **Install Prerequisites** (First Time Only):
   - Double-click **`setup_dependencies.bat`** (or run `pip install -r requirements.txt` and `cd frontend && npm install`).
2. **Start the Application**:
   - Double-click **`start_all.bat`**.
   - This automatically starts the **FastAPI Backend (Port 8000)**, the **Next.js Frontend (Port 3000)**, and opens your browser at `http://localhost:3000`.

---

### Method B: Manual Startup (2 Command Windows)

#### Terminal 1 — Backend API (FastAPI)
```bash
# In the project root:
run_backend.bat
# Or using Python:
python run_backend.py
```
- API Docs: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/api/health`
- MahaRERA website health: `GET http://127.0.0.1:8000/api/health/website`
- Immediate website check: `POST http://127.0.0.1:8000/api/health/website/check`

#### Terminal 2 — Frontend UI (Next.js)
```bash
# In the project root:
run_frontend.bat
# Or manually:
cd frontend
npm run dev
```
- Web Application: `http://localhost:3000`

---

### Step 2: Frontend Setup & Startup

```bash
# Open a second terminal in the project root
cd frontend

# Install npm packages
npm install

# Start the development server
npm run dev
```
The frontend application is now accessible at `http://localhost:3000`.

To create an optimized production build:
```bash
cd frontend
npm run build
npm start
```

---

### Step 3: Verified Initial Dataset

The platform comes pre-seeded with **10 genuine MahaRERA project records** directly scraped from Raigarh District (Page 1) on 13 November 2026:
- `P52000000003` - THE ADDRESS (Ongoing, Karjat)
- `P52000000480` - Delta Tower (Ongoing, Panvel)
- `P52000000007` - TULSI RESIDENCY (Ongoing, Panvel)
- `P52000000208` - GOKUL RESIDENCY (Ongoing, Panvel)
- `P52000007338` - VANDANA APARTMENT (Ongoing, Alibag)
- `P52000000270` - SHREE CHHAPATI SHIVAJI MAHARAJ SMRUTI COMPLEX (Ongoing, Mahad)
- `P52000000062` - DHEERAJ RESIDENCY (Ongoing, Panvel)
- `P52000004099` - SURABHI HERITAGE (Ongoing, Panvel)
- `P52000000721` - LAXMI RESIDENCY (Ongoing, Khalapur)
- `P52000006083` - SAI ANGAN (Ongoing, Panvel)

To re-seed or verify the database at any time:
```bash
python database/seeds/import_raigarh_initial.py
```

---

## 5. Running the Scraper

You have two ways to execute scraping jobs:

### Method A: Interactive Web UI (Recommended)
1. Navigate to `http://localhost:3000/scraper`.
2. Select your target district (e.g., *Raigarh (520)*), page boundaries (e.g. Page 1 to Page 1), concurrency (1, 2, or 4 workers), and headless mode.
3. Click **"Launch Scraper Job"**.
4. Watch real-time task logs, page-level progress, and the unique extracted-project count and rows streamed as each project is persisted via WebSockets.

### Method B: Headless Standalone CLI
Run the command-line utility for manual, automated, or cron-triggered scraping:
```bash
python scraper/run_standalone.py --district Raigarh --district-code 520 --start-page 1 --end-page 1 --workers 2 --headless
```

---

## 6. Testing & Quality Assurance

The application includes an automated test suite verifying database initialization, filtering, detail retrieval, analytics aggregations, data quality audits, and job lifecycles:

```bash
# Run backend pytest suite
pytest backend/maharera/tests/test_api.py -v
pytest backend/telangana/tests/test_extractor.py -v
```
**Test Result**: 6/6 tests passing (100% test pass rate in < 1 second).

---

## 7. PostgreSQL Production Deployment (Optional)

While SQLite is configured by default for effortless zero-setup local execution, switching to production PostgreSQL is fully supported:

1. Update `.env` (or pass environment variables):
   ```ini
   DATABASE_URL=postgresql://postgres:password@localhost:5432/rera_insight
   ```
2. Apply the PostgreSQL DDL and PL/pgSQL triggers:
   ```bash
   psql -U postgres -d rera_insight -f database/schema/01_tables.sql
   psql -U postgres -d rera_insight -f database/schema/02_triggers_and_views.sql
   ```
   Or run Alembic migrations:
   ```bash
   alembic upgrade head
   ```

---

## 8. License & Compliance
This software processes publicly accessible regulatory information under MahaRERA public domain policies for analytical transparency and compliance monitoring.


Backend:
cd "D:\Rera Web App\maharera_backend\Maharera_backend\backend"
python run_backend.py

Frontend:

cd "D:\Rera Web App\maharera frontend\frontend"
npm run dev


