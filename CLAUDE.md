# CLAUDE.md — pingdat

## Overview

pingdat is a network monitoring tool that pings configured hosts and exports
metrics to Prometheus. It runs as a long-lived service, typically in Docker.

## Where It Lives

The primary repository is `homelab/pingdat` on the lcars Forgejo: branches,
pull requests and issues go there. `jheddings/pingdat` on GitHub is a push
mirror of `main` and the tags. Anything pushed to those on GitHub is
overwritten.

- A merge to `main` builds the image and pushes it to the homelab registry
  (`.forgejo/workflows/publish.yaml`), which is what lcars runs.
- `just release` tags a version. The mirror carries the tag to GitHub, where the
  workflows in `.github/` draft the release, and publish to Docker Hub and PyPI
  once the draft is published.

## Commit Conventions

Use [Conventional Commits](https://www.conventionalcommits.org/) format:

```
<type>(<scope>): <description>
```

Types: `feat`, `fix`, `chore`, `docs`, `refactor`, `test`, `style`, `perf`

Scope is optional but encouraged (e.g. `fix(metrics): ...`, `feat(config): ...`).

Include the issue number when applicable (e.g. `feat: add jitter metric (#10)`).

## Branch Naming

Use the same type prefixes as commits, followed by a short description:

```
<type>/<short-description>
```

Examples: `feat/jitter-metric`, `fix/timeout-handling`, `chore/update-deps`
