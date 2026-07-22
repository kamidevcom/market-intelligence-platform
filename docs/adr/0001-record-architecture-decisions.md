# ADR-0001: Record Architecture Decisions

**Status:** Accepted
**Date:** 2026-07-22

## Context

Significant product and architecture decisions were made during the initial product-definition phase. Without a written record, future development (human or AI-assisted) can drift away from the original vision without noticing.

## Decision

We record every significant architectural and product decision as an Architecture Decision Record (ADR) in `docs/adr/`, using this lightweight format: Context, Decision, Consequences.

## Consequences

- Decisions made in conversation are preserved and citable.
- A proposed change that conflicts with an accepted ADR must be flagged explicitly and, if adopted, recorded as a new ADR superseding the old one.
