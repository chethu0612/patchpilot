from prometheus_client import Gauge
from prometheus_fastapi_instrumentator import Instrumentator


from datetime import datetime, timezone

from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from api.db import Base, Incident, Server, SessionLocal, engine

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