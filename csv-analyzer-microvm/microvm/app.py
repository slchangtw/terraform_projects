import io
import os
import threading

import pandas as pd
import uvicorn
from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from libs import agent
from libs.sandbox import DF_PATH

MAX_CSV_BYTES = int(os.getenv("MAX_CSV_MB", "50")) * 1024 * 1024
MAX_ROWS = int(os.getenv("MAX_ROWS", "5000000"))
MAX_COLS = int(os.getenv("MAX_COLS", "500"))

app = FastAPI()
state: dict = {"overview": None, "history": [], "filename": None}
lock = threading.Lock()


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


def parse_csv(raw: bytes) -> pd.DataFrame:
    for encoding in ("utf-8", "latin-1"):
        try:
            df = pd.read_csv(io.BytesIO(raw), encoding=encoding, low_memory=False)
            break
        except UnicodeDecodeError:
            continue
        except Exception as e:
            raise HTTPException(400, f"Invalid CSV: {e}")
    else:
        raise HTTPException(400, "Unsupported encoding.")
    if df.shape[0] > MAX_ROWS or df.shape[1] > MAX_COLS:
        raise HTTPException(413, f"Max {MAX_ROWS} rows and {MAX_COLS} columns.")
    if df.empty:
        raise HTTPException(400, "CSV is empty.")
    return df


@app.get("/health")
def health():
    return {"status": "ok", "loaded": state["overview"] is not None}


@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    raw = await file.read(MAX_CSV_BYTES + 1)
    if len(raw) > MAX_CSV_BYTES:
        raise HTTPException(413, f"File exceeds {MAX_CSV_BYTES // 1024 // 1024} MB.")
    df = parse_csv(raw)
    with lock:
        df.to_pickle(DF_PATH)
        state.update(overview=agent.build_overview(df), history=[], filename=file.filename)
    return {"rows": df.shape[0], "columns": df.shape[1], "overview": state["overview"]}


@app.post("/chat")
def chat(req: ChatRequest):
    if state["overview"] is None:
        raise HTTPException(409, "Upload a CSV first.")
    with lock:
        checkpoint = len(state["history"])
        try:
            answer, runs = agent.chat(req.question, state["overview"], state["history"])
        except Exception as e:
            del state["history"][checkpoint:]
            raise HTTPException(502, f"LLM error: {e}")
    return {"answer": answer, "code_runs": runs}


@app.post("/reset")
def reset():
    with lock:
        state["history"] = []
    return {"status": "ok"}


hooks = FastAPI()
HOOK_PREFIX = "/aws/lambda-microvms/runtime/v1"


@hooks.post(f"{HOOK_PREFIX}/ready")
def hook_ready():
    return ""


@hooks.post(f"{HOOK_PREFIX}/validate")
def hook_validate():
    return ""


@hooks.post(f"{HOOK_PREFIX}/run")
def hook_run():
    agent._bedrock = None
    return ""


@hooks.post(f"{HOOK_PREFIX}/resume")
def hook_resume():
    agent._bedrock = None
    return ""


@hooks.post(f"{HOOK_PREFIX}/suspend")
def hook_suspend():
    return ""


@hooks.post(f"{HOOK_PREFIX}/terminate")
def hook_terminate():
    return ""


if __name__ == "__main__":
    threading.Thread(
        target=lambda: uvicorn.run(hooks, host="0.0.0.0", port=9000, log_level="warning"),
        daemon=True,
    ).start()
    uvicorn.run(app, host="0.0.0.0", port=8080)
