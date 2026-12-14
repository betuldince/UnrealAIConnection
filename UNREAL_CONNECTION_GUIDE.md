# Guide: Connect the Unreal PlayerController to the local LLM agent (VaRest)

## Goal

Make the project's **PlayerController** send a text message over HTTP to a local LLM agent server,
get the agent's reply back, and **print the reply on screen**. This is only a connection test:
one character (the PlayerController), plain text in and plain text out.

Use the **VaRest** plugin (already downloaded) and Blueprints.

---

## 1. What is on the other side (the agent server)

A small Python server (FastAPI) running on the same machine. It forwards the text to
**Qwen 3.5 9B** (running locally through Ollama; Qwen2.5-7B-Instruct when this guide was written) and returns the model's reply. It
remembers the conversation between requests.

| Item         | Value                                                   |
|--------------|---------------------------------------------------------|
| Base URL     | `http://127.0.0.1:8010`                                 |
| Port         | **8010**. Do NOT use 8000, Unreal Editor already uses 8000 on this machine. |
| Auth         | None                                                    |
| Content type | `application/json`                                      |

### Endpoint 1: send a message (`POST /turn`)

Request body:

```json
{"text": "Hello, who are you?"}
```

Response body (HTTP 200):

```json
{"text": "Hello! I'm an assistant in this game. How can I help?"}
```

- The request has exactly one field, `text` (string).
- The response has exactly one field, `text` (string), the agent's reply. It may contain line breaks.
- If the request is missing the `text` field the server returns HTTP 422.

### Endpoint 2: clear the conversation memory (`POST /reset`)

Request body: none (an empty JSON object `{}` is fine).
Response: `{"ok": true}`

### Timing

- A normal reply takes about **0.3 to 2 seconds**.
- The **first** request after Ollama has been idle can take **up to about 40 seconds**, because
  the model has to load into GPU memory. That is normal. Do not treat it as a failure.

---

## 3. Unreal setup
 

### 3.2 Make sure the PlayerController is actually used

1. Open the PlayerController Blueprint the project uses (for example `BP_PlayerController`). If
   there is none, create one: Content Browser → right-click → Blueprint Class → **PlayerController**.
2. Open the **GameMode** the level uses (World Settings → GameMode Override, or
   Project Settings → Maps & Modes → Default GameMode) and set
   **Player Controller Class** to this PlayerController Blueprint.

All the Blueprint work below goes into the **Event Graph of this PlayerController**.

---

## 4. Blueprint: send a message and print the reply

Build two parts: **(A)** a custom event `SendToAgent` that sends text, and **(B)** the callback
event that receives the reply.

### 4.1 Variables (PlayerController)

| Name       | Type   | Default                                |
|------------|--------|----------------------------------------|
| `AgentURL` | String | `http://127.0.0.1:8010/turn`           |

### 4.2 Part A: custom event `SendToAgent`

Create a **Custom Event** named `SendToAgent` with one input: `Message` (String).

Nodes, in execution order:

1. **Get VaRest Subsystem**: gives the VaRest subsystem object (pure node).
2. **Construct Json Object** (target: VaRest Subsystem): creates the request body object.
3. **Set String Field** (target: the Json Object from step 2)
   - `Field Name` = `text`
   - `String Value` = the `Message` input of the event
4. **Call URL** (target: VaRest Subsystem)
   - `URL` = `AgentURL` variable
   - `Verb` = **POST**
   - `Content Type` = **JSON** (`application/json`)
   - `VaRest Json` = the Json Object from step 2
   - `Callback` = see Part B (drag off the red **Callback** pin → **Add Custom Event**)

Optionally, before the Call URL node, add a **Print String** with `"You: " + Message` so the sent
text shows on screen too.

### 4.3 Part B: the callback event `OnAgentReply`

Dragging off the **Callback** pin of **Call URL** and choosing *Add Custom Event* creates an
event with the right signature: one input `Request` (type **VaRest Request JSON**). Rename it to
`OnAgentReply`.

Nodes, in execution order:

1. From `Request`: **Get Response Code** (returns int).
2. **Branch** on `Response Code == 200`.
3. **True**:
   1. From `Request`: **Get Response Object** (returns VaRest Json Object).
   2. From that object: **Get String Field** with `Field Name` = `text`.
   3. **Print String**: `"Agent: " + <the text>`. Set **Duration** to about `10` seconds so it
      stays on screen long enough to read. Leave **Print to Log** on.
4. **False**: **Print String** with something like
   `"Agent request failed, code: " + Response Code` (text color red). Response code `0` (or
   -1) means the server could not be reached at all.

