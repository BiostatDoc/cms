# BIOS 700 worked example

Made-up data for a made-up course. No real student, instructor or USC data is used. Titles,
materials, rubrics and weights are invented. The seven learning outcomes are the BIOS 700
outcomes.

| File | What it shows |
|---|---|
| `core.yaml` | A locked core package: 7 outcomes, 14 materials, 7 assessments, 3 rubrics and 1 cross-course rule |
| `overlay-001.yaml` | A valid section for the fall of 2027 that follows every rule |
| `overlay-bad.yaml` | A section that breaks four rules on purpose |

## The core package

- Weights add up to 1.0: five homeworks at 0.08, a midterm at 0.25 and a final project at 0.35.
- Every outcome is covered by at least one material and one assessment that has a rubric.
- The final project is an accreditation artifact.
- Each rubric type is used once: `points_range` (homeworks), `percentage_range` (midterm) and
  `no_points` (final project).
- Two materials are unlocked (`M10` and `M14`), so an instructor may leave them out.
- Rule `X01` says outcome LO04 must be taught by week 5.
- Version strings are quoted (`"2027.1"`). Unquoted, YAML reads them as numbers and the file
  fails to load.

## The valid section

`overlay-001.yaml` places every core item inside its week window and after the items it must
follow. It adds one custom video in week 1 and one custom discussion with weight 0 in week 12,
so the weights still add up to 1.0.

## The broken section

`overlay-bad.yaml` breaks these rules, and nothing else:

| Problem | Rule | How |
|---|---|---|
| A locked material is missing | `completeness` | `M11` is not scheduled |
| An item is outside its window | `placement` | `M03` is in week 6, but may be in weeks 2 to 4 |
| LO04 comes too late | `cross_course` | its first item is in week 6, but rule `X01` says week 5 |
| Weights do not add up to 1.0 | `weights` | an extra credit quiz adds 0.2, for a total of 1.2 |

## Try it

```sh
uv run pytest packages/cms_core/tests/test_examples.py
```
