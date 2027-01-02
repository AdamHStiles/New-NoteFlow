#!/bin/sh
# Builds the two downloads, build/noteflow-app.tar.gz and build/noteflow-server.tar.gz.
# WGPU is where wgpu-native is installed.
set -eu
cd "$(dirname "$0")/.."
wgpu=${WGPU:-$HOME/.local/wgpu-native}
out=build/package
rm -rf "$out"
mkdir -p "$out/noteflow-app" "$out/noteflow-server"

# The app looks for the graphics library beside itself. Blood allows only headers that are in the
# compiler's own folder, so they are copied there.
mkdir -p "$out/tool/bin"
cp -r "$wgpu/include" "$out/tool/"
cat > "$out/tool/bin/cc" <<EOF
#!/bin/sh
exec clang -DUI_LINUX_HAS_WGPU=1 -I"$PWD/$out/tool/include" -L"$wgpu/lib" -Wl,-rpath,'\$ORIGIN' "\$@"
EOF
chmod +x "$out/tool/bin/cc"
here=$PWD
(cd src && BLOOD_CC="$here/$out/tool/bin/cc" blood build app/main.blood -o "../$out/noteflow-app/noteflow")
(cd src && BLOOD_CC=clang blood build server/main.blood -o "../$out/noteflow-server/noteflow-server")
cp "$wgpu/lib/libwgpu_native.so" "$out/noteflow-app/"
cp deploy/README.md deploy/noteflow.service deploy/Caddyfile "$out/noteflow-server/"
strip "$out/noteflow-app/noteflow" "$out/noteflow-app/libwgpu_native.so" "$out/noteflow-server/noteflow-server"
for p in noteflow-app noteflow-server; do tar -C "$out" --owner=0 --group=0 -czf "build/$p.tar.gz" "$p"; done
ls -lh build/noteflow-app.tar.gz build/noteflow-server.tar.gz
