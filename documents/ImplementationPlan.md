# CMS Implementation Plan

Curriculum and LMS course-framework management for the Arnold School of Public Health (ASPH),
University of South Carolina.

- Repo: <https://github.com/BiostatDoc/cms>
- Jira project: `CMS`
- Sources: `old-cms/Specification.docx` and `old-cms/background/PromptDB.xlsx`
  (kept outside the repo)

## 1. Purpose

ASPH needs two tool sets:

1. **LMS tools.** The curriculum manager defines a locked *core package* for each course
   (learning outcomes, required materials, assessments, rubrics, timing rules). Each instructor
   gets a *section overlay* to add and arrange their own material. A linter checks the merged
   section before the term. Program managers publish the framework to each Blackboard Ultra
   section, audit sections for drift, and harvest accreditation evidence at term end.
2. **Curriculum tools.** Our own copy of the school's curricular data (units, programs, courses,
   Carolina Core designations, accreditors, program and course learning outcomes, course
   distinctions, rubrics), with reports and a check for discrepancies against the university's
   public pages.

Constraints:

- The university does not allow API access to Blackboard settings. Automation uses Playwright
  driving a signed-in browser.
- The core logic must not depend on any one LMS. A Canvas adapter will follow Blackboard.
- Generated .docx and .pdf files must pass the LMS accessibility checker.

## 2. Users and permissions

| Capability | Dean (curriculum manager) | Program manager | Instructor |
|---|---|---|---|
| Create and manage user accounts and roles | All users | No | No |
| Assign program managers to programs | Yes | No | No |
| Edit units, programs, accreditors, program LOs | Yes | Own programs: propose only | No |
| Edit course core packages (LOs, locked items, rubrics, rules) | Yes | Own programs' courses | No |
| Create sections and assign instructors | Yes | Own programs' courses | No |
| Edit a section overlay | Yes | Own programs' sections | Own sections |
| Run the linter | Any section | Own programs' sections | Own sections |
| Publish a framework to Blackboard | Any section | Own programs' sections | No |
| Run drift audit and evidence harvest | Any section | Own programs' sections | No |
| Reports | All | Own programs | Own sections |

"Own programs" comes from a `ProgramAssignment` table. A course belongs to every program that
requires or lists it, so a program manager may see a shared course but only edit what their
programs own (set by the Dean per course).

## 3. Decisions

| Topic | Decision | Reason |
|---|---|---|
| Language | Python 3.12+, managed with uv | Spec; Playwright and Pydantic are mature in Python |
| Repo layout | One repo, uv workspace, four packages | Shared schema; role checks separate the tool sets |
| Storage | SQLite behind a `Storage` protocol; REDCap adapter later | Relational links are natural; easy to test |
| Core package format | YAML validated by Pydantic; JSON Schema exported | Human readable, holds metadata, easy to validate |
| Instructor editing | Web forms; YAML stays available to power users | Not every instructor is comfortable with YAML |
| Web app | FastAPI + Jinja2 + HTMX, one host on the campus network, logins and roles | Few moving parts, server-rendered forms |
| Publishing | Build an IMS Common Cartridge package, import it with Playwright, then use Playwright for what the package cannot carry (rubrics, dates, settings) | Fewer brittle clicks; Canvas also reads Common Cartridge |
| Guardrails | Detect and report | Ultra gives instructors full edit rights, so locks cannot be enforced in Blackboard; we snapshot sections and report changes to locked items |
| Documents | Jinja2 to Quarto markdown to .docx/.pdf (Quarto bundles Pandoc; R optional) | Accessible output, already installed |
| Data privacy | Repo is public. Real USC data, users, rosters and student work live only in the git-ignored `data/` folder | FERPA and the repo rules |

## 4. Architecture

```
packages/
  cms_core/         LMS-agnostic: schema, YAML I/O, merge, linter, package builder,
                    standard local folders and CSV files
  cms_curriculum/   SQLite models, migrations, importers, reports, discrepancy check
  cms_lms/          LmsAdapter protocol, BlackboardUltraAdapter (Playwright)
  cms_web/          FastAPI app: auth, roles, forms, dashboards
examples/           Made-up example packages (BIOS 700)
documents/          Plans and design notes
data/               Git-ignored: real database, exports, rosters, harvested work
```

