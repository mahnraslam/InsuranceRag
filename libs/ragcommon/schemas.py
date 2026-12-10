from dataclasses import asdict, dataclass, field
from typing import Any

ABSTENTION_ANSWER = (
    "I cannot answer this question based on the available insurance policy documents."
)


@dataclass
class Health:
    status: str
    service: str


@dataclass
class Citation:
    doc_id: str
    page: int
    section: str
    snippet: str
    score: float


@dataclass
class Timing:
    stage: str
    duration_ms: float


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    estimated_usd: float = 0.0


@dataclass
class QueryResponse:
    answerable: bool
    answer: str
    citations: list[Citation] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    timings_ms: list[Timing] = field(default_factory=list)
    request_id: str = ""


@dataclass
class DocumentJob:
    job_id: str
    sha256: str
    filename: str
    raw_path: str
    doc_version: int = 1
    metadata: dict[str, Any] = field(default_factory=dict)


def to_dict(value: Any) -> dict[str, Any]:
    return asdict(value)
