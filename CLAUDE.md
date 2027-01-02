# Samepage

- Use the `blood` skill for every coding task, including in subagents.
- `NoteFlow/` is the old app. Read it only to learn what a feature should do. Never copy or port its code, structure or protocol.
- To check the UI, build with `BLOOD_CC=$HOME/.local/wgpu-native/bin/wgpu-clang blood build ENTRY -o build/NAME`, run it in the background with `(unset WAYLAND_DISPLAY; exec timeout 60 build/NAME) &`, then use `python3 tools/xwin.py "WINDOW TITLE" shot build/shot.png` (also `click X Y`, `type TEXT`, `key NAME`) and look at the image.
- Do not add co-authored by Claude to my git commit messages
- Put all build output and screenshots in the root `build/` folder (`-o build/NAME`), which git ignores.
- Claude makes the commits. Never push; Adam does that.
