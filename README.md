# Samepage

**Write code together, as if at one desk.** Samepage is a native Linux code editor where everyone in a room edits the same files at the same time, like Google Docs for code. You run the server yourself.

![Two people editing a Python file in Samepage, with the room's chat on the right](docs/images/light.png)

## Features

- **Edit together.** Several people can type in the same file, even on the same line, and everyone ends up with the same text.
- **See where the others are.** Everyone's cursor and selection shows in their own colour, with their name while they move.
- **Your typing never waits.** Letters appear at once and are sent in the background.
- **Survives a bad connection.** Keep typing while you are offline. The app reconnects by itself and sends each edit exactly once.
- **Undo that is yours.** Undo takes back your own edits, never someone else's.
- **Private rooms.** Each room has its own link and password. There are no accounts.
- **Files and chat in one place.** Share files of up to 5 MB, open them in tabs, save a copy whenever you like, and talk next to the code.
- **Light and dark.** With syntax colours for the common languages.

| Dark | Joining a room |
|---|---|
| ![The same room in dark colours](docs/images/dark.png) | ![The form for joining a room: link, password and name](docs/images/join.png) |

## Try it

Samepage runs on x86-64 Linux with glibc 2.38 or newer, including WSL2. There are no ready-made downloads yet, so build it first:

1. Install [Blood](https://github.com/anomalyco/blood) 0.0.30 and clang 16 or newer.
2. Unpack [wgpu-native](https://github.com/gfx-rs/wgpu-native/releases) into `~/.local/wgpu-native`, or set `WGPU` to where you put it.
3. Build the app and the server:

   ```sh
   tools/package.sh
   ```

Then start both on your machine:

```sh
build/package/samepage-server/samepage-server &
build/package/samepage-app/samepage
```

Create a room, press **Copy invite link**, and open a second window to join it. To share files from your computer, press **+ Add**.

`tools/package.sh` also makes `build/samepage-app.tar.gz` and `build/samepage-server.tar.gz`, to copy to other machines.

## Run a server for others

The server is one program with one SQLite database. To let people join from other machines, put it behind a proxy that handles encryption. [deploy/README.md](deploy/README.md) walks through it, with a systemd service and a Caddy configuration to start from.

The app refuses unencrypted connections to other machines, so passwords never cross a network in the open. The server stores passwords only as salted Argon2 hashes and slows down repeated guesses.

## How it works

Every edit is a small description of a change: keep this much, insert that, delete this much. The app applies your edit at once and sends it to the server. The server puts all edits to a file in one order, adjusts each one for those that got in before it, saves it, and passes it on. Each app makes the same adjustments on its side, so all copies end up identical. This approach is called *operational transformation*.

```
 app ── your edit ──▶ server ── saved, in order ──▶ everyone else
  ▲                     │
  └──── confirmed ──────┘
```

The code is split into packages under `src/`:

| Package | What it does |
|---|---|
| `core` | Edits, merging, undo and the messages between app and server |
| `editor` | The code editor. It knows nothing about Samepage, so [other Blood programs can use it](src/editor/README.md) |
| `client` | The app's connection: reconnecting, resending, staying in step |
| `app` | The window: rooms, files, tabs and chat |
| `server` | Rooms and everyone in them |
| `store`, `socket`, `access` | The server's database, WebSocket connections, and passwords and limits |

[PLAN.md](PLAN.md) lists every requirement, the design and the reasons behind it.

## Benchmarks

Measured on a laptop with an Intel Core Ultra 9 285H, under WSL2, with the server and everyone connected on the same machine. Real networks add their own delay.

**From sending an edit to the server having saved it**

| | Edits per second | Half within | 99% within | Slowest | Server memory |
|---|--:|--:|--:|--:|--:|
| 50 people in 5 rooms | 249 | 2 ms | 4 ms | 5 ms | 87 MB |
| 200 people in 5 rooms | 996 | 2 ms | 4 ms | 5 ms | 93 MB |
| 5 people in one 4.9 MB file | – | 7 ms | 14 ms | 15 ms | 182 MB |

No connection was lost, and everyone in a room ended with the same text. Letting all 200 people in at once took 9 seconds, because checking a password is slow on purpose.

**From pressing a key to seeing the letter**

| | Half within | Slowest |
|---|--:|--:|
| 11 KB C file | 15 ms | 19 ms |
| 4.7 MB C file | 26 ms | 37 ms |
| The end of a single 4.7 MB line | 116 ms | 126 ms |

These are 15 keys each, in a window on a virtual display. Start a fresh server and run the load tool to measure your own:

```sh
cd src
blood build client/load/main.blood -o ../build/samepage-load
../build/samepage-load --rooms 5 --people 10
```

## Tests

```sh
cd src
blood test core store socket access server editor client app
```

There are 240 tests. Besides ordinary ones, they include:

- **Random edits** from several people, checked for identical copies and lost text.
- **Every ordering** of small editing sessions, run through the real app and server code with dropped connections and late messages.
- **A simulated network** with delays and outages that can be replayed exactly.
- **Crashes** in the middle of saving.

## Status

Samepage works, but it is young, and so is the language it is written in. Not there yet:

- Linux only.
- No input methods for Japanese, Chinese and similar, though pasting such text works. Showing it needs fonts for it on your computer.
- Screen readers have not been tried.

## Background

Samepage began as NoteFlow, a C++ and Qt project I started with a friend in our freshman year. This is a rewrite from scratch in [Blood](https://github.com/anomalyco/blood), a new programming language I wanted to try, built with the help of AI agents.

## Licence

Samepage is under the [MIT licence](LICENSE).

Code is set in [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono) and the interface in [Inter](https://github.com/rsms/inter). Both are under the SIL Open Font License, and the licences are in [assets/fonts](assets/fonts).
