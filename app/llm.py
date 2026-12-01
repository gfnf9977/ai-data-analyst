import os
import json
import traceback
from typing import Optional
import pandas as pd
import numpy as np
from fastapi import HTTPException
from google import genai
from google.genai import types

from app.schemas import (
    EDAReport,
    HypothesesResponse,
    PandasCodePlan,
    ExecutiveSummaryResponse,
)

# Пріоритет моделей: спочатку моделі з квотою 500 запитів/день, потім резервні
MODELS_PRIORITY = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash",
]


def get_client(api_key_header: Optional[str] = None) -> genai.Client:
    api_key = api_key_header or os.getenv("GEMINI_API_KEY")
    if not api_key or api_key == "your_gemini_api_key_here":
        raise HTTPException(
            status_code=400,
            detail="API ключ не задано. Додайте GEMINI_API_KEY у .env або вкажіть його у верхній панелі.",
        )
    # v1beta потрібен для коректної роботи response_schema
    return genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})


def _generate_json(client: genai.Client, prompt: str, schema, temperature: float) -> dict:
    last_error = None
    for model_name in MODELS_PRIORITY:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=schema,
                    temperature=temperature,
                ),
            )
            return json.loads(response.text)
        except Exception as e:
            last_error = e
            continue
    raise HTTPException(status_code=502, detail=f"Усі моделі недоступні або вичерпано ліміт: {str(last_error)}")


def analyze_eda(stats: dict, api_key: Optional[str] = None) -> dict:
    client = get_client(api_key)
    prompt = (
        "Ти - Senior Data Analyst. Проведи первинний аудит даних (EDA) на основі статистики з Pandas.\n"
        "Використовуй лише передані числа, нічого не вигадуй. Відповідай українською мовою.\n\n"
        f"Статистика:\n{json.dumps(stats, ensure_ascii=False, indent=2)}"
    )
    return _generate_json(client, prompt, EDAReport, temperature=0.2)


def generate_hypotheses(stats: dict, api_key: Optional[str] = None) -> dict:
    client = get_client(api_key)
    prompt = (
        "Ти - продуктовий дата-аналітик. На основі статистики сформулюй 6 аналітичних гіпотез.\n"
        "Кожна гіпотеза має спиратися на конкретні цифри, кореляції або різницю між сегментами.\n"
        "Відповідай українською мовою.\n\n"
        f"Дані:\n{json.dumps(stats, ensure_ascii=False, indent=2)}"
    )
    return _generate_json(client, prompt, HypothesesResponse, temperature=0.4)


def generate_summary(stats: dict, api_key: Optional[str] = None) -> dict:
    client = get_client(api_key)
    prompt = (
        "Ти - Head of Analytics. Підготуй стислий бізнес-звіт (Executive Summary) для керівництва "
        "на основі агрегованих метрик. Чітко, без води, з опорою на фактичні цифри. Мова - українська.\n\n"
        f"Метрики:\n{json.dumps(stats, ensure_ascii=False, indent=2)}"
    )
    return _generate_json(client, prompt, ExecutiveSummaryResponse, temperature=0.3)


def execute_nl_query(df: pd.DataFrame, question: str, api_key: Optional[str] = None) -> dict:
    client = get_client(api_key)
    schema_info = {col: str(dtype) for col, dtype in df.dtypes.items()}
    sample_rows = df.head(3).fillna("").to_dict(orient="records")

    prompt = (
        "Ти - Python Data Engineer. Напиши код на Pandas для DataFrame `df`, який відповідає на запит.\n"
        f"Схема колонок: {json.dumps(schema_info, ensure_ascii=False)}\n"
        f"Приклад рядків: {json.dumps(sample_rows, ensure_ascii=False)}\n\n"
        "Вимоги до коду:\n"
        "1. Не роби import і не читай файли. Змінна `df` вже завантажена.\n"
        "2. Збережи результат у змінну `result`.\n"
        "3. Після groupby() викликай .reset_index(), щоб таблиця була плоскою.\n"
        "4. Округлюй дробові числа через .round(2) та обмежуй великі таблиці через .head(15).\n"
        "5. Якщо результат підходить для графіка, вкажи chart_type ('bar' або 'line'), x_col та y_col.\n\n"
        f"Запит: \"{question}\""
    )

    plan = _generate_json(client, prompt, PandasCodePlan, temperature=0.1)
    code = plan["python_code"]

    forbidden = ["import ", "open(", "exec(", "eval(", "os.", "sys.", "subprocess", "__"]
    if any(token in code for token in forbidden):
        raise HTTPException(status_code=400, detail="Згенерований код не пройшов перевірку безпеки.")

    safe_builtins = {
        "round": round, "len": len, "min": min, "max": max,
        "sum": sum, "int": int, "float": float, "str": str,
    }
    local_vars = {"df": df.copy(), "pd": pd, "np": np, "result": None}

    try:
        exec(code, {"__builtins__": safe_builtins}, local_vars)
    except Exception as e:
        return {
            "error": f"Помилка виконання: {str(e)}",
            "traceback": traceback.format_exc(),
            "generated_code": code,
            "explanation": plan["explanation"],
        }

    raw_result = local_vars.get("result")
    records = []
    scalar_result = None

    if isinstance(raw_result, pd.DataFrame):
        records = raw_result.fillna("").to_dict(orient="records")
    elif isinstance(raw_result, pd.Series):
        records = raw_result.reset_index().fillna("").to_dict(orient="records")
    elif isinstance(raw_result, dict):
        records = [{"key": k, "value": v} for k, v in raw_result.items()]
    else:
        scalar_result = str(raw_result)

    return {
        "question": question,
        "explanation": plan["explanation"],
        "generated_code": code,
        "records": records,
        "scalar_result": scalar_result,
        "chart": {
            "type": plan["chart_type"],
            "x_col": plan["x_col"],
            "y_col": plan["y_col"],
        },
    }