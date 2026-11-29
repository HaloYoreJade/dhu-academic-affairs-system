# GitHub Copilot Instructions

Follow `AGENTS.md`, `CONTRIBUTING.md` and `docs/engineering-collaboration-guide.md`.

Key constraints:

- Public repository: never generate or suggest secrets, personal data or authenticated school data.
- Do not invent dependencies, APIs, test results or university rules.
- Keep code scoped to the current issue and existing architecture.
- Do not propose direct changes to `main`, autonomous merges or self-approval.
- For Java, use Java 21, Spring Boot and Flyway patterns defined by the repository.
- For frontend, use Vue 3, TypeScript and the shared request/error model.
- For enrollment work, explain idempotency, concurrency control, compensation and failure behavior.
- For data import work, preserve provenance, validation, idempotency and human review.
- Mark material AI-assisted changes in the PR template.
