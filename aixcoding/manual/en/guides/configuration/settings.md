# Configure AIxCoding-CLI settings

AIxCoding-CLI settings control the interface appearance, default agent, sessions, tools, notifications, and some safety options. This guide explains how to configure these basics in the terminal user interface (TUI) and check when changes take effect.

To edit `settings.yaml` directly or configure settings through environment variables, see the [AIxCoding-CLI settings file reference](../../reference/settings.md) for file locations, settings keys, and source precedence.

## 1. Settings dialog

### Open the Settings dialog

The Settings dialog can only be opened while the agent is idle.

Open **Settings** in any of these ways:

- Press **F10**.
- Click `f10 Settings` at the bottom of the interface.
- Type `/settings` in the input field, press **Space** or **Enter** to show the tab list, then select a tab.

You can also open a tab directly with `/settings <tab>`:

| Tab | `<tab>` | Main settings |
| --- | --- | --- |
| General | `general` | Appearance and input |
| Models & Agents | `models` | Default agent and model roles |
| Safety | `safety` | Approval and working directory trust |
| Sessions | `sessions` | Session titles, storage, rollback snapshots, and backup cleanup |
| Tools | `tools` | Images, agent questions, and file change notices |
| Notifications | `notifications` | Notification toggles and events |

For example, enter `/settings safety` to open the **Safety** tab directly.

### Save changes and check when they take effect

Changes are saved automatically as you make them. Press **Enter** to submit a change in a text field; it is also submitted when you move to another setting or close the dialog. Closing the dialog with **Esc** does not undo changes already submitted.

The status message at the bottom right of the Settings dialog explains when changes take effect. If changes have different pending application times, the corresponding messages appear together.

| Status message | When changes take effect |
| --- | --- |
| "Changes are saved as you make them" | Changes are saved, with no changes waiting for the dialog to close or a restart |
| "Changes apply on close (reload)" | After you press **Esc** to close **Settings** |
| "Changes apply when the current turn ends" | Replaces "Changes apply on close (reload)" while a turn or workflow is running; changes apply after you close **Settings** and the run ends |
| A message showing how many changes apply after restart | Changes are saved, but you must quit and restart AIxCoding-CLI for them to take effect |

The "Takes effect" column in the following tables describes each setting's usual behavior.

## 2. Settings

### General

#### Appearance

