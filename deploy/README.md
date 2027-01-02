# Running a Samepage server

You need a Linux machine with a domain name pointing at it, [Caddy](https://caddyserver.com/docs/install), and ports 80 and 443 open. Caddy does the encryption and passes connections on to Samepage, which listens only on the machine itself.

1. `sudo cp samepage-server /usr/local/bin/`
2. `sudo cp samepage.service /etc/systemd/system/`
3. Put your domain in `Caddyfile`, and add it to `/etc/caddy/Caddyfile`.
4. `sudo systemctl daemon-reload && sudo systemctl enable --now samepage && sudo systemctl reload caddy`

In the app, create a room with the server `wss://your-domain`. Then press "Copy invite link" and send the link and the password to the others.

- **`--behind-proxy`** makes the server believe the address the proxy reports for each person. Use it only when nobody can reach the server except through the proxy. Without it, everyone counts as one address and shares its limits.
- **Anyone who can reach the server can create rooms:** 5 at once from one address, then one every 10 minutes.
- **Everything is in one SQLite database,** `/var/lib/samepage/samepage.db`. To copy it while the server runs, use `sqlite3 samepage.db ".backup copy.db"`, not `cp`.
- **Logs:** `journalctl -u samepage`.

To try it on one machine, run `samepage-server` with no options and use `ws://127.0.0.1:8080` in the app. Plain `ws://` is refused for any other machine, as passwords would cross the network unprotected.
