import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .messaging import build_note, build_replies
from .rules import diagnose
from .schemas import CaseInput

BASE_DIR = Path(__file__).resolve().parent.parent
SETTINGS = json.loads((BASE_DIR / "config" / "settings.json").read_text(encoding="utf-8"))

app = FastAPI(title="FibrePulse CX", version="0.1.0")


def _run(case: CaseInput):
    """Run the diagnosis for a case and attach the SLA details from settings."""
    isps = {i["id"]: i for i in SETTINGS["isps"]}
    isp = isps.get(case.isp, isps["other"])
    diag = diagnose(
        case.power,
        case.pon,
        case.los,
        case.lan,
        affected_customers=case.affected_customers,
        isp_id=isp["id"],
        isp_name=isp["name"],
    )
    diag["sla"] = SETTINGS["sla"][diag["severity"]]
    return isp, diag


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/config")
def config():
    return {"settings": SETTINGS}


@app.post("/api/analyse")
def analyse(case: CaseInput):
    isp, diag = _run(case)
    return {"diagnosis": diag, "replies": build_replies(case, diag, isp)}


@app.post("/api/note")
def note(case: CaseInput):
    isp, diag = _run(case)
    return {"note": build_note(case, diag, isp, SETTINGS)}


@app.get("/")
def index():
    return FileResponse(BASE_DIR / "static" / "index.html")


app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
