# Install and use skills

A skill is a reusable set of instructions that can include reference materials and scripts to extend an agent's ability to handle specific tasks. This guide explains how to install skills for agents of the "Built-in" type, confirm that they have loaded, and use them.

## 1. Skill installation locations

Choose an installation location based on where the skill should be available and whether it needs to be shared:

| Location | When to use it | How AIxCoding-CLI loads it |
| --- | --- | --- |
| AIxCoding-CLI user skills directory | Make skills available to all agents of the "Built-in" type in AIxCoding-CLI | Always loaded automatically |
| Agent Skills shared directory | Share skills between AIxCoding-CLI and other tools that support Agent Skills | Loaded automatically by default; can be disabled per agent |
| `<working-directory>/.agents/skills` | Make skills available only in the current working directory | Loaded only after you turn on “Load working directory skills”; can also be disabled per agent |
| `.agents/skills` in a workspace folder | Available to conversations in the workspace | Requires “Load working directory skills” and the agent’s working-folder skills option |
| Custom directory | Load skills from a specific location | Must be added manually to the corresponding agent's configuration |

Here, `<working-directory>` is the current working directory. When the working directory has skills that are not loaded, AIxCoding-CLI shows a notice. When you switch working directories or workspaces, AIxCoding-CLI reloads the skills from the new working directory.

The skills directories have the following paths on each platform:

| Directory | macOS and Linux | Windows |
| --- | --- | --- |
| AIxCoding default user-level skills directory | `~/.chrys/skills` | `%APPDATA%\chrys\skills` |
| AIxCoding-CLI user skills directory | `~/.aixcoding/skills` | `%USERPROFILE%\.aixcoding\skills` |
| AIxCoding marketplace skills | `~/.aixcoding/market-skills` | `%USERPROFILE%\.aixcoding\market-skills` |
| AIxCoding team skills | `~/.aixcoding/team-skills/<team>` | `%USERPROFILE%\.aixcoding\team-skills\<team>` |
| IDE skills | `~/.aixcoding_intellij/{skills,market-skills,team-skills/<team>}` | `%USERPROFILE%\.aixcoding_intellij\{skills,market-skills,team-skills\<team>}` |
| Desktop installation storage skills | mac:  `~/Library/Application Support/AIxCoding/users/<key>/private/skills/system`<br>linux:  `${XDG_CONFIG_HOME:-~/.config}/AIxCoding/users/<key>/private/skills/system` | `%APPDATA%\AIxCoding\users\<key>\private\skills\system`<br>`%APPDATA%\AIxCoding\<env>\users\<key>\private\skills\system` |
| Agent Skills shared directory | `~/.agents/skills` | `%USERPROFILE%\.agents\skills` |
| AIxCoding workspace Skills directory | `<cwd>/.aixcoding/skills` | `<cwd>\.aixcoding\skills` |
| AIxCoding workspace agents Skills directory | `<cwd>/.agents/skills` | `<cwd>\.agents\skills` |
| agents directory of a registered workspace reference folder | `<folder>/.agents/skills` | `<folder>\.agents\skills` |


For the default installation locations, copy or move the skill directory to the corresponding location. For a custom directory, there is no need to move the skill; add its directory to the corresponding agent's configuration.

AIxCoding-CLI searches for `SKILL.md` files in configured skills directories and up to two levels of subdirectories. Once it finds a `SKILL.md`, it recognizes the containing directory as a skill directory and stops searching for nested skills within it.

## 2. Install and enable skills

The AIxCoding-CLI user skills directory is always loaded automatically. The Agent Skills shared directory is also loaded automatically by default. The current working directory's skills directory loads once “Load working directory skills” is on. If a source has been disabled in the agent's configuration, enable it again. For a custom directory, add it to the corresponding agent's configuration.

To define an inline skill without files directly in an agent's YAML, see [Agent profile reference](../../reference/agent-profile.md#skillsinline).

To check or adjust an agent's skill configuration:

1. Enter `/agents skills` in the input field to open the current agent's "Skills" tab. To configure another agent, select it in the list on the left.
2. Confirm that the source corresponding to the skill's location is enabled:

   * "Load skills from user folder (if present)" corresponds to the Agent Skills shared directory.
   * "Load from working & reference folders (if present)" corresponds to `<working-directory>/.agents/skills` and `.agents/skills` in workspace reference folders. It takes effect only while “Load working directory skills” is on in “Settings → Safety → Working directory trust”.

3. If the skill is in another directory, click "+ Add" and enter the directory containing the skill:

   * For a path relative to the working directory, select "Relative path".
   * For an absolute path, clear "Relative path".

