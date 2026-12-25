# The Rust build governor

`hyperi-rust-govern` is installed by the `developer-rust` role as
`~/.local/bin/cargo`, ahead of the real cargo on PATH, so a developer or an
agent who knows none of this runs `cargo build` and is governed. Every build
runs at nice 19, and on Linux with a live user manager it also runs inside
`rustbuild.slice`. Only `cargo` is shimmed: a bare `rustc`, or anything run
through `rustup run`, is ungoverned unless wrapped in `hyperi-rust-govern`.

## Memory is bounded, CPU is deferred

Two instruments, answering two different questions.

**Memory is bounded by the slice.** `MemoryHigh` (27% of the host's RAM)
throttles a build by reclaim, `MemoryMax` (33%) kills it, and `MemorySwapMax`
(25%) caps what it may push to swap. The role works the two limits out from the
host's RAM at converge, with floors of 3 GiB and 4 GiB so a small host can still
build, so one role fits a laptop and a build box and the build dies before the
host does. A 30 GB host gets about 8 GB and 10 GB, a 92 GB host about 25 GB and
30 GB. A host dedicated to builds raises `rust_governor_memory_high_pct` and
`rust_governor_memory_max_pct` in its own host or group vars, or sets
`rust_build_role: target` for 50% and 60%. sccache-hosted
compiles sit inside the same budget because `hyperi-sccache.service` carries
`Slice=rustbuild.slice`.

**An image needs `developer_rust_image_build: true`.** The host that bakes an
image isn't the host that runs it, so sizes worked out at converge are wrong on
every machine that boots it. With the setting on, both slices are written as
percentages and systemd resolves them against the booting host's RAM. The MiB
floors don't apply there, and `agents.slice` gets `TasksMax=10%`.

**CPU is not bounded at all -- it is deferred.** Nothing withholds cores and
nothing sets a job count: cargo's own default is already every core. A build
takes the whole machine while nobody else wants it, and drops to about a
quarter of it the moment the desktop does. Rationing CPU -- a reserve, a
computed `-j` -- is paid on an idle machine as well as a busy one, and buys
nothing that yielding does not buy at the moment it is needed. The semaphore
this replaced did exactly that: on a 32-core box it withheld two cores and
divided the rest between the eight builds it would admit, so every build ran
at `-j3`.

```mermaid
flowchart LR
    Cargo[cargo build] --> Shim[hyperi-rust-govern]
    Shim -->|Linux with a live user manager| Scope[systemd-run --scope<br>nice 19]
    Shim -->|macOS, container, no manager| Nice[nice 19]
    Scope --> Slice[rustbuild.slice<br>MemoryHigh / MemoryMax<br>CPUWeight]
    Sccache[hyperi-sccache.service<br>Nice=19] --> Slice
```

## Which instrument makes a build yield

| host | what defers the build | what bounds memory |
|---|---|---|
| Linux, cpu controller delegated to the user manager | `CPUWeight=30` on the slice, against the desktop's `app.slice` | the slice |
| Linux, cpu controller not delegated | nice 19, against everything in the same cpu cgroup -- the desktop included | the slice |
| Linux with no live user manager (container, stale bus socket, degraded session) | nice 19, within the build's own cpu cgroup | nothing |
| macOS | nice 19 | nothing |

`CPUWeight`, not nice, is the Linux instrument. In cgroup v2 the CPU split
between sibling cgroups is decided by `cpu.weight`, and a task's nice value
only orders threads inside its own cgroup. The slice is a direct child of the
user manager, so its siblings are `app.slice` and `session.slice` -- the
desktop -- and 30 against their 100 is the split under contention. The name
has no dash on purpose: systemd reads `-` as a hierarchy separator, so a
`rust-build.slice` would sit alone under an auto-created `rust.slice` whose
default weight of 100 is what would actually face the desktop.

What the weight does not reach is another login session. An ssh login is a
`session-N.scope` beside the whole user manager, not inside it, so a build and
a second ssh session split the CPU evenly whatever the slice says. A weight on
`user@UID.service` itself would change that, and that is a system unit, not
this role's.

nice is what remains where the weight cannot apply -- no cpu controller
delegated, no live user manager, macOS. It orders the build against everything
sharing the build's own cpu cgroup and reaches nothing outside it. With the cpu
controller not delegated into the user manager, the build and the desktop's
processes are in that same cgroup, and nice 19 is what defers one to the other.
A desktop app in another login session is still untouched by it -- the same
boundary that stops `CPUWeight`.

## What it does not do

**It does not queue builds.** Several builds started at once all run, at every
core, and share the slice's memory budget. On a small-RAM host that can mean one
is killed at `MemoryMax` instead of waiting its turn -- a failed build, retried,
rather than a failed host. Nothing queues them, and nothing ever did so
reliably: the slot count was shared state two sessions could compute
differently.

**It does not touch disk priority.** `ionice` was considered and dropped: the
idle class only binds under BFQ, and NVMe hosts run `none` or `mq-deadline`,
where it does nothing.

**It does not cap test threads.** libtest defaults `RUST_TEST_THREADS` to the
visible CPU count, which is now also what the build itself uses.

## Bypass and tuning

    HYPERI_RUST_GOVERNOR=off cargo build     # bypass one invocation
    hyperi-rust-govern <command> [args...]   # govern any other command

The bypass covers cargo's own process tree. Compiles that sccache hosts run
inside `hyperi-sccache.service`, which keeps its slice and its nice whatever
the caller set. A service started with `cargo run` keeps the nice and the
memory bound for its whole life, so bypass that one.

`-e rust_governor_enabled=false` removes the lot -- shim, slice and config --
rather than merely stopping it. To see what a host actually got:

    systemctl --user show rustbuild.slice -p CPUWeight -p MemoryHigh -p MemoryMax

The role writes `~/.config/hyperi/rust-governor.conf`, which the shim sources
first. The value in it is written as `${VAR:-default}` on purpose, so an
export in the shell beats the deployed file for one invocation and the shim can
be tested against a real config. Nothing per-machine is needed: the memory
limits are worked out from the host's own RAM (re-converge with
`--tags rust-governor` after a RAM change), and there is no core count to tune.

