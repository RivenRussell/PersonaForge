import sqlite3

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from personaforge.db.sqlite import get_connection
from personaforge.schemas.providers import ProviderConfig, ProviderConfigView
from personaforge.services.providers import (
    ProviderConnectionResult,
    ProviderConnectionTester,
    activate_provider,
    get_current_provider,
    get_provider_secret,
    save_provider,
    sanitize_provider_message,
)


router = APIRouter(prefix="/api/providers", tags=["providers"])


class ProviderIdResponse(BaseModel):
    provider_id: str


def get_provider_connection_tester() -> ProviderConnectionTester:
    return ProviderConnectionTester()


@router.post("/validate")
def validate_provider(config: ProviderConfig) -> ProviderConnectionResult:
    return ProviderConnectionResult(ok=True, message="Provider config is valid.")


@router.post("")
def save_provider_route(
    config: ProviderConfig,
    connection: sqlite3.Connection = Depends(get_connection),
) -> ProviderIdResponse:
    return ProviderIdResponse(provider_id=save_provider(connection, config))


@router.get("/current")
def get_current_provider_route(
    connection: sqlite3.Connection = Depends(get_connection),
) -> ProviderConfigView | None:
    return get_current_provider(connection)


@router.post("/{provider_id}/activate")
def activate_provider_route(
    provider_id: str,
    connection: sqlite3.Connection = Depends(get_connection),
) -> dict[str, bool]:
    try:
        activate_provider(connection, provider_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Provider not found") from exc
    return {"ok": True}


@router.post("/{provider_id}/test")
async def test_provider_route(
    provider_id: str,
    connection: sqlite3.Connection = Depends(get_connection),
    tester: ProviderConnectionTester = Depends(get_provider_connection_tester),
) -> ProviderConnectionResult:
    try:
        secret = get_provider_secret(connection, provider_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Provider not found") from exc

    config = ProviderConfig(
        provider_type=secret.provider_type,
        base_url=secret.base_url,
        api_key=secret.api_key,
        chat_model=secret.chat_model,
        embedding_provider_type=secret.embedding_provider_type,
        embedding_base_url=secret.embedding_base_url,
        embedding_api_key=secret.embedding_api_key,
        embedding_model=secret.embedding_model,
        timeout_seconds=secret.timeout_seconds,
        cloud_privacy_confirmed=secret.provider_type == "cloud"
        or secret.embedding_provider_type == "cloud",
    )
    result = await tester.test(config)
    return ProviderConnectionResult(ok=result.ok, message=sanitize_provider_message(result.message))
