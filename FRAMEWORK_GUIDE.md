# Changing the agent framework without breaking Unreal

This repository is the **brain** of the virtual human: it decides *what* the character says. Everything about *how*
the character says it (voice, gaze, gestures, lip sync) lives in a separate project, the SmartBody/MetaHuman app
("the app" below), and never needs to change when the brain changes.

This guide says what you may change freely, what you must keep, and how to check a new framework before you run it
with Unreal.

## 1. How the two sides meet

```
  The app (other repository)                                         This repository
  ───────────────────────────────────────────────────────          ─────────────────────────────
  Unreal chat panel                                                 server.py (port 8010)
     │  the line you type                                              │
     ▼                                                                 │
  agent bridge (services/agent_bridge, port 7401) ── POST /turn ──▶  your framework:
     │                                               {"text": line}   one model, several agents,
     │                                      ◀──────  {"text": answer} tools, memory, ...
     │  answer, cleaned
     ▼
  SIMA (port 7402): picks gestures, nods, expressions → BML
     │
     ▼
  Unreal: voice, gaze, gestures, lip sync on the MetaHuman
```

Unreal never talks to this repository. The only connection is two HTTP routes on one address, and the app knows
only that address (`agent_url` in its local config, `http://127.0.0.1:8010` by default). **Anything behind those
two routes can change without touching Unreal or the app.**

## 2. The contract: what must stay the same

### 2.1 Routes

| Route | Request body | Response body (HTTP 200) | When the app calls it |
|---|---|---|---|
| `POST /turn` | `{"text": "<what the person typed>"}` | `{"text": "<what the character says>"}` | Every chat line |
| `POST /reset` | `{}` | anything in JSON, e.g. `{"ok": true}` | Once when the app starts (a new conversation), before the first `/turn` |

- The field names are exactly `text`, lowercase. Other fields in the response are ignored, so you may add some
  (e.g. `"agent": "planner"` for your own debugging).
- Any non-200 answer, or no answer, shows up in the app's chat panel as the turn's error, with the first 300
  characters of your response body. A useful error message in the body is worth writing.
- The address is set in the app's local config, not here: if you change the port or run the brain on another
  machine, change `agent_url` there (and `--host`/`--port` here). Note: `--host 0.0.0.0` exposes the server to the
  network; keep `127.0.0.1` unless the app really runs on another machine.

### 2.2 Time

The answer must come back in **under 55 seconds**. The app's bridge waits 55 s, and Unreal itself gives up on a
request after 60 s. A single local or frontier model answers in about 1 s, but a multi-agent chain (planner → writer
→ critic, tool calls, retries) adds up: measure it (section 5). The person is waiting in front of the character, so
aim for a few seconds anyway.

The first request after Ollama has been idle can take up to ~40 s while the model loads; that is still inside the
limit.

### 2.3 What the answer must look like

The whole answer is spoken aloud and timed word by word with gestures, so it must be **only the words the character
says**:

- Two to four sentences is a good length for a conversation (the current prompt asks for that). Long answers work
  but keep the person waiting while the character talks.
- No stage directions (`*sighs*`, `(crosses arms)`), no markdown (`**bold**`, lists, headings), no emojis, no
  speaker labels (`Boss:`), no JSON.
- One answer, not several alternatives.

The app's bridge removes stage directions in brackets or asterisks, `**`, emojis, curly quotes and dashes as a
safety net, but it cannot fix everything (a speaker label, a list, a JSON object or a note to another agent would be
spoken). **Your framework is responsible for returning clean speech.** In a multi-agent setup, make sure only the
final, speaking agent's text is returned, never the internal messages between agents.

### 2.4 Memory

