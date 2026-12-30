# Automatio for Ulauncher

[Automatio](https://automatio.ai) is an AI agent for automation, coding and research. This extension gives it a task from [Ulauncher](https://ulauncher.io) and shows the result there.

![The newest tasks, and the result of one of them (sample data)](docs/tasks.png)

## Use

| Type | Then |
| --- | --- |
| `aut compare the prices of three standing desks` | Enter starts the task. The agent works in the cloud, and a notification tells you when it is done. |
| `aut` | Your newest tasks. Enter shows the result, and Enter again copies it. |
| `aut` and some words, **Search the web** | Lists the results. Enter opens a page. |
| `aut example.com/article` | Copies the main text of the page as Markdown. |

A task takes from ten seconds to many minutes. Nothing is sent while you type, only when you press Enter. `aut` alone asks for the list of your tasks.

## Set up

1. In Ulauncher, open Preferences, Extensions, Add extension, and paste `https://github.com/automatio-co/automatio-ulauncher`.
2. Sign up at [automatio.ai](https://automatio.ai). It is free and starts with 1,000 credits, with no card.
3. Open [Integrations, API Keys](https://automatio.ai/integrations?tab=api-keys) and press **Generate Key**. Tick **Agent runs** for tasks and **Data tools** for searching and reading pages. **Max credits per job** limits what one task can spend.
4. Paste the key into the preferences of the extension and press Save.

Tasks, searches and page reading use credits. When the free ones are used up, paid plans start at $18 a month ([pricing](https://automatio.ai/pricing)).

Tested with Ulauncher 5.16. It needs no extra Python packages.

## Your data

- The extension talks to one service, `https://automatio.ai`: your API key with the task, search or web address you chose.
- Automatio keeps your tasks and results in your account until you delete them: [privacy policy](https://automatio.ai/privacy), [terms](https://automatio.ai/terms-of-service).
- Ulauncher keeps your key as plain text in its settings on your computer.
- There is no telemetry. Results are written by an AI and can be wrong: check them before you rely on them.

## Help

Write to [support@automatio.ai](mailto:support@automatio.ai) or open an issue here. Tests: `python3 test/test_automatio.py`. On every push, GitHub Actions also works through the extension in the real Ulauncher (`e2e/run.sh`). MIT license.
