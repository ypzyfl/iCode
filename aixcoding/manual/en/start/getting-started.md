# Getting started with AIxCoding-CLI

This tutorial shows how to install AIxCoding-CLI and use agents to complete a development task in a working directory.

Enter `/chdir <project directory>` to switch to a project directory and start working.

## 1. Install AIxCoding-CLI

The CLI ships installers for the platforms below. Before installing, download the package that matches your system and processor architecture from the download page `http://aicoding.s.bocsys.cn/#/homeDown/index`:

| Platform |
|---|
| Galaxy Kylin |
| UnionTech OS |
| Windows |
| macOS (Apple silicon) |
| macOS (Intel) |

### Kylin OS / UnionTech OS

1. Double-click the downloaded `.deb` package to open the installer.
2. When the installer says that authentication is required to install the package, select your user, enter your password, and click Authorize.
3. Click Install and wait until it reports that the installation succeeded; if it says the same version is already installed, you can click Reinstall.

### Windows

1. Double-click the downloaded installer. If Windows shows "Smart App Control blocked an app that may be unsafe", first turn off Smart App Control: open Settings → Privacy & security → Windows Security → App & browser control → Smart App Control settings, choose Off, then run the installer again.
2. In the setup wizard, choose the installation location and click Install to start the installation.
3. On the final page you can select "Run AIxCoding" and "Create a desktop shortcut"; click "Finish" to close the installer.
4. If you did not select "Run AIxCoding", open a new terminal.

### macOS

1. Double-click the downloaded `.pkg` package to open the Install AIxCoding-CLI wizard, which walks through the Introduction, Destination Select and Installation Type pages.
2. If macOS says the package was "Not Opened" (Apple cannot verify the software), open System Settings → Privacy & Security, allow the package to open under Security, then open the package again.
3. On the Installation Type page click Install, and click Close once the installer reports that the installation succeeded.

### Verify the installation

```shell
aixcoding-cli --version
```

The command should print the AIxCoding-CLI version number. The installer configures the command entry automatically.

- Kylin OS / UnionTech OS (Linux): the program is installed to `/opt/aixcoding-cli`; open a new terminal and the `aixcoding-cli` command is ready to use.
- Windows: open a new terminal after installation; if the installer reported that updating the user PATH failed, add `%LOCALAPPDATA%\chrys\bin` to your user `PATH` manually.
- macOS: the program is installed to `/usr/local/lib/aixcoding-cli`; open a new terminal and the `aixcoding-cli` command is ready to use.

On Kylin OS / UnionTech OS or macOS, if the version shown does not match the one you just installed, an old installation's command is most likely still in `~/.local/bin`: run `command -v aixcoding-cli` first to confirm the path actually being hit and check which old command it is before deleting — verify with `/usr/bin/aixcoding-cli --version` (Kylin OS / UnionTech OS) or `/usr/local/bin/aixcoding-cli --version` (macOS) to compare versions.

> **Start instructions**: after installation, start AIxCoding-CLI from a terminal with the `aixcoding-cli` command; you can also open it from the Start menu (Windows), the Applications folder (macOS) or the app menu (Kylin OS / UnionTech OS).

### Uninstall AIxCoding-CLI

Uninstall by install method:

- Windows: open Settings → Apps → Installed apps (Apps & features on Windows 10), find AIxCoding CLI and uninstall it, like any regular Windows program.
- Kylin OS / UnionTech OS (Linux): run `sudo apt remove aixcoding-cli`.
- macOS: delete AIxCoding-CLI from Applications, then delete the `/usr/local/lib/aixcoding-cli` folder and the `aixcoding-cli` and `aixcoding` command files in `/usr/local/bin`; the last two deletions require administrator permission.

Do not use the `aixcoding-cli uninstall` command for any of these three installs: on Kylin OS / UnionTech OS and macOS it does not remove the files the package wrote to system directories, and on Windows it leaves the entry in Installed apps and the Start-menu shortcut behind.

AIxCoding-CLI keeps its data in `~/.chrys` (`%APPDATA%\chrys` on Windows): your settings, API keys, model profiles, agents, skills, sessions and more. Uninstalling keeps this folder; delete it manually if you want to remove everything in it as well.

## 2. Start AIxCoding-CLI in a working directory

Open a terminal (PowerShell on Windows) and enter the `aixcoding-cli` command to start AIxCoding-CLI.

To start it in a specific working directory, first go to that directory (replace `<working-directory>` with the actual path of your working directory):

```shell
cd <working-directory>
```

then enter the start command:

```shell
aixcoding-cli
```

To switch directories after startup, enter `/chdir`; see [Working directory](../guides/daily-use/workspaces.md) for details.

When AIxCoding-CLI starts, the terminal may briefly show `Starting AIxCoding...`, and a loading screen appears while it gets ready. When the main screen appears, it keeps showing that it is loading until the agent is ready.

## 3. Use agents

### Select an agent

