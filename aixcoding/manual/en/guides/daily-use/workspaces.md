# Working directory

The working directory is the default directory AIxCoding-CLI uses for file operations and command execution. Before asking the agent to modify files, save any unsaved content to disk and record existing changes with a Git commit. This makes it easier to distinguish the agent's changes and restore the previous state if needed.

## 1. Choose a working directory at startup

In a terminal, enter the working directory and start AIxCoding-CLI:

```shell
cd <working-directory>
aixcoding-cli
```

AIxCoding-CLI uses the directory it was started in as the working directory.

## 2. Change the working directory during a session

When the agent is idle, click the current working directory path at the right end of the conversation area's bottom border, or enter `/chdir` in the input field to open the "Change Directory" dialog. Browse to and select the target directory. To create a new folder, click the folder it should go in, click "New Folder", enter a name, and press Enter; the new folder is then selected. If you have used the target working directory recently, select it from the "Recent" group on the "Favorites" tab.

If you know the target path, enter the following command in the input field to switch directly:

```text
/chdir <working-directory>
```

`<working-directory>` can be an absolute path or a path relative to the current working directory. If the target does not exist or is not a directory, AIxCoding-CLI displays an error and keeps the current working directory.

After the switch, the new working directory path appears at the right end of the conversation area's bottom border. The agent uses the new working directory as the default location for subsequent file reads, commands, and other operations.

When switching working directories, AIxCoding-CLI reloads the current agent and loads memory and skills from the new working directory (its skills only while “Load working directory skills” is on). For configuration details, see [Configure memory](../configuration/memory.md) and [Install and use skills](../extensions/skills.md).

In an Unspecified session, changing the working directory keeps the conversation and its history. When working on an unrelated project, first enter `/new` to create a new session, then switch working directories in that session. This avoids recording the working directory change in the original session or mixing context from different projects.

## 3. Workspaces

A workspace groups a primary folder and optional reference folders. A session can belong to a workspace or be Unspecified.

1. Click the workspace label in the bottom status bar to open the picker. From the keyboard, type `/workspace switch`, press Esc if suggestions are open, then press Enter.
2. Choose **New workspace…**, enter a name, and select the primary folder. Use **Add folder…** to include reference folders.
3. Click **Create**. AIxCoding-CLI saves the workspace. If the conversation has messages or saved `/btw` answers, the confirmation shows how moving will affect the conversation and working directory. You can move the conversation, start a new session in the workspace, or cancel the switch.

After you select a folder, you return to the workspace form. AIxCoding-CLI checks the selection before you can save. You can cancel the form while this check is in progress. AIxCoding-CLI adds a reference folder only if it is available and neither matches, contains, nor is contained by the primary folder or another reference folder. When you create or save a workspace, AIxCoding-CLI checks for a duplicate name or an identical set of folders. If it finds a duplicate, the form keeps your draft so you can change the name or folders.

### Workspace commands in the terminal

In the terminal, type a space after `/workspace` for action and name suggestions, with the current workspace marked **◦**. See [Slash commands](../../reference/tui-slash-commands.md) for how Enter treats a highlighted suggestion.

| Command | Effect |
| --- | --- |
| `/workspace` | Show usage and available actions. |
| `/workspace switch` | Open the picker in the terminal. |
| `/workspace switch <name>` | Switch to the named workspace. |
| `/workspace switch Unspecified` | Switch to Unspecified and keep the working directory. The terminal also accepts the label shown in the current display language. |
| `/workspace new <name>` | Create a workspace with the current directory as its primary folder. After entering the workspace, use `/workspace add-folder <path>` to add reference folders. |
| `/workspace delete <name>` | Delete the named workspace immediately. Its folders and conversations are kept. |

When you switch with `/workspace switch` and the conversation already has messages, you can move the conversation, start a new session, or cancel the switch. If you cancel, you can enter the saved workspace later from the workspace picker.

In the terminal, if a workspace shown in the delete suggestions is replaced with a different workspace of the same name, AIxCoding-CLI asks you to check the list and try the command again.

**Unspecified** and its translated labels are reserved workspace names. If an existing workspace already uses one of these names, rename it with `aixcoding-cli workspace rename <id> <new-name>`, using the full ID from `aixcoding-cli workspace list --json`. Workspace names must be unique, ignoring case; if an edited workspace list contains the same name twice, AIxCoding-CLI cannot read the list until one of them is renamed in the file.

Type names and paths with spaces directly, without quotes. Relative paths start at the session's current directory. You can also enter an absolute path or use `~` for your home directory. Workspace names are matched without regard to case. Unspecified is a reserved item and cannot be deleted. Edits to the current workspace apply immediately when the session is in its primary folder. If the session uses another folder, edits apply the next time you open the session. To use a different primary folder, create a workspace.

## 4. If the working directory is deleted or moved

If the working directory is deleted or moved outside AIxCoding-CLI, for example in a file manager or another terminal, AIxCoding-CLI cannot keep using it:

- A task that is already running continues. Commands and file operations that need the working directory fail, and the agent tells you that the directory no longer exists.
- When the task ends, or when you send a message, AIxCoding-CLI shows the "Working Folder Not Found" dialog. Click "Choose Folder…" and select a folder; the "Change Directory" dialog opens at the nearest folder that still exists. AIxCoding-CLI switches to the selected folder and keeps the current conversation.
- A message you sent stays in the input field. Send it again after switching.
- If you close the dialog without choosing a folder, it appears again the next time you send a message. You can also switch with `/chdir`, or move the folder back to where it was.

When you resume a session whose working directory no longer exists, AIxCoding-CLI asks you to choose a folder to open the session in. If you cancel during startup with `-s`, you can retry or choose **Start new session**.

If the agent fails to load after AIxCoding-CLI has closed the previous session, change directories or switch models to start a new conversation, or try opening the saved session again. The new conversation is Unspecified and starts in the previous folder, or in the startup folder if the previous folder no longer exists.

If you resume the current session in a replacement folder, its running background commands stay in the task list and stop when you close the session or exit AIxCoding-CLI.

If you start AIxCoding-CLI from a directory that no longer exists, AIxCoding-CLI shows an error and exits. Enter an existing directory, or pass `-C` with the full path of the working directory, such as `aixcoding-cli -C ~/projects/my-app`.

---
