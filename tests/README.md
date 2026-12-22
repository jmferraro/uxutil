# UXUTIL/TESTS

Tests for the scripts in this repository.  Each test file is a plain bash script, run directly from the checkout.

## Tests:

### test-setup-agents.sh
*tests/test-setup-agents.sh \[TEST...\]*
<br>Tests for [*setup-agents.sh*](../setup/README.md#setup-agentssh) and each agent's *setup.sh*.  Each test copies *setup/*, replaces its data files with small fixtures, and runs it against an empty scratch HOME, so the real home directory is never touched; *test_real_files* keeps the real data files instead, to check that they install.  With *TEST* names (e.g. *test_claude_merge*) only those tests run.
Prints each failing check, with the output of the run that failed, and a summary of the checks passed and failed; the exit status is 0 only if every check passed.
Needs *jq* and *python3* 3.11+ (its *tomllib* checks the TOML results); the omp tests need *omp* in *PATH* and are skipped without it.  *test_real_files* checks the installed *CLAUDE.md* and *AGENTS.md* with [*../setup/common/md-sections.py*](../setup/common/README.md#md-sectionspy).

### test-git-no-commit.sh
*tests/test-git-no-commit.sh \[TEST...\]*
<br>Tests for [*git-no-commit*](../git/README.md#git-no-commit).  Each test makes a scratch repository with the global and system git config switched off, so nothing outside it is read or touched.  With *TEST* names (e.g. *test_remove*) only those tests run.
Prints each failing check, with the output of the run that failed, and a summary of the checks passed and failed; the exit status is 0 only if every check passed.

### test-git-alias.sh
*tests/test-git-alias.sh \[TEST...\]*
<br>Tests for [*git-alias*](../git/README.md#git-alias).  Each test makes a scratch repository and a user config file of its own, with the real global and system git config switched off, so nothing outside the scratch directory is read or touched.  With *TEST* names (e.g. *test_help_scopes*) only those tests run.
Prints each failing check, with the output of the run that failed, and a summary of the checks passed and failed; the exit status is 0 only if every check passed.

### test-git-hooks.sh
*tests/test-git-hooks.sh \[TEST...\]*
<br>Tests for the [*pre-commit*](../git/hooks/README.md#pre-commit) and [*pre-push*](../git/hooks/README.md#pre-push) hooks and the [*.gitrules*](../git/hooks/README.md#gitrules) file they read.  Each test makes a scratch repository and a user config file of its own, with the real global and system git config switched off, so nothing outside the scratch directory is read or touched; one test pushes to a scratch bare repository through the installed hook.  With *TEST* names (e.g. *test_pp_real_push*) only those tests run.
Prints each failing check, with the output of the run that failed, and a summary of the checks passed and failed; the exit status is 0 only if every check passed.

### test-git-install-hook.sh
*tests/test-git-install-hook.sh \[TEST...\]*
<br>Tests for [*git-install-hook*](../git/README.md#git-install-hook).  Each test makes a scratch repository and a user config file of its own, with the real global and system git config switched off, so nothing outside the scratch directory is read or touched.  With *TEST* names (e.g. *test_interactive_answers*) only those tests run.
Prints each failing check, with the output of the run that failed, and a summary of the checks passed and failed; the exit status is 0 only if every check passed.

### test-extract-spinner-verbs.sh
*tests/test-extract-spinner-verbs.sh \[TEST...\]*
<br>Tests for [*extract-spinner-verbs.py*](../claude/README.md#extract-spinner-verbspy).  Each test builds a small fixture executable in a scratch directory, modeled on one of the two formats the verbs are stored in (JavaScript source, or the JavaScriptCore heap image of Claude Code 2.1.341 and later), and runs the extractor on it.  *test_installed_claude* runs it on the installed *claude* (read only) to check that the fixtures still match the real format, and is skipped when *claude* is not in *PATH*.  With *TEST* names (e.g. *test_heap_image*) only those tests run.
Prints each failing check, with the output of the run that failed, and a summary of the checks passed and failed; the exit status is 0 only if every check passed.

### test-setup-git.sh
*tests/test-setup-git.sh \[TEST...\]*
<br>Tests for [*setup-git.sh*](../setup/README.md#setup-gitsh).  Each test runs a copy of the script against a fixture *gitconfig* and a global git config file of its own (*GIT_CONFIG_GLOBAL*), so the real *~/.gitconfig* is never read or touched.  With *TEST* names (e.g. *test_add*) only those tests run.
Prints each failing check, with the output of the run that failed, and a summary of the checks passed and failed; the exit status is 0 only if every check passed.
