# LAB: etcd-io/raft

Lab fork of [etcd-io/raft](https://github.com/etcd-io/raft) for step 2 of the verification-research programme. Upstream code is unchanged; lab work lives on the `lab` branch, and this file is its log. The knowledge-base notes this lab builds on are in `../verification-research`: [Raft](../verification-research/papers/2014-ongaro-raft/), [trace validation](../verification-research/papers/2024-cirstea-trace-validation/), [Mocket](../verification-research/papers/2023-wang-mocket/), [ModelFuzz](../verification-research/papers/2025-gulcan-modelfuzz/) and gaps G1–G2.

## Pin

| | |
|---|---|
| Upstream | `https://github.com/etcd-io/raft.git`, branch `main` |
| Base commit | `99f9ffb3d19c2dee73cc802737cd7e1e5f008986` (2026-11-11, "Merge pull request #555 … go1.26.11") |
| Go required | `go 1.26`, toolchain `go1.26.11` (`go.mod`) |
| Local tools | Java 25.0.1 present (enough for TLC). **Go not installed yet.** |

## Pinned tools

Kept outside the repo, in `../tools/tla/`. [`lab/run-tlc.sh`](lab/run-tlc.sh) reproduces the runs below.

| Jar | Source | Size (bytes) | SHA-256 |
|-----|--------|-------------:|---------|
| `tla2tools-1.8.0.jar` (TLC 2026.11.15.002146, rev `bc1b506`) | [tlaplus v1.8.0 release](https://github.com/tlaplus/tlaplus/releases/tag/v1.8.0) (pre-release, 2026-11-15) | 4,510,884 | `7e53aa636dac8a3cb0533f343115c0548e03fc0ce5edc7739becf58d3d0fb84f` |
| `CommunityModules-deps-202611060952.jar` | [CommunityModules 202611060952](https://github.com/tlaplus/CommunityModules/releases/tag/202611060952) | 4,930,534 | `a3b27c40f1fb5085f30c6ead37e918457f8cfc62c1e50a1dc668ef592ad2b5fb` |

Sizes match the GitHub release assets. **Why not the last stable TLC (v1.7.4, 2024-08-08):** every CommunityModules build tried, from September 2024 and from November 2026, fails under it with `NoClassDefFoundError: tlc2/value/impl/KSubsetValue`, raised from the `FiniteSetsExt` override. CommunityModules tracks TLC's nightly builds. That is why the upstream scripts download `nightly` + `latest`, and why a pinned run needs a TLC newer than 1.7.4.

Machine: 20 cores, 23.7 GB RAM, Windows 11, Java 25.0.1.

## What is here (survey, 2026-11-17)

**TLA+ setup, `tla/`.** Added in `195edd6` (2024-04-18, "etcd Raft TLA+ Trace Validation"). The only later change is `96b36c4` (2025-12-21, a division-by-zero fix in `StepToNextTrace`).

| File | Lines | Role |
|------|------:|------|
| `etcdraft.tla` | 926 | Spec of the library's algorithm, including joint-consensus reconfiguration, learners, snapshots, restarts, message drop and duplication (`NextUnreliable`) |
| `MCetcdraft.tla` / `.cfg` | 119 / 68 | Model-checking wrapper |
| `Traceetcdraft.tla` / `.cfg` | 478 / 74 | Trace-validation spec; reads NDJSON traces via the `Json` and `IOUtils` community modules |
| `validate-model.sh`, `validate.sh` | 51, 191 | Bash drivers. They download the **nightly** `tla2tools.jar` and the **latest** `CommunityModules-deps.jar`, so versions are not pinned |
| `example.ndjson` | 4,888 | Example trace |

Invariants in `etcdraft.tla` include `LogInv`, `MoreThanOneLeaderInv`, `ElectionSafetyInv`, `LogMatchingInv`, `QuorumLogInv`, `MoreUpToDateCorrectInv`, `LeaderCompletenessInv` and `CommittedIsDurableInv`.

**Trace emission in Go.** `state_trace.go` (339 lines, build tag `with_tla`) emits 19 event kinds through `Config.TraceLogger`: `InitState`, `Ready`, `BecomeCandidate`, `BecomeFollower`, `BecomeLeader`, `Commit`, `Replicate`, `ChangeConf`, `ApplyConfChange`, send and receive of `RequestVote` and `AppendEntries` requests and responses, `SendSnapshot` and `ReceiveSnapshot`. `state_trace_nop.go` compiles them out otherwise.

**Deterministic test driver.** `rafttest/` contains the data-driven *interaction* environment (deliver messages, tick, campaign, propose, conf change, snapshot, …), with 28 scenario files in `testdata/`. It plays the role of CCF's scenario driver.

## Findings so far

1. **No CI job runs trace validation here.** None of the `.github/workflows` files mention `tla` or `with_tla`, and the `Makefile` doesn't either. Whether `etcd-io/etcd` runs it was not checked. The knowledge base currently says etcd "adopted" the tooling (Cirstea §6). That is true of the code, but it is not evidence of CI use.
2. **The trace producer for `example.ndjson` is not in the repo.** Its log lines name `rafttest/trace_logger.go:42`, a file that never existed in this repository's history. To validate traces we have to write the logger ourselves.
3. **PreVote and CheckQuorum are not modelled.** `etcdraft.tla` contains neither, although the library implements both (`testdata/prevote*.txt`, `checkquorum.txt`). This matches the open question in the Raft assessment.
4. **`UpdateTerm` is a separate disjunct of `Receive`** (`etcdraft.tla` line 664). That is the pattern Mocket reported as Raft spec bug #1 and CCF handles with action composition. `Traceetcdraft.tla` does not mention `UpdateTerm`; how it matches merged term updates is still to be read.

## Experiments

| # | Experiment | Status |
|---|-----------|--------|
| E0 | Clone, pin, survey (this file) | done |
| E1 | Run TLC on `MCetcdraft` with **pinned** `tla2tools.jar` and `CommunityModules-deps.jar` versions, and record states, time and the invariants checked | done (bounded), see below |
| E1b | A smaller config, to see whether BFS can finish | done: it cannot, see below |
| E1c | Time-budgeted random simulation of the upstream config | done, see below |
| E2 | Validate `example.ndjson` with `Traceetcdraft`: record states, time and verdict | done: full trace **accepted** with matching only; with the upstream checks, 90% after 60 min |
| E7 | Find where trace-validation time goes | done: the per-state checks and cluster growth, not trace length, see below |
| E3 | Write a `TraceLogger` for the interaction environment (`go test -tags=with_tla`), emit one trace per `testdata/*.txt` scenario, and validate all 28 | needs Go |
| E4 | Seed a known bug (e.g. ModelFuzz's quorum `n/2+1 → n/3+1`) and check whether E3's traces are rejected | |
| E5 | Read how `Traceetcdraft` handles `UpdateTerm` (finding 4) | |
| E6 | Spec delta for PreVote and CheckQuorum, then validate `prevote*.txt` and `checkquorum.txt` traces (Raft assessment, idea 1) | |

## Results

### At a glance

What each experiment exercises:

```mermaid
flowchart LR
    subgraph Spec["TLA+ spec (tla/etcdraft.tla)"]
        MC["MCetcdraft<br/>+ cfg"]
        TS["Traceetcdraft<br/>+ cfg"]
    end
    MC -- "BFS, 20 min" --> E1["E1 / E1b<br/>no violation,<br/>not exhaustive"]
    MC -- "simulation, 10 min" --> E1c["E1c<br/>174k behaviours,<br/>no violation"]
    TR["example.ndjson<br/>4,888 lines"] -- "strip + sort<br/>(as validate.sh)" --> TS
    TS -- "matching only" --> E2d["E2d: accepted<br/>7.5 min"]
    TS -- "upstream checks" --> E2f["E2f: 90% in 60 min,<br/>no violation"]
    TS -- "1,000-line prefix,<br/>4 configs" --> E7["E7: checks cost ~84%<br/>of the time"]
```

| Figure | Shows |
|--------|-------|
| ![BFS distinct states by depth](lab/figures/e1-states-by-depth.svg) | **E1 vs E1b.** Distinct states found by BFS depth, for the upstream and the small config. The x axis is depth, not time, because the two runs were made on different days. The small config is no smaller: the shallow state space is driven by actions the config does not bound. Progress is first sampled at depth 11; earlier levels finished within the first minute. |
| ![Full-trace validation progress](lab/figures/e2-full-trace-progress.svg) | **E2d vs E2f.** States matched over time for the full trace, with matching only and with the upstream checks, in the same session. The shaded band marks the stretch of the trace where servers 6–10 join; both curves flatten there. |
| ![Ablation on the 1,000-line prefix](lab/figures/e7-ablation.svg) | **E7.** Seconds (as reported by TLC) to validate the 1,000-line prefix under four configs, in two repeats. Upstream is stable at ≈ 111 s; matching only takes 17 s. The single removals vary between repeats. |

The figures are SVGs generated from the logs in `lab/results/` by [`lab/plot_results.py`](lab/plot_results.py) (`python lab/plot_results.py`). They follow the viewer's light or dark theme. The tables below hold the same numbers. Their times are wall-clock, about 1 s above TLC's own figure because of JVM start-up.

### E1: bounded model checking of `MCetcdraft` (2026-11-18)

Config `MCetcdraft.cfg` unchanged: `InitServer = {s1,s2,s3}`, `Server = {s1..s4}`, `ReconfigurationLimit = 2`, `MaxTermLimit = 10`, `RequestLimit = 5`, with `SYMMETRY` and `VIEW` and the 8 invariants listed above. BFS, 16 workers, 8 GB heap, stopped by a **20-minute** wall-clock limit. Log: [`lab/results/E1-model-check.log`](lab/results/E1-model-check.log).

| Measure | Value |
|---------|-------|
| Initial states | 1 |
| Depth reached | 16 |
| States generated | 75,795,295 |
| Distinct states | 14,629,034 |
| Queue when stopped | 10,515,084, still growing |
| Rate | ≈ 0.8 M distinct/min while E2 ran in parallel, ≈ 1.2 M/min alone |
| Invariant violations | **none** |
| State directory | 1.8 GB on disk after 20 min |

**Reading.** This is **not** an exhaustive check. The frontier grows by about 0.6 M states per minute at depth 16, so the configured model is far beyond a 20-minute run on this machine. That matches the upstream README ("at least hours"). The result is "no violation in the first 16 BFS levels", which says nothing about deeper behaviours, e.g. two reconfigurations plus a term change. A useful E1 for CI needs a smaller config, or TLC's simulation mode with a time budget, as CCF did (§4 of its paper).

### E2: validation of `tla/example.ndjson` (2026-11-18)

The trace has 4,888 lines from 10 `InitState` events, 1 leader election, 9 `ChangeConf` and 134 `ApplyConfChange`, and is dominated by `AppendEntries` traffic. It was preprocessed exactly as `validate.sh` does: strip any prefix before `{`, then `sort -t: -k 3`, which reorders the file. BFS with **one worker** (the spec `ASSUME`s both). Acceptance is the temporal property `TraceMatched` plus `etcdSpec` and the 7 invariants in `Traceetcdraft.cfg`.

| Run | Trace lines | Verdict | Distinct states | Depth | Time | Log |
|-----|------------:|---------|----------------:|------:|-----:|-----|
| E2b | first 1,000 (`MAX_TRACE=1000`) | **accepted** ("No error has been found") | 1,031 | 1,031 | 51 s | [log](lab/results/E2b-example-trace-prefix1000.log) |
| E2c | first 2,000 (`MAX_TRACE=2000`) | **accepted** | 2,040 | 2,040 | 2 min 50 s | [log](lab/results/E2c-example-trace-prefix2000.log) |
| E2 | all 4,888 | **not finished**: stopped at 25 min at 39% progress (1,971 distinct states), no violation so far | ≥ 1,971 | — | > 25 min | [log](lab/results/E2-example-trace.log) |

Observations:

1. **One state per trace line.** The state graph has outdegree at most 1 (E2b: "minimum is 0, the maximum 1"), and depth ≈ lines + the bootstrap steps. Logging is precise enough that TLC never branches: Cirstea et al.'s full-information case, $|T| = 1$.
2. **Cost grows faster than trace length.** Doubling the prefix from 1,000 to 2,000 lines multiplied the time by 3.3. In the full run, the first ~1,200 states took ≈ 9 min **alone** (≈ 0.45 s per state), against ≈ 0.05 s per state in E2b. *The hypothesis recorded here first, that operators scanning the whole `TraceLog` such as `BootstrapLogIndices` were re-evaluated per state, was **refuted** by E7 (2026-11-24): see "E7" below.*
3. **The full run was confounded.** E1 ran in parallel from minute 12, and E2's rate fell from ≈ 130 to ≈ 30 states/min. A clean full-trace timing needs a run alone.
4. **The acceptance condition differs from the paper.** `Traceetcdraft` checks `TraceMatched == [](l <= Len(TraceLog) => [](TLCGet("queue") = 1 \/ l > Len(TraceLog)))`, a "poor man's hyperproperty" that only works with one BFS worker. Cirstea et al. describe a `TraceAccepted` postcondition on the graph diameter (§4.2). The etcd spec also checks `etcdSpec`, refinement of the trace behaviours into `NextDynamic`, which the paper's generic module does not.

### Runs of 2026-11-24

All runs below were made on 2026-11-24, one at a time, with only the editor's Java language servers running alongside. **Timings are only comparable within this session.** The control E7b, the upstream spec on the 2,000-line prefix, took **497 s** that day against **170 s** for the identical run E2c on 2026-11-18. The machine was about 3× slower that day, for reasons we did not identify (power plan or thermal state are candidates).

### E1b: a smaller config does not make BFS finish

[`lab/cfg/MCetcdraft-small.cfg`](lab/cfg/MCetcdraft-small.cfg): `Server = InitServer = {s1,s2,s3}`, `ReconfigurationLimit = 0`, `MaxTermLimit = 3` (the minimum the spec's comments allow), `RequestLimit = 1`. Everything else is as upstream. 16 workers, 20 min. Log: [`E1b-model-check-small.log`](lab/results/E1b-model-check-small.log).

| | Upstream config (E1, 11-18) | Small config (E1b, 11-24) |
|---|---:|---:|
| Depth after 20 min | 16 | 16 |
| Distinct states | 14,629,034 | 16,872,535 |
| Queue when stopped | 10,515,084 | 11,966,786 |
| Violations | none | none |

The small config grows **as fast as the upstream one**. The limits the wrapper exposes (servers, terms, requests, reconfigurations) are not what drives the shallow state space. `NextDynamic` also includes `Heartbeat`, `Restart`, `Ready`, `DuplicateMessage` and `DropMessage`, and `MCetcdraft` bounds none of them. Exhaustive BFS of this spec needs extra constraints, e.g. a restart budget and a heartbeat or fault budget, which upstream does not provide.

### E1c: time-budgeted simulation

`-simulate -depth 100 -seed 1`, upstream `MCetcdraft.cfg`, 16 workers, 10 min. Log: [`E1c-simulate.log`](lab/results/E1c-simulate.log).

| Measure | Value |
|---------|-------|
| States checked | 18,235,263 |
| Random behaviours | 173,975 |
| Behaviour length | mean 58, sd 42 (cap 100) |
| Invariant violations | **none** |

This is CCF's route (§4 of its paper): sampling with all 8 invariants checked on every state. It reaches **deeper** than BFS (behaviours of up to 100 steps against BFS depth 16) within a fixed budget. It is sampling, not proof, so no state-space coverage is claimed.

### E2-full: the full trace

| Run | Config | Verdict | Distinct states | Time | Log |
|-----|--------|---------|----------------:|-----:|-----|
| E2d | matching only: `TraceMatched`, no invariants, no `etcdSpec` ([`lab/cfg/no-both.cfg`](lab/cfg/no-both.cfg)) | **accepted** ("No error has been found") | 4,998, depth 4,998 | 7 min 32 s | [log](lab/results/E2d-full-trace-matching-only.log) |
| E2f | upstream `Traceetcdraft.cfg` | **not finished** in 60 min: 4,489 of 4,998 states (≈ 90%), no violation; at ≈ 20 states/min near the end, ≈ 85 min in total (extrapolated) | ≥ 4,489 | > 60 min | [log](lab/results/E2f-full-trace-upstream-checks.log) |

So the example trace **is a behaviour of the spec**: every one of its 4,888 lines is matched (E2d). The invariants and the refinement property `etcdSpec` held on the 90% of it that E2f reached, and on the 1,000- and 2,000-line prefixes in full (E2b, E2c).

### E7: where the validation time goes

**Caching hypothesis: refuted.** With `BootstrapLogIndices` wrapped in `TLCEval` ([patch](lab/e7/cache-bootstrap-indices.patch)), the 2,000-line prefix took 518 s against 497 s for the unpatched control in the same session (E7a, E7b), with the same verdict and the same 2,040 states. `BootstrapLogIndices` depends only on constants, and TLC evaluates constant definitions once in any case.

**Ablation on the 1,000-line prefix** (same session, each run alone; all accepted, 1,031 states each):

| Config | Run 1 (E7c) | Run 2, reverse order (E7d) |
|--------|------------:|---------------------------:|
| upstream: `TraceMatched` + `etcdSpec` + 7 invariants | 113 s | 111 s |
| without `etcdSpec` ([cfg](lab/cfg/no-etcdSpec.cfg)) | 43 s | 60 s |
| without the invariants ([cfg](lab/cfg/no-invariants.cfg)) | 24 s | 67 s |
| matching only ([cfg](lab/cfg/no-both.cfg)) | — | 18 s |

The upstream time is stable (113 s, 111 s), and the single removals are noisy. Robust conclusion: **replaying the trace costs about 16% of the upstream time (18 of ≈ 112 s). The rest is spent checking the invariants and `etcdSpec` at every state.** How it splits between the two is not resolved by these runs.

**Cluster growth, not trace length.** With matching only, 1,000 lines take 18 s, 2,000 lines take 17 s, and all 4,888 lines take 453 s (E2d, E2e). The extra cost is concentrated in the second half. The E2d progress log runs at ≈ 2,200 states/min up to state ≈ 2,600, ≈ 900/min to ≈ 3,500, then 200–400/min to the end. States run about 110 ahead of trace lines, because of the bootstrap steps. Servers 6, 7, 8, 9 and 10 first appear at trace lines 3,108, 3,417, 4,078, 4,283 and 4,652, after `ChangeConf` events. *Our reading:* each step evaluates the spec's actions and the message bags over all servers in the configuration, so per-step cost grows with the cluster. That was not measured directly (e.g. with TLC's profiler).

### Conclusions for `raft-sim` and the knowledge base

1. **Trace validation of real etcd traces works, and is cheap to replay.** 4,888 lines are matched with one spec state per line. With full logging there is no search, which is Cirstea et al.'s $|T| = 1$ case.
2. **The checks, not the matching, dominate the cost.** For an online checker inside a simulator (gap G1), check matching per step. Check the invariants either in a separate, cheaper monitor (they are state predicates and can be evaluated natively in Rust), or every $k$ steps.
3. **Per-step cost grows with the number of servers.** A simulator that grows the cluster by reconfiguration should expect checking to slow down accordingly. Scenarios should keep clusters small unless reconfiguration is the point.
4. **The model-checking wrapper does not bound the shallow state space.** Neither the upstream nor a much smaller config finishes BFS in 20 minutes. Simulation with invariants (E1c) is the practical CI check. That matches CCF's experience.
5. **Measure within one session.** Day-to-day variance on this machine was 3×. Every comparison above is within one session and has a control.

## Notes for Windows

The `validate*.sh` scripts assume GNU tools (`wget`, `nproc`, `sed -i`, `mktemp`). Run them under Git Bash or WSL, or call TLC directly with `java -cp tla2tools.jar;CommunityModules-deps.jar tlc2.TLC …`; note the `;` path separator on Windows. `lab/run-tlc.sh` picks the separator automatically and **does not** modify `tla/example.ndjson`, unlike `validate.sh`, which edits traces in place with `sed -i` and `sort -o`.
