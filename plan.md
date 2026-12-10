# ΖΞΟΝ implementation plan

## Approach
A single FastAPI service owns authentication, validation, object-level authorization, SQLAlchemy persistence, analytics, comments, and activity logs. A Next.js App Router client consumes `/api/v1` with JWT bearer tokens and renders responsive role-specific workspaces. SQLite is the zero-config default for local assessment runs; PostgreSQL is supported through `DATABASE_URL`.

## Design
Alternatives: Neo-brutalist control room (0.06); Soft SaaS canvas (0.08); **Midnight operations console (0.07)**.

- **Design movement:** editorial data-dense operations console.
- **Principles:** high-contrast hierarchy, fast scanning, restrained ornament, clear action states.
- **Color philosophy:** ink navy and graphite keep attention on work; electric violet and cyan mark focus and progress; warm amber flags risk.
- **Layout:** persistent left rail with a wide working canvas and offset metric cards rather than centered marketing blocks.
- **Signature elements:** violet hairline dividers, uppercase micro-labels, and monospaced IDs.
- **Interaction:** immediate feedback, safe destructive actions, filters that feel like control-room toggles.
- **Animation:** subtle 180ms lift/fade only for cards and menus; no distracting looping motion.
- **Typography:** Geist/Inter-like system sans with mono for IDs and timestamps.
- **Brand essence:** one control surface for teams shipping real work; precise, calm, accountable.
- **Voice:** “Ship the next clear move.” “Review is a handoff, not a black hole.”
- **Wordmark:** ΖΞΟΝ in a compact squared wordmark with a violet slash.
- **Signature color:** electric violet `#8b5cf6`.
