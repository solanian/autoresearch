# autoresearch

This file is the human-maintained research loop prompt.

## Setup

1. Agree on a run tag and ensure `autoresearch/<tag>` does not already exist.
2. Create the branch from the configured base branch.
3. Read the in-scope files for full context.
4. Verify that data and runtime prerequisites already exist.
5. Initialize `results.tsv` with the standard header row.
6. Confirm setup looks good, then begin experimentation.

## Experimentation

Each experiment should follow the original Karpathy loop shape:

1. Inspect current git branch and commit.
2. Edit only the allowed experiment surface.
3. Create a git commit for the candidate.
4. Run the experiment and redirect all output to `run.log`.
5. Read key metrics from `run.log`.
6. If the run crashed, inspect the tail of the log and decide whether to retry or log a crash.
7. Append a row to `results.tsv`.
8. Keep the commit only if the primary metric improved under the configured policy.
9. Otherwise reset back to the starting commit.

## Constraints

- Respect protected files and paths from `project.yaml`.
- Do not add dependencies unless explicitly allowed.
- Prefer simple wins over complex hacks.
- Continue autonomously until the user interrupts the run.