Note: **Call URL** runs its Callback on success and on failure, which is why the response code
check is needed.

### 4.4 Graph overview

```
[Custom Event: SendToAgent (Message: String)]
        │
        ▼
[Construct Json Object] ──▶ [Set String Field  name="text"  value=Message]
        │
        ▼
[Call URL  URL=AgentURL  Verb=POST  ContentType=JSON  VaRestJson=<object>  Callback=●]
                                                                               │
                                                     ┌─────────────────────────┘
                                                     ▼
[Custom Event: OnAgentReply (Request: VaRest Request JSON)]
        │
        ▼
[Branch: Request.GetResponseCode == 200]
   │True                                         │False
   ▼                                             ▼
[Request.GetResponseObject]                  [Print String "Agent request failed, code: X"]
   ▼
[GetStringField "text"]
   ▼
[Print String "Agent: " + text   (Duration 10)]
```

---

## 5. Trigger it (pick one)

### Option 1: automatic test on Play (simplest, do this first)

In the PlayerController Event Graph:

```
[Event BeginPlay] ──▶ [Delay 1.0s] ──▶ [SendToAgent  Message="Hello! Reply with one short sentence."]
```

### Option 2: press a key to send

Add a keyboard event to the PlayerController (for example **T**, found by right-clicking in the
graph and searching "T" under Input → Keyboard Events). Its **Pressed** pin calls `SendToAgent`
with a test message. If the project uses only Enhanced Input and raw key events do not fire,
create an Input Action (for example `IA_SendToAgent`), map it to **T** in the active Input
Mapping Context, and use that action's **Triggered** event instead.

### Option 3 (optional, later): text box

A UMG widget with an Editable Text box whose **On Text Committed** event (commit method
*On Enter*) calls `SendToAgent` on the owning PlayerController (`Get Owning Player` → cast to the
PlayerController Blueprint → `SendToAgent`). Not needed for the connection test.

### Optional: reset the conversation

Same pattern as Part A, but with **Call URL** set to `URL` = `http://127.0.0.1:8010/reset`,
`Verb` = POST, `Content Type` = JSON and an empty **Construct Json Object** as the body. No
`Set String Field` is needed.

---

## 6. How to verify it works

1. The server terminal is running and the curl test from section 2 passed.
2. Press **Play** in the editor.
3. Within a few seconds the screen shows (top left): `Agent: <some reply>`.
4. The same line appears in the **Output Log** (`LogBlueprintUserMessages`).
5. The server terminal shows a line like `"POST /turn HTTP/1.1" 200 OK`.

If all of this happens, the connection works.

---

## 7. Troubleshooting

| Symptom | Likely cause and fix |
|---|---|
| Response code `0` / `-1`, nothing in the server terminal | Server not running, or wrong URL/port. Must be `http://127.0.0.1:8010/turn`. Check that it is `http` and not `https`. |
| Server terminal shows `422 Unprocessable Entity` | The JSON body is wrong. The field must be named exactly `text` (lowercase), and Content Type must be JSON. |
| Server terminal shows `405 Method Not Allowed` | Verb is GET. It must be **POST**. |
| Server terminal shows `404 Not Found` | The URL path is wrong. It must end in `/turn`. |
| A server error (500) mentioning port 11434 / connection refused | Ollama is not running. Start the Ollama app (or run `ollama serve`) and retry. |
| The first request times out, later ones work | The model was loading. Run the curl test from section 2 once before pressing Play. |
| `Agent:` is printed but the text is empty | Wrong field name in **Get String Field**. It must be `text`. |
| Nothing happens at all, no request in the server terminal | The PlayerController Blueprint is not the one in use (check the GameMode's Player Controller Class), or the trigger event never fires. Add a Print String at the start of `SendToAgent` to check. |
| VaRest nodes not found in the node search | The plugin is not enabled. Enable it and restart the editor. Untick "Context Sensitive" in the node search if needed. |
| Address already in use when starting the server | Something is already on 8010 (often an old server instance). Stop it, or start on another port and update `AgentURL`. Do not use 8000. |

---

## 8. Constraints (keep it simple)

- Only one character: the **PlayerController**. Do not create NPCs, AI controllers or multiple agents.
- Only plain text: send `{"text": ...}`, read `"text"` from the reply, print it.
- Do not change the Python server. The contract in section 1 is fixed.
- Requests made through VaRest are asynchronous, so the game does not freeze while waiting.
  Do not add any blocking or polling loops.
