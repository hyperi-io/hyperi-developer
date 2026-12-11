# Contributing

This guide covers this repository, which is licensed Apache-2.0 or MIT as its LICENSE file says.

## Issues

- Pick the form that fits: bug report, feature request or task. A maintainer triages it, so leave labels alone.
- Search open and closed issues first. Add to an existing one rather than opening a duplicate.
- Security problems never go in a public issue. Follow the [security policy](https://github.com/hyperi-io/.github/blob/main/.github/SECURITY.md).

## Pull requests

1. Open or find the issue first. One issue, one pull request. No drive-by changes alongside it.
2. Fork and branch from `main`. Members of the organisation branch in the repository itself.
3. Name the issue it fixes, as in `Fixes #NNN`.
4. Title it as a Conventional Commit, such as `fix: handle an empty config file`. A squash merge uses the title as the commit subject.
5. The type sets the release. `fix:` ships a patch and `feat:` a minor, and most changes are `fix:`. Leave versions, tags and the changelog alone, because CI writes them.
6. Don't add a dependency unless the issue asked for one.
7. Run the repository's own checks before you push. Repositories with a `.hyperi-ci.yaml` use `hyperi-ci check`. Read the workflow files too, as some repos add their own steps.

In repositories that use hyperi-ci, pull requests from forks skip CI and every check reads as passed. A maintainer runs the full checks before merging.

## Tests

Change the fewest tests that prove the fix, in this order.

1. Run the existing tests and find the one that should have caught it.
2. Amend that test, or add a case to its table.
3. Write a new test only when nothing existing covers the behaviour.

Test the failure cases, not only the happy path: bad input, empty input, the boundary. Test data is made up or scrubbed. No real hostnames, addresses, tokens, customer names or log lines.

## Using AI tools

You can use AI tools here. Most of us do. But a person opens the issue or pull request, and that person answers for every line of it. So leave AI attribution out: no co-author trailer and no tool named in the change. An agent never files, comments or pushes on its own.

Agents get the cause wrong far more often than they get the code wrong. They see a symptom, find something nearby that looks guilty, and fix that. So whether you are a person or an agent, the rules below are the same.

**Reproduce a bug first.** Run it on the latest release or `main`, and write down the version or commit you ran. If you can't reproduce it, say so.

**Write the root cause out step by step.** From the input to the wrong output, one step a line, each pointing at a file and line or a command you ran. "Probably a race in X" is a guess, not a cause.

**Keep facts and guesses apart.** Facts are things you ran or read, with the output. Guesses are labelled as guesses, with how confident you are and what result would prove them wrong.

**Review your own change before anyone else sees it.** Assume it is wrong. Re-read the diff and every caller of every function you changed, then run the checks again. With an agent, start a fresh session for this, so it isn't marking its own homework.

**Don't push straight away.** Open the pull request only once the cause is written out, the checks pass and the review is done. A draft pull request is fine for asking a question.

Pull requests that skip these get closed without review. Not personal. Reviewer time is the scarce part.

## Licence

Your contribution is licensed under this repository's LICENSE, the same terms everyone receives it under. Section D.6 of GitHub's Terms of Service says so for any licence, and section 5 of the Apache License 2.0 says it again for an Apache repository. There is no sign-off and no contributor agreement to sign.

## Table of Contents

- [How to Contribute](#how-to-contribute)
- [Code Standards](#code-standards)
- [Pull Request Guidelines](#pull-request-guidelines)
- [Development Workflow](#development-workflow)
- [Testing](#testing)
- [Reporting Issues](#reporting-issues)
- [Code of Conduct](#code-of-conduct)

## How to Contribute

### 1. Fork the Repository

```bash
# Fork via GitHub UI, then clone your fork
git clone https://github.com/YOUR-USERNAME/hyperi-developer
cd hyperi-developer
git remote add upstream https://github.com/hyperi-io/hyperi-developer
```

### 2. Create a Feature Branch

```bash
git checkout -b feature/your-feature-name
# Or for bug fixes
git checkout -b fix/issue-description
```

### 3. Make Your Changes

- Follow the KISS principle (Keep It Simple, Stupid)
- Match the existing code style and conventions in the file you are editing
- Ansible tasks must be idempotent - run twice and the second run is all green
- Run the playbook as a regular user with per-command sudo
- Update documentation as needed

### 4. Test Your Changes

This project is Ansible-first. From `ansible/`:

```bash
# Lint + syntax (required)
ansible-lint
ansible-playbook --syntax-check playbooks/main.yml -i inventories/localhost/inventory.yml

# Shell scripts (required if you touched any)
shellcheck ../install.sh

# Portability (required if you touched any) - macbash flags GNU/Linux-only
# constructs that break on macOS. Install it with
# `cargo install --git https://github.com/hyperi-io/macbash --locked`.
macbash ../install.sh

# Syntax under BOTH bashes: a stock mac is still bash 3.2, so a bash 4+ construct
# that passes locally on brew's bash 5 will fail on someone else's machine.
/bin/bash -n ../install.sh                 # macOS system bash 3.2
/opt/homebrew/bin/bash -n ../install.sh    # current bash 5.x

# Container matrix - clean install on Ubuntu + Fedora, current and n-1 (no hosts needed)
molecule test -s matrix
```

### 5. Commit Your Changes

Use conventional commit format:
- `feat:` - New features
- `fix:` - Bug fixes
- `docs:` - Documentation changes
- `chore:` - Maintenance tasks
- `refactor:` - Code refactoring
- `test:` - Test additions or fixes

```bash
git add .
git commit -m "feat: add support for Ubuntu 22.04"
```

**Important:**
- Write clear, concise commit messages
- No tool attribution in commit messages
- Reference issue numbers: `fix: resolve #123`

### 6. Push and Create Pull Request

```bash
git push origin feature/your-feature-name
```

Then create a PR via GitHub UI targeting the `main` branch.

## Code Standards

### Shell Script Guidelines

- **Shebang**: `#!/bin/bash`, with `set -euo pipefail` at the top
- **Portability**: the bootstrap `install.sh` must run on macOS's Bash 3.2 (it
  runs before any newer bash is installed) - no Bash 4+ features there
- **Error Handling**: check command results and clean up temp files on exit (trap)
- **Execution**: run as a regular user, use sudo only when needed
- **Idempotency**: safe to run multiple times
- **Output helpers**: each script defines its own `print_info` / `print_error` /
  `print_warning` / `print_success` (see `install.sh`) - there is no shared `lib.sh`
- **shellcheck clean**: silence a genuine false positive with a scoped
  `# shellcheck disable=` plus a reason, never blanket-disable
- **macbash clean, where macOS can actually run it**: a script that is
  guaranteed Linux-only does NOT need BSD compatibility, and macbash findings
  against it are expected rather than defects. `hyperi-update-linux.sh` and
  `hyperi-update-macos.sh` are split precisely so each can use its own
  platform's idiom - `sha256sum` and `${var,,}` are CORRECT in the Linux one and
  must not be rewritten to `shasum -a 256`, which is not what Linux ships.
  Read every macbash finding against the file's target platform before acting.
  Note the macOS updater is zsh, which shellcheck refuses outright (SC1071);
  macbash still checks it

### Code Style

```bash
# Good - uses the script's print helpers
print_info "Installing package..."
sudo dnf install -y package-name

# Bad - direct echo
echo "Installing package..."
```

### File Operations

```bash
# Good - use pushd/popd
pushd /tmp >/dev/null || exit 1
# do work
popd >/dev/null || exit 1

# Bad - use cd
cd /tmp
# do work
cd -
```

### Version Detection

Always detect latest versions dynamically, never hardcode:

```bash
# Good - dynamic detection
CONFLUENT_VERSION=$(curl -sL https://packages.confluent.io/rpm/ 2>/dev/null | grep -oE '[0-9]+\.[0-9]+' | sort -V | tail -1)
if [ -z "$CONFLUENT_VERSION" ]; then
    print_warning "Could not detect latest version, using fallback"
    CONFLUENT_VERSION="8.1"
fi

# Bad - hardcoded version
CONFLUENT_VERSION="7.7"
```

### Character Policy

- **All Output**: ASCII only - no emojis or special Unicode characters
- **Console Output**: Plain text with standard symbols only
- **Log Files**: Plain ASCII only
- **Code Comments**: ASCII only
- **Commit Messages**: ASCII only

### Script Headers

All scripts must have a standardized header:

```bash
#!/bin/bash
# ============================================================================
# script-name - Brief Description
# ============================================================================
# Longer description of what the script does
#
# USAGE:
#   ./script-name.sh [options]
#
# INSTALLS/OPTIMIZES:
#   - Item 1
#   - Item 2
#
# NOTE: Important context or prerequisites
#
# LICENSE:
#   Licensed under the Apache License, Version 2.0
#   See ../LICENSE file for full license text
# ============================================================================
```

## Pull Request Guidelines

### Before Submitting

- [ ] ansible-lint + `--syntax-check` clean, shellcheck clean on any shell touched
- [ ] macbash clean on any shell that macOS runs, and `bash -n` under both 3.2 and 5.x
- [ ] molecule matrix passes for playbook changes
- [ ] Code follows project style guidelines
- [ ] Documentation updated (README.md)
- [ ] CHANGELOG.md updated if applicable
- [ ] Commit messages follow conventional format
- [ ] No merge conflicts with main branch

### PR Description

Include:
1. **Summary**: What does this PR do?
2. **Motivation**: Why is this change needed?
3. **Testing**: How was it tested?
4. **Screenshots**: If UI changes
5. **Breaking Changes**: Clearly marked if any

### PR Size

- Keep PRs focused and reasonably sized
- Split large changes into multiple PRs
- One feature or fix per PR

### Review Process

1. Maintainers will review within 48 hours
2. Address review feedback promptly
3. Keep PR updated with main branch
4. Be respectful in discussions

## Development Workflow

### Setting Up Development Environment

```bash
# Clone and setup
git clone https://github.com/YOUR-USERNAME/hyperi-developer
cd hyperi-developer

# Keep your fork synced
git remote add upstream https://github.com/hyperi-io/hyperi-developer
git fetch upstream
git rebase upstream/main
```

### Making Changes

1. Check existing issues before starting work
2. Create an issue for discussion if needed
3. Create a feature branch
4. Make changes incrementally
5. Test frequently
6. Commit with clear messages

### Adding or changing an Ansible role

1. Put the task in the right role: generic dev tooling in `developer` (or a
   `developer-<lang>` / `developer-gui` sibling), IaC/cloud in `infrastructure`,
   HyperI-only policy in `soe` / `soe-gui`, the CI toolchain in `contributor`.
2. Tag it so it can be selected on its own (`./install.sh --list-apps` lists every tag).
3. Make it idempotent, and guard by platform with
   `when: ansible_facts['distribution'] == ...`.
4. If you DROP a tool, add a tombstone in `developer/tasks/removals.yml` in the
   same change - Ansible cannot prune what you stop declaring.
5. For an optional upstream download, wrap it in `block:`/`rescue:` that records
   into `deploy_warnings`, so one dead upstream does not abort the whole run
   (see `docs/resilient-deploy.md`).

## Testing

The test suite needs no HyperI infrastructure. Run everything from `ansible/`.

### Required

1. **Lint + syntax**
   ```bash
   ansible-lint
   ansible-playbook --syntax-check playbooks/main.yml -i inventories/localhost/inventory.yml
   ```

2. **shellcheck** on any shell script you changed
   ```bash
   shellcheck ../install.sh
   ```

3. **Container matrix** - a clean install on Ubuntu + Fedora, current and n-1,
   in Docker (no VMs, no cloud):
   ```bash
   molecule test -s matrix
   ```
   Other scenarios: `existing-host` (convergence on a long-lived box) and
   `remediation` (an old host converges to current).

### Optional

- **The self-updater**, across the same container matrix:
  ```bash
  tests/update/test-hyperi-update.sh
  ```
- **A real VM**: `tests/proxmox/` resets Fedora/Ubuntu VMs from a snapshot and
  runs the playbook. Every host and secret is read from `.env` via
  `lookup('env', ...)` - copy `tests/.env.sample` to `tests/.env` and fill it
  in. Nothing internal is ever committed.

### Manual testing

Run the playbook straight on a throwaway machine or VM:

```bash
./install.sh --check     # dry run first
./install.sh             # the default lightweight base
```

macOS is tested by running `./install.sh` on the Mac itself.

## Reporting Issues

### Bug Reports

Use GitHub Issues and include:

1. **Fedora Version**: Output of `cat /etc/fedora-release`
2. **Script**: Which script(s) failed
3. **Error Output**: Full error messages and logs
4. **Steps to Reproduce**: Clear reproduction steps
5. **Expected Behavior**: What should have happened
6. **Actual Behavior**: What actually happened

### Feature Requests

Include:

1. **Use Case**: Why is this feature needed?
2. **Proposed Solution**: How should it work?
3. **Alternatives**: Other approaches considered
4. **Additional Context**: Relevant information

### Search First

- Check existing issues before creating new ones
- Comment on existing issues if you have the same problem
- Use issue templates when available

## Code of Conduct

### Our Standards

- Be respectful and professional
- Focus on technical merit
- Welcome newcomers and help them learn
- Provide constructive feedback
- Accept constructive criticism gracefully

### Unacceptable Behavior

- Harassment or discriminatory language
- Personal attacks or trolling
- Publishing others' private information
- Other conduct inappropriate in a professional setting

### Enforcement

Violations will result in:
1. Warning from maintainers
2. Temporary ban from project
3. Permanent ban for repeated violations

Report issues to project maintainers via GitHub Issues.

## Additional Resources

- `./install.sh --list-apps` - the full role and tag list
- [README.md](README.md) - Project overview and quick start
- [CHANGELOG.md](CHANGELOG.md) - Version history
- [LICENSE](LICENSE) - Apache License 2.0 text

## Questions?

- Open a GitHub Issue for questions
- Run `./install.sh --list-apps` for the role and tag list
- Review existing PRs for examples

Thank you for contributing to Hyperi Developer Environment!
