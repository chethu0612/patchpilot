from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title = "PatchPilot API")

servers = {}

class ServerReport(BaseModel):
    hostname: str
    cpu_percent: float
    memory_percent: float
    disk_percent: float

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/servers")
def receive_report(report: ServerReport):
    servers[report.hostname] = report
    return {"message": "report received", "hostname": report.hostname}

@app.get("/servers")
def list_servers():
    return list(servers.values())

 