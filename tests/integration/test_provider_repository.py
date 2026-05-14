import sqlite3

from personaforge.db.schema import initialize_schema
from personaforge.schemas.providers import ProviderConfig
from personaforge.services.providers import activate_provider, get_current_provider, save_provider


def create_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    return connection


def test_save_provider_redacts_api_key_on_read() -> None:
    connection = create_connection()
    provider_id = save_provider(
        connection,
        ProviderConfig(
            provider_type="cloud",
            base_url="https://api.example.com/v1",
            api_key="sk-secret",
            chat_model="chat",
            embedding_model="embed",
            cloud_privacy_confirmed=True,
        ),
    )

    activate_provider(connection, provider_id)
    current = get_current_provider(connection)

    assert current is not None
    assert current.api_key == "********"


def test_only_one_provider_is_active() -> None:
    connection = create_connection()
    first_id = save_provider(
        connection,
        ProviderConfig(
            provider_type="local",
            base_url="http://localhost:11434/v1",
            chat_model="a",
            embedding_model="b",
        ),
    )
    second_id = save_provider(
        connection,
        ProviderConfig(
            provider_type="local",
            base_url="http://localhost:11435/v1",
            chat_model="c",
            embedding_model="d",
        ),
    )

    activate_provider(connection, first_id)
    activate_provider(connection, second_id)

    active_count = connection.execute(
        "select count(*) from model_provider where is_active = 1"
    ).fetchone()[0]
    assert active_count == 1
