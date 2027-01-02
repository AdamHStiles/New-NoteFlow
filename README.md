# About 
This project is a concurrent Code editor that allows many users to edit the same files at once like Google Docs

I started it in freshman year with a friend and we used C++ with Qt, this repo contains a rewrite of the old project
in Blood.

I want to try out the new Blood programming language so I am using agents to rewrite the old project in Blood

# Running it

Linux only for now. You need Blood 0.0.30, clang, and [wgpu-native](https://github.com/gfx-rs/wgpu-native/releases) in `~/.local/wgpu-native` (or set `WGPU` to where it is).

`tools/package.sh` builds two downloads:

- `build/noteflow-app.tar.gz`: unpack it and run `noteflow`.
- `build/noteflow-server.tar.gz`: to try it on one machine, unpack it and run `noteflow-server`. To run it for others, follow [deploy/README.md](deploy/README.md).

`PLAN.md` holds the requirements and the design. The editor in `src/editor/` is a package of its own that other Blood programs can use.
