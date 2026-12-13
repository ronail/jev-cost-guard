# SDLC Workflow — Roles, Skills, Acceptance Criteria

Standalone. Read top to bottom; nothing here depends on other docs.

**Model of the world:** one **orchestrator** (`default` profile) holds the plan,
transcript and verification. Every specialist step is a `delegate_task` call with
`profile=<name>`; the specialist runs as itself (its model, skills, credentials)
and returns a self-reported result the orchestrator must verify.

---

## Roles

| Profile | Owns | Never does |
|---|---|---|
| `default` (orchestrator) | Plan, sequencing, delegation, verification of every child claim, final report | Specialist work inline (docs, code, review, tests) |
| `product` | PRD, scope, user stories, priorities | Code, estimates in hours |
| `researcher` | Spikes, feasibility, source-grounded findings | Commit code |
| `planner` | Implementation plan (task-sized, file paths), progress tracking | Write code |
| `dev` | Implementation, branch, commits, PR | Merge or self-approve |
| `tester` | Test plan, test code, execution, evidence | Fix the bug it found |
| `reviewer` | Gate 1 spec compliance + Gate 2 code quality, verdict | Edit the code under review |
| `devops` | CI, deploy, env, secrets wiring, rollback | Change product scope |

---

## Steps

Each step: **Owner → Artifact → Skills → Acceptance criteria (AC) → Gate**.

### 0. Intake & routing
- **Owner:** `default`
- **Artifact:** one-paragraph problem statement + chosen route (profile list or `kanban create` for anything crossing restarts).
- **Skills:** `jev-skill-gate` (which skills this task actually needs — load nothing else), `jev-source-digest` (any external link), `jev-context-economy`.
- **AC:**
  - Problem stated in terms of observed behaviour, not proposed solution.
  - Every delegated task carries goal, file paths, constraints, output format. No child is expected to know this conversation.
  - If the work must survive a restart → kanban card, not a subagent.
- **Gate:** none — pass through.

### 1. Requirements
- **Owner:** `product` (skip for trivial/internal fixes; say so in one line)
- **Artifact:** PRD section — problem, non-goals, user-visible behaviour, edge cases, open questions.
- **Skills:** `superpowers:brainstorming`, `research-compare` (option matrix when >1 candidate), `jev-source-digest`.
- **AC:**
  - Problem, non-goals and success signal each present.
  - Every requirement is testable as written (no "fast", "clean", "robust").
  - Open questions are listed as questions, not silently decided.
- **Gate:** orchestrator verifies the PRD against the original request — scope creep and invented requirements are rejected here, not later.

### 2. Research spike (optional)
- **Owner:** `researcher`
- **Artifact:** findings with citations, "what we measured vs what we inferred", recommendation.
- **Skills:** `grounded-citations`, `jev-source-digest`, `jev-context-firewall` (do the bulk reading off the main context).
- **AC:**
  - Every factual claim has a source or is labelled as inference.
  - Version numbers / API shapes taken from live docs, not memory.
  - Ends with one recommendation and its cost.
- **Gate:** orchestrator spot-checks two claims. A spike that contradicts itself does not proceed.

### 3. Planning
- **Owner:** `planner`
- **Artifact:** implementation plan — ordered tasks, each with target file path, exact change, and its own verification command. Branch name declared.
- **Skills:** `superpowers:writing-plans`, `working-tree-change-triage`, `using-git-worktrees` (descriptive branch name, one worktree per feature).
- **AC:**
  - Each task is one sitting of work and names the file(s) it touches.
  - Each task has a runnable check (test, build, grep, or command) — not "looks right".
  - Plan states what is deliberately **not** built.
  - Branch name is descriptive; worktree path decided up front.
- **Gate:** orchestrator rejects any task whose check cannot be executed.

### 4. Implementation
- **Owner:** `dev` (one child per independent task; parallel only if file sets are disjoint)
- **Artifact:** commits on the feature branch, working tree clean of unrelated edits.
- **Skills:** `superpowers:executing-plans`, `ponytail` (smallest diff that works), `superpowers:systematic-debugging` (bug fixes — root cause, grep all callers), `superpowers:test-driven-development`, `jev-context-economy`, `jev-delegate-guard`.
- **AC:**
  - Scope matches the plan; no drive-by refactors, renames or reformats.
  - New code follows existing project conventions; dependencies added to the manifest if used.
  - The task's own check was actually run and its real output is quoted.
  - Bug fixes fix the class at the shared chokepoint, not the single reported caller.
- **Gate:** orchestrator re-runs the check itself. If it did not run, the task is not done — self-reports are not evidence.

### 5. Testing
- **Owner:** `tester`
- **Artifact:** test plan mapped 1:1 to requirements, plus execution evidence.
- **Skills:** `superpowers:test-driven-development`, `jev-test-output-triage` (failures only into context), `verification-before-completion`.
- **AC:**
  - Every requirement from step 1 has at least one test or an explicit "not covered because X".
  - Tests fail before the fix and pass after (or the diff shows why that cannot apply).
  - Full-suite run with exit code quoted, not summarised.
- **Gate:** any red test blocks step 6. No "expected failures".

