"""Anbindung des Sprachmodells über die OpenAI-kompatible Schnittstelle.

Ollama und viele andere Anbieter sprechen dieselbe Schnittstelle. Ein Modellwechsel ist
deshalb nur Konfiguration:

    LLM_BASE_URL          Adresse, Standard http://127.0.0.1:11434/v1 (Ollama)
    LLM_MODEL             Modellname, Standard bei OpenAI gpt-6-luna, sonst qwen3.5:9b
    LLM_API_KEY           Schlüssel; Ollama braucht keinen. Nie ins Repository schreiben.
    LLM_TEMPERATURE       Standard 0; leer = Voreinstellung des Anbieters
    LLM_SEED              Standard 7; leer = nicht senden. Entfällt bei gpt-6-luna.
    LLM_REASONING_EFFORT  Standard none (Denkmodus aus); leer = nicht senden, bei gpt-6-luna immer none
    LLM_TIMEOUT           Sekunden je Anfrage, Standard 180
    LLM_MAX_TOKENS        Höchstzahl Token je Antwort, Standard 2048; leer = keine Grenze. Wiederholt sich
                          das Modell endlos, bricht die Anfrage damit nach Minuten ab statt am Zeitlimit.
"""

import json
import os
import time
from dataclasses import asdict, dataclass, replace

import openai

DEFAULT_BASE_URL = "http://127.0.0.1:11434/v1"
DEFAULT_MODEL = "qwen3.5:9b"
OPENAI_BASE_URL = "https://api.openai.com/v1"
LUNA_MODEL = "gpt-6-luna"


class LlmError(Exception):
    """Technischer Fehler beim Sprachmodell, mit einer für Menschen lesbaren Meldung."""


@dataclass(frozen=True)
class LlmSettings:
    base_url: str
    model: str
    temperature: float | None
    seed: int | None
    reasoning_effort: str | None
    timeout: float
    max_tokens: int | None = None

    @classmethod
    def from_env(cls, model: str | None = None) -> "LlmSettings":
        def read(name: str, default: str, cast):
            value = os.environ.get(name, default).strip()
            try:
                return cast(value) if value else None
            except ValueError:
                raise LlmError(f"{name}={value!r} ist keine gültige Zahl.")

        base_url = os.environ.get("LLM_BASE_URL") or DEFAULT_BASE_URL
        default_model = LUNA_MODEL if base_url.rstrip("/") == OPENAI_BASE_URL else DEFAULT_MODEL
        return cls(
            base_url=base_url,
            model=model or os.environ.get("LLM_MODEL") or default_model,
            temperature=read("LLM_TEMPERATURE", "0", float),
            seed=read("LLM_SEED", "7", int),
            reasoning_effort=read("LLM_REASONING_EFFORT", "none", str),
            timeout=read("LLM_TIMEOUT", "180", float) or 180.0,
            max_tokens=read("LLM_MAX_TOKENS", "2048", int),
        )

    def to_dict(self) -> dict:
        return asdict(self)  # enthält bewusst keinen Schlüssel


class Llm:
    """Schickt Nachrichten an das Modell und merkt sich Dauer und Tokenzahl jeder Anfrage."""

    def __init__(self, settings: LlmSettings):
        if settings.model == LUNA_MODEL:
            # Chat Completions unterstützt Funktionsaufrufe mit Luna nur ohne Denkmodus.
            settings = replace(settings, reasoning_effort="none", seed=None)
        self.settings = settings
        self.calls: list[dict] = []
        self._client = openai.AsyncOpenAI(
            base_url=settings.base_url, api_key=os.environ.get("LLM_API_KEY") or "nicht-noetig",
            timeout=settings.timeout, max_retries=0)

    async def aclose(self) -> None:
        await self._client.close()

    async def chat(self, phase: str, messages: list[dict], tools: list[dict] | None = None,
                   schema: dict | None = None):
        options: dict = {}
        for name in ("temperature", "seed", "reasoning_effort"):
            if getattr(self.settings, name) is not None:
                options[name] = getattr(self.settings, name)
        if self.settings.max_tokens is not None:
            limit_parameter = "max_completion_tokens" if self.settings.model == LUNA_MODEL else "max_tokens"
            options[limit_parameter] = self.settings.max_tokens
        if tools:
            options["tools"] = tools
        if schema:
            options["response_format"] = {
                "type": "json_schema", "json_schema": {"name": phase, "strict": True, "schema": schema}}

        start = time.perf_counter()
        try:
            response = await self._client.chat.completions.create(
                model=self.settings.model, messages=messages, **options)
        except openai.APITimeoutError:
            raise LlmError(f"Das Modell {self.settings.model} hat nach {self.settings.timeout:g} s nicht geantwortet.")
        except openai.APIConnectionError:
            raise LlmError(f"Das Sprachmodell ist unter {self.settings.base_url} nicht erreichbar. Läuft Ollama?")
        except openai.APIStatusError as error:
            raise LlmError(f"Das Sprachmodell meldet Fehler {error.status_code}: {error.message}")
        if not response.choices:
            raise LlmError("Das Sprachmodell hat keine Antwort geliefert.")
        choice, usage = response.choices[0], response.usage
        self.calls.append({
            "phase": phase, "seconds": round(time.perf_counter() - start, 2),
            "prompt_tokens": usage.prompt_tokens if usage else None,
            "completion_tokens": usage.completion_tokens if usage else None,
            "finish_reason": choice.finish_reason,
        })
        if choice.finish_reason == "length":
            # Eine abgeschnittene Antwort ist unbrauchbar: halbe Tool-Aufrufe oder halbes JSON.
            limit = f"die Obergrenze von {self.settings.max_tokens} Token" if self.settings.max_tokens else "die Längengrenze"
            raise LlmError(f"Die Antwort des Modells {self.settings.model} hat {limit} erreicht und wurde abgeschnitten. "
                           "Meist wiederholt sich das Modell dann endlos.")
        return choice.message

    async def chat_json(self, phase: str, messages: list[dict], schema: dict) -> dict:
        """Strukturierte Ausgabe. Bei ungültigem JSON gibt es genau einen zweiten Versuch."""
        for _ in range(2):
            message = await self.chat(phase, messages, schema=schema)
            try:
                data = json.loads(message.content or "")
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict) and all(key in data for key in schema.get("required", [])):
                return data
        raise LlmError(f"Das Modell hat in der Phase „{phase}“ zweimal kein gültiges JSON geliefert.")