4. If the skill includes scripts, confirm that their extensions are listed in "Allowed Script Extensions". The defaults are `.py`, `.sh`, and `.ps1`; other available extensions include `.ts`, `.js`, and `.rb`. The interpreters required to run the scripts must already be installed. On Windows, `.sh` scripts need a Windows `bash`, such as the one Git for Windows installs; WSL's `bash` is not used.
5. To adjust the maximum runtime for skill scripts, enter a positive integer in "Script Execution Timeout (seconds)".
6. Click "Save".

> **Note**: Skill scripts run as local processes without sandbox isolation. Before installing a third-party skill, inspect its `SKILL.md`, scripts, and other related files, and install skills only from trusted sources. AIxCoding-CLI runs skill scripts through the `run_skill_script` tool. Whether this tool requires confirmation depends on the agent's approval rules and the [current approval mode](../configuration/approval.md).

When a skill script prints more than 32 MiB to standard output or standard error, AIxCoding-CLI keeps only the beginning and end of that output; the middle is not saved, and the result tells the agent how much was left out.

## 3. Confirm that skills have loaded

When an agent and its local sub-agents load together with the same skills directories and scanning options, AIxCoding-CLI scans those files once for that load. Each agent keeps its own skill configuration and script settings. The loading dialog shows which sub-agent is loading skills. Files edited during loading are picked up on a later refresh.

After you save the agent's configuration and return to the session, AIxCoding-CLI reloads its skills. If you add skill directories or change their files directly on disk, AIxCoding-CLI does not monitor those changes in real time. The next time you send a message or run `/reload`, AIxCoding-CLI rescans the current agent's enabled skills directories before processing the message.

Use either of the following methods to confirm that a skill has loaded:

* Enter `/` in the input field, then start typing the skill name (for example, `/release-`). The autocomplete list filters matches as you type. If the skill name appears in the "Loaded skills" group, it has loaded.
* Enter `/runtime`, or click the skill count at the right end of the status bar above the input field, to open "Runtime Details". Check the skill name and source in the "Skills" tab.

If the skill does not appear, check the following in order:

