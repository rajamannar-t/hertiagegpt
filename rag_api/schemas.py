"""Versioned JSON contract shared by the Python service and Java gateway."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from pydantic.alias_generators import to_camel


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, alias_generator=to_camel,
                              populate_by_name=False)


ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]
HistoryText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
QuestionText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Filters(RequestModel):
    district: ShortText = ""
    category: ShortText = ""


class HistoryTurn(RequestModel):
    query: HistoryText
    cited_titles: list[ShortText] = Field(default_factory=list, max_length=5)


class ChatRequest(RequestModel):
    question: QuestionText
    language: Literal["auto", "english", "telugu"] = "auto"
    top_k: int = Field(default=5, ge=1, le=10)
    filters: Filters = Field(default_factory=Filters)
    history: list[HistoryTurn] = Field(default_factory=list, max_length=3)
    itinerary: bool = False


class ResponseModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True,
                              extra="ignore", allow_inf_nan=False)


class Source(ResponseModel):
    source_number: int = Field(ge=1)
    title: str
    source_file: str
    source_url: str = ""
    district: str = ""
    category: str = ""
    chunk_id: str
    record_id: str = ""
    excerpt: str
    distance: float | None = None
    page_number: int | None = None
    latitude: float | None = None
    longitude: float | None = None
    record_type: str | None = None
    source_publisher: str | None = None
    source_locator: str | None = None
    source_date: str | None = None
    last_verified: str | None = None
    reuse_note: str | None = None
    district_as_reported: str | None = None
    locality: str | None = None
    district_verified_source_url: str | None = None
    history_period: str | None = None

    @field_validator("latitude", "longitude", mode="before")
    @classmethod
    def nullable_coordinate(cls, value):
        # Legacy tourism metadata may carry coordinates as strings.
        return None if value == "" else value


class MapMarker(ResponseModel):
    title: str
    latitude: float
    longitude: float
    district: str = ""
    source_numbers: list[int]


ChatStatus = Literal["success", "no_context", "insufficient_evidence", "query_resolution_error",
                     "llm_error", "citation_error", "language_error"]


class ChatResponse(ResponseModel):
    request_id: str
    question: str
    answer: str = Field(min_length=1)
    status: ChatStatus
    retrieval_query: str
    answer_language: Literal["english", "telugu"]
    retrieved_count: int = Field(ge=0)
    generation_attempts: int = Field(ge=0, le=2)
    query_resolution_attempts: int = Field(ge=0, le=2)
    itinerary: bool
    sources: list[Source]
    map_markers: list[MapMarker]


class Readiness(ResponseModel):
    status: Literal["UP", "NOT_READY"]
    indexed_chunks: int = Field(ge=0)
    missing_curated_records: int = Field(ge=0)
    reason: str | None = None
