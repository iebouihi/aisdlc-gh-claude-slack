# Automation setup

GitHub Actions run the workflow without anyone prompting Claude:

| Workflow | When | What |
|---|---|---|
| `refine-kickoff.yml` | An issue gets `needs-refinement` | Claude reads it, opens a thread in `#claude-app` with questions, labels it `in-refinement` |
| `refine-sync.yml` | Every 10 min (or *Run workflow*) | Claude reads new replies: asks follow-ups, posts the 📋 proposal; after approval writes back the issue and opens the living spec PR (announced in Slack); nudges / marks `blocked`. Then hands Slack remarks mentioning @Claude on open design PRs to the designer (needs `actions: write` to start `design-agent.yml`) |
| `tests.yml` | Push to automation, skills or config | Offline tests of the whole loop |
| `design-agent.yml` | A person adds `design` (or `skip-design`) to a `ready-for-design` issue; or the sync job, for Slack review remarks | The designer agent writes the technical spec, the HTML mockup and the technical decisions in `design/` and opens a PR, announced in Slack with a mockup link (`skip-design`: straight to `ready-for-dev`) |
| `dev-agent.yml` | A person adds `implement` to a `ready-for-dev` issue | The developer agent (Claude Code GitHub Action) implements it in `app/` and opens a PR, announced in Slack; then calls `test-agent.yml` |
| `test-agent.yml` | Called when a developer or fix PR opens; or a person adds `test` / `qa-approved` | The tester agent writes Playwright tests per AC, runs the regression suite, explores and posts a report (issue, PR, Slack) with the `QA` commit status; `qa-approved` sets it to success |
| `bug-flow.yml` | `need-fix` / `fix-approved` on a bug (type Bug or `bug` label) | Investigator posts the root-cause report (Slack: status only); after validation the developer agent opens the fix PR |
| `claude.yml` | `@claude` in a PR or issue comment | The designer agent (on `design/` PRs) or the developer agent applies the requested change |
| `pr-merged.yml` | A PR is merged | Spec PR → issue `ready-for-design`; design PR → `ready-for-dev`; feature or fix PR → issue `done` and closed |
| `app-ci.yml` | Every PR, and pushes to `app/` | Typecheck, tests, build, Playwright e2e suite; agent PRs must stay in their folder (`dev/`, `fix/` → `app/`; `design/` → `design/`) |

Claude's instructions: the agents in `.claude/agents/` and their skills in `.claude/skills/`.
Settings and texts: `config/refinement.yml`. Plumbing: `automation/refinement/`.

## One-time setup (≈10 minutes)

### 1. Slack app (Claude's own bot identity)
1. Go to <https://api.slack.com/apps> → **Create New App** → **From a manifest** → pick your workspace.
2. Paste `docs/slack-app-manifest.yml` → **Create** → **Install to Workspace** → **Allow**.
3. Copy the **Bot User OAuth Token** (`xoxb-…`) from *OAuth & Permissions*.
4. In Slack, in `#claude-app`, type `/invite @Claude`.

### 2. GitHub secrets
Repo → **Settings → Secrets and variables → Actions → Secrets → New repository secret**:

| Name | Value |
|---|---|
| `ANTHROPIC_API_KEY` | A key from <https://console.anthropic.com> |
| `SLACK_BOT_TOKEN` | The `xoxb-…` token from step 1 |

### 3. Settings
Channel, approver, model, labels and all texts are in `config/refinement.yml`: edit and push.
To override one without a commit, add a repo **variable** with the same effect:

| Variable | Overrides in `config/refinement.yml` |
|---|---|
| `SLACK_CHANNEL_ID` | `slack.channel_id` |
| `SLACK_APPROVER_ID` | `slack.approver_id` |
| `CLAUDE_MODEL` | `claude.model` |

Until the secrets exist, both workflows exit with a warning and do nothing.

### 4. Let Actions open the spec pull requests
Repo → **Settings → Actions → General → Workflow permissions** → tick
**Allow GitHub Actions to create and approve pull requests** → Save.
Without it, approval still pushes the spec branch and posts a one-click "open the pull request"
link in Slack instead.

