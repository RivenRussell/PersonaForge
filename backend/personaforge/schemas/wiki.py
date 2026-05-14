from typing import Literal

from pydantic import BaseModel


WikiSourceType = Literal["markdown", "txt", "pdf", "manual"]


class WikiSourceRecord(BaseModel):
    source_id: str
    persona_id: str
    source_type: WikiSourceType
    filename: str | None
    content_text: str
