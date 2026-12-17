"""
Клиент внешней языковой модели (ТЗ раздел 9, 15.5; паттерн Factory, ТЗ 23).

LLMClient — общий интерфейс: приложение зависит от него, а не от конкретного
провайдера. create_llm_client() выбирает реализацию по настройкам:
  * OpenAICompatibleClient — любой API формата Chat Completions;
  * DisabledLLMClient      — ключ не задан: всегда None, пояснения отключены.
В тестах подставляется любая реализация с методом complete().

Любой сбой (таймаут, 5xx, 429, неверный ответ) даёт None, а не исключение —
подбор книг продолжается без пояснений (ТЗ 15.1, правило 37). Ключ и тексты
запросов в журнал не пишутся.
"""

import logging
from typing import Protocol

import httpx

from ..config import Settings, get_settings

logger = logging.getLogger(__name__)


class LLMClient(Protocol):
    enabled: bool

    def complete(self, system: str, user: str, max_tokens: int = 700) -> str | None: ...


class DisabledLLMClient:
    enabled = False

    def complete(self, system: str, user: str, max_tokens: int = 700) -> str | None:
        return None


class OpenAICompatibleClient:
    enabled = True

    def __init__(self, settings: Settings) -> None:
        self._url = settings.openai_base_url.rstrip("/") + "/chat/completions"
        self._headers = {"Authorization": f"Bearer {settings.openai_api_key}", "Content-Type": "application/json"}
        self._model = settings.openai_model
        self._timeout = settings.openai_timeout
        self._retries = settings.openai_retries

    def complete(self, system: str, user: str, max_tokens: int = 700) -> str | None:
        payload = {
            "model": self._model,
            "temperature": 0.3,
            "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        for attempt in range(self._retries + 1):  # ограниченные повторы (ТЗ 13.5)
            try:
                with httpx.Client(timeout=self._timeout) as client:
                    response = client.post(self._url, json=payload, headers=self._headers)
                if response.status_code == 200:
                    return response.json()["choices"][0]["message"]["content"]
                if response.status_code < 500 and response.status_code != 429:
                    logger.warning("LLM отклонила запрос: HTTP %s", response.status_code)
                    return None
                logger.warning("LLM временно недоступна: HTTP %s (попытка %s)", response.status_code, attempt + 1)
            except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
                logger.warning("Сбой обращения к LLM (попытка %s): %s", attempt + 1, type(exc).__name__)
        return None


def create_llm_client(settings: Settings | None = None) -> LLMClient:
    """Factory: реализация выбирается по конфигурации при каждом вызове (настройки читаются свежими)."""
    settings = settings or get_settings()
    return OpenAICompatibleClient(settings) if settings.llm_enabled else DisabledLLMClient()
