import os
from typing import Optional
import pandas as pd
from fastapi import FastAPI, UploadFile, File, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from app.schemas import NLQueryRequest
from app.stats import compute_dataset_stats
from app.llm import analyze_eda, generate_hypotheses, generate_summary, execute_nl_query

load_dotenv()

app = FastAPI(title="AI Data Analyst")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="static"), name="static")

DEFAULT_CSV_PATH = os.path.join("data", "spotify_songs.csv")
current_df: Optional[pd.DataFrame] = None
current_filename: str = "spotify_songs.csv"

if os.path.exists(DEFAULT_CSV_PATH):
    current_df = pd.read_csv(DEFAULT_CSV_PATH)


def get_active_df() -> pd.DataFrame:
    if current_df is None or current_df.empty:
        raise HTTPException(status_code=404, detail="Датасет не завантажено або порожній.")
    return current_df


@app.get("/")
def serve_index():
    return FileResponse(os.path.join("static", "index.html"))


@app.get("/api/info")
def dataset_info():
    df = get_active_df()
    return {
        "filename": current_filename,
        "rows": int(df.shape[0]),
        "columns": list(df.columns),
    }


@app.post("/api/upload")
async def upload_csv(file: UploadFile = File(...)):
    global current_df, current_filename
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Потрібен файл у форматі CSV.")
    try:
        current_df = pd.read_csv(file.file, sep=None, engine="python")
        current_filename = file.filename
        return {"message": f"Завантажено: {file.filename}", "rows": int(current_df.shape[0])}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Не вдалося прочитати CSV: {str(e)}")


@app.post("/api/auto-eda")
def api_auto_eda(x_api_key: Optional[str] = Header(default=None)):
    df = get_active_df()
    stats = compute_dataset_stats(df, current_filename)
    report = analyze_eda(stats, x_api_key)
    return {"raw_stats": stats, "ai_report": report}


@app.post("/api/hypotheses")
def api_hypotheses(x_api_key: Optional[str] = Header(default=None)):
    df = get_active_df()
    stats = compute_dataset_stats(df, current_filename)
    return generate_hypotheses(stats, x_api_key)


@app.post("/api/ask")
def api_ask(req: NLQueryRequest, x_api_key: Optional[str] = Header(default=None)):
    df = get_active_df()
    return execute_nl_query(df, req.question, x_api_key)


@app.post("/api/summary")
def api_summary(x_api_key: Optional[str] = Header(default=None)):
    df = get_active_df()
    stats = compute_dataset_stats(df, current_filename)
    return generate_summary(stats, x_api_key)