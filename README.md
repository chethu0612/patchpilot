![CI](https://github.com/chethu0612/patchpilot/actions/workflows/ci.yml/badge.svg)

# PatchPilot

A small platform I built to patch Linux servers safely. It patches one server first, waits, checks that the server is still healthy, and only then patches the rest. If the first server has a problem, it stops and the other servers are left alone.

I work in infrastructure support, where OS patching is a big part of the job. The idea came from that: patching is usually routine, but when an update goes wrong on every server at once, it's a bad day. I wanted to see how far I could automate the "patch one, check, then continue" approach, and learn the cloud and DevOps tools along the way.

## How it works

```mermaid
flowchart LR
    subgraph Fleet["Fleet (Ubuntu 24.04)"]
        A1["agent web-01"]
        A2["agent web-02"]
        A3["agent web-03"]
    end

    A1 & A2 & A3 -- "metrics, job results" --> API["FastAPI API"]
    API -- "patch jobs (pull)" --> A1 & A2 & A3
    API <--> DB[("PostgreSQL")]
    PROM["Prometheus"] -- "scrapes /metrics" --> API
    PROM -- "alerts" --> AM["Alertmanager"]
    AM -- "webhook /alerts" --> API
    GRAF["Grafana"] --> PROM
    API -- "explain halted run" --> AI["Gemini API"]
```

Each server runs a small Python agent. Every 10 seconds it sends CPU, memory and disk usage to the API and asks if there is a patch job for it. The API doesn't send commands to the servers. It only says "patch", and the agent runs its own fixed `apt-get upgrade`. I did it this way so that even if someone got into the API, they couldn't run whatever they wanted on the servers.

Prometheus scrapes the API, Grafana shows the dashboards, and Alertmanager sends alerts back to the API, which opens an incident and closes it again when the alert resolves.

## A patch run

```mermaid
stateDiagram-v2
    [*] --> running: create run
    running --> verifying: canary patched successfully
    running --> halted: canary failed or timed out
    verifying --> running: health gate passed
    verifying --> halted: canary silent, high CPU, or critical incident
    running --> completed: all servers patched
```

1. The first server in the list is the canary. Only its job is queued; the others wait.
2. After the canary patches, the run waits 60 seconds (configurable).
3. Then it checks three things: the canary has reported in the last 30 seconds, its CPU is under 80%, and there is no open critical incident.
4. If everything is fine, the other servers are patched. If not, the run is halted, the reason is saved, and the waiting servers are skipped.
5. If a job gets no result for 20 minutes (for example, the server died mid-patch), it's marked failed. If that was the canary, the run halts.

I tested the failure cases by stopping the canary container at the wrong moment:

| Run | What I did | What happened |
| --- | --- | --- |
| 1 | Nothing, normal run | All 3 servers patched, run `completed` |
| 4 | Stopped web-01 right after it patched | `halted`: "canary silent for 66s", web-02 and web-03 skipped |
| 5 | Stopped web-01 in the middle of patching | `halted`: "canary job timed out", web-02 and web-03 skipped |

## AI copilot

When a run halts, `POST /patch-runs/{id}/explain` sends the run details, the end of each job's output and any open incidents to Gemini and returns a short explanation with suggested next steps. The prompt tells it to use only that data and to say when something is missing, and it never takes any action. For run 5 it said, roughly: the canary stopped responding during the patch, the logs needed to find the root cause aren't in the data, check web-01 and its agent first, then decide whether to run it again.

It uses the free tier of the Gemini API, so the key goes in `.env` (see `.env.example`).

<!--
## Screenshots

| Grafana fleet dashboard | Alert firing in Prometheus |
| --- | --- |
| ![Grafana](docs/screenshots/grafana.png) | ![Alert](docs/screenshots/alert-firing.png) |

| Halted patch run | CI pipeline |
| --- | --- |
| ![Halted run](docs/screenshots/halted-run.png) | ![CI](docs/screenshots/ci.png) |
-->

## Stack

- Python, FastAPI, SQLAlchemy, PostgreSQL
- Docker and Docker Compose
- Prometheus, Grafana (the dashboard is saved as JSON and loaded at startup), Alertmanager
- Kubernetes with kind: the API as a Deployment with probes, PostgreSQL as a StatefulSet
- GitHub Actions: runs the tests against a real Postgres, checks the Kubernetes files with kubeconform, and pushes images to GHCR tagged with the commit SHA
- Terraform for Oracle Cloud (network, firewall rules, ARM server)
- Gemini API for the copilot

## Running it locally

You need Docker with Compose.

```bash
git clone https://github.com/chethu0612/patchpilot.git
cd patchpilot
cp .env.example .env        # optional: add a Gemini API key for the copilot
docker compose up -d --build
```

- API docs: http://localhost:8000/docs
- Grafana: http://localhost:3000 (admin / patchpilot)
- Prometheus: http://localhost:9090
- Alertmanager: http://localhost:9093

Start a patch run and check it:

```bash
curl -X POST http://localhost:8000/patch-runs \
  -H "Content-Type: application/json" \
  -d '{"hostnames": ["web-01", "web-02", "web-03"]}'

curl http://localhost:8000/patch-runs/1
```

## Things that went wrong along the way

- I added a column to a table and it didn't show up, because SQLAlchemy's `create_all` only creates missing tables. Since it was test data I dropped the table. In a real project I'd use Alembic migrations.
- The first CI image push failed with `denied`. The repo's workflow permissions were read-only, and then the agent image wasn't linked to the repo. Fixed with the repo setting and the `org.opencontainers.image.source` label.
- Oracle's free ARM servers in Mumbai kept returning "Out of host capacity". Terraform had already created the network, so I wrote a loop that retries just the server every couple of minutes.

## What's missing

This is a learning project, not something I'd run in production as it is:

- The API has no authentication.
- There are no database migrations yet.
- The health gate runs inside the API, so with more than one API replica it would run several times. It should be a separate worker or use a database lock.
- Only the core endpoints have tests.
- The demo servers are containers, so they all report the host's CPU and memory.

## Author

Chethan K S · [GitHub](https://github.com/chethu0612)
