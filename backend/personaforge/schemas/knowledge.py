from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


SourceKind = Literal["manual", "markdown", "txt", "pdf", "chat_import"]
Visibility = Literal["private", "shared"]


class KnowledgeSourceCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    persona_id: str
    source_kind: SourceKind
    visibility: Visibility
    content: str | None = None
    filename: str | None = None
    linked_import_job_id: str | None = None


class KnowledgeSourceCreateResponse(BaseModel):
    source_id: str


class KnowledgeSourceView(BaseModel):
    id: str
    persona_id: str
    source_kind: str
    visibility: Visibility
    filename: str | None = None
    created_at: str
    claim_count: int = 0
    linked_import_job_id: str | None = None


class KnowledgeSourcesResponse(BaseModel):
    sources: list[KnowledgeSourceView] = Field(default_factory=list)


ClaimStatus = Literal["pending", "confirmed", "rejected", "conflict"]


class KnowledgeCompileRequest(BaseModel):
    persona_id: str
    source_id: str


class KnowledgeCompileResponse(BaseModel):
    created_claim_count: int
    skipped_duplicate_count: int = 0


class KnowledgeClaimView(BaseModel):
    id: str
    persona_id: str
    source_id: str | None = None
    claim_type: str
    status: ClaimStatus
    text: str
    subject_text: str | None = None
    predicate: str | None = None
    object_text: str | None = None
    confidence: float
    evidence_quote: str | None = None
    location_json: str
    created_at: str
    updated_at: str


class KnowledgeClaimsResponse(BaseModel):
    claims: list[KnowledgeClaimView] = Field(default_factory=list)


class KnowledgeClaimUpdateRequest(BaseModel):
    persona_id: str
    status: ClaimStatus
