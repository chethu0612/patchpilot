from fastapi import FastAPI

app = FastAPI(title="PatchePilot API")


@app.get("/health")
def health():
    return {"status": "ok"}