# Repository Guidelines

## Project Structure

This repository keeps small shell configuration and maintenance snippets at the root. `add-too-path` exports a local bin directory into `PATH`. `arquivos-atualizacao.txt` records the Codex update command for manual use. Keep related changes in the existing file and use descriptive filenames for new standalone snippets.

## Local Development and Testing

The repository currently has no build step or automated test suite. Run the following checks before submitting changes.

- `bash -n add-too-path` and `bash -n arquivos-atualizacao.txt` check each file's shell syntax without executing its commands.
- `bash --noprofile --norc -c 'source ./add-too-path; printf "%s\n" "$PATH"'` displays the resulting `PATH` in a child shell. Confirm the local bin directory comes first and the original entries are preserved.
- `git diff --check` flags whitespace errors in unstaged tracked changes. Use `git diff --cached --check` for staged changes.

Review changes to update commands before running them, especially when they download and execute a script.

## Shell Style and Configuration

Keep snippets short and compatible with Bash. Quote path expansions and preserve the existing `PATH` when adding directories. Use `$HOME/.local/bin` for new home-relative configuration so it works across accounts. Keep simple commands on one line and indent multiline command blocks with two spaces. Use short comments to identify the purpose of maintenance commands.

## Commits and Pull Requests

Git has no commits yet. Use a short imperative subject such as `Make the local bin path portable`. In pull requests, describe the changed shell behavior, note any machine-specific assumptions, and list the checks you ran. Link a related issue when one exists.
