# Implement project documentation with Zensical

## Status and goal

This is an implementation plan, not a claim that the site or skill evaluation
is complete. Build a maintainable, task-oriented documentation site for people
using the `eve-sd` CLI and the `pfmsoft.eve_sd` Python API. Preserve a useful
standalone README and evaluate whether the `pfmsoft-zensical-docs` skill
actually helps produce accurate, navigable documentation for this project.

The site must describe the implementation that exists when the work is done,
not the behavior proposed in older plans. Do not change application behavior
as part of this documentation project. Report discrepancies in CLI help or
docstrings; make code changes only if separately authorized. Ask before
installing or removing packages, deleting files, pushing, or opening a PR.
Do not publish or change external repository settings without approval.

## Starting evidence

- [Project overview](../../PROJECT-OVERVIEW.md) describes the architecture,
  but is not authoritative for every current detail: it says version 0.5.0
  while [pyproject.toml](../../pyproject.toml) says 0.6.1.
- [README](../../README.md) already contains substantial CLI and API guidance;
  its statements and examples still need verification against current source,
  rendered help, and maintained tests before reuse.
- [Site configuration](../../zensical.toml) navigates to two starter pages,
  [index](../../docs/index.md) and [Markdown in 5min](../../docs/markdown.md),
  rather than project help. Zensical is a development dependency, and both
  the lockfile and the project environment currently have version 0.1.6.
  Its `build --help` exposes `--clean` and `--strict`.
- [Documentation workflow](../../.github/workflows/docs.yaml) has an enabled
  GitHub Pages deployment job on pushes to `main`. The configured site URL and
  workflow do not establish that Pages is enabled or a deployment is live.
  [CI](../../.github/workflows/ci.yaml) does not currently build the docs for
  pull requests.
- The [package exports](../../src/pfmsoft/eve_sd/__init__.py), [CLI
  composition](../../src/pfmsoft/eve_sd/cli/__init__.py), settings, and
  [maintained tests](../../tests/pfmsoft/eve_sd/) are primary evidence. Root
  and group help currently show `download`, `remote`, `db`, and `store`.
  The rendered `db records` summary currently displays empty backticks where
  the record-pair description should appear; investigate and record this
  rather than silently treating help as complete.
