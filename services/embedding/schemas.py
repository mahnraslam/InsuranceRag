from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

InputType = Literal["query", "document"]


class EmbedRequest(BaseModel):
    texts: list[str] = Field(..., min_length=1)
    input_type: InputType = "document"

    @field_validator("texts")
    @classmethod
    def validate_non_blank_texts(cls, values: list[str]) -> list[str]:
        for idx, item in enumerate(values):
            if not item or not item.strip():
                raise ValueError(f"texts[{idx}] must not be empty or whitespace-only")
        return values


class EmbedResponse(BaseModel):
    embeddings: list[list[float]]
    model: str
    dimensions: int
    input_type: InputType
    normalized: bool = True
    duration_ms: float
    request_id: str


class ErrorResponse(BaseModel):
    code: str
    message: str
    request_id: str
