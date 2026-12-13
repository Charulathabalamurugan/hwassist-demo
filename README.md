# Local hardware Q&A assistant (Linux)
Run (Python 3.9+, no pip installs): `python3 assistant.py` · Test: `python3 test.py`
Local LLM (recommended): install Ollama, `ollama pull llama3.2`, then `OLLAMA_MODEL=llama3.2 python3 assistant.py`
Without it, a rule-based router answers.
Tools used: lsblk (util-linux), lspci (pciutils), dmidecode.

## Root access (RAM slots only)
Do not run the app as root. Allow one exact command with `sudo visudo` (check path with `which dmidecode`):
`yourusername ALL=(root) NOPASSWD: /usr/sbin/dmidecode -t memory`

## Design choices
| Method | Verdict |
|---|---|
| Fixed menu / scripts (traditional) | reliable but no natural language |
| LLM writes shell commands | flexible but unsafe |
| LLM answers from memory | invents specs |
| **Used: LLM calls fixed tools, parsed JSON, rule fallback** | natural, safe, works offline |

- Safety: no shell, fixed commands, model arguments ignored, unknown tool names dropped.
- Accuracy: temperature 0; an answer with numbers not found in the data is replaced by the template. This check does not catch wrong words.
- Privacy: everything stays on the machine.
- Portability: missing tools or permissions give "I don't know". Non-PCI GPUs (many ARM boards) are not detected.

## Against the reference guide
Used: allow-list, no shell, scoped sudo, tool discovery, cached results for follow-ups, /sys DMI fallback, local LLM.
Not used: Typer/Textual and `jc` (extra installs), background root daemon (too much for a demo), cloud LLM (privacy).

## Windows
`python test.py` then `python assistant.py` in PowerShell. Uses constant PowerShell/CIM queries (tools_win.py); no admin or sudo steps.
Values come from firmware and can be incomplete. Tested with sample data only, not on a real Windows machine.