Dependency direction: `cms_web` uses `cms_curriculum`, `cms_lms`, `cms_core`.
`cms_lms` and `cms_curriculum` use `cms_core`. `cms_core` depends on no other package here and
never imports Playwright or any LMS code.

### 4.1 `cms_core`

- `schema.py`: Pydantic models for the core package (section 5).
- `overlay.py`: instructor section overlay model.
- `paths.py`: `validate_relative_path` and `RelativePath`, used by every file path field.
- `patterns.py`: the `Season` enum, term and course code patterns, and `CourseCode` and `Term`
  types with plain error messages.
- `ids.py`: the id types (`LearningOutcomeId`, `MaterialId`, and so on) with plain error
  messages.
- `io.py`: `load_core(path)`, `load_overlay(path)`, `dump_yaml(model)`,
  `save_yaml(model, path)`, `schema_paths(out_dir)`, `export_json_schema(out_dir)`.
- `atomic.py`: `write_files_atomically(contents)`, all-or-nothing file writes used by
  `save_yaml` and `export_json_schema`.
- `merge.py`: `merge(core, overlay) -> SectionPlan`.
- `lint/`: one file per rule; `lint(plan, core, related_cores) -> list[Finding]`.
- `package/` (Phase 5): `build_common_cartridge(plan, out_path)`.
- `folders.py` (Phase 6): the standard local layout for rosters, submissions, rubric scores
  and renamed files, as CSV plus files, so grading and roster matching never touch the LMS.
- `cli.py`: Typer app `cms` with `schema export`, `merge`, `lint`. `schema export` and
  `merge --out` refuse to overwrite existing files unless `--force` is given.

### 4.2 `cms_curriculum`

- SQLModel tables and Alembic migrations on SQLite (`data/cms.sqlite`).
- `Storage` protocol with `SqliteStorage`; `RedcapStorage` in Phase 7.
- `import_xlsx.py`: loads `PromptDB.xlsx` (rules in section 8).
- `reports/`: Dean and program reports (CSV, HTML, .docx through Quarto).
- `discrepancy.py`: compares our records to the USC bulletin and course pages and lists
  differences; it never overwrites our data.

### 4.3 `cms_lms`

```python
class LmsAdapter(Protocol):
    def login(self) -> None: ...
    def list_sections(self, term: str) -> list[SectionRef]: ...
    def import_package(self, section: SectionRef, package: Path) -> None: ...
    def create_rubric(self, section: SectionRef, rubric: Rubric) -> str: ...
    def set_dates(self, section: SectionRef, plan: SectionPlan) -> None: ...
    def snapshot_section(self, section: SectionRef) -> SectionSnapshot: ...
    def download_submissions(self, section: SectionRef, item_id: str, dest: Path) -> None: ...
```

`BlackboardUltraAdapter` uses Playwright with a saved browser state in `playwright/.auth/`
(git-ignored). The user completes USC SSO and Duo by hand; automation runs only while they are
signed in. Program managers (or the Dean) must be enrolled in each section with an
instructor-level role for publishing, audit and harvest.

### 4.4 `cms_web`

FastAPI with Jinja2 templates and HTMX. Password login (argon2 hashes), session cookies, and a
role check on every route. Pages: user admin (Dean), program dashboard (program manager),
section overlay editor (instructor: drag core items into allowed weeks, add custom items),
lint results, reports. Runs on one host; settings come from environment variables and `.env`.

## 5. Core schema (draft)

Every core item has a stable `id`. Overlays refer to core items only by `id`.

### 5.1 Course core package

```yaml
schema_version: 1
version: "2027.1"
course:
  code: BIOS 700
  title: Introduction to Biostatistics
  credit_hours: 3
  weeks: 15
  prerequisites: []
  programs: [MPH-BIOS]            # program codes from the curriculum database
learning_outcomes:
  - id: LO01
    name: Data classification
    text: >-
      Identify variable types and measurement scales (nominal, ordinal, discrete,
      continuous).
    program_outcomes: [MPH-BIOS-PLO2]
    accreditor_refs: [{accreditor: CEPH, ref: "D2.4"}]
materials:
  - id: M01
    title: Variables and measurement
    kind: lecture                 # lecture | reading | dataset | video | other
    path: materials/m01-variables.qmd
    learning_outcomes: [LO01]
    locked: true
    placement: {earliest_week: 1, latest_week: 2}
assessments:
  - id: A01
    title: Homework 1, describing data
    kind: assignment              # assignment | quiz | exam | project | discussion
    learning_outcomes: [LO01, LO02]
    rubric: R01
    locked: true
    accreditation_artifact: false
    weight: 0.05
    placement: {earliest_week: 2, latest_week: 3, after: [M01]}
rubrics:
  - id: R01
    title: Describing data
    type: points_range            # percentage | percentage_range | points | points_range | no_points
    criteria:
      - id: C01
        name: Variable classification
        alignment: Supports LO01, recognising scale before choosing a summary.
        levels:
          excellent:      {description: "...", min: 9, max: 10}
          satisfactory:   {description: "...", min: 7, max: 8}
          unsatisfactory: {description: "...", min: 4, max: 6}
          poor:           {description: "...", min: 0, max: 3}
cross_course_rules:
  - id: X01
    description: Inference must be taught before the co-requisite lab uses it.
    item: LO04                    # an LO, material or assessment id in this package
    by_week: 5
```

