from typing import Any


def custom_item(item_id: str = "U01") -> dict[str, Any]:
    return {
        "id": item_id,
        "title": "Welcome video",
        "kind": "video",
        "path": "custom/welcome.mp4",
    }


def custom_assessment(assessment_id: str = "UA01", week: int = 3) -> dict[str, Any]:
    return {
        "id": assessment_id,
        "title": "Reflection",
        "kind": "assignment",
        "week": week,
        "weight": 0.0,
    }


def week_entry(
    week: int,
    items: list[str] | None = None,
    custom: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {"week": week, "items": items or [], "custom": custom or []}


def overlay_data() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "core": "BIOS 700",
        "core_version": "2027.1",
        "section": "BIOS700-001",
        "term": "2027-spring",
        "instructors": ["jdoe01"],
        "schedule": [
            week_entry(1, ["M01"], [custom_item()]),
            week_entry(2, ["A01"]),
        ],
        "custom_assessments": [custom_assessment()],
    }
