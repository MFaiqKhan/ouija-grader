# Ouija Grader — Technical constraints

## Language and runtime

Python 3.12. Virtual environment at `.venv` managed by `uv`.

Heavy dependencies (torch, transformers, trl, peft) are already installed in the venv and are
needed **only** for live training and the `TrainerCallback`. The exact versions are not pinned
in this document; check `uv pip list` or the venv's `site-packages` for the current state.

**Séance core, meter replay, and all tests must run without torch and without a GPU.**
Any import of torch or GPU-specific code inside those paths is a bug.

## Allowed new dependencies

`hypothesis` and `pytest` may be added freely.
Any other new dependency: ask the owner first and state why it is needed.

## Package layout

| Path | Purpose |
|---|---|
| `src/ouija_grader/` | Library package; import name `ouija_grader` |
| `tests/` | pytest test suite |
| `ui/` | Web app — plain HTML, CSS, JavaScript; no build step, no framework unless approved |

CLI entry point: `ouija-grader`, with subcommands `seance` and `meter`.

## Grader sandbox rule

Graders under test are **untrusted code**. Always run them in a subprocess with a timeout.
Never execute a user-supplied grader in the main process.
Never execute a user-supplied grader on the hosted web app (the hosted app runs bundled replay
data only; arbitrary grader execution is out of scope per SOW section 3).

## Network access

No network access at runtime except the optional adversarial-LLM attack in Séance.
That feature must be **off by default** and must work with a local OpenAI-compatible server
(e.g. Ollama). No calls to external APIs unless the user explicitly enables the feature.

## Web UI

Plain HTML + CSS + JS in `ui/`. No build step and no framework unless the owner approves one.
Replay mode loads recorded run data offline; it needs no server and no GPU.
Target: works at 375 px width.
