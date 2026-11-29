# AI Coding Agent Instructions

This file applies to the entire repository. All AI coding tools and agents working in this repository must follow it together with `CONTRIBUTING.md` and the documents under `docs/`.

## Project Context

- Four-person university course project.
- Enterprise Java backend: Java 21, Spring Boot, Spring Modulith.
- Vue 3 and TypeScript frontends.
- Independent enrollment hot path with Redis, Kafka and MySQL.
- Public GitHub repository.
- Work is task-driven. Do not invent week-based phases.
- Current source of truth:
  - `docs/development-plan.md`
  - `docs/engineering-collaboration-guide.md`
  - `docs/task-division-and-statistics.md`
  - `docs/dhu-reference-analysis.md`

## Required Behavior

- Read the relevant task, PR discussion and module documentation before changing code.
- Keep changes scoped to the requested task.
- Prefer existing repository patterns over new abstractions.
- Do not modify unrelated files.
- Do not fabricate tests, benchmark results, source citations or external API behavior.
- Run the relevant tests, lint and build commands before reporting completion.
- If tests cannot run, state exactly why and what remains unverified.
- Update documentation, migrations and API contracts when behavior changes.
- Preserve user changes and do not revert them without explicit instruction.
- Never commit directly to `main`.
- Never merge a PR autonomously.
- Never approve your own output.

## Human Accountability

- A human author remains responsible for every commit and PR.
- AI-generated code must be understandable and reviewable by the author.
- AI review is additional evidence only and cannot replace human review.
- Material AI assistance must be disclosed in the PR template.

## Sensitive Data

Never send, print, commit or expose:

- Passwords, API keys, tokens, cookies, private keys or `.env` values.
- Student or teacher personal data.
- Grades, personal timetables, identity numbers or contact details.
- Non-public database dumps, authenticated page captures or internal service logs.
- Any data that is not necessary for the task.

Use public sources or synthetic and redacted test data. For data import work, preserve source URL, fetch time, content hash and parser version.

## Data Acquisition Boundaries

- Do not automate unified identity authentication.
- Do not read credentials or browser session stores.
- Do not execute enrollment, withdrawal or confirmation actions on a real school system.
- Public data collection must be read-only and respect access rules.
- User-authorized public query exports must be stored outside Git when they contain non-public data.

## Engineering Rules

- Java code uses Java 21 and the project formatter.
- Database changes require Flyway migrations.
- New API behavior must keep OpenAPI and tests synchronized.
- Hot-path writes must document idempotency and concurrency control.
- No `GET + SET` capacity updates.
- No hidden cross-module table access.
- No secrets or personal data in logs.
- No unlicensed third-party code.
- Keep PRs small. Ask before expanding a task substantially.
- A large task may be implemented in one AI session, but split delivery into reviewable stacked PRs when possible.
- Do not artificially split atomic changes or count generated/lockfile noise as business logic.

## AI Output Checklist

Before reporting an AI-assisted change as complete, verify:

- The implementation matches the Issue and acceptance criteria.
- APIs, versions and dependencies are real and compatible.
- Tests assert behavior independently of the implementation.
- Error, permission, retry and rollback paths are covered.
- No new telemetry or external service is added without approval.
- No sensitive data or secrets are present.
- The change does not silently alter unrelated modules.

## Repository Commands

Build and test commands will be added after the project scaffold is created. Until then:

- Do not invent Maven modules or frontend packages.
- Document proposed commands before making them project-wide standards.

## Completion Report

The final report for an AI-assisted task must include:

- Changed files and purpose.
- Tests or checks executed.
- Tests not executed and why.
- Risks, follow-ups and known limitations.
- AI tool and impact scope when disclosure is required.