Five role variables went with the rationing: `rust_governor_slots`,
`rust_governor_cpu_reserve_cores`, `rust_governor_build_allowance_gb`,
`rust_governor_lock_wait_seconds` and `rust_governor_macos_qos`
(`rust_governor_serialize` before them). A host that still sets one fails the
converge rather than having it ignored: a host asking for one build at a time
would otherwise silently get as many as it starts. Delete the setting.

## What it needs

**Enough RAM for the biggest crate.** `MemoryMax` is 33% of the host's RAM, so
a 16 GB laptop gives the whole slice 5.3 GB -- and one `rustc` on a large
crate has been measured at 11.6 GB. That build is killed, and cargo reports the
rustc process dying on signal 9 rather than an out-of-memory error. The levers
are bypassing the governor for that one build, building it on a box with more
RAM, or raising `rust_governor_memory_max_pct` on a host that can spare it.
A third leaves the desktop and its sessions the rest: a 70% slice on a 30 GB
host let one 16 GB clippy run take the whole machine down.

**Swap.** `MemoryHigh` throttles by reclaim, and on a swapless host the only
reclaimable memory is page cache -- so a build past the line stalls rather than
slows. The `zram_swap` role is the other half, and a converge onto a swapless
host says so in its warnings.

**Incremental compilation left alone, by default.** sccache refuses to cache
any `rustc` call carrying `-C incremental`, so `rust_governor_no_incremental`
can turn incremental off to make builds cacheable -- but the win is narrower
than it looks. Cargo never builds *dependencies* incrementally, so those were
always cacheable; what this buys is caching of *workspace* crates, and it pays
by losing incremental on those same crates. Edit a large single-`rustc` crate
and sccache misses on the changed source with nothing to fall back on.

Turn it on for a build box, a CI runner, or a workstation running many sessions
against the same workspaces, where builds start from clean trees and there is no
incremental state to lose. `HYPERI_RUST_GOVERN_NO_INCREMENTAL=1` turns it on for
one invocation where the role left it off, and `=0` opts out where the role
turned it on. Neither is `CARGO_INCREMENTAL=1`, which makes sccache refuse the
build outright.

## The agents slice

The same RAM budget also bounds Claude Code sessions. Everything a session
starts (shell commands, subagents, MCP servers, browsers) inherits its cgroup,
so one cap on `agents.slice` covers all of it. The role writes
`~/.config/systemd/user/agents.slice` and hyperi-ai moves each session into an
`agents-<session>.scope` under it at SessionStart, doing nothing on a host
without the slice.

The three budgets add up to the host's RAM, so no agent or build can cause a
host-wide OOM:

- Desktop reserve: the larger of 30% of RAM and 9 GiB, left unlimited.
- `rustbuild.slice`: `MemoryMax` 33%, `MemoryHigh` 27%, as above.
- `agents.slice`: `MemoryMax` is RAM minus the reserve minus the rust `MemoryMax`
  (floor 2 GiB), `MemoryHigh` 90% of that, `CPUWeight` 25, `TasksMax` 1024 per
  vCPU.

A 30 GB host (12 vCPU) gets a 9.1 GiB reserve, rust 10 and 8 GiB, agents 11.3
and 10.1 GiB. A 92 GB host (32 vCPU) gets 27.6 GiB, rust 30.4 and 24.8 GiB,
agents 34.0 and 30.6 GiB. Every input is a role default (`agents_*`), so a host
var overrides it, and `agents_slice_enabled: false` removes the slice.

Two optional pieces stay off by default. `agents_oomd_enabled` adds a
systemd-oomd drop-in on `agents.slice` that kills at 80% memory pressure held
for 20 s, and works only where oomd watches the user manager.
`agents_delegate_enabled` writes `/etc/systemd/system/user@.service.d/` so the
user manager delegates `cpuset` and `io` as well. That one is system scope,
needs sudo, and applies at the next login.