### 5. Install the Claude GitHub App (developer agent)
Install <https://github.com/apps/claude> on this repository. The developer agent's workflows
authenticate as this app, so it can push branches and open pull requests, and CI runs on its
commits. It uses the same `ANTHROPIC_API_KEY` secret. Optional: a `DEV_CLAUDE_MODEL` repo
variable overrides `delivery.model`, and `DESIGN_CLAUDE_MODEL` overrides `design.model` (the
designer agent runs through the same app).

Optional: `TEST_CLAUDE_MODEL` overrides `testing.model` (the tester agent).

### Model provider of the developer agent (OpenRouter)
The developer agent (features, bug fixes and `@claude` on their PRs) runs Claude Code with its
model calls sent to OpenRouter (`config/refinement.yml` → `delivery.provider: openrouter`).
1. Create a key at https://openrouter.ai/settings/keys and add it as the repo secret
   **`OPENROUTER_API_KEY`**.
2. Optional repo variables: `DEV_OPENROUTER_MODEL` (an OpenRouter slug, default
   `anthropic/claude-sonnet-5.5`) and `DEV_PROVIDER=anthropic` to go back to the Claude API with
   `ANTHROPIC_API_KEY`.
Other agents keep `anthropic`; give any of them `provider: openrouter` and an `openrouter_model` in
its config section to move it too. Claude Code is tuned for Anthropic models: a non-Anthropic
slug may not follow the skills and tools well.

### Token usage
Nothing to set up: the first recorded call creates the orphan `metrics` branch
(`token-usage/issue-<n>-<title>.csv`) and a "Token usage" comment on the issue. Prices used to
estimate refinement calls are in `config/refinement.yml` → `usage.prices` (agent runs report their
own cost); update them when models or prices change. If branch protection covers all branches,
exclude `metrics`. Turn it off with `usage.enabled: false`.

### 6. Enforce the QA gate (recommended)
Repo → **Settings → Branches → Branch protection rule** for `main` → **Require status checks to
pass** → add `QA` (and `check`, `e2e`). Then a developer or fix PR can only be merged after a
person adds `qa-approved`. Labels used by the test phase: `test`, `in-test`, `test-review`,
`qa-approved` (created on first use; create `test` and `qa-approved` up front so people can add them).

Mockup links in Slack use `design.preview_url` (htmlpreview.github.io, public repos). For a
private repo, point it at your own preview (e.g. GitHub Pages or the Vercel preview).

## Check it works
1. Open a new issue with the **Requirement** template (it adds `needs-refinement`).
2. Within a minute, Claude posts the kick-off in `#claude-app` and the issue turns `in-refinement`.
3. Reply in the thread. Within 10 minutes Claude follows up or posts the 📋 proposal
   (or go to **Actions → Refinement sync → Run workflow** to skip the wait).
4. As the approver, react ✅ or reply "approved" → after the next sync the issue body is
   rewritten, a living spec PR is opened and announced in Slack, and the issue is `spec-review`.
5. Merge the PR → the issue becomes `ready-for-design` and `specs/` holds the new decisions.
6. Add the `design` label → within a few minutes the designer agent opens a design PR with
   `design/issue-<n>/technical-spec.md`, `mockup.html` and an updated `design/TECHNICAL-DECISIONS.md`
   (announced in Slack with a mockup link); the issue is `design-review`. Merge it → `ready-for-dev`.
   (Or add `skip-design` to go straight to `ready-for-dev`.)
7. Add the `implement` label → within a few minutes the developer agent opens a PR (announced
   in Slack) and the issue is `in-review`. Comment `@claude …` on the PR to ask for changes.
8. The tester agent starts by itself on that PR → the issue is `in-test`, then `test-review` with
   the test report on the issue, the PR and in Slack. Add `qa-approved` → the `QA` status turns
   green and the issue is `in-review`.
9. Merge it → the issue is `done` and closed.

Bug fix: open a **Bug report** (type Bug + `bug` label), add `need-fix` → Slack says it's being analyzed and
the root-cause report appears on the issue (`fix-proposed`). Add `fix-approved` → the fix PR
opens (`in-review`). Merge → `done`. Optional repo variable `BUG_CLAUDE_MODEL` overrides the
investigator's model.
