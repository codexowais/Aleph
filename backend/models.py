"""Portable ALEPH protocol v0.1. Relationships are assertions, not truth scores."""

from datetime import datetime, timezone
from typing import Annotated, Literal
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    model_validator,
)


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def valid_timestamp(value: str) -> str:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timestamps must include a UTC offset")
    return value


Timestamp = Annotated[
    str,
    AfterValidator(valid_timestamp),
    Field(json_schema_extra={"format": "date-time"}),
]


Epistemic = Literal[
    "open_question",
    "empirical",
    "philosophical_argument",
    "religious_belief",
    "hypothesis",
    "definition",
]
RelationType = Literal[
    "REQUIRES",
    "LEADS_TO",
    "CHALLENGES",
    "EXPLAINS",
    "ANALOGOUS_TO",
    "GENERALIZES",
    "SPECIALIZES",
    "REFERENCES",
    "RELATED_TO",
]
Provenance = Literal[
    "curated", "editorial", "wikipedia_link", "wikidata_statement", "algorithmic"
]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: str = Field(min_length=1, max_length=300)
    version: Literal["0.1"] = "0.1"
    created_at: Timestamp = Field(default_factory=now)
    updated_at: Timestamp = Field(default_factory=now)
    revision: int = Field(default=1, ge=1)


class Node(Record):
    disciplines: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    concepts: list[str] = Field(default_factory=list)
    epistemic_status: Epistemic = "definition"


class Question(Node):
    kind: Literal["question"] = "question"
    text: str = Field(min_length=1, max_length=1000)
    epistemic_status: Epistemic = "open_question"


class Concept(Node):
    kind: Literal["concept"] = "concept"
    title: str = Field(min_length=1, max_length=500)
    summary: str = ""
    wikidata_id: str | None = None
    article_title: str | None = None


class Claim(Node):
    kind: Literal["claim"] = "claim"
    text: str = Field(min_length=1)
    epistemic_status: Epistemic


class Source(Record):
    kind: Literal["source"] = "source"
    title: str = Field(min_length=1)
    url: HttpUrl
    license: str = Field(min_length=1)
    attribution: str = Field(min_length=1)
    retrieved_at: Timestamp = Field(default_factory=now)
    revision_id: str | None = None
    revision_url: HttpUrl | None = None
    history_url: HttpUrl | None = None
    extract: str = ""
    metadata: dict = Field(default_factory=dict)


class Relationship(Record):
    model_config = ConfigDict(
        json_schema_extra={
            "allOf": [
                {
                    "if": {
                        "properties": {"review_status": {"const": "reviewed"}},
                        "required": ["review_status"],
                    },
                    "then": {
                        "required": ["evidence", "reviewer", "reviewed_at"],
                        "properties": {
                            "evidence": {"minItems": 1},
                            "reviewer": {"type": "string", "minLength": 1},
                            "reviewed_at": {"type": "string", "minLength": 1},
                            "provenance": {"const": "curated"},
                        },
                    },
                },
                {
                    "if": {
                        "properties": {
                            "provenance": {
                                "enum": ["wikipedia_link", "wikidata_statement"]
                            }
                        },
                        "required": ["provenance"],
                    },
                    "then": {"properties": {"type": {"const": "REFERENCES"}}},
                },
                {
                    "if": {
                        "properties": {"provenance": {"const": "algorithmic"}},
                        "required": ["provenance"],
                    },
                    "then": {
                        "required": ["review_status"],
                        "properties": {"review_status": {"const": "candidate"}},
                    },
                },
            ]
        }
    )
    kind: Literal["relationship"] = "relationship"
    source: str
    target: str
    type: RelationType
    justification: str = Field(min_length=1)
    evidence: list[str] = Field(default_factory=list)
    provenance: Provenance
    review_status: Literal["unreviewed", "candidate", "reviewed", "rejected"] = (
        "unreviewed"
    )
    reviewer: str | None = None
    reviewed_at: Timestamp | None = None
    metadata: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def consistent_review(self):
        if self.review_status == "reviewed" and (
            not self.evidence
            or not self.reviewer
            or not self.reviewed_at
            or self.provenance != "curated"
        ):
            raise ValueError(
                "Reviewed relationships require curated provenance, evidence, reviewer and review date"
            )
        if (
            self.provenance in {"wikipedia_link", "wikidata_statement"}
            and self.type != "REFERENCES"
        ):
            raise ValueError(
                "Raw source connections must use REFERENCES; semantic interpretation requires a separate record"
            )
        if self.provenance == "algorithmic" and self.review_status != "candidate":
            raise ValueError("Algorithmic relationships must remain candidates")
        return self


AnyRecord = Annotated[
    Question | Concept | Claim | Relationship | Source, Field(discriminator="kind")
]


class Bundle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    protocol: Literal["aleph/0.1"] = "aleph/0.1"
    records: list[AnyRecord]