| Setting | Effect and notes | Takes effect |
| --- | --- | --- |
| Theme | Changes the TUI theme. To adjust colors or create a custom theme, see [Theme file reference](../../reference/themes.md#theme-file-reference). | Immediately |
| UI Language | Changes only AIxCoding-CLI interface text, not conversation content, the model's output language, or existing records. You can also switch the interface language with `/language`. | Immediately |

#### Display preferences

| Setting | Effect and notes | Takes effect |
| --- | --- | --- |
| Full-color images | Enabled by default (`ui.chat.image_graphics`). In Ghostty, kitty and iTerm2 3.7.5 or later, images in the conversation, such as attached screenshots and images that tools return, are shown in full color at the terminal's own resolution; in WezTerm, VS Code and Windows Terminal 1.22 or later, at 10 by 20 pixels to a character cell. VS Code shows them only with `terminal.integrated.enableImages` on and GPU acceleration (`terminal.integrated.gpuAcceleration`) not turned off. Over SSH, Ghostty, kitty and iTerm2 show them in full color too when `COLORTERM=truecolor` is set on the remote host, for example in its shell profile. To tell which terminal it runs in, AIxCoding-CLI asks the terminal as it starts; a terminal that never answers delays the start by up to a second and a half. In other terminals, inside screen or Zellij, or with this setting off, images are drawn with colored blocks, two pixels to a character cell. In WezTerm, VS Code and Windows Terminal, an image shows as colored blocks while the conversation scrolls and sharpens once it stops. If images still show as blocks in Windows Terminal, start AIxCoding-CLI from a Windows Terminal tab rather than from a console window that Windows opened in Windows Terminal. | After restart |

#### Input

| Setting | Effect and notes | Takes effect |
| --- | --- | --- |
| Save prompt history | Saves submitted input across sessions for reuse. When no other dialog covers the main screen, press **Ctrl+R** to open the prompt history list above the input field. Type to search it; the most relevant prompts are listed first. Press **Ctrl+R** again, the up and down arrow keys, or **Page Up** and **Page Down** to move through the list. Click an entry, or select it with the up and down arrow keys and press **Enter**, to copy the prompt into the input field. The history file, `prompt_history.jsonl`, is stored in `~/.chrys/` on macOS and Linux, or `%APPDATA%\chrys\` on Windows. Turning this setting off does not delete the file; AIxCoding-CLI stops reading it, and **Ctrl+R** says that prompt history is off. Re-enable the setting and restart AIxCoding-CLI to read the file's entries again. To clear the history, delete the history file; deletion cannot be undone. | After restart |

When no suggestion list is open, **Up** and **Down** move through the rows of the prompt, including automatically wrapped rows. **Up** recalls an older prompt only from the first row. While browsing history, **Down** moves to a newer prompt only from the last row; moving past the newest entry restores your draft.

### Models & Agents

This tab selects existing agent or model profiles; it does not edit them. For those operations, see [Configure agents](./agents.md) and [Configure models](./models.md).

#### Agent

| Setting | Effect and notes | Takes effect |
| --- | --- | --- |
| Default agent | Determines only the default agent for the next TUI launch; it does not affect the current session. | Saved immediately; applies at the next launch |

#### Model roles

| Setting | Effect and notes | Takes effect |
| --- | --- | --- |
| Session title model | Defaults to "Use active model". Used only when [Auto-generate session titles](#sessions) is enabled. | On close |
| Approval judge model | Defaults to "Use active model". Used only in [automatic approval mode](./approval.md#1-understand-the-three-approval-modes). | On close |

### Safety

#### Approval

| Setting | Effect and notes | Takes effect |
| --- | --- | --- |
| Default approval mode | Sets the default approval mode for the next AIxCoding-CLI launch; it does not affect the current session. Only `manual` and `auto` are offered; `/approval bypass` switches the current session to bypass and saves it as the default for the next launch. For switching the current session's mode and the differences between modes, see [Configure approval modes](./approval.md). | Saved immediately; applies at the next launch |
| Allow file edits in Git repositories | On by default; turn off to route file edits inside Git repositories through your current approval mode. | Immediately |
| Automatic review strategy | **Direct review** (default) lets the model judge the action as a whole. **Individual risk checks** ask you to confirm detected risks such as file deletion or code publication. Used only in automatic mode. See [Choose how automatic review works](./approval.md#3-choose-how-automatic-review-works). | After closing Settings |
| Human approval timeout (seconds) | Defaults to `0` (no timeout); positive values set a deadline in seconds. Negative values are adjusted to `0`. Applies to TUI human approvals; a timeout rejects the call. | After restarting AIxCoding-CLI |
| Show the approval dialog only when Auto-Review flags a call | On by default. In automatic mode, no dialog opens while the approval judge model evaluates a call, and calls it judges safe run without one; the dialog opens only for flagged calls or when evaluation fails. When disabled, the dialog opens at once and shows **Evaluating**, so you can decide before evaluation finishes. Requests already waiting keep the behavior they started with. See [Handle approval requests in the TUI](./approval.md#4-handle-approval-requests-in-the-tui). | Immediately |

#### Working directory trust

These user-level switches control what AIxCoding-CLI loads from each session’s primary working directory. All three are off by default. When a switch keeps a source unloaded, AIxCoding-CLI shows a notice identifying the switch.

If AIxCoding-CLI cannot save a backup during upgrade, it leaves the older trust keys in place and reads them at startup. The notification, theme, and Buddy settings can still be upgraded. If the older and renamed keys for a switch disagree, AIxCoding-CLI turns the switch off and names it in a warning.

| Setting | Effect and notes | Takes effect |
| --- | --- | --- |
| Load working directory settings | Reads `.chrys/settings.yaml` in the current working directory and applies supported settings such as request retries, automatic session titles, and working directory notices. See [Working-directory settings](../../reference/settings.md#5-working-directory-settings) for allowed keys and override restrictions. | On close |
| Load working directory hooks | Controls whether AIxCoding-CLI loads hooks from `.chrys/hooks` in the current working directory; it does not affect user-level hooks. | On close |
| Load working directory skills | Controls whether AIxCoding-CLI loads skills from `.agents/skills` in the working directory and workspace reference folders (requires the agent's matching option to be on); it does not affect your own skills directories. See [Install and use skills](../extensions/skills.md). | On close |

### Sessions

#### Titles

| Setting | Effect and notes | Takes effect |
| --- | --- | --- |
| Auto-generate session titles | Makes additional model requests to generate titles based on the conversation. **Once you set a session title manually, AIxCoding-CLI stops updating that session's title automatically.** To set or clear a manual title, see [Change a session title](../daily-use/sessions.md#2-change-the-session-title). | On close |

#### Location

| Setting | Effect and notes | Takes effect |
| --- | --- | --- |
| Session storage root | Determines where AIxCoding-CLI saves sessions. Leave blank to use the default location; sessions are stored in the root's `sessions` subdirectory. "In use" shows the `sessions` directory used by the current launch. After changing the root, restart AIxCoding-CLI to use the new location; until then, sessions continue to be saved in the directory shown under "In use". **After restart, new sessions are saved in the new directory, but existing session files are not moved automatically.** To continue using existing sessions at the new location, see [Migrate session storage](../daily-use/sessions.md#9-migrate-session-storage). | After restart |

#### Rollback

| Setting | Effect and notes | Takes effect |
| --- | --- | --- |
| Rollback snapshots to keep | Sets the maximum number of rollback snapshots kept per session. AIxCoding-CLI creates a snapshot before it starts processing each newly submitted prompt; older snapshots are deleted automatically when the limit is exceeded. Snapshots are stored in the session folder's `snapshots` subdirectory. Keeping more snapshots lets `/rollback` return to more earlier session states, but uses more disk space. | On close |

#### File backups

| Setting | Effect and notes | Takes effect |
| --- | --- | --- |
| Cleanup after (days) | When set to a positive number of days (default `0` = off), deletes `mutations/` file-change backups for sessions idle longer than that period on startup. Conversation history and `/rollback` snapshots are preserved; only file restoration and diff content previews for those old sessions are removed permanently. | After restart |

Enabling cleanup, shortening retention, or changing the directory while enabled prompts for confirmation.

### Tools

#### Images

| Setting | Effect and notes | Takes effect |
| --- | --- | --- |
| Image size limit (KB) | The largest an image's file can be when it is sent to the model, from 32 to 3072 KB. The default is 256. In the request an image takes about a third more than its file, since it is sent as text. A larger image that you attach or that the agent views is compressed to a JPEG within the limit; the image file itself is not changed. Each new turn and each retry also compresses the images sent earlier in the session that are larger than the limit, and the session keeps the compressed copies, so an image that an MCP tool returns is compressed from the next turn or retry on. If a request with images fails because it is too large, for example with an HTTP 413 error from a gateway, lower the limit and retry. With a lower limit the model sees less detail in each image. | On close |

#### Ask user

| Setting | Effect and notes | Takes effect |
| --- | --- | --- |
| Show questions in the chat | When enabled, the agent's questions appear directly in the conversation. When disabled, they appear in a popup. | On close |
| Ask-user timeout (seconds) | Sets how long AIxCoding-CLI waits for an answer. When left blank, it uses the default value shown in the TUI. If no answer arrives before the timeout, AIxCoding-CLI returns a timeout result to the agent. Set to `0` to wait until an answer arrives or the task is interrupted. | On close |

#### File changes

| Setting | Effect and notes | Takes effect |
| --- | --- | --- |
| File change notices | When processing a newly submitted prompt, AIxCoding-CLI gives the agent a summary of working directory file changes since the previous prompt was submitted. This includes changes made by the current session's agent and its sub-agents, as well as changes made manually, by other programs, or by other AIxCoding-CLI sessions. | On close |

### Notifications

#### General

| Setting | Effect and notes | Takes effect |
| --- | --- | --- |
| Enable Notifications | The master switch for event notifications. When disabled, no desktop popups or sounds are sent, but delivery and event selections are preserved and still apply when notifications are re-enabled. | Immediately |

#### Events

| Setting | Effect and notes | Takes effect |
| --- | --- | --- |
| Approval required | Controls whether a notification is triggered when approval is required. | Immediately |
| Agent needs input | Controls whether a notification is triggered when the agent needs input. | Immediately |
| Agent finished | Controls whether a notification is triggered when the agent finishes a task. | Immediately |
| Agent error | Controls whether a notification is triggered when the agent encounters an error. | Immediately |

---