Validation rules (enforced by the models):

- Ids are unique across `learning_outcomes`, `materials`, `assessments` and `rubrics`.
- Versions are strings. Quote them in YAML (`"2027.1"`), because an unquoted `2027.1` is read as a number.
- Every reference (`learning_outcomes`, `rubric`, `after`, `item`) points to an existing id.
- `placement`: `1 <= earliest_week <= latest_week <= course.weeks`.
- Rubric levels: `min <= max`; ranges do not overlap; for `percentage*` types values lie in
  0 to 100; `no_points` has no `min`/`max`; `points` and `percentage` (non-range) need
  `min == max`.
- Every LO has at least one assessment (the linter reports a gap; the model allows it so a
  draft can be saved).
- A rubric needs at least one criterion. An LO may have zero rubrics.

### 5.2 Instructor section overlay

```yaml
schema_version: 1
core: BIOS 700
core_version: "2027.1"
section: BIOS700-001
term: 2027-spring
instructors: [jdoe]               # user ids, not names; at least one
schedule:
  - week: 1
    items: [M01]
    custom:
      - {id: U01, title: Welcome video, kind: video, path: custom/welcome.mp4}
  - week: 2
    items: [A01]
custom_assessments:
  - {id: UA01, title: Reflection, kind: assignment, week: 3, weight: 0.0}
```

Terms are written from the `Season` enum in `patterns.py` (`spring`, `maymester`, `summer`
or `fall`), for example `2027-maymester`. Paths are
relative to the course folder; absolute paths and `..` are rejected.

Instructors may move core items between allowed weeks, add custom items (ids start with `U`)
and reorder within a week. They may not remove, rename or edit core items.

### 5.3 Merged section plan

`SectionPlan` lists each week's items with the source (`core` or `instructor`), the lock flag,
due dates computed from the term calendar, and the rubric and LO links. It is the single input
to the linter, syllabus generator, package builder and drift audit.

## 6. Linter rules

| Rule | Checks | Severity |
|---|---|---|
| Completeness | Every core LO, locked material and locked assessment appears in the plan exactly once; a core rubric that no planned assessment uses is a warning | error |
| Placement | Each core item sits inside its `earliest_week`/`latest_week` window and after its `after` items | error |
| Cross-course | `cross_course_rules` items are scheduled by `by_week`; rules from related courses are checked too | error |
| LO coverage | Every LO has at least one assessment with a rubric in the section plan | warning |
| Weights | Assessment weights sum to 1.0 (within 0.001) | error |
| Accreditation artifacts | Lists every item tagged `accreditation_artifact` with its week and LOs, for the harvest step | info |

`cms lint` exits with code 1 if any error is found.

## 7. Blackboard Ultra layout

Each section gets two top-level Course Content folders:

- **Core (do not edit)**: imported from the core package; one subfolder per week.
- **Instructor materials**: free for the instructor.

The drift audit snapshots each section (titles, folder, visibility, due dates, rubric
attachment) and compares it to the approved `SectionPlan`. Changes to locked items go to the
program manager as a report. Instructors can always edit in Ultra, so the audit is the
guardrail.

## 8. Curriculum database

Tables from `PromptDB.xlsx`: `Unit`, `Program`, `Course`, `CarolinaCore` (sheet CMW),
`Accreditor`, `ProgramLO`, `CourseLO`, `CourseDistinction`.

