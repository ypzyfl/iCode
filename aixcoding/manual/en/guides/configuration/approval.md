# Configure approval modes

When an agent makes a tool call, such as running a Shell command or writing a file, AIxCoding-CLI may require approval first. This guide explains how to choose an approval mode and handle approval requests in the terminal user interface (TUI), as well as how approval settings differ across ways of running AIxCoding-CLI.

## 1. Understand the three approval modes

The approval mode determines how AIxCoding-CLI handles tool calls that require approval. Which calls require approval depends on both the `approval` policy in the agent profile and AIxCoding-CLI's safety rules. See the [approval field in the agent profile reference](../../reference/agent-profile.md#9-approval).

The three approval modes behave as follows:

| Mode | Behavior |
| --- | --- |
| MANUAL | Tool calls that require approval open a dialog and wait for a person to approve or decline. |
| AUTO | An approval judge model evaluates tool calls. Calls judged safe are approved automatically; suspicious calls are flagged for a person to decide. |
| BYPASS | Tool calls run without asking, even when the agent configuration or safety rules require approval. |

**Approval judge model**: In automatic mode, AIxCoding-CLI calls the approval judge model and sends it the current time, the workspace directories, all user prompts of the current turn and the latest of them, and the tool name, tool kind, and arguments. By default, the approval judge uses the current session's model. To change it, press **F10** to open **Settings**, select the **Models & Agents** tab, and change **Approval judge model** in the **Model roles** section.

