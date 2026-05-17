from pydantic import BaseModel, Field, field_validator


class PersonaCreateRequest(BaseModel):
    label: str = Field(min_length=1, max_length=64)
    display_name: str = Field(min_length=1)
    target_sender_id: str | None = None

    @field_validator("label")
    @classmethod
    def validate_label(cls, value: str) -> str:
        return _clean_label(value)


class PersonaUpdateRequest(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=64)
    display_name: str | None = Field(default=None, min_length=1)

    @field_validator("label")
    @classmethod
    def validate_label(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _clean_label(value)


class PersonaView(BaseModel):
    id: str
    label: str
    display_name: str
    target_sender_id: str | None = None
    alias_count: int = 0
    message_count: int = 0
    source_count: int = 0
    created_at: str
    updated_at: str | None = None


class PersonaCreateResponse(BaseModel):
    persona_id: str


class PersonaListResponse(BaseModel):
    personas: list[PersonaView]


class PersonaAliasView(BaseModel):
    id: str
    alias_type: str
    alias_value: str
    source_label: str | None = None
    created_at: str


class PersonaAliasesResponse(BaseModel):
    aliases: list[PersonaAliasView]


def _clean_label(value: str) -> str:
    label = value.strip()
    if not label:
        raise ValueError("label is required")
    if len(label) > 64:
        raise ValueError("label must be 64 characters or fewer")
    if any(character in label for character in ("/", "\\", "\x00")):
        raise ValueError("label contains invalid characters")
    for character in label:
        if character == "_" or character == "-" or character.isalnum():
            continue
        if "\u4e00" <= character <= "\u9fff":
            continue
        raise ValueError("label contains invalid characters")
    return label
