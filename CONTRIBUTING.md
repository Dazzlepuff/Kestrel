# Contributing

## From task to pull request

1. Open an issue using the task or bug template. Describe the outcome and how
   the team will know it is complete. Assign an owner before starting.
2. Update your local `main` and create a branch such as
   `feat/12-domain-lookup`, `fix/23-category-count`, or `docs/7-architecture`.
3. Keep changes focused on the issue. Include relevant documentation and
   validation results.
4. Push the branch and open a pull request against `main`. Fill out the
   template and use `Closes #12` to link the issue.
5. Request review from another teammate. Address feedback, squash and merge
   after approval, then delete the merged branch.

For incomplete work, open a draft pull request so teammates can see progress.
Agree on shared interfaces in the issue before changing another component's
inputs or outputs.

## Where work belongs

- Application logic: `src/kestrel/`, grouped by component.
- Dashboard: `src/kestrel/web/templates/` and `src/kestrel/web/static/`.
- Repeatable checks: `tests/`; document manual lab checks there too.
- Model exploration: `notebooks/`; reusable inference belongs in application code.
- Decisions and findings: `docs/`; keep original references in `Context/`.
- Small, shareable domain lists and synthetic examples: `data/`.

Never commit credentials, real traffic captures, runtime databases, or private
device records. Document dataset provenance and licensing before adding data.

## Validation

Until a test runner is selected, explain the manual or automated checks used
in each pull request. Do not report unrun checks as passing. Add setup and test
commands to the README when the first runnable application component lands.

## Suggested GitHub board

Create a project board with **Backlog**, **Ready**, **In progress**, **In review**,
and **Done**. Use the five phases in `docs/planning/README.md` as milestones.
Keep each issue small enough for one teammate to complete and review.

Repository settings are configured separately in GitHub. The team should enable
protection for `main` requiring a pull request and one approval. Add required
CI checks when executable code and a test runner are in place.
