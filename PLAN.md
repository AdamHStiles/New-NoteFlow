# Samepage plan

Samepage is a desktop code editor where people in a room edit the same files at once and chat beside them. Each room has its own URL and password. It is a rewrite of NoteFlow, the "old app" below.

## Requirements

Every requirement gets at least one test whose name starts with its ID, so `blood test -k "EDIT-1 "` shows its status.
**Old** means the old app shows the intent. **New** means the old app got it wrong or left it out.

### Editing

| ID | Requirement | From |
|---|---|---|
| EDIT-1 | When everyone's edits have been delivered, all copies of a file are identical | New: old edits were applied at raw positions, so copies could drift apart |
| EDIT-2 | Typing shows up locally at once, without waiting for the server | Old |
| EDIT-3 | Simultaneous edits never lose inserted text, unless someone deletes that text after seeing it | New |
| EDIT-4 | Edits never split a UTF-8 character. The server rejects invalid edits without changing the file | New |
| EDIT-5 | Someone who joins late gets the current text, including every accepted edit | New: old joiners got the original upload |
| EDIT-6 | Undo reverts only your own edits | New |
| EDIT-7 | Your cursor stays with its surrounding text when others edit | New |
| SEEN-1 | You see the cursor and selection of everyone viewing the same file, with their name while they move. It goes when they leave, look at another file or lose the connection | New |
| SEEN-2 | Those cursors stay with their surrounding text when anyone edits | New |

### Connection and storage

| ID | Requirement | From |
|---|---|---|
| SYNC-1 | The client reconnects by itself and shows whether it is online | Old |
| SYNC-2 | Edits made while briefly disconnected arrive exactly once after reconnecting | New |
| SYNC-3 | A connection that stops answering is dropped, and the user count updates | Old |
| STORE-1 | Rooms, messages and files survive a server restart | Old |
| STORE-2 | An edit the server has acknowledged survives a crash | New |

### Rooms, files and chat

A room replaces the old app's channel: it holds one set of files and one chat.

| ID | Requirement | From |
|---|---|---|
| ROOM-1 | Creating a room takes a name and a password, and gives you a URL to share | New |
| ROOM-2 | Nobody can see or change anything in a room without its password. A wrong password and a room that doesn't exist get the same answer | New |
| ROOM-3 | Passwords are stored only as salted Argon2 hashes, never logged, and repeated wrong guesses are slowed down | New |
| ROOM-4 | Joining a room leaves the previous one and loads its files and messages | Old |
| ROOM-5 | Members see how many people are in the room | Old: sent by the server, never displayed |
| FILE-1 | Uploading a file shares it with the room. The size limit is enforced | Old: 50 MB per message |
| FILE-2 | A file name can never read or write outside its intended folder | New |
| FILE-3 | You can save a shared file to disk | Old |
| FILE-4 | Code is highlighted by file type | Old |
| CHAT-1 | Messages arrive in the same order for everyone, with sender and time. Blank messages are not sent | Old |
| USER-1 | You pick a non-blank display name without emoji when joining; there are no accounts. Two people with the same name still see each other's messages and edits | New: old clients ignored them |

## Design

```
src/
  workspace.blood
  core/     edits, merging, client and server sync logic, messages   (pure, caps: [])
  store/    rooms, files, edits and messages in SQLite
  socket/   WebSocket event loop, knows nothing about Samepage
  access/   password hashing, room IDs, slowing down guesses
  server/   joins the three together
  editor/   reusable code editor for Blood's `ui`, knows nothing about Samepage
  client/   native window and connection, uses `core` and `editor`
```

