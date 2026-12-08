from collections import Counter
from collections.abc import Iterable
from enum import StrEnum
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from cms_core.paths import RelativePath
from cms_core.patterns import COURSE_CODE_PATTERN

LEVEL_NAMES = ("excellent", "satisfactory", "unsatisfactory", "poor")


class MaterialKind(StrEnum):
    LECTURE = "lecture"
    READING = "reading"
    DATASET = "dataset"
    VIDEO = "video"
    OTHER = "other"


class AssessmentKind(StrEnum):
    ASSIGNMENT = "assignment"
    QUIZ = "quiz"
    EXAM = "exam"
    PROJECT = "project"
    DISCUSSION = "discussion"


class RubricType(StrEnum):
    PERCENTAGE = "percentage"
    PERCENTAGE_RANGE = "percentage_range"
    POINTS = "points"
    POINTS_RANGE = "points_range"
    NO_POINTS = "no_points"


class SchemaModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class PlacementRule(SchemaModel):
    earliest_week: int = Field(ge=1)
    latest_week: int = Field(ge=1)
    after: list[str] = []

    @model_validator(mode="after")
    def check_window(self) -> Self:
        if self.earliest_week > self.latest_week:
            raise ValueError(
                f"earliest_week {self.earliest_week} is after latest_week {self.latest_week}"
            )
        return self


class AccreditorRef(SchemaModel):
    accreditor: str
    ref: str


class CourseInfo(SchemaModel):
    code: str = Field(pattern=COURSE_CODE_PATTERN)
    title: str
    credit_hours: int = Field(ge=1, le=12)
    weeks: int = Field(default=15, ge=1, le=30)
    prerequisites: list[str] = []
    programs: list[str] = []


class LearningOutcome(SchemaModel):
    id: str = Field(pattern=r"^LO[0-9]{2}$")
    name: str
    text: str
    program_outcomes: list[str] = []
    accreditor_refs: list[AccreditorRef] = []


class Material(SchemaModel):
    id: str = Field(pattern=r"^M[0-9]{2,3}$")
    title: str
    kind: MaterialKind
    path: RelativePath | None = None
    learning_outcomes: list[str] = []
    locked: bool = True
    placement: PlacementRule | None = None


class Assessment(SchemaModel):
    id: str = Field(pattern=r"^A[0-9]{2,3}$")
    title: str
    kind: AssessmentKind
    learning_outcomes: list[str] = []
    rubric: str | None = None
    locked: bool = True
    accreditation_artifact: bool = False
    weight: float = Field(default=0.0, ge=0, le=1)
    placement: PlacementRule | None = None


class RubricLevel(SchemaModel):
    description: str
    min: float | None = Field(default=None, allow_inf_nan=False)
    max: float | None = Field(default=None, allow_inf_nan=False)


class RubricLevels(SchemaModel):
    excellent: RubricLevel
    satisfactory: RubricLevel
    unsatisfactory: RubricLevel
    poor: RubricLevel

    def ordered(self) -> list[tuple[str, RubricLevel]]:
        return [(name, getattr(self, name)) for name in LEVEL_NAMES]


class Criterion(SchemaModel):
    id: str = Field(pattern=r"^C[0-9]{2}$")
    name: str
    alignment: str
    levels: RubricLevels


class Rubric(SchemaModel):
    id: str = Field(pattern=r"^R[0-9]{2,3}$")
    title: str
    type: RubricType
    criteria: list[Criterion] = Field(min_length=1)

    @model_validator(mode="after")
    def check_criteria(self) -> Self:
        duplicates = _duplicates(criterion.id for criterion in self.criteria)
        if duplicates:
            raise ValueError(f"rubric {self.id} has duplicate criterion id: {duplicates[0]}")
        for criterion in self.criteria:
            self._check_levels(criterion)
        return self

    def _check_levels(self, criterion: Criterion) -> None:
        where = f"rubric {self.id} criterion {criterion.id}"
        levels = criterion.levels.ordered()
        for name, level in levels:
            self._check_level(f"{where} level {name}", level)
        if self.type is RubricType.NO_POINTS:
            return
        for (higher_name, higher), (lower_name, lower) in zip(levels, levels[1:], strict=False):
            if higher.min <= lower.max:
                raise ValueError(
                    f"{where} level {lower_name} must score below level {higher_name}"
                )

    def _check_level(self, where: str, level: RubricLevel) -> None:
        if self.type is RubricType.NO_POINTS:
            if level.min is not None or level.max is not None:
                raise ValueError(f"{where} must not have min or max")
            return
        if level.min is None or level.max is None:
            raise ValueError(f"{where} needs both min and max")
        if level.min > level.max:
            raise ValueError(f"{where} has min {level.min} above max {level.max}")
        if self.type in (RubricType.POINTS, RubricType.PERCENTAGE) and level.min != level.max:
            raise ValueError(f"{where} needs min equal to max for type {self.type}")
        is_percentage = self.type in (RubricType.PERCENTAGE, RubricType.PERCENTAGE_RANGE)
        if is_percentage and not (0 <= level.min and level.max <= 100):
            raise ValueError(f"{where} must lie between 0 and 100")