* For the Agent Skills shared directory or working directory skills directory, confirm that the corresponding option is enabled (the working directory skills directory also needs “Load working directory skills”). For a custom directory, confirm that it has been added to the current agent.
* Confirm that the skill directory is at the selected location or within at most two levels of subdirectories.
* Confirm that the skill meets the [basic requirements for creating skills](#basic-requirements-for-creating-skills).

## 4. Use skills

Skills usually do not need to be invoked manually. When a task matches a skill's description, the agent automatically loads its full instructions and follows them to complete the task. For example:

```text
Draft release notes based on the changes in the current repository since the previous release.
```

You can also explicitly invoke a loaded skill by starting a message with `/skill-name`. For example:

```text
/release-notes Draft release notes based on the changes in the current repository since the previous release.
```

If the skill name matches a built-in AIxCoding-CLI slash command, you cannot invoke it explicitly with `/skill-name`. In that case, name the skill directly in your message, for example:

```text
Use the release-notes skill to draft release notes based on the changes in the current repository since the previous release.
```

The first time the skill loads in the current session, a `load_skill` tool call card appears with the skill name `release-notes`. The agent then follows the skill's instructions to complete the task.

## 5. Priority for skills with the same name

Skills loaded from the [installation locations](#1-skill-installation-locations) listed earlier are directory-based skills, each containing a `SKILL.md`. AIxCoding-CLI also supports inline skills defined directly in an agent profile. These do not require a skill directory or `SKILL.md`.

If multiple skills have the same name, AIxCoding-CLI loads only the one with the highest priority. Priority, from highest to lowest, is:

1. Directories added manually in the agent's "Skills" tab, with those higher in the list taking priority (new directories are added at the top).
2. AIxCoding default user-level skills directory
3. AIxCoding workspace Skills directory
4. AIxCoding-CLI user skills directory
5. AIxCoding marketplace skills
6. AIxCoding team skills
7. IDE skills (the same three kinds of directory: user, marketplace and team)
8. Desktop installation storage skills
9. Agent Skills shared directory
10. AIxCoding workspace agents Skills directory (included only after “Load working directory skills” is turned on)
11. agents directory of a registered workspace reference folder (in workspace folder order, under the same switch)
12. Inline skills in the agent profile, in definition order; directory skills take priority over inline skills with the same name

Note the difference: the AIxCoding workspace Skills directory (`<cwd>/.aixcoding/skills`) is AIxCoding’s own directory and is loaded automatically by default; the AIxCoding workspace agents Skills directory (`<cwd>/.agents/skills`) is the standard Agent Skills location and is loaded only after you turn on “Load working directory skills”.

If multiple skills with the same name exist within one installation location or custom directory, their discovery order is unspecified. To ensure that a particular version loads, keep only that version.

## 6. Appendix

### Basic requirements for creating skills

Each skill uses its own directory with a `SKILL.md` at the directory root. The following is a minimal skill that AIxCoding-CLI can load:

```markdown
---
name: release-notes
description: Draft user-facing release notes from commit history
---

# Draft release notes

1. Read the commit history since the previous release.
2. Group changes into additions, fixes, and compatibility changes.
3. Include only changes observable to users.
```

#### Write `SKILL.md`

UTF-8 is recommended for `SKILL.md`. AIxCoding-CLI also detects common legacy encodings such as GBK/GB18030 and BOM-marked UTF-16/UTF-32. The file starts with a YAML configuration block enclosed by `---`, also called frontmatter, followed by instructions for the agent. The frontmatter should be a valid YAML mapping; if it is not valid YAML, AIxCoding-CLI tries to read it line by line and logs a warning. AIxCoding-CLI validates the file as follows:

| Content | Loading requirements |
| --- | --- |
| frontmatter | Required; the top-level content must be a YAML mapping, without anchors (`&`) or aliases (`*`), at most 16,384 characters long and nested at most 64 levels deep |
| `name` | Required; must exactly match the skill directory name; 1-64 characters long; may contain only lowercase letters, digits, and hyphens (`-`). Uppercase letters, underscores (`_`), and other characters are not allowed. Must not start or end with a hyphen or contain consecutive hyphens |
| `description` | Required; text of at most 1,024 characters. Describe both the skill's purpose and when to use it to help the agent decide when to load it |
| `compatibility` | Optional; text of at most 500 characters |
| `license`, `allowed-tools` | Optional; AIxCoding-CLI reads their text without further validation |
| `metadata` | Optional; must be a YAML mapping whose values are plain text or numbers, otherwise AIxCoding-CLI does not retain this field |
| Body | AIxCoding-CLI imposes no additional length or structure restrictions |

Use valid YAML for the frontmatter to ensure that the skill loads reliably. AIxCoding-CLI does not load a skill if its file cannot be decoded using the detected encoding, if its frontmatter, `name`, or `description` is missing, or if field values fail the validation rules above. An optional field given as a list or mapping is ignored.

The optional fields serve the following purposes:

* `compatibility`: Describes the runtime environment the skill depends on, such as supported products, required system packages, or network access requirements.
* `license`: Declares the skill's license. This can be a license name or the name of a license file in the skill directory.
* `allowed-tools`: Declares tools that may be approved in advance under the Agent Skills specification. This field is still experimental. AIxCoding-CLI currently only reads and retains its value; it does not automatically grant tool permissions based on it.

AIxCoding-CLI skill directories and the `SKILL.md` format follow the common Agent Skills specification. For details on these fields and the complete skill specification, see the official Agent Skills specification.

#### Add scripts and resources

A skill can include scripts, reference materials, and other text resources as needed.

For example:

```text
release-notes/
├── SKILL.md
├── scripts/
│   └── collect.py
├── references/
│   └── style-guide.md
└── assets/
    └── template.html
```

AIxCoding-CLI recognizes text files as skill resources only if they have one of these extensions: `.md`, `.txt`, `.rst`, `.html`, `.htm`, `.xml`, `.svg`, `.json`, `.jsonl`, `.yaml`, `.yml`, `.toml`, `.csv`, `.tsv`, `.ini`, `.cfg`, `.css`.

Text resources use the same automatic encoding detection as `SKILL.md`; UTF-8 is recommended. In addition:

* Script extensions must be listed in the agent configuration's "Allowed Script Extensions".
* AIxCoding-CLI reads files at the skill directory root and up to two levels of subdirectories. For example, it discovers `guide.md`, `references/guide.md`, and `references/api/guide.md`, but ignores `references/api/v1/guide.md`.
* Within a skill directory, AIxCoding-CLI skips files and directories accessed through symbolic links or Windows directory junctions. Both point to other locations on disk. To use their contents, place the actual files in the skill directory.

Files that do not meet the extension, directory depth, or link rules do not appear in the skill's resource or script list. A missing, inaccessible, or undecodable resource fails when read. These issues do not prevent an otherwise valid `SKILL.md` from loading.

---