- **Merging: operational transformation with one server order per file.** The server numbers each accepted edit. Clients adjust their unacknowledged edits around incoming ones. This is simpler than a CRDT because we always have a server, and small enough to model-check.
- **Sync logic has no I/O.** Client and server sync are plain functions: state and message in, new state and replies out. The tests run the same code that ships.
- **Each edit carries** a client ID, a sequence number and the revision it was based on. The server uses the first two to ignore resends.
- **`core` owns the shared text** and decides what undo reverts. The editor shows that text and manages the cursor and selection. Files use LF line endings inside Samepage.
- **Server connections:** one event loop over plain sockets, with a no-I/O state machine per connection. A client that falls too far behind is dropped and reconnects.
- **Client connection:** `http.WsClient` (no I/O) driven by our own loop, not the blocking `WsConn`, so client and server can share a simulated run.
- **Editor: a separate package others can use**, as QScintilla was for the old app. It never imports `core`, `server` or `client`. The app gives it text and colours; it reports each local edit and accepts edits from outside without losing the cursor. Blood's `v.editor` has no colours or line numbers, cannot both wheel-scroll and follow the cursor, and fails above 1 MiB.
- **Access:** the server checks the room password before sending anything. Use `wss://` outside your own machine, since passwords cross the network. A reverse proxy handles the encryption at first.
- **Storage:** SQLite through `sql.sqlite`, with an edit log plus snapshots. The server acknowledges an edit only after saving it. Always WAL mode with `synchronous = FULL`: the default, `NORMAL`, loses acknowledged edits. Blood silently goes back to `NORMAL` after a disk error, so set it again after any database error.
- **Messages:** JSON through `@derive(std.Json)`, with a protocol version.

## Testing

| Blood feature | What it checks |
|---|---|
| Property tests, with shrinking | Merging converges, text survives, UTF-8 stays valid, messages round-trip (EDIT-1, 3, 4) |
| Differential tests (`verify.compare`) | The fast edit code matches a slow, obvious version |
| Model checking (`verify.spec`) | Every ordering of small sessions of the real client and server code, with dropped connections, resends and late messages, ends with everyone agreeing (EDIT-1, SYNC-2) |
| Simulated network (`std.sim.SimHost`) | Several clients with delays and disconnects, repeatable from a seed (SYNC-1 to 3). An outage must end in a reconnect, because the simulator drops data sent during it. Slow clients need real local sockets |
| Crash sweep (`sim_fs_cut_sweep`) | Power loss at each disk write loses no acknowledged edit (STORE-2). Must fail with `synchronous = NORMAL` |
| Swapped services | In-memory database, files and clock for all server tests |
| Headless UI (`ui.FakeShell`) | Clicks and typing without opening a window |
| Planted bugs (`verify.breaks`) | The tests fail when we break the merge or sync rules on purpose |
| `ReachTracker` | Simulations really did hit conflicts, reconnects and resends |

Model checking covers every case only within its small limits. Property and simulation tests sample larger ones.

Write a failing test for the requirement first, then the code. Save the replay token of any random failure as a regression test.

## Phases

Each phase ends with `blood test`, `blood check` and `blood lint` passing.

**0. Prove the risky parts. Done.** Results are in `docs/phase0/`:
- [Editor](docs/phase0/editor.md): windows, input, remote edits and own-only undo work, but we must build the editor view.
- [WebSocket server](docs/phase0/websocket.md): works on real and simulated networks with a small connection layer of our own.
- [SQLite](docs/phase0/sqlite.md): works, and the crash sweep catches planted bugs.

**1. Merging. Done.** `src/core/edit.blood`: apply, compose, transform. EDIT-3 passes, and so does EDIT-4's checking of edits; the server uses it too.

**2. Sync. Done.** `src/core/document.blood` (server) and `src/core/replica.blood` (client). EDIT-1, EDIT-2 and SYNC-2 pass in `core`. The model checker runs the real code, so no separate model or conformance test is needed.

**3. Server. Done.** `store`, `socket` and `access`, joined in `server`. EDIT-5, SYNC-3, STORE-\*, ROOM-1 to ROOM-4, FILE-1, FILE-2 and CHAT-1 pass on the server. `socket` is tested on the simulated network, the server's decisions in random sessions with drops and failing saves, and the whole server over real sockets. The shared interfaces are `src/core/message.blood` and `src/store/store.blood`.

To run it: `blood build server.main -o ../build/samepage-server` in `src/`, then `build/samepage-server --help`.

