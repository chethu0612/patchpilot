from prometheus_client import Gauge
from prometheus_fastapi_instrumentator import Instrumentator


from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from api.db import Base, Incident, PatchJob, PatchRun, Server, SessionLocal, engine

app = FastAPI(title="PatchPilot API")

Base.metadata.create_all(engine)

CPU = Gauge("patchpilot_server_cpu_percent", "CPU usage reported by the agent", ["hostname"])
MEMORY = Gauge("patchpilot_server_memory_percent", "Memory usage reported by the agent", ["hostname"])
DISK = Gauge("patchpilot_server_disk_percent", "Disk usage reported by the agent", ["hostname"])

Instrumentator().instrument(app).expose(app)


class ServerReport(BaseModel):
    hostname: str
    cpu_percent: float
    memory_percent: float
    disk_percent: float


class ServerOut(ServerReport):
    model_config = ConfigDict(from_attributes=True)
    updated_at: datetime


class AlertItem(BaseModel):
    status: str
    labels: dict[str, str]
    annotations: dict[str, str] = {}
    startsAt: datetime
    fingerprint: str


class AlertmanagerWebhook(BaseModel):
    alerts: list[AlertItem]


class IncidentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    alertname: str
    severity: str
    summary: str
    status: str
    started_at: datetime
    resolved_at: datetime | None


class PatchRunCreate(BaseModel):
    hostnames: list[str] = Field(min_length=2)


class JobResult(BaseModel):
    success: bool
    output: str = ""


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/servers")
def receive_report(report: ServerReport):
    with SessionLocal() as session:
        server = session.get(Server, report.hostname)
        if server is None:
            server = Server(hostname=report.hostname)
            session.add(server)
        server.cpu_percent = report.cpu_percent
        server.memory_percent = report.memory_percent
        server.disk_percent = report.disk_percent
        server.updated_at = datetime.now()
        session.commit()
        
    CPU.labels(hostname=report.hostname).set(report.cpu_percent)
    MEMORY.labels(hostname=report.hostname).set(report.memory_percent)
    DISK.labels(hostname=report.hostname).set(report.disk_percent)

    return {"message": "report received", "hostname": report.hostname}


@app.get("/servers", response_model=list[ServerOut])
def list_servers():
    with SessionLocal() as session:
        return session.scalars(select(Server)).all()


@app.post("/alerts")
def receive_alerts(payload: AlertmanagerWebhook):
    with SessionLocal() as session:
        for alert in payload.alerts:
            incident = session.scalars(
                select(Incident).where(
                    Incident.fingerprint == alert.fingerprint,
                    Incident.status == "open",
                )
            ).first()

            if alert.status == "firing" and incident is None:
                session.add(Incident(
                    fingerprint=alert.fingerprint,
                    alertname=alert.labels.get("alertname", "unknown"),
                    severity=alert.labels.get("severity", "none"),
                    summary=alert.annotations.get("summary", ""),
                    status="open",
                    started_at=alert.startsAt,
                ))
            elif alert.status == "resolved" and incident is not None:
                incident.status = "resolved"
                incident.resolved_at = datetime.now(timezone.utc)

        session.commit()
    return {"received": len(payload.alerts)}


@app.get("/incidents", response_model=list[IncidentOut])
def list_incidents():
    with SessionLocal() as session:
        return session.scalars(
            select(Incident).order_by(Incident.id.desc())
        ).all()



@app.post("/patch-runs")
def create_patch_run(request: PatchRunCreate):
    with SessionLocal() as session:
        known = set(session.scalars(select(Server.hostname)).all())
        unknown = [name for name in request.hostnames if name not in known]
        if unknown:
            raise HTTPException(status_code=404, detail=f"Unknown servers: {unknown}")

        canary = request.hostnames[0]
        run = PatchRun(status="running", canary=canary, created_at=datetime.now(timezone.utc))
        session.add(run)
        session.flush()

        for index, hostname in enumerate(request.hostnames):
            session.add(PatchJob(
                run_id=run.id,
                hostname=hostname,
                wave=0 if index == 0 else 1,
                status="queued" if index == 0 else "waiting",
            ))
        session.commit()
        return {"run_id": run.id, "canary": canary}


@app.get("/jobs/next")
def next_job(hostname: str):
    with SessionLocal() as session:
        job = session.scalars(
            select(PatchJob)
            .where(PatchJob.hostname == hostname, PatchJob.status == "queued")
            .order_by(PatchJob.id)
        ).first()
        if job is None:
            return {"job": None}

        job.status = "running"
        job.started_at = datetime.now(timezone.utc)
        session.commit()
        return {"job": {"id": job.id, "action": "patch"}}


@app.post("/jobs/{job_id}/result")
def job_result(job_id: int, result: JobResult):
    with SessionLocal() as session:
        job = session.get(PatchJob, job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found")

        job.status = "success" if result.success else "failed"
        job.output = result.output[-2000:]
        job.finished_at = datetime.now(timezone.utc)
        run = session.get(PatchRun, job.run_id)

        waiting = session.scalars(
            select(PatchJob).where(PatchJob.run_id == run.id, PatchJob.status == "waiting")
        ).all()

        if job.wave == 0:
            if result.success:
                for other in waiting:
                    other.status = "queued"
            else:
                run.status = "halted"
                for other in waiting:
                    other.status = "skipped"

        unfinished = session.scalars(
            select(PatchJob).where(
                PatchJob.run_id == run.id,
                PatchJob.status.in_(["waiting", "queued", "running"]),
            )
        ).all()
        if not unfinished and run.status == "running":
            run.status = "completed"

        session.commit()
        return {"job_id": job.id, "status": job.status, "run_status": run.status}


@app.get("/patch-runs/{run_id}")
def get_patch_run(run_id: int):
    with SessionLocal() as session:
        run = session.get(PatchRun, run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="Run not found")

        jobs = session.scalars(
            select(PatchJob).where(PatchJob.run_id == run_id).order_by(PatchJob.wave, PatchJob.id)
        ).all()
        return {
            "id": run.id,
            "status": run.status,
            "canary": run.canary,
            "jobs": [
                {"hostname": j.hostname, "wave": j.wave, "status": j.status, "finished_at": j.finished_at}
                for j in jobs
            ],
        }