# editor

A code editor for Blood's `ui`: visible lines only, colours, line numbers, selection,
clipboard, mouse and keyboard. It does not know about files or undo; the app does those.

## Use

```blood
enum Msg { Editor(editor.Msg) }
struct State { pane: editor.Pane }

fn draw(s: State, mut v: ui.View<Msg>) {
    s.pane.draw(mut v, "code", "Code editor", editor.Theme.dark(), []) { move m => Msg.Editor(m) }
}

fn on(mut s: State, move msg: Msg, mut cmds: ui.Cmds<Msg>, mut clip: editor.Clipboard) needs { ui.WindowHost } {
    match move msg {
        .Editor(m) => {
            let reply = s.pane.update(move m, mut clip, mut cmds) { move inner => Msg.Editor(inner) }
            match reply {
                .Changed { change } => {},  // the text changed
                .Undo => {},                // the user asked; apply your undo with `pane.apply`
                .Redo => {},
                .Quiet => {},
            }
        },
    }
}

pub fn main() -> u8 {
    provide { ui.WindowHost } {
        let state = State { pane: editor.Pane.new(editor.Editor.new("fn main() {}\n", editor.Options { file_name: "a.rs" })) }
        editor.run("Editor", 900.0, 600.0, [], state, draw, { mut s, move m, mut c, mut k => on(mut s, move m, mut c, mut k) }, { _, _ => {} })
    }
}
```

A complete program is in `example/` (`blood build editor_example.main`, then run it with a file name).

The app's `package.blood` needs `Dep { name: "editor", allow_ffi: true }`, and `ui` and `ui.app`
as in `example/package.blood`.

## Interface

| | |
|---|---|
| `Pane.new(editor)` | An `Editor` with its scroll position. Keep one per editor shown; `pane.editor` is the `Editor` |
| `pane.draw(mut v, key, label, theme, guests, wrap)` | Fills the space it is given. `label` is for screen readers. `guests` are other people's cursors and selections: a `Guest { at, anchor, color, name }` each, where a name shows as a flag |
| `pane.update(msg, mut clip, mut cmds, wrap)` | Returns `Reply`: `Quiet`, `Changed { change }`, `Undo` or `Redo` |
| `pane.apply(changes)` | Changes from elsewhere (or undo). The cursor keeps its place and the lines on screen stay put |
| `pane.reveal()` | Scrolls to the cursor. Call it after moving the cursor yourself, for example after undo |
| `pane.top_line()`, `left_column()`, `focused()` | |
| `Theme.dark()`, `Theme.light()` | Plain structs; change any field |
| `editor.run(title, w, h, fonts, state, draw, on, watch)` | `ui.app.run` that also loads fonts and hands `on` the clipboard, with `watch` for `sh.fd` and timers |
| `Clipboard.new(window)` | For your own loop: pass `runner.window_handle(id)`. With 0, text stays in the value |

Call `pane.apply` rather than `pane.editor.apply`, or the view may jump.

To be woken by a socket, declare it in `watch`: `sh.fd(socket, Msg.Network)`. Stop declaring it
once the other end has closed, or it wakes the app again and again.

## Keys

| | |
|---|---|
| Arrows, Home, End, Page Up, Page Down | Move. With Shift, select |
| Ctrl+Left, Right / Ctrl+Home, End | By word / to the start or end of the text |
| Ctrl+Up, Down | Scroll one line |
| Backspace, Delete | With Ctrl, a word |
| Tab, Shift+Tab | Indent, outdent |
| Esc, then Tab or Shift+Tab | Move focus out of the editor |
| Ctrl+A, C, X, V | Select all, copy, cut, paste. Copy and cut take the whole line when nothing is selected |
| Ctrl+Z / Ctrl+Shift+Z, Ctrl+Y | Ask the app to undo / redo |

Other shortcuts go to the app.

Mouse: click, Shift+click, double click for a word, triple for a line, and drag. Dragging past an
edge scrolls. The wheel scrolls, sideways with Shift. The scrollbar drags.

## Limits

- One window in `editor.run`.
- Characters the monospaced font lacks (often CJK and emoji) show as boxes, on the right columns.
- No typing through an input method yet; pasting and other committed text work.
- No line wrapping, no blinking cursor, no horizontal scrollbar. X11 reports no sideways wheel.
- Lines over 20,000 bytes are not coloured. On a single line of several MB, typing near its end lags.
- The size of the editor is learnt from events, so the scrollbar can be slightly off until the
  pointer or keyboard first reaches it.
