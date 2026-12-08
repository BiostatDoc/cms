from collections import Counter
from typing import Literal, Self

from pydantic import Field, model_validator

from cms_core.paths import RelativePath
from cms_core.patterns import COURSE_CODE_PATTERN, TERM_PATTERN
from cms_core.schema import AssessmentKind, MaterialKind, SchemaModel


class CustomItem(SchemaModel):
    id: str = Field(pattern=r"^U[0-9]{2,3}$")
    title: str
    kind: MaterialKind
    path: RelativePath | None = None


class CustomAssessment(SchemaModel):
    id: str = Field(pattern=r"^UA[0-9]{2,3}$")
    title: str
    kind: AssessmentKind
    week: int = Field(ge=1)
    weight: float = Field(default=0.0, ge=0, le=1)


class WeekEntry(SchemaModel):
    week: int = Field(ge=1)
    items: list[str] = []
    custom: list[CustomItem] = []


class SectionOverlay(SchemaModel):
    schema_version: Literal[1]
    core: str = Field(pattern=COURSE_CODE_PATTERN)
    core_version: str
    section: str
    term: str = Field(pattern=TERM_PATTERN)
    instructors: list[str] = Field(min_length=1)
    schedule: list[WeekEntry] = []
    custom_assessments: list[CustomAssessment] = []

    def placed_core_ids(self) -> list[str]:
        return [item_id for entry in self.schedule for item_id in entry.items]

    @model_validator(mode="after")
    def check_instructors_unique(self) -> Self:
        for name, count in Counter(self.instructors).items():
            if count > 1:
                raise ValueError(f"duplicate instructor: {name}")
        return self

    @model_validator(mode="after")
    def check_weeks_unique(self) -> Self:
        counts = Counter(entry.week for entry in self.schedule)
        for week, count in counts.items():
            if count > 1:
                raise ValueError(f"week {week} appears more than once in the schedule")
        return self

    @model_validator(mode="after")
    def check_custom_ids_unique(self) -> Self:
        ids = [
            *(item.id for entry in self.schedule for item in entry.custom),
            *(assessment.id for assessment in self.custom_assessments),
        ]
        for custom_id, count in Counter(ids).items():
            if count > 1:
                raise ValueError(f"duplicate custom id: {custom_id}")
        return self

    @model_validator(mode="after")
    def check_items_are_core_ids(self) -> Self:
        for entry in self.schedule:
            for item_id in entry.items:
                if item_id.startswith("U"):
                    raise ValueError(
                        f"{item_id} in week {entry.week} items looks like a custom id; "
                        "put custom items in custom"
                    )
        return self
