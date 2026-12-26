# RERA INSIGHT — AWS EC2 Deployment & Architecture Guide

- **Repository:** https://github.com/aditi969/MahaRera_Scapper
- **Production URL:** `http://52.66.253.179/`
- **Stack:** Next.js (Port `3000`) + FastAPI (Port `8000`) + PostgreSQL (Port `5432`) + Nginx (Port `80`)

---

## 1. System Architecture & Request Flow

```mermaid
flowchart LR
    User["User Browser\nhttp://52.66.253.179/"] --> Nginx["Nginx Reverse Proxy\nPort 80"]
    Nginx -->|"/ (Web UI)"| Frontend["Next.js Frontend\n127.0.0.1:3000"]
    Nginx -->|"/api/* (REST API)"| Backend["FastAPI Backend\n127.0.0.1:8000"]
    Frontend -->|"SSR / API Proxy"| Backend
    Backend -->|"SQLAlchemy / asyncpg"| DB[("PostgreSQL\nPort 5432\nDB: rera_insights")]
    Backend -->|"Playwright + Tesseract"| Portal["MahaRERA Portal\n(maharera.maharashtra.gov.in)"]
```

---

## 2. AWS EC2 Deployment Workflow

```mermaid
flowchart TD
    A["1. Launch / Connect to EC2\n(Ubuntu, Open Ports 22 & 80)"] --> B["2. Install System Packages\nPython, Node.js 20, PostgreSQL, Nginx, Tesseract"]
    B --> C["3. Clone Repository\ngit clone https://github.com/aditi969/MahaRera_Scapper.git"]
    C --> D["4. Configure PostgreSQL\nCreate DB: rera_insights"]
    D --> E["5. Create Production .env\nDATABASE_URL & CORS_ORIGINS=http://52.66.253.179"]
    E --> F["6. Setup Backend\nvenv + pip install + playwright install chromium"]
    F --> G["7. Setup Frontend\ncd frontend && npm install && npm run build"]
    G --> H["8. Configure systemd Services\nrerainsight-backend & rerainsight-frontend"]
    H --> I["9. Configure Nginx\nProxy / to :3000 and /api/ to :8000"]
    I --> J["10. Live at http://52.66.253.179/"]
```

---

## 3. Prerequisites on AWS EC2

### Security Group (Inbound Rules)
| Type | Port | Source | Purpose |
| :--- | :--- | :--- | :--- |
| SSH | `22` | Your IP | Server administration |
| HTTP | `80` | `0.0.0.0/0` | Public web access (`http://52.66.253.179/`) |
| HTTPS | `443` | `0.0.0.0/0` | Optional SSL/TLS |

> **Note:** Ports `3000`, `8000`, and `5432` should **not** be exposed publicly. Nginx handles external traffic on port `80` and forwards internally.

---

## 4. Step-by-Step Setup

### Step 1: Install System Dependencies (Ubuntu)
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y git python3 python3-venv python3-pip nginx postgresql postgresql-contrib tesseract-ocr

# Install Node.js 20
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install -y nodejs
```

### Step 2: Clone the Repository
```bash
cd /opt
sudo git clone https://github.com/aditi969/MahaRera_Scapper.git
sudo chown -R $USER:$USER /opt/MahaRera_Scapper
cd /opt/MahaRera_Scapper
```

### Step 3: Configure PostgreSQL
> **Important:** Locally you may use `postgres` as the database name, while production uses `rera_insights`. Always match `.env` to the database name on that server.

```bash
sudo -u postgres psql -c "CREATE USER rera_user WITH PASSWORD 'your_strong_password';"
sudo -u postgres psql -c "CREATE DATABASE rera_insights OWNER rera_user;"
```

### Step 4: Create Production `.env`
Create `/opt/MahaRera_Scapper/.env`:
```env
DATABASE_URL=postgresql://rera_user:your_strong_password@localhost:5432/rera_insights
ASYNC_DATABASE_URL=postgresql+asyncpg://rera_user:your_strong_password@localhost:5432/rera_insights
SECRET_KEY=replace-with-a-long-random-secret-key
CORS_ORIGINS=http://52.66.253.179
LOG_LEVEL=INFO
SCRAPER_HEADLESS=true
MAX_WORKERS=4
TESSERACT_PATH=/usr/bin/tesseract
BASE_SEARCH_URL=https://maharera.maharashtra.gov.in/projects-search-result
```

### Step 5: Setup Backend (Port 8000)
```bash
cd /opt/MahaRera_Scapper
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
playwright install chromium
playwright install-deps chromium
```

### Step 6: Setup Frontend (Port 3000)
```bash
cd /opt/MahaRera_Scapper/frontend
npm install
npm run build
```

---

## 5. Run as Background Services (`systemd`)

### Backend Service: `/etc/systemd/system/rerainsight-backend.service`
```ini
[Unit]
Description=RERA INSIGHT FastAPI Backend
After=network.target postgresql.service

[Service]
User=ubuntu
WorkingDirectory=/opt/MahaRera_Scapper
EnvironmentFile=/opt/MahaRera_Scapper/.env
ExecStart=/opt/MahaRera_Scapper/.venv/bin/python run_backend.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

### Frontend Service: `/etc/systemd/system/rerainsight-frontend.service`
```ini
[Unit]
Description=RERA INSIGHT Next.js Frontend
After=network.target rerainsight-backend.service

[Service]
User=ubuntu
WorkingDirectory=/opt/MahaRera_Scapper/frontend
ExecStart=/usr/bin/npm start
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Enable and start both services:
```bash
sudo systemctl daemon-reload
sudo systemctl enable rerainsight-backend rerainsight-frontend
sudo systemctl start rerainsight-backend rerainsight-frontend
```

---

## 6. Configure Nginx Reverse Proxy (Port 80)

Create `/etc/nginx/sites-available/rerainsight`:
```nginx
server {
    listen 80;
    server_name 52.66.253.179;

    location /api/ {
        proxy_pass http://127.0.0.1:8000/api/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 300s;
    }

    location / {
        proxy_pass http://127.0.0.1:3000/;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_cache_bypass $http_upgrade;
    }
}
```

Enable and reload Nginx:
```bash
sudo ln -s /etc/nginx/sites-available/rerainsight /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl restart nginx
```

---

## 7. Updating Production from GitHub

Whenever you push new changes to `https://github.com/aditi969/MahaRera_Scapper`:

```bash
cd /opt/MahaRera_Scapper
git pull origin main

# Update backend dependencies if requirements.txt changed
source .venv/bin/activate
pip install -r requirements.txt

# Rebuild frontend
cd /opt/MahaRera_Scapper/frontend
npm install
npm run build

# Restart services
sudo systemctl restart rerainsight-backend rerainsight-frontend
```