> **Tip**
>
> **Manual mode does not mean every tool call opens a dialog.** It means that calls requiring approval are decided by the user. Calls that do not require approval or qualify for automatic approval run directly. See [Understand automatic approval and safety protections](#7-understand-automatic-approval-and-safety-protections).

In MANUAL and AUTO modes, built-in file writes or edits targeting paths outside the session's working directories always ask for human confirmation and display the resolved destination (BYPASS skips this check).

## 2. Switch approval modes in the TUI

Use either of these methods to switch the current approval mode in the TUI:

- Type `/approval` in the input field, then press **Space** or **Enter** to open the approval mode list and choose a mode. You can also specify a mode directly, for example `/approval auto`.
- Click the approval mode label in the upper-right corner of the interface and choose a mode in the **Approval Mode** dialog.

You can switch modes while a task is running. Approval requests that are already open are unaffected; subsequent tool calls use the new mode.

### Set the default approval mode

The TUI starts in manual mode on first launch with the default settings. When you switch modes, AIxCoding-CLI saves your choice for the next launch, including bypass. Each time the TUI starts in bypass mode, a warning reminds you that tools can run without approval.

To change only the default for the next launch without changing the current approval mode, press **F10** to open **Settings** and change **Default approval mode** on the **Safety** tab. **Settings** does not offer bypass mode as a default that can be saved.

## 3. Choose how automatic review works

Automatic mode uses **Direct review** by default. Direct review judges the action as a whole; **Individual risk checks** use a fixed checklist and ask you to confirm any flagged risk.

| Strategy | What you can expect |
| --- | --- |
| Direct review (default) | The approval model considers your request and the proposed action together. It runs actions it judges safe and asks you about the others. |
| Individual risk checks | The model checks risks one by one (such as deleting or emptying files, sensitive file access, sensitive data transfer, or violating user boundaries). A detected risk opens an approval dialog with an explanation, so you can approve or decline. |

Both strategies ask you to confirm file deletion, including temporary files and build outputs.

To choose a strategy:

1. Enter `/approval auto` to switch to automatic mode.
2. Press **F10**, open **Safety → Approval**, and find **Automatic review strategy**.
3. Choose **Direct review** or **Individual risk checks**, then close Settings. Your choice is saved automatically and takes effect when the window closes. A review already in progress finishes as before.

When no risk is found, the action can run automatically. If something is unclear, AIxCoding-CLI reviews the action again before deciding whether to run it or ask you. For workflows started without task input, actions with no detected risk also get this extra review. If the judge model is unavailable, times out, or fails to produce a valid verdict, AIxCoding-CLI falls back to asking you rather than auto-approving.

This setting applies only in automatic mode and does not affect actions that do not need approval or remembered approvals.

## 4. Handle approval requests in the TUI

Tool calls that require approval open an **Approval Required** dialog showing the tool name and call arguments. For file edits, it also shows the planned diff so you can review changes before they are made. An argument too long to show at once, such as the whole content of a file, appears in a box with a scroll bar: scroll it with the mouse wheel, or click it and use the arrow keys, **Page Up**, **Page Down**, **Home** and **End** to read it to the end.

- In automatic mode, no dialog opens while the approval judge model evaluates a call; **Reviewing** appears, after a spinning icon, to the left of the approval mode label in the upper-right corner. Calls the model judges safe run without a dialog. If the model judges a call suspicious, the dialog opens with the title **Flagged by Auto-Review**, shows the reason, and waits for a person to decide. The cursor starts in the reason field so that a stray key press does not approve the call: type a reason and decline, or press **Tab** to move to the buttons. If the approval judge model is unavailable, or evaluation fails or times out, the dialog opens for a person to decide instead of approving the tool call automatically.
- To see each call while it is evaluated, press **F10** to open **Settings** and turn off **Show the approval dialog only when Auto-Review flags a call** on the **Safety** tab. The dialog then opens at once and shows **Evaluating**: it closes by itself if the model judges the call safe, and you can approve or decline before evaluation finishes.

## 5. Remember approvals

You can let AIxCoding-CLI remember a Shell command or a file change you approve, so the same request does not ask you again. The approval dialog for a Shell command or a file write or edit shows a **Remember Approval** box:

1. Check **Don't ask again for this command** (for files: **Don't ask again to modify these files**).
2. Choose **This session** or **This working directory**. **This session** also applies after you restore the session; **This working directory** also applies in your other sessions using the same physical directory that are not in a workspace. In a session that belongs to a [workspace](../daily-use/workspaces.md#3-workspaces), the second choice is **This workspace**, which applies in the workspace's other sessions; leaving the workspace ends reuse of its approvals in the session. The original command and path constraints still apply.
3. Select **Approve**.

The next time the agent makes the same request, it runs without a dialog. Only that command, or those files, are remembered; other operations still ask. Approving without checking the box approves this one call only. A few cases are never remembered:

- A call that the approval judge model approves in automatic mode. A call that Auto-Review flags still offers the box, and you can remember it when you approve it.
- A request you edit in the dialog: the edited call runs once.
- A command for which the agent names the folder to run in, and requests that touch sensitive files such as credentials or SSH keys.
- Writes outside the working directories.
- Sub-agents, workflows, MCP tools and other tools.

If a folder or file link changes between your approval and the run, so that the call would act on a different place, the call stops with an error instead of running there.

For a simple command, **Advanced options** offers **Allow arguments added to the end of this command**. Then the remembered command also runs without asking when the agent adds more arguments to its end. Remembering `git push origin main` this way also allows `git push origin main --force`, so the dialog shows a warning. Leave this unchecked unless you trust every argument that could be added.

If AIxCoding-CLI cannot save your choice, the call still runs once and a notice says that the approval was not remembered.

### Manage remembered approvals

Use the `aixcoding-cli approval` command to see and remove what you have remembered:

```bash
aixcoding-cli approval list                          # everything you have remembered
aixcoding-cli approval list --workdir /work/demo     # only one working directory
aixcoding-cli approval list --session SESSION_ID --json
aixcoding-cli approval revoke GRANT_ID               # remove one approval by its ID from the list
aixcoding-cli approval clear --workdir /work/demo    # remove all approvals for one working directory
aixcoding-cli approval clear --session SESSION_ID    # remove all approvals for one session
aixcoding-cli approval clear --workspace NAME       # remove all shared approvals for one workspace
aixcoding-cli approval clear --all                   # remove everything
```

Pass `--workdir` with `--session` to limit the selection to that session’s grants for the directory. A removed directory can still be used as a filter.

Both filters require a non-empty value. Use `clear --all` on its own to remove every grant.

Approvals for a session are deleted with that session and are not copied to a branch you create with `/fork`. Approvals for a working directory or a workspace stay until you remove them. Pass a workspace name or ID to `--workspace` to select its shared approvals; for a deleted workspace, use its full ID.

## 6. Personalized approval baselines

If you already know which command or files to approve again, select [Remember Approval](#5-remember-approvals) in the dialog. Your choice takes effect as soon as you approve. To review past decisions and choose which operations to allow on which files, ask AIxCoding-CLI to suggest personalized rules.

For example, you can let the main agent edit part of `docs/guide.md`. Overwriting the whole file or creating a file requires separate permission. Personalized rules apply only to the built-in file write and edit tools. Sensitive files and Shell commands keep their usual approval requirements.

### Review and enable suggestions

**A one-time approval covers only that request.** AIxCoding-CLI can use it to suggest a rule. You must enable the rule before it can approve future requests.

1. Find the [session ID](../daily-use/sessions.md#8-find-the-session-id-and-storage-location) in `/sessions`. In a terminal, run `aixcoding-cli model list` and choose a model profile ID. During learning, AIxCoding-CLI may send relevant user messages, file paths, operations and approval information to that model.
2. Substitute both IDs below to learn from the saved session and list the rules.

```sh
aixcoding-cli approval baseline learn --session SESSION_ID --model MODEL_PROFILE_ID
aixcoding-cli approval baseline list
```

3. Find a rule marked `candidate`. Check the supporting decisions, operation, file paths and which sessions the rule covers. For example, `file.edit` on `docs/*.md` allows edits to all files ending in `.md` directly under `docs/`, including files added later. It excludes subdirectories.
4. If the scope suits you, replace `RULE_ID` with the rule's `id` below. To enable a shared suggestion for just one session, append `--session SESSION_ID` to the command.

```sh
aixcoding-cli approval baseline activate RULE_ID
```

Run `aixcoding-cli approval baseline list` again to check that the rule is `active`. Shared rules also apply to other sessions in the same workspace or working directory.

Learning saves withdrawals before opening the model client. If setup or a later step fails, saved withdrawals still apply. The terminal reports how many withdrawal records were processed, including earlier ones. Run `aixcoding-cli approval baseline list` to check which rules are active.

### Revoke a rule

**To stop using a rule immediately**, run the following commands and check that the state changes to `revoked`.

```sh
aixcoding-cli approval baseline revoke RULE_ID
aixcoding-cli approval baseline list
```

To stop using a shared rule in just one session, append `--session SESSION_ID` to the `revoke` command. Look for a separate `revoked` entry for that session. The shared rule stays active in other sessions.

In your next message after an edit, you can also say “Ask me before editing `docs/guide.md` again.” **A request in chat takes effect only after AIxCoding-CLI recognizes and saves it during learning.** By default, you need to run `learn` manually. Even with automatic learning on, the next operation may happen first. Check with `list` and use `revoke` if the rule is still active.

When a turn touches several files, use the exact path and capitalization shown for the call. For example, say “Ask me before editing `A.md` again” if a personalized rule covered `A.md` and another edit used a remembered approval or BYPASS mode. If AIxCoding-CLI cannot identify the target of another call, such as creating a file in a new directory, “that file” will not revoke a rule. A different spelling must refer to the same file for AIxCoding-CLI to accept it.

If you reject a file write or edit in the approval dialog, the next round of learning may withdraw matching suggestions or rules. If the request was marked as session-only, mentioning “this project” in the original task does not extend the rejection to other sessions. A timeout, cancellation or failed approval request blocks that call without changing your rules or suggestions.

Older sessions may record both a timeout and a refusal as a user rejection. When the saved call lacks a structured authorization record, learning ignores that rejection. If the older approval log is unreadable, AIxCoding-CLI skips calls that depend on it and continues processing structured records. Use `revoke` to withdraw a rule directly.

After you revoke a rule, other rules, [remembered approvals](#manage-remembered-approvals) or [automatic approval for Git repositories](#7-understand-automatic-approval-and-safety-protections) can still allow the same operation.

### Turn on automatic learning

Automatic learning is off by default. To learn without running `learn` manually, set a learning interval. For example, with an interval of `3`, AIxCoding-CLI starts learning after every three successfully saved replies from the main agent in each session. It uses the current model in the background while you continue chatting.

**Edit your user settings file**

Use `~/.chrys/settings.yaml` on macOS and Linux or `%APPDATA%\chrys\settings.yaml` on Windows. If the file already has an `approval` section, add or update the interval there.

```yaml
approval:
  baseline_learning_interval_replies: 3
```

Save the file and run `/reload` in AIxCoding-CLI when the agent is idle.

**Check the results**

Run `aixcoding-cli approval baseline list` in a terminal. Learning can revoke existing rules and suggest new ones. You still need to review and enable each `candidate` manually. The list may stay the same if there are no suitable suggestions.

If the model returns an invalid format, AIxCoding-CLI asks it to try again. If the second response is also invalid, AIxCoding-CLI skips that batch and continues with later records. It retries the affected records on the next automatic run. After another failed run, automatic retries stop for those records with that model. You can still run `learn` manually.

**Counting replies and pausing learning**

- A reply counts once even if it uses several tools. Failed or interrupted replies do not count. A retry counts once if AIxCoding-CLI saves the successful reply.
- Resuming a session keeps its count. A session created with `/fork` starts its reply count at zero. It inherits the identifiers of evidence already processed and tracks its own learning progress from then on.
- Changing the interval keeps the count. AIxCoding-CLI checks the new interval the next time it saves a successful reply.
- Set the interval back to `0` to pause counting and automatic learning and clear queued tasks. Requests already sent can finish and save their progress. While paused, AIxCoding-CLI sends no further batches or retries for malformed responses. Enabled rules stay active, and you can still run `learn` manually.

Each trigger records the current model and the saved session version. If multiple triggers for a session are waiting, AIxCoding-CLI keeps only the latest one. If the saved version has changed when the task reads it, AIxCoding-CLI skips the task. Requests already sent may finish, but earlier tasks cannot send later messages to the previous model or apply later withdrawals.

Pausing keeps your history. Content saved during the pause may still be used when you run `learn` manually or when automatic learning next triggers after you resume it.

## 7. Understand automatic approval and safety protections

The following operations usually run without an approval dialog:

- Safe, read-only Shell commands that do not access sensitive targets, with unambiguous targets, such as `ls`, `cat`, and `grep`; commands with unresolved wildcards or variable expansions still go through approval.
- File writes within the working directory's Git repository that do not access sensitive targets (can be turned off under **Settings → Safety → Approval → Allow file edits in Git repositories**).

With `approval.default: auto` and `approval.overrides: {}` explicitly set, Bash commands such as `if command -v git; then echo ok; fi` and `xargs -n1 wc -l` can run without prompting (omitting `approval.overrides` keeps the default `shell: require` override). With `shell: require`, `xargs -n1 wc -l` does not qualify for the read-only shortcut; use `xargs -n 1 wc -l` instead.

Shell commands and file reads or writes that access sensitive targets such as `.env` files, credentials, and private keys still go through approval, even for read-only operations or writes within a Git working directory. Commands that print environment variables, such as `printenv` or `env` without a program, also require approval, including when quoted or run through wrappers such as `sudo`. This protection applies in manual and automatic modes. Bypass mode skips these approval protections.

Skill scripts run locally with the current user's permissions, without sandbox isolation, so they request approval by default. When the session uses bypass mode, skill scripts run without asking. Before installing or running a third-party skill, review its `SKILL.md`, scripts, and related files to make sure they are trustworthy.

## 8. Verify approval modes in the TUI

Select the built-in Code agent, then submit this request:

```text
Use the Shell tool to run aixcoding-cli --version
```

This command only displays the version and does not modify files, but it is not among the read-only Shell commands approved automatically. Expect the following results:

- In manual mode, the **Approval Required** dialog opens. After approval, the AIxCoding-CLI version is displayed.
- In automatic mode, **Reviewing** appears to the left of the approval mode label while the approval judge model evaluates the command. The model will usually judge it safe, and the AIxCoding-CLI version is displayed without an approval dialog. If the model flags it as suspicious, the dialog shows the evaluation reason and waits for a decision.
- In bypass mode, the command runs and displays the AIxCoding-CLI version without an approval dialog.

## 9. Set the human approval timeout

Press **F10** → **Settings** → **Safety**, then set **Human approval timeout (seconds)** in the **Approval** section. This setting applies to the TUI. The default is **0 (no timeout)**; positive values set a deadline in seconds. Negative values are adjusted to **0**. Restart AIxCoding-CLI after saving.

With a positive timeout configured, the TUI timer starts when the approval dialog is shown and the call is ready for a human decision. Waiting behind another approval dialog and preparing its content (including file diffs) do not use up the timeout. If no response arrives before the timeout, AIxCoding-CLI rejects that tool call.

Without a timeout, a request waits until you approve or decline it, it is cancelled, or the session closes.

---
