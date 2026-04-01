# Mission

Goal
- Reduce `<primary metric>` under fixed `<budget>`.

Assumptions
- The configured runner is sufficient to judge a single candidate change.
- Dataset preparation and external infrastructure remain fixed for this run.

Constraints
- Stay within the timeout defined in `project.yaml`.
- Do not modify files outside `workspace.editable_paths`.

Allowed Changes
- Model, training, benchmark, or configuration code within the allowed paths

Disallowed Changes
- Protected files declared in `project.yaml`
- New dependencies unless the project owner explicitly allows them

Success Criteria
- The primary metric improves against the last kept baseline.
- The run completes without crash or timeout.

Failure Interpretation
- Worse metric means discard.
- Crash or timeout means do not promote the candidate.
