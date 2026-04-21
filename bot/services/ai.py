from __future__ import annotations

import logging

import httpx


LOGGER = logging.getLogger(__name__)


class GeminiClient:
    def __init__(self, api_key: str | None, model_name: str = "gemini-2.5-flash") -> None:
        self._api_key = api_key
        self._model_name = model_name

    @property
    def enabled(self) -> bool:
        return bool(self._api_key)

    async def answer_question(self, question: str, context: str) -> str | None:
        if not self._api_key:
            return None

        prompt = (
            "Ты помощник университета. Отвечай на языке вопроса. "
            "Используй только предоставленный контекст. "
            "Если ответа в контексте нет, прямо скажи, что информация не найдена в базе знаний. "
            "Ответ должен быть кратким, точным и практичным. "
            "Если в контексте есть источник или URL, можешь кратко сослаться на него в конце.\n\n"
            f"Контекст:\n{context}\n\n"
            f"Вопрос: {question}"
        )
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._model_name}:generateContent?key={self._api_key}"
        )
        payload = {"contents": [{"parts": [{"text": prompt}]}]}

        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.post(url, json=payload)
                response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                LOGGER.warning(
                    "Gemini model not found for generateContent: model=%s url=%s",
                    self._model_name,
                    url,
                )
                return None
            if exc.response.status_code in {401, 403, 429}:
                LOGGER.warning(
                    "Gemini unavailable, falling back to local answer path: status=%s model=%s",
                    exc.response.status_code,
                    self._model_name,
                )
                return None
            LOGGER.exception("Gemini request failed with status=%s", exc.response.status_code)
            return None
        except Exception:
            LOGGER.exception("Gemini request failed")
            return None

        data = response.json()
        candidates = data.get("candidates") or []
        if not candidates:
            return None
        parts = candidates[0].get("content", {}).get("parts", [])
        texts = [part.get("text", "").strip() for part in parts if part.get("text")]
        return "\n".join(texts).strip() or None
