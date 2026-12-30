# Configure models

A model profile contains the information needed to connect to a model service. This guide explains how to create, clone, edit, switch, and delete model profiles in the terminal user interface (TUI). Once saved, profiles let you switch between tasks without entering connection parameters again.

## 1. Where models come from

Models in AIxCoding-CLI come from two channels: **assigned by the administrator** and **created by you**. They are managed differently.

- **Models assigned by the administrator**: these are distributed centrally by the administrator through the server. After you sign in, they appear automatically in the model selection list and are ready to use. Assigned models are maintained by the server and follow the server-side catalog automatically (added, changed, or removed there). They do not appear in the list of the "Model Configuration" window and cannot be edited or deleted locally.
- **Models you create**: create, clone, edit, and delete them in the "Model Configuration" window. Their profiles are saved locally.

Before using a model, [sign in](../../start/login.md#signing-in-and-sign-in-state) first; after signing in, you can use the default assigned model.

## 2. Open the model configuration window

Open the "Model Configuration" window in any of these ways:

- Press **F4**.
- Click `f4 Models` at the bottom of the interface.
- Enter `/models` in the input field.

The list on the left shows the model profiles you created (models assigned by the administrator are not in this list). The form on the right shows the currently selected profile.

While a task is running, the "Model Configuration" window opens in read-only mode. You cannot create, edit, or delete profiles. Wait for the task to finish before changing the configuration.

## 3. Manage model profiles

### Create a model profile

1. Click "New".
2. Enter a "Profile Name" of your choice, such as `My Model`.
3. In the "Model Options" section, select the "Provider" and "API Style". Before configuring it, check the model service's documentation for supported APIs and follow its recommendation when choosing "Chat Completions" or "Responses". If the service supports only one API, select its corresponding style; if it supports both, choose according to the service's recommendation or your needs.
4. Fill in "Base URL" and "API Key" as needed (leave them blank to use the address and environment variable shown in gray), then enter the model ID; click "Fetch" next to the "Model" input to choose from the service's model list; it lists every model, with those containing the text you entered shown first. If "API Key" uses a `{{!command}}` placeholder, fetching is disabled and you must enter the model ID manually.
5. Set "Max Context Window" and the "Max Output Tokens" field according to the provider's documentation.
6. Adjust "Streaming", "Vision Model", and "Connection Options" as needed. "Streaming" is on for a new profile.
7. Click "Save".

**Notes:**

- Clicking "New" immediately creates and saves a blank profile. You must click "Save" for any subsequent entries or changes to take effect. Closing the window does not delete the blank profile you created.
- The profile name identifies the model profile in the interface and is not sent to the model service. It cannot be empty or duplicate an existing name (case-insensitive). Names can contain Chinese characters, spaces, letters, numbers, and common symbols.
- A profile with missing required information, such as the model ID or token limits, does not appear in the model selection list.
- Model IDs may use characters from any language, as some gateways name models that way. The request body sends the name exactly as written. The `Chrys-Model-Id` header carries an all-ASCII ID unchanged, and percent-encodes an ID only when it contains other characters, so a literal `%` in an ASCII ID is not encoded. A gateway should decode that header only for non-ASCII IDs, or match on the request body's `model` instead. A model ID still cannot contain control characters or start or end with whitespace.
- With "Streaming" on, the reply appears as the model writes it. While it is being written, the text and the bar to its left are gray. When it turns out to be the final reply, the bar turns green and the text takes its normal color; text the model wrote before using tools stays gray. A long reply can take longer than "HTTP Read Timeout (s)" as long as the model service keeps sending it; the timeout applies only when the service stops sending for that long. Profiles that an earlier version saved with "Streaming" unchecked now stream too; to turn it off, uncheck "Streaming" and save again.
- With "Vision Model" on, images are sent to the model in PNG, JPEG, GIF, or WebP format. An image a tool returns in another format is sent as a short note that the image was left out, and the conversation continues.
- An image larger than the image size limit that you attach or the agent views is sent to the model as a JPEG within the limit: AIxCoding-CLI scales it down to at most 2048 pixels on its longer side, and further if it is still too large. The limit is 256 KB unless you change "Image size limit (KB)" on the "Tools" tab of "Settings". The image file itself is not changed. An image can be up to 50 MB and 80 million pixels. If a request with images fails because it is too large, lower the limit and retry: images sent earlier in the session are compressed to the new limit too.
- If no usable model profile existed before, the new profile automatically becomes the current model profile after you save it and close the window. If another model profile is already in use, saving a new profile does not automatically switch models.

### Clone a model profile

Clone an existing profile when you need another profile with mostly the same parameters. For example, you might use a different model ID from the same provider, or set different context and output limits for the same model.

1. Select the model profile to copy in the list on the left.
2. Click "Clone".
3. AIxCoding-CLI creates and selects a copy containing all fields from the original profile, and generates a unique name for it.
4. Edit the profile name and any fields you want to change.
5. Click "Save".

Clicking "Clone" saves the copy immediately, but does not switch the current model to the copy.

### Edit a model profile

1. Select a model profile in the list on the left.
2. Edit the fields you want to change.
3. Click "Save".

If you edit the model profile currently in use, the updated configuration applies to subsequent requests after you save it and close the configuration window.

### Delete a model profile

Delete a custom model profile. Once you are sure you no longer need the profile:

1. Open the "Model Configuration" window.
2. Select the profile to delete in the list on the left.
3. Click "Delete".
4. In the confirmation window, check the profile name again, then click "Delete".

AIxCoding-CLI keeps at least one model profile, so "Delete" is unavailable when only one profile remains in total (administrator-assigned models included). Models assigned by the administrator are not in this list: you can therefore delete every profile you created, and a new blank profile is created automatically so you can continue. If you delete the profile currently in use, AIxCoding-CLI automatically switches to another selectable profile after you close the configuration window.

## 4. Switch and verify model profiles

### Switch the current model profile

You can switch model profiles by clicking the model profile name or using the input field. Both models assigned by the administrator and profiles you created appear in the switch list.

To switch by clicking the model profile name:

1. Click the model profile name in the status bar above the input field (for example `T-MTP Qwen3.6`) to open the model selection window.
2. Click a model profile, or select one with the Up and Down arrow keys and press Enter to confirm.

To switch quickly from the input field:

1. Enter `$` in the input field. The model profile list appears above it.
2. Continue typing the profile name to filter the results.
3. Use the Up and Down arrow keys to select a model profile, then press Enter to confirm.

After switching, the status bar shows the new model profile name. The profile currently in use appears in gray in the list, with a hollow circle before its name. Profiles with missing required fields do not appear in the list.

Administrator-assigned thinking models also show their thinking state after the name in the status bar: `·` followed by the level when thinking is on (for example `·high`), and `·关闭` when it is off. See "Set the thinking mode and effort" below.

If the model profile name in the status bar is grayed out, the current agent is bound to a specific model profile, and clicking it only shows a notice about the binding. In this case, entering `$` does not display the model profile list either. You must first [change the agent's model settings](./agents.md#set-the-model-an-agent-uses)(see “Set the model an agent uses”) before you can switch model profiles. You also cannot switch while the agent is running.

### Set the thinking mode and effort

Administrator-assigned thinking models can turn thinking off; models with two or more levels can also choose an effort level. Models you create yourself do not have this option.

Enter `/think` in the input field:

- Without an argument it lists the current model's options with **●** marking the current one: models with two or more levels offer "关闭" (off), "默认" (default) and the levels. The levels currently provided are `low`, `medium` and `high`; the list shown is authoritative. "默认" uses the default level the server assigns to the model.
- With an argument it switches directly, for example `/think high`.

The choice applies to the current model only. It is saved immediately, takes effect on the next turn and survives a restart; other models keep their own settings. It cannot be changed while the agent is running.

If AIxCoding-CLI reports "当前模型不支持思考设置" after you run the command, the model does not support thinking settings and there is nothing to set.

### Verify a model profile

Click "Test" in the "Model Configuration" window to check the current form values before saving; this sends a short request and uses a small number of tokens.

After switching models, submit the following in the input field:

```text
Hello
```

AIxCoding-CLI should respond with a greeting. If the model service returns an error, check the model ID, base URL, API key, and other model profile settings.

---
