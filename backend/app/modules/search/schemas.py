from typing import Literal

from pydantic import BaseModel


SearchEntityType = Literal[
    "institution",
    "contact",
    "lead",
    "trainer",
    "training_program",
    "batch",
    "school_partnership",
    "college_engagement",
]


class SearchResult(BaseModel):
    entity_type: SearchEntityType
    id: int
    label: str
    description: str | None = None
    href: str


class SearchGroup(BaseModel):
    key: str
    label: str
    results: list[SearchResult]


class GlobalSearchResponse(BaseModel):
    query: str
    groups: list[SearchGroup]
    total: int