`/reset` must clear the conversation memory: the app calls it when it starts so that each session starts afresh.
If your framework keeps memory in several places (each agent's history, a summary, a vector store), clear all of
the conversation-specific ones. Long-term knowledge that should survive sessions (a persona, facts about the world)
may stay.

`/turn` calls arrive one at a time (the bridge sends the next line only after the previous answer), so you do not
need locking for a single user.

## 3. What you may change freely

Everything else, for example:

- **The model:** another Ollama model, a frontier model through its provider's API, or several models.
- **The framework:** plain Python, LangGraph, AutoGen, CrewAI, your own orchestrator, tools, retrieval.
- **The persona and prompts:** `SYSTEM_PROMPT` in `server.py` today.
- **The web server:** FastAPI/uvicorn today; any server works as long as section 2 holds.
- **Files, dependencies, folder layout** of this repository.

None of these needs a change in the app or in Unreal, and nothing there needs to be rebuilt.

## 4. Recipes

### 4.1 Swap to a frontier model

1. Install the provider's Python SDK and add it to `requirements.txt`.
2. In `server.py`, replace the `httpx.post(OLLAMA_URL, ...)` call inside `turn()` with the provider's chat call,
   passing the same `history` list (system prompt + alternating user/assistant messages). Keep appending the reply
   to `history` and returning `{"text": reply}`.
3. **Keys stay out of this repository.** Put the key alone in a file in your home folder, for example
   `C:\Users\<you>\.config\unrealaiconnection\<provider>-key`, and read it at startup:

   ```python
   from pathlib import Path
   API_KEY = (Path.home() / ".config" / "unrealaiconnection" / "provider-key").read_text().strip()
   ```

   `.gitignore` also ignores `.env`, `*.key` and `*-key` files in case one lands in the folder, but a key file
   outside the repository cannot be committed by accident at all.
4. Frontier models write longer, more "written" answers: keep the spoken-style instruction in the system prompt
   (section 2.3).

### 4.2 Make it multi-agent

Keep `server.py` as the thin HTTP layer and put the framework behind one function:

```python
def respond(user_text: str) -> str:
    """Runs the whole agent system for one turn and returns only what the character says."""
    ...

@app.post("/turn")
def turn(msg: UserTurn):
    return {"text": respond(msg.text)}

@app.post("/reset")
def reset():
    clear_all_conversation_memory()
    return {"ok": True}
```

Inside `respond`, anything goes: a planner agent, a character agent, a critic that rewrites the answer for speech,
tools. Rules from section 2 that matter most here: return only the final spoken text (2.3), stay well under 55 s
in total (2.2), and clear every agent's conversation memory on `/reset` (2.4).

### 4.3 Let the framework also choose the gestures (instead of SIMA)

This one *does* need a small change on the app side, so plan it with whoever maintains the app. The app asks a
second service, `POST /bml {"text": answer}` → `{"bml": "<BML block>"}`, for the character's behaviour; today that
service is SIMA. Your framework could offer that route too, but the app starts its behaviour service itself, so a
small bridge like the dialogue one is needed on the app side to point it at this repository. Until then, the app
keeps using SIMA, which works with any answer that follows section 2.3.

## 5. Checking a change before running Unreal

Start the server (from this folder):

```powershell
python -m uvicorn server:app --host 127.0.0.1 --port 8010
```

On Windows with Smart App Control on, start it with this command rather than `start_server.bat`: Smart App Control
blocks unsigned `.bat` files.

Then, in a second PowerShell window, run the same calls the app makes, in the same order, and time them:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8010/reset -ContentType "application/json" -Body '{}'
Measure-Command { $r = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8010/turn -ContentType "application/json" -Body '{"text": "Sorry I am late, my bus broke down."}' } | Select-Object TotalSeconds
$r.text
```

Checklist:

- [ ] `/reset` answers with HTTP 200.
- [ ] `/turn` answers with `{"text": ...}` in well under 55 s (try a few lines, and the first one after a restart).
- [ ] The text is only spoken words: no `*...*`, `(...)`, `**`, lists, labels or JSON (2.3).
- [ ] After `/reset`, the agent no longer remembers earlier lines (ask "What is my name?" after telling it).
- [ ] No key or secret in `git status` before you commit.

When all of these pass, start the app as usual; nothing in it needs to change.

## 6. Where the other side's settings are (for reference)

These live in the app's repository, not here; you only need them if you move the brain to another address.

| What | Where in the app | Value today |
|---|---|---|
| Address of this server | `agent_url` in the `"dialogue"` part of the app's local config | `http://127.0.0.1:8010` |
| The bridge (cleanup, reset, 55 s limit) | `services/agent_bridge/server.py` | |
| How to switch the app to this server and back | `docs/install.md`, section 3.6 | |
