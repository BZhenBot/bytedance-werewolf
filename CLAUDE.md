# Claude Code Project Rules

## Project

This repository is for an AI full-stack project.

The current project is a Werewolf multi-agent memory demo.

## Writing Workflow

When asked to write project documents, always produce structured markdown files under docs/.

Preferred document order:

1. Product spec
2. Technical architecture
3. Task breakdown
4. Agent team prompt
5. Acceptance criteria

## Architecture Preference

Frontend:

- React
- TypeScript
- Next.js
- Tailwind CSS
- shadcn/ui
- Recharts or ECharts

Backend:

- Python
- FastAPI
- Pydantic
- pytest
- JSON storage for MVP
- SQLite/PostgreSQL for later versions

## Writing Rules

- Be concrete.
- Avoid vague advice.
- Use tables for task breakdown.
- Every task must include:
  - owner
  - input
  - output
  - acceptance criteria
- Always separate P0, P1, and P2.
- For AI-agent systems, always include:
  - agent roles
  - memory strategy
  - prompt ownership
  - evaluation metrics
  - failure modes
  - logs and observability

## Do Not

- Do not over-engineer MVP.
- Do not make every step depend on LLM calls.
- Do not skip acceptance criteria.
- Do not write generic product language.
