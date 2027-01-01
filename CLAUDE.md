# NoteFlow

- Use the `blood` skill for every coding task, including in subagents.
- `NoteFlow/` is the old app. Read it only to learn what a feature should do. Never copy or port its code, structure or protocol.
- To check the UI, build with `BLOOD_CC=$HOME/.local/wgpu-native/bin/wgpu-clang blood build ENTRY -o OUT`, run it in the background with `(unset WAYLAND_DISPLAY; exec timeout 60 OUT) &`, then use `python3 tools/xwin.py "WINDOW TITLE" shot out.png` (also `click X Y`, `type TEXT`, `key NAME`) and look at the image.
