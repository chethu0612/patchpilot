from prometheus_client import Gauge
from prometheus_fastapi_instrumentator import Instrumentator


from datetime import datetime

from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from api.db import Base, Server, SessionLocal, engine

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