class CrossCourseRule(SchemaModel):
    id: str = Field(pattern=r"^X[0-9]{2}$")
    description: str
    course: str | None = Field(default=None, pattern=COURSE_CODE_PATTERN)
    item: str
    by_week: int = Field(ge=1)


class CorePackage(SchemaModel):
    schema_version: Literal[1]
    version: str
    course: CourseInfo
    learning_outcomes: list[LearningOutcome]
    materials: list[Material] = []
    assessments: list[Assessment] = []
    rubrics: list[Rubric] = []
    cross_course_rules: list[CrossCourseRule] = []

    def item_ids(self) -> set[str]:
        return (
            {outcome.id for outcome in self.learning_outcomes}
            | {material.id for material in self.materials}
            | {assessment.id for assessment in self.assessments}
            | {rubric.id for rubric in self.rubrics}
        )

    @model_validator(mode="after")
    def check_ids_unique(self) -> Self:
        all_ids = [
            *(outcome.id for outcome in self.learning_outcomes),
            *(material.id for material in self.materials),
            *(assessment.id for assessment in self.assessments),
            *(rubric.id for rubric in self.rubrics),
        ]
        for label, ids in (("item", all_ids), ("rule", [r.id for r in self.cross_course_rules])):
            duplicates = _duplicates(ids)
            if duplicates:
                raise ValueError(f"duplicate {label} id: {duplicates[0]}")
        return self

    @model_validator(mode="after")
    def check_references(self) -> Self:
        outcome_ids = {outcome.id for outcome in self.learning_outcomes}
        rubric_ids = {rubric.id for rubric in self.rubrics}
        for item in (*self.materials, *self.assessments):
            for outcome_id in item.learning_outcomes:
                if outcome_id not in outcome_ids:
                    raise ValueError(f"{item.id} refers to unknown learning outcome {outcome_id}")
        for assessment in self.assessments:
            if assessment.rubric is not None and assessment.rubric not in rubric_ids:
                raise ValueError(f"{assessment.id} refers to unknown rubric {assessment.rubric}")
        return self

    @model_validator(mode="after")
    def check_placements(self) -> Self:
        schedulable = {item.id for item in (*self.materials, *self.assessments)}
        for item in (*self.materials, *self.assessments):
            placement = item.placement
            if placement is None:
                continue
            if placement.latest_week > self.course.weeks:
                raise ValueError(
                    f"{item.id} latest_week {placement.latest_week} is beyond the course's "
                    f"{self.course.weeks} weeks"
                )
            for after_id in placement.after:
                if after_id == item.id:
                    raise ValueError(f"{item.id} cannot be placed after itself")
                if after_id not in schedulable:
                    raise ValueError(f"{item.id} is placed after unknown item {after_id}")
        return self

    @model_validator(mode="after")
    def check_own_course_rules(self) -> Self:
        known = {
            *(outcome.id for outcome in self.learning_outcomes),
            *(material.id for material in self.materials),
            *(assessment.id for assessment in self.assessments),
        }
        for rule in self.cross_course_rules:
            if rule.course not in (None, self.course.code):
                continue
            if rule.item not in known:
                raise ValueError(f"rule {rule.id} refers to unknown item {rule.item}")
            if rule.by_week > self.course.weeks:
                raise ValueError(
                    f"rule {rule.id} by_week {rule.by_week} is beyond the course's "
                    f"{self.course.weeks} weeks"
                )
        return self


def _duplicates(ids: Iterable[str]) -> list[str]:
    return [value for value, count in Counter(ids).items() if count > 1]
