# How the factory works

| Step | Who | Result |
| --- | --- | --- |
| 1. Work order | Sebastian | Issue with goal and acceptance criteria |
| 2. Spec | `spec-writer` | Requirements in `specs/`. **Sebastian approves** |
| 3. Architecture | `architect` | ADR and design update, if interfaces change. **Sebastian approves** |
| 4. Code | `implementer` | Pull request with unit tests |
| 5. Tests | `test-engineer` | SIL and HIL tests written from the spec |
| 6. Review | `reviewer` | Findings on the pull request, [at most two rounds](#when-a-review-is-finished) |
| 7. Merge | **Sebastian** | Change on `main` |
| 8. Release | `release-manager` | Release candidate. **Sebastian releases after the lamp test** |

Known but unresolved points are in the [list of open points](open-points.md), each with a priority.

Every push to `main` updates the [dashboard](https://seppgraf.github.io/vidx/) with test results, requirement coverage and open points. In a pull request, the same page is attached to the CI run as the artifact `github-pages`.

The roles are files in `.claude/agents/`. In a Claude Code session, ask for one by name, for example "use the reviewer agent on this branch". The review uses a different model from the implementation and starts without its conversation.

## When a review is finished

1. **Only real errors block.** A finding holds up the merge only if it is blocking as defined in [reviewer.md](../.claude/agents/reviewer.md), for example a safety risk or a contradiction in the spec. Every other finding is fixed in the same push or goes into the [list of open points](open-points.md).
2. **At most two rounds.** A round is one review and the push that answers it. After the second round, only blocking findings are fixed. If the review of that fix still finds a blocking error, Claude stops and asks Sebastian.
3. **One push per round.** Wait until CI and the review have both finished, collect all fixes, then push once. Every push cancels the running CI and review, so `ci-ok` never finishes if pushes come too fast.
4. **Follow-up reviews stay narrow.** The first review covers the whole pull request. Later ones cover only the changes since the last finished review, and from the third on they report only blocking findings. `claude-review.yml` works out the range.

A review without blocking findings needs no further push.

A pull request that changes `claude-review.yml` gets no automatic review, because the Claude action runs only the version on `main`. Its `review` check fails to show that. Use the reviewer agent in a Claude Code session instead. The check is not required for the merge.

## One-time setup by the repository owner

1. **Protect `main`.** Under [Settings, Rules](https://github.com/seppgraf/vidx/settings/rules), create a branch ruleset for the default branch: require a pull request, and require the status check `ci-ok`.
2. **Connect Claude.** Install the [Claude GitHub App](https://github.com/apps/claude) for this repository. Run `claude setup-token` locally and store the result as the [Actions secret](https://github.com/seppgraf/vidx/settings/secrets/actions) `CLAUDE_CODE_OAUTH_TOKEN`. For API billing, change the marked line in both Claude workflows instead.
3. **Switch it on.** Create the [Actions variable](https://github.com/seppgraf/vidx/settings/variables/actions) `CLAUDE_ENABLED` with the value `true`. Any other value switches both workflows off again.

4. **Publish the dashboard.** Under [Settings, Pages](https://github.com/seppgraf/vidx/settings/pages), set the source to `GitHub Actions`. Without this, the job `publish` fails on `main`.

Then write `@claude` with a request in an issue or pull request. By default the action accepts requests only from people with write access.
