# cms

Curriculum and LMS course-framework management tools for the Arnold School of Public Health
(University of South Carolina).

Two tool sets share one repo:

- **Curriculum tools**: a local database of units, programs, courses, learning outcomes,
  accreditors, and rubrics, with reports for deans and program managers.
- **LMS tools**: locked core course packages, instructor section overlays, a linter, and
  publishing to Blackboard Ultra.

See [documents/ImplementationPlan.md](documents/ImplementationPlan.md) for the design and
phases.

## Development

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv sync
make pre-pr
```

| Package | Purpose |
|---|---|
| `packages/cms_core` | LMS-agnostic schema, merge engine, linter |
| `packages/cms_curriculum` | Curriculum database and reports |
| `packages/cms_lms` | LMS adapters (Blackboard Ultra first) |
| `packages/cms_web` | Web app with role-based access |

Real university data, user accounts, and student work never go in this repo. Keep them in the
git-ignored `data/` folder.
