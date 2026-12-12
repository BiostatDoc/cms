# CMS Specification

What the Curriculum Management System (CMS) must do, for the Arnold School of Public Health
(ASPH), University of South Carolina.

This file records the requirements. [ImplementationPlan.md](ImplementationPlan.md) records how we
build them. Keep both in step (see section 9).

- Origin: rebuilt from the original request, `Specification.docx`, and the table layout in
  `background/PromptDB.xlsx`. Both are kept outside the repo, in `c:/Users/James/codespec/old-cms`.
- Requirement ids (`R-xx`) are stable. Never renumber or reuse one. Retire a requirement by
  marking it *Dropped*.

## 1. Purpose

Give the school a core set of tools to manage curricula, courses and course materials. There are
two tool sets. They may share one interface or be separate.

1. **LMS tools** move materials (files and folders) from a local repository to the learning
   management system (LMS) and keep each course section aligned with its curriculum.
2. **Curriculum tools** manage the information behind the curricula: units, programs, courses,
   learning outcomes and related records.

Only high-level users may reach the curriculum tools.

## 2. Users

| Level | Role | Scope |
|---|---|---|
| Highest | Curriculum manager (Dean level, school-wide) | Everything, all reports |
| Middle | Program manager | Own programs |
| Lower | Instructor | Own sections |

- R-01: Tools are aimed at these three levels, and access follows the level.
- R-02: Dean-level users can access any information and generate any report.
- R-03: Program managers can access information and generate reports for their programs.
- R-04: Instructors work only on their own sections.

The permission matrix is in section 2 of the implementation plan.

## 3. Constraints

- R-05: Build mainly in Python, using browser automation with Playwright.
- R-06: R may be used for other tools, such as generating course materials with Quarto (or plain
  markdown).
- R-07: Generated .docx and .pdf files must pass the LMS automated accessibility reviewers.
- R-08: The university does not allow API access to the LMS settings. Automation must work
  through the browser.
- R-09: Each tool has its own implementation, tracked as separate steps in Jira.
- R-10: Alternative software tools are open for discussion.

## 4. Curriculum tools

### 4.1 Data to keep

The database holds the tables laid out in `PromptDB.xlsx`:

| Sheet | Content |
|---|---|
| Units | Academic departments and centers of the school |
| Programs | Academic programs (certificates, minors, degrees) |
| Courses | Academic courses under school responsibility |
| CMW | Carolina Core designations (apply to some courses) |
| Accreditors | Accreditors tied to the university, school, departments, centers or programs |
| ProgramLO | Program-level learning outcomes |
| CourseLO | Course-level learning outcomes |
| CourseDist | University course-level distinctions |

- R-11: Store all of the tables above.
- R-12: Add a maintained set of rubrics, one or more for each learning outcome. The workbook has
  no rubric sheet.
- R-13: Manage every accreditor that oversees one or more programs.
- R-14: Manage learning outcomes at school, department, program and course level.
- R-15: Course-level learning outcomes are mostly missing. The university once published them for
  each course, but that site is nearly empty for ASPH courses, and instructors rarely include
  them in syllabi. Where published outcomes exist, copy them into the database.
- R-16: Link outcomes across levels. A program may require a course and impose a program-level
  outcome. An accreditor (for example the Council on Education for Public Health) may impose
  accreditation-level outcomes that the curriculum manager or Associate Dean of Curriculum
  assigns to certain courses.

### 4.2 Storage

- R-17: The database may live in REDCap or in local files, whichever is easiest and most robust.
  The choice should be an option.

## 5. LMS tools

### 5.1 Layering

- R-18: The core logic layer is LMS-agnostic. Assignment generation, rubric scoring, roster
  matching and file renaming are independent of any one LMS.
- R-19: The core layer reads and writes standardized local folders and CSV files.
- R-20: A separate adapter layer talks to the LMS. The first adapter is for Blackboard Ultra. A
  Canvas adapter follows later.
- R-21: The adapter is swappable. Changing LMS means changing only the adapter (for example
  `BlackboardAdapter`).

### 5.2 Inheritance with guardrails

- R-22: The curriculum manager supplies each course as a read-only *core package* in structured
  data (YAML or JSON).
- R-23: Each instructor gets a lightweight configuration file and a content folder, the
  *section overlay*, to add, reorder and customize material. That material may come from the
  curriculum manager or from the instructor's own collection.
- R-24: The overlay holds custom lectures, supplementary readings, the pacing schedule and extra
  assignments or requirements.
- R-25: Instructors may place core items in any week they prefer, provided every core item stays
  present and satisfies its placement restrictions.
- R-26: Copy-paste is not the model. The curriculum manager imposes standardized rubrics on
  standardized requirements, using standardized materials within a standardized time frame, all
  based on the course's place in its curricula.
- R-27: The core format is human readable, holds metadata (outcome tags, rubric weights and so
  on) and is easy to validate in Python.
- R-28: Instructors need not edit text or YAML. Offer a form-based interface for specifying a
  section.

### 5.3 Linter

