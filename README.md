# Unreal AI Connection

The brain of a conversational virtual human: an LLM agent behind a small HTTP server. Today it is one agent
(Qwen 3.5 9B, thinking off, running locally through Ollama) playing an improv boss.

It is used by the SmartBody/MetaHuman conversation app (a separate repository): the line typed in the app's chat
panel comes here, and the answer goes on to SIMA (gestures) and the MetaHuman in Unreal (voice, gaze, lip sync).
This repository knows nothing about Unreal; the two sides meet only through the two routes below.

**To change the model or the framework (multi-agent, a frontier model, ...) without breaking Unreal, read
[FRAMEWORK_GUIDE.md](FRAMEWORK_GUIDE.md).**

## Run

Once:

```powershell
pip install -r requirements.txt
ollama pull qwen3.5:9b
```

Each time, start this server **before** the app, and leave its window open:

```powershell
cd C:\Users\Public\UnrealAIConnection; python -m uvicorn server:app --host 127.0.0.1 --port 8010
```

It is ready when it prints `Application startup complete.` Then start the app (its own `docs/install.md`, section
3.6, says how it is pointed at this server).

`start_server.bat` runs the same command with `--reload` in its own window, but on Windows with **Smart App
Control** on, double-clicking it shows "Smart App Control blocked an app that may be unsafe": Smart App Control
blocks unsigned `.bat` files. Keep Smart App Control on and use the PowerShell command above instead.

Port 8010 is used because Unreal Editor already listens on port 8000.

## Using it from another account on this computer

The folder is `C:\Users\Public\UnrealAIConnection`, so every account on the computer can open and run it. Each
account sets up its own side once:

1. **Python packages.** Packages are installed per account, so run `pip install -r requirements.txt` in this folder
   from that account.
2. **Ollama and the model.** Ollama is installed per account on Windows, and so are its models: install Ollama and
   run `ollama pull qwen3.5:9b` from that account.
3. **Git (only to commit or pull).** Git refuses a repository created by another account ("detected dubious
   ownership"). Allow this one folder, once, from that account:

   ```powershell
   git config --global --add safe.directory C:/Users/Public/UnrealAIConnection
   ```

   Commits and pushes go to whichever GitHub account that person signs in with, so they need write access to the
   repository on GitHub (Settings > Collaborators).

Only one copy of the server can run at a time on port 8010; if two people are signed in at once, the second start
fails with "address already in use".

The system prompt (`SYSTEM_PROMPT` in `server.py`) is read once at startup. After changing it, restart the server,
or add `--reload` to the command so it restarts whenever `server.py` is saved. A restart also clears the
conversation memory.

## API

- `POST /turn` with `{"text": "Hello"}` returns `{"text": "<agent reply>"}`
- `POST /reset` clears the conversation memory

The full contract (time limit, what the answer may contain, memory) is in [FRAMEWORK_GUIDE.md](FRAMEWORK_GUIDE.md),
section 2.

## Test

PowerShell:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8010/turn -ContentType "application/json" -Body '{"text": "Hello"}'
```

## Other files

`UNREAL_CONNECTION_GUIDE.md` and `guide.txt` describe the first connection test, before the app: a PlayerController
calling this server through the VaRest plugin (the AgentChat plugin). The app does not use that route; its own chat
panel replaces it.

## How to run the project in Unreal

Talk to the character (every time you want to use it):

1. Make sure Ollama is running. Its llama icon should be in the system tray, bottom right. If it isn't, open
   "Ollama" from the Start menu.
2. Open PowerShell and paste this. Leave the window open.

   ```powershell
   cd C:\Users\Public\UnrealAIConnection; python -m uvicorn server:app --host 127.0.0.1 --port 8010
   ```

   Wait until you see `Application startup complete.`
3. Open a second PowerShell window and paste this:

   ```powershell
   cd C:\Users\Public\smartbody; uv run app/run.py --local-config "$env:USERPROFILE\.config\gazetool\smartbody-config.local.json"
   ```

   The `--local-config` file is in each account's own home folder: an account that has none, or keeps its settings in
   the app's `app/config.local.json`, leaves the `--local-config ...` part out.
4. When Unreal opens, type in the chat box at the bottom right and press Enter.
5. When you're done, close the Unreal window, then press Ctrl+C in the first window.
