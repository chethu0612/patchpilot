![CI](https://github.com/chethu0612/patchpilot/actions/workflows/ci.yml/badge.svg)
# PatchPilot

PatchPilot monitors Linux servers and patches them safely, one step at a time.

## What it does

1. **Checks health**: CPU, memory, disk and services on every server.
2. **Patches safely**: updates one server first (canary). If it stays healthy, it updates the rest. If it breaks, it stops.
3. **Raises alerts**: when something goes wrong, it creates an incident and sends a notification.
4. **Shows a dashboard**: all servers on one screen.

## Who it helps

| Who | How it helps |
|---|---|
| Small companies and startups | A few servers but no ops team: PatchPilot watches and patches them for free |
| Freelancers | Keeps client servers updated and running |
| Colleges and labs | Makes patching lab servers simple |
| Students learning DevOps | A complete, real project they can study and run |

**The problem it solves:** patching is necessary for security but risky, because a bad patch can break servers. PatchPilot makes it safe and visible.

## Tech stack

Python, FastAPI, PostgreSQL, Docker, Kubernetes, Prometheus, Grafana, Alertmanager, GitHub Actions, Terraform, Oracle Cloud.

## Status

Work in progress, built step by step.
