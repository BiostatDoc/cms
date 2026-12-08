from enum import StrEnum
from typing import Literal

from cms_core.overlay import CustomAssessment, CustomItem, SectionOverlay, WeekEntry
from cms_core.schema import Assessment, CorePackage, Material, SchemaModel


class Source(StrEnum):
    CORE = "core"
    INSTRUCTOR = "instructor"


class MergeError(Exception):
    pass


class PlannedItem(SchemaModel):
    id: str
    title: str
    category: Literal["material", "assessment"]
    kind: str
    source: Source
    locked: bool
    learning_outcomes: list[str]
    rubric: str | None
    weight: float
    accreditation_artifact: bool
    position: int


class PlannedWeek(SchemaModel):
    week: int
    items: list[PlannedItem]


class SectionPlan(SchemaModel):
    course_code: str
    core_version: str
    section: str
    term: str
    instructors: tuple[str, ...]
    weeks: list[PlannedWeek]

    def all_items(self) -> list[tuple[int, PlannedItem]]:
        return [(week.week, item) for week in self.weeks for item in week.items]

    def week_of(self, item_id: str) -> int | None:
        for week, item in self.all_items():
            if item.id == item_id:
                return week
        return None

    def occurrences(self, item_id: str) -> int:
        return sum(1 for _, item in self.all_items() if item.id == item_id)

    def lo_first_week(self, lo_id: str) -> int | None:
        weeks = [week for week, item in self.all_items() if lo_id in item.learning_outcomes]
        return min(weeks, default=None)


def _from_material(material: Material, position: int) -> PlannedItem:
    return PlannedItem(
        id=material.id,
        title=material.title,
        category="material",
        kind=material.kind.value,
        source=Source.CORE,
        locked=material.locked,
        learning_outcomes=list(material.learning_outcomes),
        rubric=None,
        weight=0.0,
        accreditation_artifact=False,
        position=position,
    )


def _from_assessment(assessment: Assessment, position: int) -> PlannedItem:
    return PlannedItem(
        id=assessment.id,
        title=assessment.title,
        category="assessment",
        kind=assessment.kind.value,
        source=Source.CORE,
        locked=assessment.locked,
        learning_outcomes=list(assessment.learning_outcomes),
        rubric=assessment.rubric,
        weight=assessment.weight,
        accreditation_artifact=assessment.accreditation_artifact,
        position=position,
    )


def _from_custom_item(item: CustomItem, position: int) -> PlannedItem:
    return PlannedItem(
        id=item.id,
        title=item.title,
        category="material",
        kind=item.kind.value,
        source=Source.INSTRUCTOR,
        locked=False,
        learning_outcomes=[],
        rubric=None,
        weight=0.0,
        accreditation_artifact=False,
        position=position,
    )


def _from_custom_assessment(assessment: CustomAssessment, position: int) -> PlannedItem:
    return PlannedItem(
        id=assessment.id,
        title=assessment.title,
        category="assessment",
        kind=assessment.kind.value,
        source=Source.INSTRUCTOR,
        locked=False,
        learning_outcomes=[],
        rubric=None,
        weight=assessment.weight,
        accreditation_artifact=False,
        position=position,
    )


def _check_compatible(core: CorePackage, overlay: SectionOverlay) -> None:
    if overlay.core != core.course.code:
        raise MergeError(
            f"overlay is for course {overlay.core} but the core package is {core.course.code}"
        )
    if overlay.core_version != core.version:
        raise MergeError(
            f"overlay expects core version {overlay.core_version!r} "
            f"but the core package is version {core.version!r}"
        )


def _check_week(where: str, week: int, last_week: int) -> None:
    if week > last_week:
        raise MergeError(f"{where} is after the last week of the course (week {last_week})")


def _plan_week(
    week: int,
    entry: WeekEntry | None,
    customs: list[CustomAssessment],
    materials: dict[str, Material],
    assessments: dict[str, Assessment],
) -> PlannedWeek:
    items: list[PlannedItem] = []
    for item_id in entry.items if entry else []:
        if item_id in materials:
            items.append(_from_material(materials[item_id], len(items)))
        elif item_id in assessments:
            items.append(_from_assessment(assessments[item_id], len(items)))
        else:
            raise MergeError(
                f"week {week} places {item_id!r}, which is not a core material or assessment"
            )
    for custom_item in entry.custom if entry else []:
        items.append(_from_custom_item(custom_item, len(items)))
    for custom in customs:
        items.append(_from_custom_assessment(custom, len(items)))
    return PlannedWeek(week=week, items=items)


def merge(core: CorePackage, overlay: SectionOverlay) -> SectionPlan:
    _check_compatible(core, overlay)
    materials = {material.id: material for material in core.materials}
    assessments = {assessment.id: assessment for assessment in core.assessments}
    entries = {entry.week: entry for entry in overlay.schedule}
    custom_by_week: dict[int, list[CustomAssessment]] = {}
    for custom in overlay.custom_assessments:
        custom_by_week.setdefault(custom.week, []).append(custom)

    weeks = []
    for week in sorted(entries.keys() | custom_by_week.keys()):
        customs = custom_by_week.get(week, [])
        if week in entries:
            _check_week(f"schedule week {week}", week, core.course.weeks)
        for custom in customs:
            _check_week(f"custom assessment {custom.id} in week {week}", week, core.course.weeks)
        weeks.append(_plan_week(week, entries.get(week), customs, materials, assessments))

    return SectionPlan(
        course_code=core.course.code,
        core_version=core.version,
        section=overlay.section,
        term=overlay.term,
        instructors=tuple(overlay.instructors),
        weeks=weeks,
    )