AIxCoding-CLI provides two main agents by default: Q&A Agent and Code Agent. Both can read the project, analyze code, and discuss approaches, but they have different roles and tools. Q&A Agent primarily provides read-only capabilities for understanding projects, explaining code, and analyzing problems. Code Agent can modify files and run commands, making it suitable for writing, reviewing, refactoring, debugging, and validating code.

You can switch agents when no agent task is running. Type `#` in the input field to display the agent list above it. Select an agent by clicking it, or use the up and down arrow keys and press Enter. You can also click the agent name in the status bar above the input field to switch agents in the agent selection dialog.

### Use Q&A Agent

Q&A Agent helps you understand a project, analyze code, trace implementations, and discuss approaches **without modifying the project**. It answers based on the project contents and aims to provide evidence you can trace back to its source.

After switching to **Q&A Agent**, type `/new` in the input field and press Enter to start a new session.

The following examples assume the current project is a to-do app and illustrate how to use the agents. Adapt the questions and tasks to your own project.

```text
Analyze the task list implementation and propose a plan for adding a "Clear completed tasks" feature. Explain which files need to change and the implementation steps.
```

Q&A Agent may search for files, read their contents, or run read-only commands. Open the work process to see them. Tool calls appear as cards, grouped under one header while the agent works through them. While they run, the header shows what the agent is doing; once they are done, it says what the calls did, by kind, for example `▸ Read 3 files · searched for 2 patterns · ran 1 command`, and ends with how many failed or were interrupted, if any, which stay in view when the window is too narrow for the whole line. When the agent made a single call there and it succeeded, the header says what that call did instead, for example `▸ Read src/app.py` or `▸ Ran zsh command: Run the tests`; a path inside the folder you work in is shown relative to it. While the agent waits with `sleep`, the header shows why and counts down the time left, for example `Sleeping: Waiting for CI · 29s left`; to stop waiting, open the work process and the cards, then click **Skip**. Once done, it says how long the agent slept and why, for example `▸ Slept 23s: Waiting for CI`. Click the header to show or hide the cards. After completing its analysis, the agent presents an implementation plan.

### Use Code Agent

Code Agent handles tasks that require **modifying files, running commands, and validating results**. It reads the relevant code first, then implements, debugs, or refactors it as requested.

After Q&A Agent provides an implementation plan, you can switch to **Code Agent** in the same session. Switching agents preserves the current session's context, so Code Agent can continue the development task using the existing plan:

```text
Implement the "Clear completed tasks" feature using the plan we just discussed. Modify the code and run the necessary tests.
```

If an approval dialog appears, review the tool call before approving it. Pay particular attention to the command, target files, and scope of its effects, and approve only when they match your expectations. For the behavior of each approval mode, see [Configure approval modes](../guides/configuration/approval.md).

When the task is complete, review the agent's final response and use `/diff` to browse the file changes recorded in the current session. Then use Git or another version control tool to inspect the complete working directory changes. Confirm that the feature works correctly, the necessary tests pass, and there are no unrelated changes. Once you have verified the changes, you can commit them.

### Ask about AIxCoding-CLI itself

You can ask the agent about AIxCoding-CLI in the input field, for example:

- "What features does AIxCoding-CLI offer?"
- "How do I configure an MCP server in AIxCoding-CLI?"
- "How does AIxCoding-CLI's context compaction work?"

The agent looks up the answer in the user guide that comes with your installed version and tells you which pages it used. If a feature described in the guide is not turned on for the current agent, the answer says so. If the agent cannot read files, it tells you that it could not check the guide.

To read the guide yourself, type `/help` or press **F8**.

### Write multi-line messages

Press **Enter** to send a message, and **Shift+Enter**, **Ctrl+Enter** or **Ctrl+J** to start a new line. Press **Ctrl+O** to write in a larger editor.

Some terminals, including macOS's built-in Terminal, can't tell Shift+Enter or Ctrl+Enter apart from Enter and send the message instead. Use Ctrl+J there.

In other multi-line fields, **Enter** and **Shift+Enter** start a new line. In the Ctrl+O editor, press **Ctrl+O** or **Ctrl+Enter** to commit.

### Run commands in the built-in terminal

When the agent is idle, type `!` in an empty input field to open a shell in the current working directory. Outside full-screen apps like vim, press **Esc** twice to return to chat while leaving the shell running; run `exit` to close the shell. During an active turn, a leading `!` stays in your message as plain text.

## 4. End the session

To finish using AIxCoding-CLI, type `/exit` or press `Ctrl+Q` to exit.

## 5. Next steps

You have installed AIxCoding-CLI and learned the basics of Q&A Agent and Code Agent, including how to use them together in the same session to complete a development task.

You can continue exploring:

- [Configure models](../guides/configuration/models.md) to create, clone, and manage the models you use; models assigned by the administrator are ready to use as they are
- [Configure agents](../guides/configuration/agents.md) to create or modify agents and set their instructions, models, tools, and sub-agents
- [Working directory](../guides/daily-use/workspaces.md)
- [Configure approval modes](../guides/configuration/approval.md)
- Extend AIxCoding-CLI with skills and MCP

---