What the client has to do:
- Wait for `Joined` before sending anything large. Until then the server refuses messages over 64 KiB.
- On `TryLater`, wait that many seconds and join again.
- After a dropped connection: join, `ResumeFile`, and on `FileResumed` send `Replica.unconfirmed()`.
- Keep files within `MAX_FILE` and free of CR and NUL while typing. The server refuses such edits with `OutOfSync`, and then the copy has to be opened again.

Choices made here: uploading a file name that already exists in the room is refused, since replacing it would throw away other people's edits. Clients never see each other's IDs, because an ID is what lets a client resume its own edits. Opening a file loads only its latest snapshot and the edits since. Older edits stay on disk, for clients that come back from further behind. A room holds at most 200 files.

**4. Client. Built, in two steps:**
- **4a. Editor package. Done.** Visible rows only, colours, line numbers, cursor, selection, scrolling, clipboard. Before building it, try what phase 0 did not: clipboard access, drag selection, and waking the window when network data arrives (`Window.watch_fd` looks right). *Done when* it has its own tests, README and a small example app that runs without Samepage.
  The interface is in `src/editor/editor.blood`. Built at the same time: text and commands (`editor.blood`), colours (`highlight.blood`), and drawing, mouse, clipboard and the example app (`view.blood`, `example/`). Undo lives in `core` (`src/core/history.blood`, done; EDIT-6 passes there), so the editor only reports that the user asked for it.
- **4b. The app. Done.** `src/app/`, on top of `src/client/` (the connection and its thread). Screens to create and join a room, files, editor, chat, status. *Done when* the remaining requirements pass headlessly and two real windows can edit one file.

**5. Finish. Done.**
- **Packaging:** `tools/package.sh` builds the downloads for the app and the server. Running a server is explained in `deploy/README.md`. The systemd service has been checked for mistakes but not yet run on a real server.
- **`wss://`:** `tools/check_wss.py` runs the server, an encrypting proxy and the client code together, and checks that an unknown certificate is refused. It also worked by hand through a real Caddy.
- **Load:** `src/client/load/`. With 200 people in 5 rooms making 996 edits a second, every edit was saved within 5 ms. Letting all 200 in at once took 9 seconds, as checking a password is slow on purpose.
- **Large files:** in a 4.7 MB code file a key takes about 30 ms to show (measured with `tools/xwin.py TITLE lag`), and 116 ms at the end of a single 4.7 MB line.

**6. Name, look and README. Done.**
- **Name:** NoteFlow became Samepage.
- **Look:** warm paper colours, light first, in `src/app/paper.blood` and `src/app/screen.blood`. Tabs can be closed, and a status bar shows the connection, the people, the cursor's place and the kind of file.
- **Fonts:** JetBrains Mono for code and Inter for the rest, from `assets/fonts/`. They ship with the app, which uses the system's fonts if they are missing.
- **Typing after the redesign:** 26 ms in the 4.7 MB code file and still 116 ms at the end of the single long line. The README has all measurements.

**7. Other people's cursors. Done.** SEEN-1 and SEEN-2 pass in `core`, `server`, `client` and `app`.
- An edit puts its author's cursor at its end, so typing needs no extra messages. Moving without typing sends `Point`, at most 20 times a second and only once all typing is confirmed, when the server knows the text it refers to.
- The server keeps each viewer's cursor in step with the file, so someone who opens it is told where everyone is. Cursors are never stored.
- If two people change the same place at the same moment, a cursor there can show slightly off until its owner moves or types again. The text is never affected.
- This made the protocol version 2: older apps and servers refuse each other with a clear message.

Known limits: Chinese, Japanese and emoji show as boxes without the fonts for them, and screen readers have not been tried.

## Decisions

- **Access:** one password per room, plus a display name. No accounts.
- **Platform:** Linux first, developed on WSL. Windows later.
- **Annotations:** not in the first version.
- **File limit (FILE-1):** UTF-8 text files up to 5 MB.

Still open, with the default we'll use unless you change it:

- **Highlighting:** Blood's `syntax` package does not list HTML, CSS, XML, Markdown, Ruby, Lua or Java, which the old app handled. Plain text for those at first.
- **Typing with an input method** (Japanese, Chinese and so on): after the first version. Pasting such text still has to work.
