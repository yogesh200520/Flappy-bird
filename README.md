# Flappy Bird – Three-Tier DevOps Practice Application

A lightweight Flappy Bird game built as a **real three-tier application**, designed so a beginner
DevOps engineer can practice the full tool chain on a Linux machine:
Git/GitHub → Docker → Docker Compose → Jenkins → Docker Hub → Kubernetes → Helm → Argo CD →
Terraform/AWS → Ansible → Prometheus/Grafana/Loki.

```
 Browser ──►  Frontend (React + Canvas, served by nginx)   :3000
                 │  /api/*  and  /health  (reverse proxy)
                 ▼
              Backend (Python Flask REST API, gunicorn)     :5000
                 │  SQL
                 ▼
              Database (PostgreSQL 16, persistent volume)   :5432
```

## Contents

1. [Project structure](#1-project-structure)
2. [Install the tools (Ubuntu/Debian)](#2-install-the-tools-ubuntudebian)
3. [Configure secrets](#3-configure-secrets)
4. [Step 1 – Run locally (no containers for the app)](#4-step-1--run-locally)
5. [Step 2 – Run with Docker Compose](#5-step-2--run-with-docker-compose)
6. [Using the API](#6-using-the-api)
7. [Git and GitHub](#7-git-and-github)
8. [Docker Hub](#8-docker-hub)
9. [Jenkins CI/CD](#9-jenkins-cicd)
10. [Kubernetes (plain manifests)](#10-kubernetes-plain-manifests)
11. [Helm](#11-helm)
12. [Argo CD (GitOps)](#12-argo-cd-gitops)
13. [Terraform and AWS (EC2 / EKS)](#13-terraform-and-aws-ec2--eks)
14. [Ansible](#14-ansible)
15. [Monitoring: Prometheus, Grafana, Loki](#15-monitoring-prometheus-grafana-loki)
16. [Troubleshooting and clean-up](#16-troubleshooting-and-clean-up)
17. [What has and has not been tested](#17-what-has-and-has-not-been-tested)

---

## 1. Project structure

```
flappy-bird-devops/
├── frontend/                 React + Vite app, canvas game engine (src/game/engine.js) + its tests
├── backend/                  Flask API (app.py), PostgreSQL access (repository.py), pytest tests
├── database/                 init.sql (schema) and backup.sh (dump / restore helper)
├── docker/                   Dockerfile.backend, Dockerfile.frontend, nginx.conf.template, build-and-push.sh
├── kubernetes/               Plain manifests, deploy.sh, create-secrets.sh, argocd/application.yaml
├── helm/flappy-bird/         Helm chart (values.yaml + values-images.yaml written by Jenkins)
├── terraform/                VPC + optional EC2 server + optional EKS cluster
├── ansible/                  Playbooks/roles: Docker + app deployment, Jenkins install
├── monitoring/               Prometheus, Grafana (dashboard), Loki, Alloy, Helm values for Kubernetes
├── Jenkinsfile
├── docker-compose.yml
├── .env.example
└── README.md
```

**Game rules:** the bird falls with gravity. Press **SPACE**, **click** or **tap** to flap. Fly through
the gaps in the green pipes; each pipe passed is +1. Hitting a pipe or the ground ends the game.
Your best score is kept in the browser; logged-in players also get server-side scores, a global
leaderboard and a game history.

**Database tables:** `users` (username, email, password hash, created_at),
`game_scores` (current_score, highest_score, updated_at, one row per user),
`game_history` (one row per finished game with its score and timestamp).

## 2. Install the tools (Ubuntu/Debian)

Commands below are for Ubuntu 22.04/24.04. Install only what you need for the step you are on.

```bash
sudo apt update
sudo apt install -y git curl unzip jq gettext-base python3 python3-venv python3-pip openssl

# Docker Engine + Compose plugin (needed from step 2 onwards)
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"
newgrp docker            # or log out and back in
docker --version && docker compose version

# Node.js 20 (only needed to run the frontend outside Docker)
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install -y nodejs
```

Later steps need extra tools; install them when you reach that section:

```bash
# Kubernetes tools (sections 10-12)
sudo snap install kubectl --classic
sudo snap install helm --classic
curl -LO https://storage.googleapis.com/minikube/releases/latest/minikube-linux-amd64
sudo install minikube-linux-amd64 /usr/local/bin/minikube && rm minikube-linux-amd64

# Terraform + AWS CLI (section 13)
wget -O- https://apt.releases.hashicorp.com/gpg | sudo gpg --dearmor -o /usr/share/keyrings/hashicorp.gpg
echo "deb [signed-by=/usr/share/keyrings/hashicorp.gpg] https://apt.releases.hashicorp.com $(lsb_release -cs) main" \
  | sudo tee /etc/apt/sources.list.d/hashicorp.list
sudo apt update && sudo apt install -y terraform
sudo snap install aws-cli --classic

# Ansible (section 14)
sudo apt install -y ansible
```

## 3. Configure secrets

Nothing secret is stored in the repository. Create your own `.env` (it is git-ignored):

```bash
cd flappy-bird-devops
cp .env.example .env
sed -i "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(openssl rand -hex 16)|"        .env
sed -i "s|^SECRET_KEY=.*|SECRET_KEY=$(openssl rand -hex 32)|"                       .env
sed -i "s|^GRAFANA_ADMIN_PASSWORD=.*|GRAFANA_ADMIN_PASSWORD=$(openssl rand -hex 12)|" .env
```

Set `DOCKERHUB_USER` in `.env` to your Docker Hub username if you plan to push images.
`docker compose` refuses to start if `POSTGRES_PASSWORD` or `SECRET_KEY` is empty.

## 4. Step 1 – Run locally

Run PostgreSQL in a container and the backend/frontend directly on your machine.

```bash
# Terminal 1 – database
docker compose up -d db
docker compose ps            # wait until db is "healthy"

# Terminal 2 – backend (http://localhost:5000)
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
set -a; source ../.env; set +a
export DB_HOST=localhost DB_PORT=5432 DB_NAME="$POSTGRES_DB" DB_USER="$POSTGRES_USER" DB_PASSWORD="$POSTGRES_PASSWORD"
pytest -q                    # 29 unit tests (use an in-memory fake; no database needed)
flask --app wsgi run --port 5000

# Terminal 3 – frontend (http://localhost:3000, proxies /api to localhost:5000)
cd frontend
npm install
npm test                     # game-engine unit tests
npm run dev
```

Open <http://localhost:3000>, click **Play**, register an account and play. Check
<http://localhost:5000/health> and <http://localhost:5000/api/docs>.

Stop everything with `Ctrl+C` and `docker compose down` (add `-v` to also delete the database volume).

## 5. Step 2 – Run with Docker Compose

```bash
docker compose up -d --build
docker compose ps                      # all three services should become healthy
curl http://localhost:5000/health      # {"database":"up","status":"ok"}
```

| Service  | URL / Port                     | Notes                                   |
|----------|--------------------------------|-----------------------------------------|
| Frontend | <http://localhost:3000>        | nginx, proxies `/api` and `/health`     |
| Backend  | <http://localhost:5000>        | `/health`, `/metrics`, `/api/docs`      |
| Database | `127.0.0.1:5432`               | data lives in the `pgdata` Docker volume |

Useful commands:

```bash
docker compose logs -f backend         # follow backend logs
docker compose restart backend
docker compose exec db psql -U "$POSTGRES_USER" "$POSTGRES_DB" -c "SELECT * FROM game_scores;"
./database/backup.sh backup            # dump the database to database/backup-<time>.sql
./database/backup.sh restore database/backup-XXXX.sql
docker compose down                    # stop (data is kept)
docker compose down -v                 # stop AND delete the database volume
```

Persistence test: register, play a game, run `docker compose down` then `docker compose up -d`
and check that the leaderboard still shows your score.

## 6. Using the API

Interactive overview: <http://localhost:5000/api/docs> (raw spec at `/api/openapi.json`).

```bash
API=http://localhost:5000
curl -s -X POST $API/api/auth/register -H 'Content-Type: application/json' \
  -d '{"username":"alice","email":"alice@example.com","password":"correct-horse-battery"}'

TOKEN=$(curl -s -X POST $API/api/auth/login -H 'Content-Type: application/json' \
  -d '{"username":"alice","password":"correct-horse-battery"}' | jq -r .token)

curl -s -X POST $API/api/scores -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"score":12}'
curl -s $API/api/scores/me   -H "Authorization: Bearer $TOKEN"
curl -s $API/api/history     -H "Authorization: Bearer $TOKEN"
curl -s "$API/api/leaderboard?limit=5"
```

| Method | Path                  | Auth | Purpose                                   |
|--------|-----------------------|------|-------------------------------------------|
| GET    | `/health`             | no   | Health check including the database (503 if DB down) |
| GET    | `/livez`              | no   | Liveness probe (no DB call)               |
| GET    | `/metrics`            | no   | Prometheus metrics                        |
| POST   | `/api/auth/register`  | no   | Create user                               |
| POST   | `/api/auth/login`     | no   | Returns a bearer token (valid 24 h)       |
| GET    | `/api/auth/me`        | yes  | Current user                              |
| POST   | `/api/scores`         | yes  | Save a finished game `{score}`            |
| GET    | `/api/scores/me`      | yes  | Current score, highest score, games played |
| GET    | `/api/leaderboard`    | no   | Global top scores (`?limit=1..100`)       |
| GET    | `/api/history`        | yes  | Your game history (`?limit=1..100`)       |

## 7. Git and GitHub

```bash
cd flappy-bird-devops
git init -b main
git add .
git status                       # confirm .env is NOT listed (it is git-ignored)
git commit -m "Initial commit: Flappy Bird three-tier app"

# Create an EMPTY repository named flappy-bird-devops on github.com, then:
git remote add origin https://github.com/<your-user>/flappy-bird-devops.git
git push -u origin main
```

GitHub asks for a username and a **personal access token** (Settings → Developer settings →
Personal access tokens) instead of a password. Practice ideas: create a `feature/...` branch, open a
pull request, and let Jenkins build it.

## 8. Docker Hub

Create a free account at <https://hub.docker.com>, then create an access token
(Account settings → Security → New Access Token).

```bash
docker login -u <your-dockerhub-user>          # paste the access token as the password
export DOCKERHUB_USER=<your-dockerhub-user>
./docker/build-and-push.sh v1 --push           # builds and pushes flappy-backend and flappy-frontend
```

The images are `docker.io/<user>/flappy-backend:<tag>` and `docker.io/<user>/flappy-frontend:<tag>`.
Keep the repositories **public** so Kubernetes can pull them without extra credentials.

## 9. Jenkins CI/CD

**Pipeline:** checkout → backend unit tests (Docker build target `test`) → build both images in
parallel (frontend tests run in its build stage) → push to Docker Hub → write the new tag into
`helm/flappy-bird/values-images.yaml` and push it to GitHub (Argo CD then deploys it).

Install Jenkins on a Linux machine (either with Ansible – see section 14 – or manually):

```bash
sudo apt install -y fontconfig openjdk-17-jre
sudo wget -O /etc/apt/keyrings/jenkins.asc https://pkg.jenkins.io/debian-stable/jenkins.io-2023.key
echo "deb [signed-by=/etc/apt/keyrings/jenkins.asc] https://pkg.jenkins.io/debian-stable binary/" \
  | sudo tee /etc/apt/sources.list.d/jenkins.list
sudo apt update && sudo apt install -y jenkins
sudo usermod -aG docker jenkins && sudo systemctl restart jenkins
sudo cat /var/lib/jenkins/secrets/initialAdminPassword     # unlock at http://<host>:8080
```

In Jenkins:

1. Install the suggested plugins during the first-run wizard.
2. **Manage Jenkins → Credentials → Global → Add credentials** (kind *Username with password*):
   * ID `dockerhub-creds` – your Docker Hub username + access token
   * ID `github-creds` – your GitHub username + personal access token (needs `repo` scope)
3. **New Item → Pipeline** (or *Multibranch Pipeline*) → *Pipeline script from SCM* → Git →
   your repository URL, branch `main`, script path `Jenkinsfile`.
4. **Build Now**. Use the build parameters to skip the push (`PUSH_IMAGES`) or the GitOps commit
   (`UPDATE_GITOPS`). To build on every push, add a GitHub webhook to
   `http://<jenkins-host>:8080/github-webhook/`.

## 10. Kubernetes (plain manifests)

Use minikube for practice (or kind, k3s, or EKS from section 13).

```bash
minikube start --driver=docker --memory=3000 --cpus=2
```

Option A – use images you pushed to Docker Hub (section 8): set `DOCKERHUB_USER` and `IMAGE_TAG` in `.env`.

Option B – use local images without Docker Hub:

```bash
./docker/build-and-push.sh latest              # with DOCKERHUB_USER=flappy (default in .env.example)
minikube image load flappy/flappy-backend:latest flappy/flappy-frontend:latest
```

Deploy:

```bash
./kubernetes/deploy.sh                         # namespace, Secret, ConfigMaps, PVC, Postgres, backend, frontend
kubectl -n flappy-bird get pods,svc,pvc
minikube service frontend -n flappy-bird --url # open the printed URL in your browser
```

What is in `kubernetes/`: `namespace.yaml`, `configmap.yaml` (settings), `postgres-init-configmap.yaml`
(schema), `secret.yaml` (template filled from `.env` by `envsubst`, so no password is stored in Git),
`postgres-pvc.yaml` + `postgres.yaml` (database with a PersistentVolumeClaim),
`backend.yaml` and `frontend.yaml` (2 replicas each, probes, resource limits), `ingress.yaml` (optional).

Handy commands:

```bash
kubectl -n flappy-bird logs deploy/backend -f
kubectl -n flappy-bird scale deploy/backend --replicas=3
kubectl -n flappy-bird exec deploy/postgres -- psql -U flappy -d flappy -c "SELECT count(*) FROM users;"
kubectl -n flappy-bird delete pod -l app=postgres      # data survives: it lives on the PVC
./kubernetes/deploy.sh delete                          # remove everything incl. the volume
```

## 11. Helm

The chart in `helm/flappy-bird/` deploys the same three tiers. Passwords are never in `values.yaml`:
either reuse the Secret created from `.env` (recommended) or pass them on the command line.

```bash
# Option 1: reuse the Secret from .env
./kubernetes/create-secrets.sh
helm upgrade --install flappy helm/flappy-bird -n flappy-bird \
  --set secrets.existingSecret=flappy-secrets

# Option 2: let the chart create the Secret
helm upgrade --install flappy helm/flappy-bird -n flappy-bird --create-namespace \
  --set secrets.postgresPassword="$(openssl rand -hex 16)" \
  --set secrets.secretKey="$(openssl rand -hex 32)"

helm lint helm/flappy-bird --set secrets.existingSecret=x
helm template flappy helm/flappy-bird --set secrets.existingSecret=x | less
helm -n flappy-bird list
helm uninstall flappy -n flappy-bird
```

Use Docker Hub images: edit `helm/flappy-bird/values-images.yaml` (or pass
`--set backend.image.repository=<user>/flappy-backend --set backend.image.tag=<tag>`).
Optional switches: `--set ingress.enabled=true`, `--set serviceMonitor.enabled=true`.

> `helm/flappy-bird/files/init.sql` is a copy of `database/init.sql` (Helm can only read files inside
> the chart). If you change the schema, run `cp database/init.sql helm/flappy-bird/files/init.sql`.

## 12. Argo CD (GitOps)

Git is the source of truth: Jenkins commits a new image tag, Argo CD notices and syncs the cluster.

```bash
kubectl create namespace argocd
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
kubectl -n argocd rollout status deploy/argocd-server

# UI: https://localhost:8081  (user: admin)
kubectl -n argocd port-forward svc/argocd-server 8081:443 &
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d; echo

# The app needs its Secret first (Argo CD never sees your passwords)
./kubernetes/create-secrets.sh

# Register the application (your repository must be on GitHub and public, or added to Argo CD)
export GITHUB_REPO_URL=https://github.com/<your-user>/flappy-bird-devops.git
envsubst '${GITHUB_REPO_URL}' < kubernetes/argocd/application.yaml | kubectl apply -f -
kubectl -n argocd get applications
```

For Argo CD to pull your images, `values-images.yaml` must point at Docker Hub images
(Jenkins does this automatically after a successful push). Try it: change something, push, run the
Jenkins job, and watch Argo CD roll out the new tag. Practice self-heal by running
`kubectl -n flappy-bird scale deploy/flappy-backend --replicas=1` and watching Argo CD revert it.

## 13. Terraform and AWS (EC2 / EKS)

> **Cost warning:** AWS is not free. EC2 `t3.micro` can be covered by the free tier, but `t3.small`,
> Elastic IPs in some cases, and especially **EKS (about $0.10/hour for the control plane plus nodes)**
> cost money. Always run `terraform destroy` when you finish practising.

```bash
aws configure                                   # access key, secret key, default region
ssh-keygen -t ed25519 -f ~/.ssh/flappy_key -N ""  # SSH key pair for the server

cd terraform
cp terraform.tfvars.example terraform.tfvars
# edit terraform.tfvars: set ec2_public_key (cat ~/.ssh/flappy_key.pub) and ideally allowed_ssh_cidr to "<your-ip>/32"
terraform init
terraform plan
terraform apply
terraform output
```

* **EC2 (default)** – one Ubuntu server with ports 22, 3000, 5000, 3001, 9090 open. Deploy the app on it with
  Ansible (section 14). Game URL: `terraform output game_url`.
* **EKS (optional)** – set `create_eks = true` (and `create_ec2 = false` if you only want Kubernetes), apply,
  then connect and deploy exactly like on minikube:

```bash
$(terraform output -raw eks_kubeconfig_command)
kubectl get nodes
cd .. && ./kubernetes/deploy.sh     # NodePort is not reachable from the internet by default; use:
kubectl -n flappy-bird port-forward svc/frontend 3000:3000
```

Clean up: `terraform destroy`.

## 14. Ansible

Playbooks live in `ansible/`. The default inventory configures the **local machine**; to configure the
EC2 server edit `ansible/inventory.ini` as shown in the file.

```bash
cd ansible
export POSTGRES_PASSWORD=$(openssl rand -hex 24)   # secrets come from the environment, never from files
export SECRET_KEY=$(openssl rand -hex 32)

# Installs Docker, clones your repo, writes .env (mode 0600) and runs docker compose up
ansible-playbook site.yml -K -e app_repo_url=https://github.com/<your-user>/flappy-bird-devops.git

# Installs Jenkins (+ Docker access for pipelines)
ansible-playbook jenkins.yml -K
```

`-K` asks for your sudo password (not needed on EC2 where `ubuntu` has passwordless sudo).
Run `ansible-playbook site.yml --syntax-check` first. The playbook is idempotent: run it again to update.

## 15. Monitoring: Prometheus, Grafana, Loki

The backend exposes Prometheus metrics at `/metrics` (request counts by status/endpoint, latency,
registrations, scores saved) and writes access logs to stdout.

**With Docker Compose** (start the app first):

```bash
docker compose -f monitoring/docker-compose.monitoring.yml --env-file .env up -d
```

| Tool       | URL                       | Notes |
|------------|---------------------------|-------|
| Prometheus | <http://localhost:9090>   | Status → Targets: `flappy-backend` should be UP |
| Grafana    | <http://localhost:3001>   | user `admin`, password = `GRAFANA_ADMIN_PASSWORD` from `.env`; dashboard **Flappy Bird** is pre-loaded |
| Loki       | queried through Grafana   | Explore → Loki → `{service="backend"}` |

Generate traffic by playing the game, then watch the dashboard. Try stopping the backend
(`docker compose stop backend`) and see the `BackendDown` alert fire in Prometheus → Alerts.
Log shipping uses Grafana Alloy (the successor of Promtail).

**On Kubernetes:**

```bash
./monitoring/install-k8s-monitoring.sh          # kube-prometheus-stack, Loki, Alloy, dashboard
helm upgrade flappy helm/flappy-bird -n flappy-bird --reuse-values --set serviceMonitor.enabled=true
kubectl -n monitoring port-forward svc/monitoring-grafana 3001:80   # http://localhost:3001
```

## 16. Troubleshooting and clean-up

| Problem | Fix |
|---------|-----|
| `required variable POSTGRES_PASSWORD is missing` | Complete section 3 (`.env`). |
| `permission denied` on `/var/run/docker.sock` | `sudo usermod -aG docker $USER`, then log out and in. |
| Port 3000 / 5000 / 5432 already in use | Stop the other program (`sudo ss -ltnp | grep :3000`) or change the left side of the port mapping in `docker-compose.yml`. |
| Backend keeps restarting | `docker compose logs backend` – usually a wrong password after changing `.env` on an existing volume. Run `docker compose down -v` to start the database fresh. |
| Pods `ImagePullBackOff` | Image name/tag wrong, repository private, or (minikube) run `minikube image load ...` for local images. |
| `Cannot reach the server` in the browser | Backend not healthy: `curl localhost:5000/health`. |
| Monitoring compose says network not found | Start the app first: `docker compose up -d`. |

Remove everything: `docker compose -f monitoring/docker-compose.monitoring.yml down -v`,
`docker compose down -v`, `minikube delete`, `terraform destroy`.

## 17. What has and has not been tested

Verified while building this project:

* Backend: 29 pytest unit tests pass (auth, validation, scores, leaderboard, history, health, metrics, docs, token expiry).
* Frontend: 8 game-engine tests pass (`npm test`), including a bot that flies through pipes and scores.
* The React app was bundled with esbuild and exercised in a headless browser against the real Flask API
  (register → log in → play → game over → score saved → leaderboard updated; desktop and mobile layouts).
* The SQL in `database/init.sql` and the queries used by `backend/repository.py` were run on PostgreSQL 16
  (schema applies twice without error, upsert keeps the highest score, ranking order, duplicate-email constraint).
* `docker-compose.yml`, the monitoring compose file, all Kubernetes manifests, the Argo CD application,
  Helm `values*.yaml`, Ansible YAML and the Grafana dashboard JSON parse correctly.

**Not executed** (the build sandbox had no Docker daemon, cluster, cloud account or Jenkins):
Docker image builds and `docker compose up`, the Jenkinsfile, Helm template rendering, Terraform
`validate/plan/apply`, Ansible runs, and the Loki/Alloy/Prometheus containers. These files follow the
standard documented patterns for each tool, but expect to fix small version-specific issues when you
run them for the first time – that is part of the practice. Start with `helm lint`, `terraform validate`
and `ansible-playbook --syntax-check`.