R-29: Before the term starts, a linter checks that the merged course is acceptable, so
instructors cannot break accreditation rules or delay prerequisites that downstream or
co-occurring courses need. It has three checks:

- R-29a **Completeness.** 100% of core learning outcomes, required materials and locked rubrics
  are still mapped into the instructor's schedule.
- R-29b **Sequencing and prerequisites.** Timing rules for cross-course dependencies hold. Example:
  learning outcome 4 must be scheduled on or before week 5, so students have seen it before the
  co-requisite lab needs it.
- R-29c **Accreditation artifact tagging.** Flag the assignments that must be exported at the end
  of the term as student performance samples for accreditation review.

### 5.4 Publishing and enforcement

- R-30: A program manager can generate and publish a framework to the LMS for every section of
  every course offered. Alternatively, the manager sets the restrictions and requirements and
  each instructor fills in the optional and instructor-specific parts.
- R-31: Either way, the program manager can ensure requirements are met: an instructor cannot
  alter a locked assignment or move an item outside its locked time window.
- R-32: Instructors can still easily change material on their own LMS site, especially material
  not tied to learning outcomes. The course content could show a locked folder next to an
  editable instructor folder, if the LMS allows it.
- R-33: Learning outcomes in the course database can be transferred to rubrics in Blackboard
  Ultra.

### 5.5 Cross-section tools

- R-34: Curriculum managers can scrape materials across many sections and courses on the LMS.
  This may run as automated exports on a date and time, or by enrolling the curriculum manager
  as an instructor-level member of each section.
- R-35: **Syllabus generator.** Merge the locked core text with the instructor's schedule to
  produce a compliant .docx and .pdf for each term, including the university-required
  statements. Suggested tools: Python with Jinja2 and Pandoc.
- R-36: **Accreditation evidence harvest.** A Python script pulls the tagged core assignment
  submissions and rubric scores from all sections into one standardized audit folder.

## 6. Core schema

The core schema was the suggested starting point. The reference example is BIOS 700,
*Introduction to Biostatistics*.

### 6.1 Reference learning outcomes

| Id | Name | Outcome |
|---|---|---|
| LO 01 | Data classification | Identify variable types and measurement scales (nominal, ordinal, discrete, continuous). |
| LO 02 | Data summarization | Calculate appropriate summary statistics and build appropriate tables and visualizations. |
| LO 03 | Probability and distributions | Explain random variables, probability models, and common discrete and continuous distributions used in health sciences. |
| LO 04 | Statistical inference | Construct and interpret confidence intervals and perform hypothesis tests to generalize from samples to populations. |
| LO 05 | Test selection | Select and run appropriate methods (such as t-tests, chi-square tests, linear regression, logistic regression) based on the research question and data structure. |
| LO 06 | Software and reproducible analysis | Write statistical software code to manage data, execute analyses, and verify model assumptions using methods that ensure reproducibility. |
| LO 07 | Scientific communication | Interpret statistical output accurately, evaluate biostatistical claims, and write technically sound scientific reports. |

- R-37: Each outcome lists its associated learning materials and its associated evaluation.
- R-38: Each learning outcome is tied to at least one assessment.
- R-39: Each assessment has a related rubric.

### 6.2 Rubrics

At a minimum a rubric has:

- R-40: A **type**: percentage, percentage range, points, points range, or no points.
- R-41: **Criteria**: the items used to judge student performance on one learning outcome.
- R-42: For each criterion, a description of what earns **Excellent**, **Satisfactory**,
  **Unsatisfactory** and **Poor**, and how the criterion aligns with the goals of the course.
- R-43: A point range, or a proportion or percentage range, for each description.

## 7. Open points from the original request

These were raised as questions. The implementation plan answers them in section 3
(Decisions): separate packages with one web app, SQLite first with REDCap later, and web forms
with YAML kept for power users.

- Whether the curriculum and LMS tools share one interface or stay separate.
- Whether REDCap or local files is the better database (R-17).
- Whether instructors accept YAML or need forms (R-28).
- Which alternative tools are worth considering (R-10).

## 8. Status

| Area | Requirements | State |
|---|---|---|
| Core schema, overlay, YAML I/O, merge | R-22 to R-27, R-37 to R-43 | Built (`cms_core`) |
| Linter and `cms` CLI | R-29a to R-29c | Built (`cms_core`) |
| Curriculum database and reports | R-11 to R-17 | Not started (`cms_curriculum`) |
| Web forms and roles | R-01 to R-04, R-28 | Not started (`cms_web`) |
| Syllabus generator | R-35 | Not started |
| Blackboard publishing and drift audit | R-20, R-21, R-30 to R-34 | Not started (`cms_lms`) |
| Evidence harvest | R-36 | Not started |

Update this table when a phase of the implementation plan finishes.

## 9. Maintaining this document

- Update this file in the same pull request as any change that adds, changes, drops or finishes
  a requirement.
- When the plan departs from a requirement, say so here and give the reason.
- When the user changes a requirement, record the new text and keep the old id.
- Keep [ImplementationPlan.md](ImplementationPlan.md) consistent with this file.
