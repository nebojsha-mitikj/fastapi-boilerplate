---
name: git-message
description: Generate a commit message for the currently staged changes, formatted as "[BRANCH_NAME] Short descriptive message". Use when the user runs /git-message or asks for a commit message for staged changes.
---

# git-message

Produce a single commit message line describing the changes that are
**staged** (the "Changes to be committed" section of `git status`).

## Steps

1. Determine the current branch name:

   ```
   git branch --show-current
   ```

2. Inspect the staged changes only:

   ```
   git status --short
   git diff --cached --stat
   git diff --cached
   ```

3. Write a descriptive summary of the staged changes in the imperative
   mood (e.g. "Add health router", not "Added health router").

   Make it genuinely descriptive: name the main components, directories
   or areas that changed rather than a vague catch-all. Prefer
   "Scaffold app/ layers, tests/ tree and Claude instructions" over
   "Add project structure". If several distinct areas changed, mention
   the most significant ones.

4. Output exactly one line, nothing else:

   ```
   [BRANCH_NAME] Short descriptive message here...
   ```

   Replace `BRANCH_NAME` with the value from step 1 and the text with
   your summary.

## Rules

- Only describe **staged** changes. Ignore unstaged and untracked files.
- Output the message line and nothing else — no code fences, no
  preamble, no explanation, no follow-up questions.
- Keep the message to a single line, but make it informative: aim for
  ~60–100 characters after the bracket. Favor naming the actual areas
  changed over brevity.
- When the change touches several areas, summarize them together
  (e.g. "Add config module, health router and request logging
  middleware") instead of describing only one.
- Do **not** run `git commit`, `git add`, or any command that modifies
  the repository. This skill only reads state and prints a message.
- If there are no staged changes, output exactly:
  `No staged changes to describe.`
