# SQLite spike (Blood 0.0.30)

**Verdict: yes.** `sql.sqlite` runs on the simulated disk and the crash sweep can check STORE-2. WAL with `synchronous = FULL` loses no acknowledged edit. **The default (`NORMAL`) does lose them.**

| # | Question | Result and evidence |
|---|---|---|
| 1 | Basics | Yes: migrate, `@derive(sql.Row)`, commit, rollback, reopen on MemFs and a temp dir (also run on ext4 via `TMPDIR`). `basics_tests` |
| 2 | Crash sweep | Yes. WAL+FULL, 5 edits: 49 edges, 1584 checks, ~11 s. With a checkpoint after each of 3 commits: 111 edges, 3568 checks, ~14 s |
| 3 | Can it fail? | Yes. Ack before commit: 444 checks lose edits. `OFF` and `NORMAL`: 602 of 1456 each |
| 4 | Defaults | WAL, `synchronous = NORMAL`. No open option for it; set `FULL` by pragma. **A writer replaced after an I/O error silently reverts to NORMAL** (`writer_tests`, 5 fault positions) |
| 4 | DELETE journal | No acknowledged edit lost, but some crash states fail to open (`Error.Internal`; direct `bsqlite` says `Error.Corrupt`). SQLite 3.46.1 recovered dumps of them with `integrity_check` ok. Happens with `EXTRA` and `FULL`. Not root-caused |
| 5 | Commit rate (release, WSL2 ext4, 2 rounds) | FULL: 690-770 edits/s one per tx, 11k-16k/s in batches of 20. NORMAL: 19k and 125k |
| 6 | 50 MB blob | Works: write 0.43 s, read 0.18 s, one bound parameter. Memory use not measured |
| 7 | Real SQLite | Python `sqlite3` 3.46.1 opens the file, and a copy with commits still only in the WAL: integrity and FK checks ok |
| 8 | Shared by tasks | Yes: 4 writers (interleaved, ~199 writer switches) and 1 reader, `readers: 2`, one `Open` under `PoolTasks`. `share_tests` |

**Not covered:** real power loss (WSL2 virtual disk); crashes during first migration or during recovery; long histories; disk full; group commit under the sweep.

**Reuse**

```blood
provide { sql.sqlite.Open(path, .{}) } {
    sql.sqlite.Sqlite.pragma_exec("synchronous = FULL")?   // again after any sql.Error
    sql.migrate(migrations().view_of())?
    sql.tx_write(|mut tx: sql.Tx| -> () { let _ = tx.exec(sql"...")? })?  // ack only after this
}
// Sweep: layer Target: std.sim.CutSweepTarget { setup, run, verify }
provide { std.sys.Clock.Fixed, std.sys.Random.Fixed, std.sim.SimDisk, std.sys.SimFs, Target } {
    let r = std.sim.sim_fs_cut_sweep()?      // r.passed() r.edges() r.checks() r.first_bad()
}
```

- The acknowledged count is an `std.sync.Atomic` field of the target layer, outside the disk; `setup` resets it.
- `sql.sqlite.Open` can't be provided in a layer method: put it in a helper `fn`, with `Clock`/`Random` in that `needs`.
- `package.blood`: deps `sql` (Clock), `sql.sqlite` (Clock, Fs, Random, Stdio); a grant for `sql.sqlite -> bsqlite`.
- Timings: `NF_SQLITE_DIR=<real disk dir> blood test measure_tests.blood --release --show-output`.