New tables: `Rubric`, `RubricCriterion`, `RubricLevel`, `User`, `Role`, `ProgramAssignment`,
`Section`, `CourseProgram` (program requires/lists course), `CourseLOProgramLO`,
`LOAccreditorRef`, `CourseCarolinaCore`, `CrossList`, `DiscrepancyFinding`.

Import rules for problems seen in the workbook:

- Each sheet has two title rows before the header; the header is the third row.
- Every learning outcome (school, department, program, course, accreditor) has a unique,
  stable id that is never reused. `CourseLO.ID` in the workbook holds the course's numeric ID,
  so the importer assigns `<course code>-LO<nn>` (for example `EPID 410-LO03`) in sheet order
  and keeps the course link in a separate column. The database enforces uniqueness.
- Course codes in the workbook sometimes use a non-breaking space (U+00A0) between the prefix
  and the number; the importer replaces it with a normal space and trims the value before it is
  checked against the course code pattern.
- `Units.ManagerCode` is blank for some units; import as null.
- `Courses.CMWIDs` and `Courses.Xlist` may hold several values in one cell; split them into
  link tables.
- Spelling errors are fixed in the source workbook before import ("Comunication" in
  Programs row 5 was corrected to "Communication"). The discrepancy check reports any other
  name that differs from the university's pages.
- There is no rubric sheet; rubrics come from core packages.

## 9. Phases

Each phase is a Jira epic. Phase 1 has detailed cards; later phases get cards when we reach
them.

| Epic | Outcome | Depends on |
|---|---|---|
| CMS-2 P0 Repo scaffold and plan | uv workspace, Makefile, CI-ready tests, this plan | none |
| CMS-3 P1 Core schema and linter | Schema models, BIOS 700 example, merge, linter, `cms` CLI | P0 |
| CMS-4 P2 Curriculum database | SQLite models, xlsx import, Dean and program reports, discrepancy check | P1 |
| CMS-5 P3 Web app | Login, roles, Dean user admin, overlay forms, program dashboards | P1, P2 |
| CMS-6 P4 Syllabus generator | Accessible .docx/.pdf syllabus per section with university statements | P1 |
| CMS-7 P5 Blackboard publishing | Spike on a sandbox course, Common Cartridge builder, Ultra adapter: import, rubrics, dates | P1 |
| CMS-8 P6 Audit and evidence | Drift audit; accreditation evidence harvest into the standard local folder | P5 |
| CMS-9 P7 More backends | `RedcapStorage`; `CanvasAdapter` | P2, P5 |

### Phase 1 cards

- CMS-1 Repository scaffold and implementation plan.
- CMS-10 Core schema models (`cms_core/schema.py`).
- CMS-11 Instructor overlay model (`cms_core/overlay.py`).
- CMS-12 YAML I/O and JSON Schema export (`cms_core/io.py`).
- CMS-13 BIOS 700 example core package and sample overlay (`examples/bios700/`).
- CMS-14 Merge engine (`cms_core/merge.py`).
- CMS-15 Linter: completeness rule.
- CMS-16 Linter: placement and cross-course rules.
- CMS-17 Linter: weights, LO coverage and accreditation artifact report.
- CMS-18 `cms` CLI (`schema export`, `merge`, `lint`).

## 10. Risks and open questions

- **Ultra UI changes** break Playwright selectors. Keep selectors in one module, prefer
  role and label locators, and run a smoke test on a sandbox course each term.
- **SSO and Duo** prevent unattended runs. All automation runs while a person is signed in.
- **Policy.** Confirm with USC that browser automation and scraping of sections we teach or
  manage is allowed.
- **Sandbox course.** The Dean will request a Blackboard Ultra sandbox (routine approval)
  before the P5 spike.
- **Common Cartridge limits.** The spike must confirm what Ultra keeps on import (folders,
  documents, assignments, dates, rubrics).
- **Student data (FERPA).** Harvested work and rosters stay in `data/`, never in Git or Jira.
- **Missing course LOs.** Most ASPH courses lack published LOs. The discrepancy report lists
  courses without LOs so program managers can collect them.
- **Hosting.** The web app runs on one machine; confirm with USC IT how program managers and
  instructors may reach it (campus network or VPN).
- **Hostile YAML files.** A YAML file with deeply nested aliases loads fast but makes the
  `LoadError` message very slow to build, because pydantic prints the input. This is unlikely
  while only people we know edit files locally. Revisit before the web app (P3) accepts
  uploads: add a file size limit and reject aliases in `load_core` and `load_overlay`.
