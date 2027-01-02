#!/usr/bin/env python3
"""Checks wss:// end to end: server, a proxy that does the encryption, and the app's client code.

Usage: tools/check_wss.py SERVER LOAD_TOOL [PORT]   (the two built programs)

Needs openssl and unshare. The throwaway certificate is trusted only inside a private mount
namespace, so nothing on this computer changes.
"""
import asyncio, os, socket, ssl, subprocess, sys, tempfile

ROOTS = "/etc/ssl/certs/ca-certificates.crt"


def sh(*args, **kw):
    return subprocess.run(args, check=True, capture_output=True, **kw)


def certificates(d):
    """A certificate authority, and a certificate from it for localhost."""
    new = ["openssl", "req", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes"]
    sh(*new, "-x509", "-days", "2", "-subj", "/CN=NoteFlow test", "-keyout", f"{d}/ca.key", "-out", f"{d}/ca.pem")
    sh(*new, "-subj", "/CN=localhost", "-keyout", f"{d}/srv.key", "-out", f"{d}/srv.csr")
    with open(f"{d}/ext", "w") as f:
        f.write("subjectAltName=DNS:localhost\nextendedKeyUsage=serverAuth\nbasicConstraints=CA:FALSE\n")
    sh("openssl", "x509", "-req", "-in", f"{d}/srv.csr", "-CA", f"{d}/ca.pem", "-CAkey", f"{d}/ca.key",
       "-CAcreateserial", "-days", "2", "-extfile", f"{d}/ext", "-out", f"{d}/srv.pem")
    with open(f"{d}/roots.pem", "w") as out:
        out.write(open(ROOTS).read() + open(f"{d}/ca.pem").read())


async def pipe(reader, writer, slow=0):
    try:
        while data := await reader.read(65536):
            await asyncio.sleep(slow)
            writer.write(data)
            await writer.drain()
    except OSError:
        pass
    finally:
        writer.close()


async def main(server, load, port):
    with tempfile.TemporaryDirectory() as d:
        certificates(d)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(f"{d}/srv.pem", f"{d}/srv.key")

        async def join(reader, writer):
            try:
                back = await asyncio.open_connection("127.0.0.1", port)
            except OSError:
                return writer.close()
            await asyncio.gather(pipe(reader, back[1], 0.005), pipe(back[0], writer))

        async def run(command, seconds):
            p = await asyncio.create_subprocess_exec(*command, stderr=asyncio.subprocess.PIPE)
            try:
                _, err = await asyncio.wait_for(p.communicate(), seconds)
            except asyncio.TimeoutError:
                p.kill()
                await p.wait()
                return None, "timed out"
            return p.returncode, err.decode()

        running = await asyncio.create_subprocess_exec(server, "--db", f"{d}/nf.db", "--listen", f"127.0.0.1:{port}")
        try:
            # Takes little at a time, as a slow connection does.
            listener = socket.create_server(("127.0.0.1", port + 1))
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 16384)
            await asyncio.start_server(join, sock=listener, ssl=context)
            await asyncio.sleep(0.5)
            tool = [load, "--server", f"wss://localhost:{port + 1}", "--rooms", "1", "--people", "3", "--seconds", "3", "--size", "4900000"]
            script = 'mount --bind "$1" "$2" && shift 2 && exec "$@"'
            trusting = ["unshare", "-rm", "sh", "-c", script, "sh", f"{d}/roots.pem", ROOTS, *tool]
            (good, said), (bad, _) = await asyncio.gather(run(trusting, 40), run(tool, 6))
        finally:
            running.terminate()
            await running.wait()
        print(said, end="")
        ok = good == 0 and bad != 0
        print("trusted certificate:", "works" if good == 0 else "FAILED")
        print("unknown certificate:", "refused" if bad != 0 else "ACCEPTED")
        return 0 if ok else 1


if len(sys.argv) < 3:
    sys.exit(__doc__)
sys.exit(asyncio.run(main(os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 8300)))
