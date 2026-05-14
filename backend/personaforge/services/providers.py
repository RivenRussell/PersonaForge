from datetime import UTC, datetime
import re
import sqlite3
from uuid import uuid4

import httpx
from pydantic import BaseModel

from personaforge.schemas.providers import ProviderConfig, ProviderConfigView, ProviderSecret


def save_provider(connection: sqlite3.Connection, config: ProviderConfig) -> str:
    provider_id = f"provider_{uuid4().hex}"
    now = datetime.now(tz=UTC).isoformat()
    connection.execute(
        """
        insert into model_provider(
            id,
            provider_type,
            base_url,
            api_key,
            chat_model,
            embedding_provider_type,
            embedding_base_url,
            embedding_api_key,
            embedding_model,
            timeout_seconds,
            cloud_privacy_confirmed,
            is_active,
            created_at,
            updated_at
        )
        values(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
        """,
        (
            provider_id,
            config.provider_type,
            config.base_url,
            config.api_key,
            config.chat_model,
            config.embedding_provider_type,
            config.embedding_base_url,
            config.embedding_api_key,
            config.embedding_model,
            config.timeout_seconds,
            1 if config.cloud_privacy_confirmed else 0,
            now,
            now,
        ),
    )
    connection.commit()
    return provider_id


def activate_provider(connection: sqlite3.Connection, provider_id: str) -> None:
    row = connection.execute("select id from model_provider where id = ?", (provider_id,)).fetchone()
    if row is None:
        raise ValueError("provider not found")

    now = datetime.now(tz=UTC).isoformat()
    connection.execute("update model_provider set is_active = 0, updated_at = ?", (now,))
    connection.execute(
        "update model_provider set is_active = 1, updated_at = ? where id = ?",
        (now, provider_id),
    )
    connection.commit()


def get_current_provider(connection: sqlite3.Connection) -> ProviderConfigView | None:
    row = connection.execute(
        "select * from model_provider where is_active = 1 limit 1"
    ).fetchone()
    if row is None:
        return None
    return _row_to_view(row)


def get_provider_secret(connection: sqlite3.Connection, provider_id: str) -> ProviderSecret:
    row = connection.execute(
        "select * from model_provider where id = ?",
        (provider_id,),
    ).fetchone()
    if row is None:
        raise ValueError("provider not found")
    return ProviderSecret(
        provider_id=row["id"],
        provider_type=row["provider_type"],
        base_url=row["base_url"],
        api_key=row["api_key"],
        chat_model=row["chat_model"],
        embedding_model=row["embedding_model"],
        embedding_provider_type=row["embedding_provider_type"],
        embedding_base_url=row["embedding_base_url"],
        embedding_api_key=row["embedding_api_key"],
        timeout_seconds=row["timeout_seconds"],
    )


def _row_to_view(row: sqlite3.Row) -> ProviderConfigView:
    return ProviderConfigView(
        provider_id=row["id"],
        provider_type=row["provider_type"],
        base_url=row["base_url"],
        api_key="********" if row["api_key"] else None,
        chat_model=row["chat_model"],
        embedding_provider_type=row["embedding_provider_type"],
        embedding_base_url=row["embedding_base_url"],
        embedding_api_key="********" if row["embedding_api_key"] else None,
        embedding_model=row["embedding_model"],
        timeout_seconds=row["timeout_seconds"],
        cloud_privacy_confirmed=bool(row["cloud_privacy_confirmed"]),
        is_active=bool(row["is_active"]),
    )


class ProviderConnectionResult(BaseModel):
    ok: bool
    message: str


class ProviderConnectionTester:
    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    async def test(self, config: ProviderConfig) -> ProviderConnectionResult:
        headers = {}
        if config.api_key:
            headers["Authorization"] = f"Bearer {config.api_key}"

        close_client = False
        client = self._client
        if client is None:
            close_client = True
            client = httpx.AsyncClient(base_url=config.base_url, timeout=config.timeout_seconds)

        try:
            response = await client.get("/models", headers=headers, timeout=config.timeout_seconds)
            if response.status_code == 401:
                return ProviderConnectionResult(ok=False, message="Provider authentication failed.")
            if response.status_code == 429:
                return ProviderConnectionResult(ok=False, message="Provider rate limit was reached.")
            if response.status_code >= 500:
                return ProviderConnectionResult(ok=False, message="Provider service is unavailable.")
            if response.status_code >= 400:
                return ProviderConnectionResult(ok=False, message="Provider connection failed.")

            try:
                payload = response.json()
            except ValueError:
                return ProviderConnectionResult(
                    ok=False,
                    message="Provider returned invalid JSON.",
                )

            model_ids = {
                item.get("id")
                for item in payload.get("data", [])
                if isinstance(item, dict) and isinstance(item.get("id"), str)
            }
            missing = [model for model in (config.chat_model,) if model not in model_ids]
            if config.embedding_provider_type == "cloud":
                embedding_model_ids = await self._model_ids(
                    base_url=config.embedding_base_url or config.base_url,
                    api_key=config.embedding_api_key,
                    timeout_seconds=config.timeout_seconds,
                )
                if config.embedding_model not in embedding_model_ids:
                    missing.append(config.embedding_model)
            elif config.embedding_model not in model_ids:
                missing.append(config.embedding_model)
            if missing:
                return ProviderConnectionResult(
                    ok=False,
                    message="Configured provider models were not found.",
                )
            return ProviderConnectionResult(ok=True, message="Provider connection succeeded.")
        except httpx.TimeoutException:
            return ProviderConnectionResult(ok=False, message="Provider connection timed out.")
        except httpx.HTTPError:
            return ProviderConnectionResult(ok=False, message="Provider network error.")
        finally:
            if close_client:
                await client.aclose()

    async def _model_ids(
        self,
        *,
        base_url: str,
        api_key: str | None,
        timeout_seconds: int,
    ) -> set[str]:
        headers = {}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        if self._client is not None:
            response = await self._client.get("/models", headers=headers, timeout=timeout_seconds)
            if response.status_code >= 400:
                return set()
            payload = response.json()
            return {
                item.get("id")
                for item in payload.get("data", [])
                if isinstance(item, dict) and isinstance(item.get("id"), str)
            }
        async with httpx.AsyncClient(base_url=base_url, timeout=timeout_seconds) as client:
            response = await client.get("/models", headers=headers, timeout=timeout_seconds)
            if response.status_code >= 400:
                return set()
            payload = response.json()
            return {
                item.get("id")
                for item in payload.get("data", [])
                if isinstance(item, dict) and isinstance(item.get("id"), str)
            }


def sanitize_provider_message(message: str) -> str:
    sanitized = re.sub(r"[A-Za-z]:\\[^\s\"'<>]+", "[path]", message)
    sanitized = re.sub(r"/(?:Users|home|var|tmp|opt|workspace)/[^\s\"'<>]+", "[path]", sanitized)
    sanitized = re.sub(r"sk-[A-Za-z0-9_-]+", "[api-key]", sanitized)
    sanitized = re.sub(
        r'"(api_key|embedding_api_key)"\s*:\s*"[^"]*"',
        r'"\1":"[api-key]"',
        sanitized,
    )
    sanitized = re.sub(
        r"\b(api_key|embedding_api_key)\s*=\s*[^\s,}]+",
        r"\1=[api-key]",
        sanitized,
    )
    return sanitized
