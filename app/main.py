from fastapi import FastAPI

app = FastAPI(title="wiezowiec2 — Rejestr telefonów")


@app.get("/")
def status():
    return {"app": "wiezowiec2", "status": "ok"}
