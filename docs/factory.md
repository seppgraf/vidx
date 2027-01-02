# How the factory works

| Step | Who | Result |
| --- | --- | --- |
| 1. Work order | Sebastian | Issue with goal and acceptance criteria |
| 2. Spec | `spec-writer` | Requirements in `specs/`. **Sebastian approves** |
| 3. Architecture | `architect` | ADR and design update, if interfaces change. **Sebastian approves** |
| 4. Code | `implementer` | Pull request with unit tests |
| 5. Tests | `test-engineer` | SIL and HIL tests written from the spec |
| 6. Review | `reviewer` | Findings on the pull request |
| 7. Merge | **Sebastian** | Change on `main` |
| 8. Release | `release-manager` | Release candidate. **Sebastian releases after the lamp test** |

Known but unresolved points are in the [list of open points](open-points.md), each with a priority.

Every push to `main` updates the [dashboard](https://seppgraf.github.io/vidx/) with test results, requirement coverage and open points. In a pull request, the same page is attached to the CI run as the artifact `github-pages`.

How tests are designed, for all roles, is described in [testing.md](testing.md).

The roles are files in `.claude/agents/`. In a Claude Code session, ask for one by name, for example "use the reviewer agent on this branch". The review uses a different model from the implementation and starts without its conversation.

## One-time setup by the repository owner

1. **Protect `main`.** Under [Settings, Rules](https://github.com/seppgraf/vidx/settings/rules), create a branch ruleset for the default branch: require a pull request, and require the status check `ci-ok`.
2. **Connect Claude.** Install the [Claude GitHub App](https://github.com/apps/claude) for this repository. Run `claude setup-token` locally and store the result as the [Actions secret](https://github.com/seppgraf/vidx/settings/secrets/actions) `CLAUDE_CODE_OAUTH_TOKEN`. For API billing, change the marked line in both Claude workflows instead.
3. **Switch it on.** Create the [Actions variable](https://github.com/seppgraf/vidx/settings/variables/actions) `CLAUDE_ENABLED` with the value `true`. Any other value switches both workflows off again.

4. **Publish the dashboard.** Under [Settings, Pages](https://github.com/seppgraf/vidx/settings/pages), set the source to `GitHub Actions`. Without this, the job `publish` fails on `main`.

Then write `@claude` with a request in an issue or pull request. By default the action accepts requests only from people with write access.
