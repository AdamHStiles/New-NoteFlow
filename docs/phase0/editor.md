# Spike: can `v.editor` be the base of the code editor? (Blood 0.0.30)

**Verdict: no for the widget, yes for the ideas.** `v.editor` passes the sync, cursor and undo needs, but cannot colour text, cannot both wheel-scroll and follow the caret, and stops working above 1 MiB. Build our own view and input on `v.on_input`; keep the authoritative text in `core`, not in `SharedDocument`. `v.editor` is usable only as a temporary stand-in.

| # | Question | Result | Evidence (H = headless test, W = real window) |
|---|---|---|---|
| 1 | Typing and selection | Works. Tab is focus traversal (override with `v.on_key`). CJK and emoji draw as boxes in the mono font here | H: "EDIT typing, ...", "pointer click". W: type, Enter, Backspace, Shift+Left. Real non-ASCII keystrokes and IME untested |
| 2 | Observe local edits | Works: `apply_change` returns `EditDelta {at, deleted_len, inserted_len, rev}`; inserted text is `text[at..at+inserted_len]` | H: same test. W: status line |
| 3 | Remote edits (EDIT-7) | Cursor and selection stay with their text. **But offsets inside a grapheme cluster are moved or widened (breaks EDIT-1)** | H: "EDIT-7 ...", "EDIT-1 ..."; W: selection kept across F2 insert |
| 4 | Undo (EDIT-6) | Built-in history is shared, so it undoes remote edits. `HistoryLimit {edits: 0, bytes: 0}` disables it; Ctrl+Z still arrives as `.Undo` for our own undo | H: two "EDIT-6 ..." tests; W: Ctrl+Z after a remote insert removed only our `Q` |
| 5 | Scrolling | In `v.scroll`: wheel works, caret is not followed. Fixed height: caret followed, wheel dead. PageUp/Down ignored (override moves the caret) | H: "wheel scrolls", "does not follow", "PageDown"; W: both modes |
| 6 | Colour, line numbers | Not in `v.editor` (one style; it wraps, so a side gutter would drift). Own rows of `v.text` spans give both | W: `edspike 300 rich` |
| 7 | 10,000 lines (578 KB) | Fine: first frame 0.3 s; key to pixels 82 ms (65 ms at 300 lines); CPU 90 ms/key (19). **30,000 lines (1.7 MB): only the top draws; no caret, clicking or following** | W: timed by polling window pixels. Includes the spike's own full-text copy per key |

Run: build `editorspike.main`, then `edspike [lines] [fixed|rich]`. F2/F3 are remote insert/delete.

## Worth reusing

```blood
ui.doc.HistoryLimit { edits: 0, bytes: 0 }              // built-in undo off
w.edit_document(mut doc, field_id, doc.rev(), .Replace { selection, text })  // remote edit, no normalising
ui.doc.map_offset(pos, delta)                            // move a position across an edit
v.on_key(.Tab, ui.Mods {}, msg)                          // right after the widget
v.on_input() { move e => match e.kind { .Text { text } => ..., .Key { key, .. } => ..., _ => .Pass } }
```

## Traps

- `apply_change` with `.Paste` (the way to edit without a `Scene`) rewrites CRLF and drops control characters. `core` should allow LF only.
- To apply a remote edit exactly, widen it to the grapheme edges of the current text and replace that span.
- Headless: after changing the document outside `on`, call `w.invalidate()` or the next keystroke is dropped.
- Own widget costs (read in source, not tried): IME composition, clipboard (needs the `Window`, so `ui.app.Runner`), drag selection, caret drawing, scrolling to the caret.
- Also untried: how network messages enter the UI loop (`ui.app.run` shows no inbound channel; see `ui.app.Runner`).
- `tools/xwin.py type` only sends characters on the X keyboard layout (`é` fails). Added a `scroll` verb.
