# Project Setup from Template

## Instructions

A new project from this template is usually created through github, using this project template to create a new repository.

Ensure github project settings are correct, check

- branch rules - restrict main and dev to update only through PRs, restrict main squashing.
- Set branch rules for PR-only updates to `dev` and `main`; see
  [workflow.md](workflow.md) for the complete workflow and protection settings.
- Require the `CI / checks` workflow check after it has run at least once.

### Edits

- Populate `PROJECT-OVERVIEW.md` with the project description, repository URL,
  architecture, key dependencies, and project-specific commands and entry point.
- Review `AGENTS.md` and adapt the general instructions if the project needs
  different conventions.
- Rename src and test package directories
- Fix directory references in .vscode/settings.json
- fix project name and directory references in pyproject.toml
- fix project references in `__init__.py`
- Optional do zensical setup, including generating a `zensical.toml`
- Optional do pypi setup