### 6. Review — two stages
- **Owner:** `reviewer`, twice, in order
- **Artifact:** two verdicts.
- **Skills:** `superpowers:requesting-code-review`, `superpowers:receiving-code-review` (for the dev child handling feedback), `github-operations` for PR context, `jev-context-firewall` for large diffs.
- **AC:**
  - **Gate 1 (spec):** each plan task and PRD requirement is present, or the gap is named. Verdict: pass/fail with the failing item.
  - **Gate 2 (quality):** correctness, security, error handling, trust-boundary validation, no dead code, diff is minimal.
  - Reviewer states what it verified vs what it assumed. "LGTM" with no evidence is rejected.
  - Reviewer does not edit code and dev does not self-approve.
- **Gate:** both verdicts pass. Failures loop back to step 4 with the reviewer's exact finding.

### 7. Integration & PR
- **Owner:** `dev` opens, `default` verifies and reports
- **Artifact:** PR — title, body, linked issue, real CI status; clean branch synchronised with target.
- **Skills:** `github-operations`, `github-issue-to-pr`, `git-pr-hygiene-branch-sync` (when target tag advanced), `finishing-a-development-branch`, `working-tree-change-triage`.
- **AC:**
  - PR body: what changed, why, how it was verified, risk/rollback.
  - CI status reported as observed from CI, not inferred from a local run.
  - Branch rebased/resynced if target moved; no force-push to a shared branch without asking.
  - No secrets, `.env` files or credentials in the diff.
- **Gate:** orchestrator reports PR number, URL, open/mergeable, CI state. **PR creation is the last step of a development task** — nothing is "done" before it exists.

### 8. Deploy / release
- **Owner:** `devops`
- **Artifact:** deployment record — version, environment, migration steps, rollback command.
- **Skills:** `devops-platforms`, `github-actions-workflow-validity` (workflow edits), `free-hosting-selection` (new hosting choice), `terraform-oci` (infra).
- **AC:**
  - Rollback procedure written and executable before the deploy starts.
  - Secrets/config through the platform's store, never committed.
  - Post-deploy smoke check defined and run; real output quoted.
- **Gate:** smoke check passes or rollback executed and reported as such.

### 9. Operate & observe
- **Owner:** `devops` for the service, `default` for agent cost
- **Artifact:** analytics report; investigation record for any blocked task.
- **Skills:** `jev-analytics` (say "jev analytics"), `jev-prompt-budget-audit` (fixed prompt cost per toolset/skill), `kanban-task-investigator` (blocked cards — root cause, not retry), `session-librarian`.
- **AC:**
  - Blocked items get a named root cause and one of: fixed, descoped, or escalated — never silently retried.
  - Cost regressions traced to a specific toolset/skill, with the cut measured.
- **Gate:** none — continuous.

---

## Cross-cutting rules (apply to every step)

| Rule | Skill | Why |
|---|---|---|
| Load only the skills the turn needs | `jev-skill-gate` | The skills index is re-sent on every API call |
| Batch tool calls; grep before reading | `jev-context-economy` | Transcript bloat is the other half of cost |
| Bulk extraction in a child, digest in code | `jev-context-firewall` | Main context keeps only the verdict |
| Delegate only when cheaper than in-context | `jev-delegate-guard` | A subagent costs a whole fresh prompt |
| Smallest diff that works | `ponytail` | Unbuilt code has no bugs |
| Never claim done without running it | `verification-before-completion` | Self-reports are not evidence |
| Blocked → investigate root cause | `kanban-task-investigator` | Retries burn tokens and hide the bug |

---

## Escalation

- Specialist cannot complete a task → returns findings, does **not** close it. Orchestrator applies the transition.
- Same task fails review twice → orchestrator stops the loop, writes the root cause, and asks the user.
- Work must survive restart / cross agent boundaries → kanban card assigned to the owning profile; the dispatcher spawns it, review still runs at step 6.

---

## Skill → step matrix

| Skill | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| jev-skill-gate | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| jev-context-economy | ● | ○ | ○ | ○ | ● | ○ | ○ | ○ | ○ | ○ |
| jev-context-firewall | ○ | ○ | ● | ○ | ○ | ○ | ● | ○ | ○ | ○ |
| jev-delegate-guard | ● | ○ | ○ | ● | ● | ○ | ○ | ○ | ○ | ○ |
| jev-source-digest | ● | ● | ● | ○ | ○ | ○ | ○ | ○ | ○ | ○ |
| jev-test-output-triage | | | | | ○ | ● | ○ | ○ | ○ | ○ |
| jev-analytics / prompt-budget-audit | | | | | | | | | | ● |
| superpowers:brainstorming | | ● | | | | | | | | |
| superpowers:writing-plans | | | | ● | | | | | | |
| superpowers:executing-plans | | | | | ● | | | | | |
| superpowers:systematic-debugging | | | ○ | ○ | ● | ○ | ○ | | | ● |
| superpowers:test-driven-development | | | | ○ | ● | ● | | | | |
| requesting / receiving-code-review | | | | | ○ | | ● | | | |
| verification-before-completion | | | | | ● | ● | ● | ● | ● | ○ |
| ponytail | | | | ○ | ● | ○ | ○ | ● | ○ | ○ |
| using-git-worktrees / working-tree-change-triage | | | | ● | ● | | | ● | | |
| github-operations / issue-to-pr / branch-sync | | | | | ○ | | ○ | ● | ○ | |
| finishing-a-development-branch | | | | | | | | ● | | |
| devops-platforms / actions-validity / terraform | | | | | | | | | ● | ○ |
| kanban-task-investigator | ○ | | | | | | | | | ● |

● required ○ optional/as-needed
