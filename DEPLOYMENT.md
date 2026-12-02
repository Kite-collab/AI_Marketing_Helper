# Deployment Guide — AI Marketing Intelligence (AWS Amplify + EC2 + CloudFront)

This guide deploys the full stack on AWS using your 6-month / $200 AWS Free account credits, **with no domain purchase required**:
- **Frontend (`frontend/`)** → **AWS Amplify Hosting** (`https://main.<id>.amplifyapp.com`)
- **HTTPS API Proxy** → **AWS CloudFront** (`https://<id>.cloudfront.net`)
- **Backend (`backend/`)** → **AWS EC2** running Docker Compose on port `80` with persistent local storage (`/app/data`)

---

## Prerequisites

- Your code is pushed to a **GitHub repository**
- An **AWS account** (6-month Free Plan / $200 credits)
- Your **TAVILY_API_KEY** and **GROQ_API_KEY**

---

## Step 1 — Launch an EC2 Instance + Elastic IP

1. Open **AWS EC2 Console** → **Launch instance**:
   - **OS:** Ubuntu Server 24.04 LTS (or 22.04 LTS)
   - **Instance type:** `t3.small` (2 GB RAM — recommended for `sentence-transformers` + `faiss-cpu`, ~$15/mo covered by credits) *(if your plan restricts to `t3.micro` 1 GB RAM, see the 2 GB swap command in Step 2)*
   - **Storage:** 20 GB gp3 EBS
   - **Security Group inbound rules:**
     - TCP `22` (SSH) — restrict to **My IP**
     - TCP `80` (HTTP) — allow `0.0.0.0/0` (or CloudFront prefix list) so CloudFront can reach FastAPI
2. Go to **EC2 → Elastic IPs** → **Allocate Elastic IP address** → **Actions → Associate Elastic IP address** → select your EC2 instance.
   - This keeps your EC2 Public IPv4 DNS fixed across reboots.
3. On your EC2 instance details page, copy **Public IPv4 DNS** (e.g. `ec2-xx-xx-xx-xx.ap-south-1.compute.amazonaws.com`).

---

## Step 2 — Start the Backend on EC2

SSH into your EC2 instance and install Docker:

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
newgrp docker
```

*(Only if using a 1 GB RAM `t3.micro`)* Add a 2 GB swap file so embeddings + FAISS don't run out of memory:
```bash
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

Clone the repo, configure `backend/.env`, and start Docker Compose:
```bash
git clone https://github.com/YOUR_USERNAME/YOUR_REPO.git app
cd app
cp backend/.env.example backend/.env
nano backend/.env
```

Fill in:
```env
TAVILY_API_KEY=your_tavily_key
GROQ_API_KEY=your_groq_key
DATABASE_URL=sqlite:///./data/app.db
KNOWLEDGE_BASE_PATH=./data/knowledge_base
FRONTEND_ORIGIN=http://localhost:3000
```

Build and run:
```bash
docker compose up -d --build
```

Verify the backend responds over HTTP on EC2:
```bash
curl http://YOUR_EC2_PUBLIC_DNS/health
```

Expected response:
```json
{"status":"ok","groq_available":true,"tavily_available":true,"knowledge_base_available":true,"model":"openai/gpt-oss-20b"}
```

> `docker-compose.yml` mounts `./backend/data:/app/data`, so the pre-built FAISS index in `backend/data/knowledge_base/`, SQLite `app.db`, and run artifacts persist on the EC2 disk across container rebuilds.

---

## Step 3 — Create a CloudFront Distribution (Free HTTPS, No Domain Needed)

Amplify serves your frontend over `https://`, so browsers block `http://` EC2 calls. CloudFront gives you a free `https://...cloudfront.net` endpoint in front of EC2:

1. Open **AWS CloudFront Console** → **Create distribution**.
2. **Origin settings:**
   - **Origin domain:** Paste your EC2 **Public IPv4 DNS** (`ec2-xx-xx-xx-xx.<region>.compute.amazonaws.com` — CloudFront requires the DNS hostname, not the raw IP).
   - **Protocol:** `HTTP only` (HTTP port `80`).
3. **Default cache behavior:**
   - **Viewer protocol policy:** `Redirect HTTP to HTTPS` (or `HTTPS only`).
   - **Allowed HTTP methods:** `GET, HEAD, OPTIONS, PUT, POST, PATCH, DELETE`.
   - **Cache key and origin requests:** Select **Cache policy and origin request policy (recommended)**:
     - **Cache policy:** `CachingDisabled` *(critical so status polling isn't cached)*.
     - **Origin request policy:** `AllViewerExceptHostHeader` *(critical so the `Origin` CORS header, query strings, and JSON request bodies reach FastAPI)*.
4. **Web Application Firewall (WAF):** Select **Do not enable security protections** (avoids extra WAF monthly charges).
5. Click **Create distribution**, wait ~3 minutes for status **Deployed**, then copy the **Distribution domain name** (e.g. `https://d12345xxxx.cloudfront.net`).

Test HTTPS:
```bash
curl https://d12345xxxx.cloudfront.net/health
```

---

## Step 4 — Deploy the Frontend to AWS Amplify Hosting

1. Open **AWS Amplify Console** → **Create new app** → **Host web app** → connect **GitHub**.
2. Select your repository and branch.
3. Check **My app is a monorepo** and set the root directory to **`frontend`**.
4. Amplify detects `amplify.yml` at the repository root automatically.
5. Under **Advanced settings** → **Environment variables**, add:

| Variable | Value |
|---|---|
| `NEXT_PUBLIC_API_URL` | `https://d12345xxxx.cloudfront.net/api/v1` |

> `NEXT_PUBLIC_API_URL` is baked into the Next.js bundle at build time. If your CloudFront URL changes, redeploy Amplify.

6. Click **Save and deploy**.
7. Once deployed, copy your Amplify URL (e.g. `https://main.d1234abcd.amplifyapp.com`).

---

## Step 5 — Wire Production CORS (Optional for `*.amplifyapp.com`, Required for Custom Domains)

`backend/app/main.py` already allows `https://*.amplifyapp.com` by regex. To also explicitly set `FRONTEND_ORIGIN` in `backend/.env` on EC2:

```env
FRONTEND_ORIGIN=https://main.d1234abcd.amplifyapp.com
```

Then restart the backend container:
```bash
docker compose up -d backend
```

Open your Amplify URL and run an end-to-end analysis from the UI.

---

## Updating / Redeploying

- **Frontend:** Push to your connected GitHub branch — Amplify auto-builds and deploys.
- **Backend:** SSH into EC2 and run:
  ```bash
  cd ~/app
  git pull
  docker compose up -d --build
  ```
  SQLite (`./backend/data/app.db`), runs, and the FAISS index stay intact on disk.
