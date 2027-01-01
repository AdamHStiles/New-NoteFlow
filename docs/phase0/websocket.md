# WebSocket server spike (Blood 0.0.30)

**Verdict: yes.** `http` has no server-side connection layer, but writing one is small, and it runs both on real sockets and on `std.sim`. Use a plain `std.sys.Net` listener, one task with a `Poll` loop, and a no-I/O per-connection state machine.

| # | Question | Result | Evidence (`blood test`, 26 pass) |
|---|---|---|---|
| 1 | Echo, ping, close with `http.WsConn` | Yes | `loopback: echo, ping and clean close`. Detaching from `http`'s server also works (`loopback: http upgrade, detach…`, `sim: the http server can upgrade…`) but needs a second poller and hand-off |
| 2 | Broadcast, stuck client, many connections | Yes. A client over 256 KiB behind is dropped | `loopback: a stuck client…` (400 x 60 kB, slowest round trip under 1 ms); `100 idle clients`; 1000 also passed once with the count edited |
| 3 | Masking, fragments, size, UTF-8, partial reads | Yes, ours to enforce: `ws_decode_frame` sees one frame | `protocol:` tests, incl. one byte at a time and random chunking |
| 4 | Dead peers (SYNC-3) | Yes | `SYNC-3 protocol:`, `SYNC-3 loopback:`, `SYNC-3 sim:` |
| 5 | Simulated network | Yes for the event loop and `WsClient`; not for blocking `WsConn` | `sim_tests.blood`, `sim_limits_tests.blood` |
| 6 | TLS | Supported by the libraries, not built | Source and docs only |

## Why not a task per connection
`Tasks.carrier_limit()` documents about 254 threads on 1-16 CPUs, 8 MiB stack each, and says to prefer `Poll` for many sockets (read, not measured).

## Simulator limits
- A partition **discards** TCP bytes; after healing, the same connection carries on with a gap (`sim: a healed partition has lost…`). Real TCP retransmits. Model an outage as a partition that ends in a reconnect.
- Send never blocks, so slow-client handling needs real sockets (`sim: a peer that never reads…`).
- `WsConn` times out against a server task in the same run (pinned by a test). Likely `SimPoll.wait` advances virtual time instead of yielding. Keep client logic on `WsClient`.

## TLS
`tls.Tls` has server operations (`open_server`, `accept`, `step`) and `tls/io` has `Handshake.server`; `tls.awslc` supports the server (needs `allow_ffi`, caps `.Fs, .Random`). `BoundServer.run_tls` exists, but I found no upgrade detach in the TLS transport. Suggest a reverse proxy first; in-process TLS would sit between the socket and `Conn`.

## Reuse
- `http.ws_decode_frame(rx, max)`, `http.ws_encode_frame_into`, `http.websocket_accept_key`, `http.WsClient` (`receive`, `tx_view`, `encode_next_reply`).
- `std.sys.Net.accept_nonblocking`, `recv_upto`, `send_from`; `Poll.register(mut p, fd.borrow().raw_fd(), …)`.
- `ws_decode_frame` calls bad UTF-8 `Malformed`; see `only_bad_utf8` to answer 1007.
- Tests: `provide { std.sim.SimTapeStore, std.sim.SimClockStore, std.sim.SimNetStore, std.sim.NetEnv, std.sim.SimRandom }`, then `std.sim.Env.{seed, set_net_faults, partition_both, heal_all, advance_ns}`.
- `defer` (not `errdefer` plus a later move) cleans up linear resources in tests.

## Not done
TLS, Origin check, connection cap (and `accept` failing on a full fd table would spin the loop), close frames on server shutdown, writes to an already-reset socket, load beyond idle connections (each turn visits every peer).
