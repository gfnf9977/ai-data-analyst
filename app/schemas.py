from typing import Optional, List
from pydantic import BaseModel, Field


class EDAReport(BaseModel):
    dataset_overview: str = Field(description="Загальний опис структури датасету")
    data_quality_issues: List[str] = Field(description="Проблеми якості: пропуски, дублікати, викиди з цифрами")
    key_patterns: List[str] = Field(description="Ключові статистичні закономірності")
    cleaning_recommendations: List[str] = Field(description="Рекомендації з очищення даних")


class HypothesisItem(BaseModel):
    title: str = Field(description="Коротка назва гіпотези")
    description: str = Field(description="Суть гіпотези")
    evidence_from_data: str = Field(description="Підтвердження конкретними цифрами зі статистики")
    how_to_test: str = Field(description="Спосіб перевірки гіпотези")


class HypothesesResponse(BaseModel):
    hypotheses: List[HypothesisItem]


class NLQueryRequest(BaseModel):
    question: str


class PandasCodePlan(BaseModel):
    explanation: str = Field(description="Пояснення логіки обчислень")
    python_code: str = Field(
        description="Валідний код на Pandas із використанням змінної df. "
                    "Результат зберегти у змінну result. Без import, print або файлових операцій."
    )
    chart_type: str = Field(description="Тип графіка: 'bar', 'line' або 'none'")
    x_col: Optional[str] = Field(default=None, description="Назва колонки для осі X")
    y_col: Optional[str] = Field(default=None, description="Назва числової колонки для осі Y")


class ExecutiveSummaryResponse(BaseModel):
    headline: str = Field(description="Головний висновок одним реченням")
    what_happened: List[str] = Field(description="3-4 ключові факти з цифрами")
    why_it_matters: str = Field(description="Вплив на продукт або бізнес-метрики")
    action_items: List[str] = Field(description="3 конкретні наступні кроки")