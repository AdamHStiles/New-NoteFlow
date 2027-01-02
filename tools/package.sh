#!/bin/sh
# Builds the two downloads, build/samepage-app.tar.gz and build/samepage-server.tar.gz.
# WGPU is where wgpu-native is installed.
set -eu
cd "$(dirname "$0")/.."
wgpu=${WGPU:-$HOME/.local/wgpu-native}
out=build/package
rm -rf "$out"
mkdir -p "$out/samepage-app" "$out/samepage-server"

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
(cd src && BLOOD_CC="$here/$out/tool/bin/cc" blood build app/main.blood -o "../$out/samepage-app/samepage")
(cd src && BLOOD_CC=clang blood build server/main.blood -o "../$out/samepage-server/samepage-server")
cp "$wgpu/lib/libwgpu_native.so" "$out/samepage-app/"
cp -r assets/fonts "$out/samepage-app/"
cp LICENSE "$out/samepage-app/"
cp LICENSE "$out/samepage-server/"
cp deploy/README.md deploy/samepage.service deploy/Caddyfile "$out/samepage-server/"
strip "$out/samepage-app/samepage" "$out/samepage-app/libwgpu_native.so" "$out/samepage-server/samepage-server"
for p in samepage-app samepage-server; do tar -C "$out" --owner=0 --group=0 -czf "build/$p.tar.gz" "$p"; done
ls -lh build/samepage-app.tar.gz build/samepage-server.tar.gz
