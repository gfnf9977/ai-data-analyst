import pandas as pd
import numpy as np


def compute_dataset_stats(df: pd.DataFrame, filename: str) -> dict:
    num_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    cat_cols = df.select_dtypes(exclude=[np.number]).columns.tolist()

    missing = df.isnull().sum()
    missing_dict = {col: int(val) for col, val in missing.items() if val > 0}

    id_duplicates = {}
    for col in df.columns:
        if col.lower().endswith("_id") or col.lower() == "id":
            dup_count = int(df[col].duplicated().sum())
            if dup_count > 0:
                id_duplicates[col] = dup_count

    numeric_summary = {}
    for col in num_cols[:12]:
        numeric_summary[col] = {
            "mean": round(float(df[col].mean()), 3),
            "median": round(float(df[col].median()), 3),
            "std": round(float(df[col].std()), 3),
            "min": round(float(df[col].min()), 3),
            "max": round(float(df[col].max()), 3),
        }

    categorical_summary = {}
    low_card_cats = [c for c in cat_cols if 1 < df[c].nunique() <= 30]
    for col in low_card_cats[:5]:
        categorical_summary[col] = df[col].value_counts().head(6).to_dict()

    # беремо пари з найбільшим модулем кореляції
    top_correlations = {}
    if len(num_cols) >= 2:
        corr_matrix = df[num_cols[:12]].corr().abs()
        pairs = []
        for i in range(len(corr_matrix.columns)):
            for j in range(i + 1, len(corr_matrix.columns)):
                c1, c2 = corr_matrix.columns[i], corr_matrix.columns[j]
                val = df[c1].corr(df[c2])
                if not np.isnan(val):
                    pairs.append((f"{c1} <-> {c2}", round(float(val), 3)))
        pairs.sort(key=lambda x: abs(x[1]), reverse=True)
        top_correlations = dict(pairs[:10])

    segment_breakdown = {}
    if low_card_cats and num_cols:
        group_col = low_card_cats[0]
        target_nums = num_cols[:6]
        grouped = df.groupby(group_col)[target_nums].mean().round(2).head(10)
        segment_breakdown = {
            "grouped_by": group_col,
            "metrics": grouped.to_dict(orient="index"),
        }

    return {
        "filename": filename,
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "column_types": {col: str(dtype) for col, dtype in df.dtypes.items()},
        "missing_values": missing_dict,
        "full_row_duplicates": int(df.duplicated().sum()),
        "id_column_duplicates": id_duplicates,
        "numeric_summary": numeric_summary,
        "categorical_top_values": categorical_summary,
        "top_correlations": top_correlations,
        "segment_breakdown": segment_breakdown,
    }