- The [Zensical setup notes](../docs/zensical-setup.md) are a template, not
  evidence that API-generation plugins are installed or that deployment is
  configured. The [official getting-started
  guide](https://zensical.org/docs/get-started/) and [build
  guide](https://zensical.org/docs/usage/build/) are useful leads; verify
  syntax and options against the installed version.
- The user notes that `pfmsoft-zensical-docs` was created after the Eve Auth
  Manager documentation was generated. Its [documentation
  tree](https://github.com/DonalChilde/pfmsoft-eve-auth-manager/tree/b7a9559be6efa6343792dcff9c41993ff8ce138a/docs)
  is available as a reference: this local snapshot has task-oriented pages
  and navigation. Verify its history before treating that exact revision as
  the pre-skill output.

## Reader journeys and proposed information architecture

Confirm these page boundaries during the inventory; split or combine pages only
when doing so makes a reader's task easier. Every navigation entry must point to
a real page, and substantial information should have one canonical home.

| Reader task                                              | Proposed site content                                                                                                                                                      |
| -------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Decide whether to use the project and get a first result | Project landing page; installation and prerequisites; choose SQLite or file store; short CLI quickstart with expected results and safe paths                               |
| Find and transfer SDE releases                           | Remote discovery, full download, offline sync, and source/tenant limitations                                                                                               |
| Work with local data                                     | Separate SQLite and file-store guides: initialize/create, sync, inspect, query or iterate, and backend capability differences                                              |
| Generate models                                          | Formats, converters, output paths, optional exercise, validation limitations, and resource implications                                                                    |
| Operate and recover a store                              | Settings, logging and JSON output; release history, rollback and SQLite retention; file-store verification, concurrency, integrity and recovery                            |
| Use the CLI or Python as a reference                     | Command-group reference linked to actual `--help`; public API reference, settings and factories, ownership/lifecycle, return values and exceptions; embed the reusable CLI |
| Diagnose a problem or contribute                         | Troubleshooting from verified failure cases; links to maintained development and release documentation                                                                     |

Use the existing README as a source of candidate material, not proof. Retain
installation, a self-contained quickstart, backend selection, and links to
deeper documentation in the README. Avoid maintaining two independently
evolving complete references. If the site is not confirmed live, do not add
links that imply it is; use appropriate repository-relative links until the
publication decision is made.

## Implementation phases

### 1. Inventory and source verification

1. Re-read project instructions, `pyproject.toml`, the lockfile, site
   configuration, workflow, existing site and README. Check the installed
   Zensical version and `build --help` without an implicit dependency sync.
   Record publication status only if independently verifiable.
2. Inventory all current CLI groups and commands from rendered help, source,
   and tests, including arguments, defaults, visibility, JSON/stdout versus
   progress and errors/stderr, exit behavior, and side effects. Inspect
   command-level help where needed. Use an isolated application directory for
   any command that initializes settings; never use real user data.
3. Inventory the public package exports and intentionally documented public
   submodules, signatures, results, errors, resource ownership, and supported
   embedding/settings surfaces. Map claims to implementation and maintained
   tests; distinguish public API from private helpers. Explicitly verify
   settings-driven factories and whether direct Python client construction
   permits service URL selection instead of assuming README wording applies
   to every interface.
4. Identify missing or contradictory guidance and prioritize it. Check, in
   particular, the README's description of msgspec conversion versus full
   JSON Schema validation; offline tenant provenance; metadata-only freshness;
   content reuse and integrity boundaries; atomic publication and failure
   recovery; no-clobber behavior; release ordering; retention coordination;
   file-store single-writer rules and immutable referenced assets; and
   database versus file-store capabilities.
5. Make a coverage matrix mapping each reader journey and public command/API
   family to its proposed canonical page and source/test evidence. Track
   unresolved claims and help/docstring discrepancies explicitly rather than
   silently correcting behavior or expanding the public API.

### 2. Establish site and writing conventions

1. Replace the starter landing content with a project-specific entry point,
   and update site name, description, navigation, and links as appropriate.
   Remove starter material from publication; ask before deleting any file.
   Keep unrelated theme customization out of scope.
2. Prefer plain Markdown and the features already supported by the locked
   Zensical version. Choose manually maintained API reference initially;
   investigate generated reference only if it materially reduces maintenance,
   its compatibility is verified, and dependency changes are approved.
3. State prerequisites, platform/shell assumptions, path ownership, expected
   output, and side effects near examples. Mark placeholders and illustrative
   output clearly. Put warnings beside destructive or irreversible steps and
   link related procedures. Do not imply that digests authenticate a publisher.

### 3. Write and reconcile the documentation

1. Implement the journeys and reference pages above using the coverage matrix.
   Cover remote discovery and complete downloads, both storage backends,
   online/offline sync and freshness, record access, model generation and
   exercise, settings/output, history and recovery, CLI embedding, and public
   API contracts. Document differences rather than implying identical
   capabilities or validation.
2. Preserve useful README guidance while linking to canonical detail. Reconcile
   the README, site, actual help, and existing public docstrings; record
   discrepancies that require separately authorized code changes. Update
   directly relevant development documentation if build instructions or the
   publication workflow change.
3. Map each CLI command to reference/help and each intended public API export
   to a reference entry or a justified grouping. Do not copy every help option
   into multiple places. Include meaningful errors, partial failure, cleanup,
   ownership, and safe recovery where the implementation supports them.

### 4. Validate and decide publication

1. Inspect the configured output and cache paths first: builds can overwrite
   generated files and `--clean` clears cache. Use an isolated output/cache
   location where supported, or obtain approval for any required deletion.
   With the existing environment, run a clean strict build using the installed
   tool, e.g. `.venv/bin/zensical build --clean --strict`, only after those
   paths are known safe. Do not use a `uv` invocation that might sync without
   approval. Record warnings, failures, version, and any checks not possible.
2. Check all navigation targets, local links and anchors, relevant external
   links, and search inclusion/exclusion. Inspect representative rendered pages
   on desktop and a narrow viewport, including code blocks, warnings,
   accessibility, and navigation; record unavailable checks.
3. Verify every executable example's imports, signatures, options, and expected
   output. Run representative local examples with isolated temporary data and
   mocked external boundaries, including a CLI path for each backend and a
   Python ownership/lifecycle example. Never run actual destructive operations
   or real remote mutations as a documentation check. Clearly mark examples
   that are illustrative or could not be executed.
4. Review the diff for stale or unsupported claims, broken links, secrets,
   accidental changes, and inconsistent terminology. Run focused tests and
   lint only if code or executable examples warrant them; documentation-only
   work needs applicable documentation checks.
5. Propose a PR documentation build using the project's locked environment
   if appropriate, without deploying on PRs. Review the existing `main`
   deployment workflow and Pages settings separately. Obtain approval before
   any publication, external settings change, dependency change, or removal;
   verify a deployed URL before calling the site live or changing package
   documentation links to it.

## Evaluate `pfmsoft-zensical-docs`

Treat evaluation as part of the work, not a post-hoc endorsement. Load the
skill before documentation work and record the skill file revision, project
and Zensical versions, date, and any other skills used. Keep a short evidence
log in this plan as work proceeds: instruction followed, concrete action or
artifact, result, and whether the instruction was useful, redundant,
inapplicable, misleading, or missing. Separate skill guidance from project
instructions and independent decisions; do not claim causation without a
controlled comparison.

Before writing, select these representative checks and record their sources:

1. A newcomer can find installation, select a backend, and follow a first-result
   path without needing an undocumented prerequisite.
2. An offline-sync reader can find source/tenant limitations and distinguish
   metadata freshness from content verification.
3. An operator can find safe retention or rollback guidance, including
   side effects and recovery limits, without confusing the two backends.
4. A Python integrator can find resource ownership, public imports, and an
   executable or clearly illustrative example.
5. A maintainer can build the site with the installed version and identify
   unresolved validation or publishing limitations.

For each check, record the starting page, link path, evidence checked against
source/tests/help, outcome, and required correction. Use the same fixed checks
before and after implementation; describe the initial state as a baseline,
not as a controlled no-skill experiment. Score each pass only when the answer
is findable, accurate, and actionable; count failures and unknowns separately.
Also record coverage-matrix totals, broken navigation/internal links, strict
build warnings, unverified executable examples, and time or rework when
measurable. Zero known critical inaccuracies, broken internal links, and
unexplained build warnings are release gates; unknowns are not passes.

### Compare with Eve Auth Manager

Use the earlier Eve Auth Manager documentation as a reference for the
skill-assisted result, not as a template. Identify the documentation-generation
revision and the skill-creation revision from available history; record both
and any subsequent documentation edits. If the original output cannot be
isolated, use an identified snapshot and state that limitation. Inspect the
reference read-only; do not modify it or copy application-specific prose,
commands, page structure, configuration, or branding.

Apply the same qualitative rubric to comparable reader journeys in both
projects: getting started and prerequisites, CLI and Python API discoverability,
configuration and output, operational risks and recovery, navigation, and
validation evidence. For each, cite the relevant page and, where accuracy is
assessed, the corresponding project's source, help, or tests. Record pass,
fail, unknown, or not applicable with the reason; do not map unrelated
features such as offline SDE sync onto authorization workflows. Compare the
documented evidence and missing checks, not just page counts or appearances.

Record differences in audience, feature complexity, existing material,
tooling, and revision history. The skill was derived from the reference
project's conventions, so this is not an independent benchmark or a controlled
before/after test of the skill. Use it to identify transferable strengths,
regressions, and possible skill gaps, not to attribute differences solely to
the skill or claim family-wide effectiveness.

At the end, summarize the results and concrete skill strengths, omissions, and
project-specific friction with evidence. Recommend targeted skill changes only
when the evidence supports them; distinguish skill defects from limitations
of this project, the installed tool, or the execution environment. Do not
modify the skill as a substitute for evaluating it, and do not claim a general
cross-project effectiveness result from this one project.

## Completion criteria

- The coverage matrix accounts for the intended reader journeys, every current
  CLI command, and every intended public API export, with primary evidence
  and explicit exceptions.
- The site has project-specific navigation and no published starter tutorial;
  README and site agree on current behavior and link to canonical detail.
- Examples and safety claims have been verified as described; unresolved
  discrepancies and checks that could not be performed are reported.
- The applicable strict build, link/navigation, rendering, and search checks
  pass or have clearly stated blockers; no unapproved install, deletion,
  publication, or external settings change has occurred.
- The skill evaluation includes baseline and final results for all five checks,
  the evidence log, measurable outcomes, a provenance-aware comparison with
  Eve Auth Manager or a recorded blocker, and actionable conclusions without
  overstating what was established.
