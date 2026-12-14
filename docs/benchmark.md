# Engineering evaluation

[中文版](benchmark.zh-CN.md) · [Design comparison](comparison.md) · [Machine-readable results](../benchmarks/results.json)

**Keep the independent checks. Leave automatic coaching off for everyday work.** 0/4 complete runs met the engineering bar, versus 1/4 in the historical reference. These trials do not justify replacing an existing production route or claiming an engineering speedup.

## What happened

| Client and task | Checks, old → run | Turns | Requests | Elapsed, old → run | Wait now | Decode, old → run (tokens/s) | Accepted |
|:--|--:|--:|--:|--:|--:|--:|:--|
| Pi cache | 16 → 14 / 21 | 2 | 60 | 5:27 → 5:03 | 1.5 s | 95.81 → 98.35 | No |
| Hermes cache | 13 → 14 / 21 | 2 | 64 | 6:42 → 8:55 | 23.7 s | 97.81 → 93.09 | No |
| Pi route | 54 → 47 / 54 | 1 | 60 | 15:56 → 9:40 | 306.6 s | 91.2 → 93.73 | No |
| Hermes route | 52 → 47 / 54 | 2 | 21 | 6:32 → 1:19 | 0.4 s | 94.86 → 99.94 | No |

Times are minutes:seconds. Client durations sum to 24:56, including 332.2 s for preparation and waiting. The reference sums to 34:36. Some trials stopped before the second requirement. A stopped trial can look fast simply because less work was done.

## Evidence by stage

| Client and task | First tool by turn, s | First request per turn, reused / fresh tokens | Existing and independent checks passed | New tests distinguished old and patched code |
|:--|:--|:--|:--|:--|
| Pi cache | 0.84 · 0.59 | 2525 / 4 · 31370 / 125 | old 5, placement 8, pool 1 | Yes |
| Hermes cache | 4.86 · 0.64 | 0 / 4839 · 60527 / 125 | old 5, placement 4, pool 5 | No proof |
| Pi route | 2.78 | 0 / 2518 | hidden 13, old 34 | Yes |
| Hermes route | 6.03 · 1.41 | 0 / 4828 · 25829 / 224 | hidden 13, old 34 | No proof |

The cache task tests old snapshots, shared capacity and restore placement. The routing task tests continuity, concurrent reservation and invalidation after configuration changes or errors. Both require modifications to an existing checkout, running tools, tests and a follow-up requirement in the same conversation. The independent grader also checks default and configured paths, test discrimination, clean scope and completion. A passing subset cannot approve the task.

One late request in the second Hermes cache turn reused 98,352 tokens and processed 632 new tokens in about 657 ms of backend input time. Four identical long reads were folded, saving 44,744 characters in that outgoing request. These figures refer to different layers. Input time excludes generation and UI rendering. The missing counterfactual prevents attributing cache reuse to folding.

## Failures retained

1. Pi reported 16 passing tests in one cache attempt. The external grader found missing cases. The independent receipt correctly stayed failed.
2. The initial Hermes routing run stopped at 60 requests in the first turn. One search appeared 53 times. The changing ordinal in a duplicate-result notice masked the loop. On a controlled replay with the same command and four notices the earlier check let every proposal through. The revision held the fourth proposal after three equivalent notices, and let genuinely different results through. A separate rerun used 21 requests over two turns. The existing gateway intervened there. No independent effect of the added search check can be inferred.
3. Pi made 11 reads from one offset, widening the range each time and exhausting the first-turn request budget. We reconstructed ten prior results and verified both lengths and their recorded truncated hashes. In replay the release held the fifth overlapping request. Forward-moving pages remained allowed. The updated filter has not been shown to complete the task in a fresh model trial.

The framework logged 0 held proposals across the four tabulated runs. Existing gateway decisions and offline replays are recorded separately. The release adds optional repeated-prose detection, timing diagnostics and text-only mode after those runs.

**Capacity and missing work.** The tabulated Hermes cache run stopped before the 35th request of turn two. Two working histories occupied 150,274 and 1,385 tokens of the shared pool. The protected test refused to evict them. Its 14/21 is a partial patch score. Both routing scores include 34 existing and 13 additional checks that already passed without solving the seven missing cases. Pi stopped at the first-turn budget. Hermes supplied no routing changes. There is no new verified routing fix.

## Scope and limitations

- 14 December 2026, Mac Studio with 64 GiB. The local 35B-A3B Q6 deployment used one Pi LoRA and MTP. The 262,144-token pool was shared. Reasoning off, temperature 0.25, seed 73129. Per stage, at most 60 client requests, with a 1,000 s run budget checked at admission after subtracting queue time. No assessment of maximum reasoning, very long simultaneous chats or other weights.
- Real Pi and Hermes clients, original private task snapshots and independent graders. The harness embedded the library before the existing model gateway, with coaching enabled. Input fingerprints match before the middleware changes. The reference used an earlier gateway build. The cache run for Pi used the initial commit. Later runs used the revised commit. The first loader stamped the adapter too late for prefix matching, so zero matches there do not imply zero reuse. Background work, warm state, runtime setup and early exits differ. One observation per cell is insufficient for attribution.
- The original cache task for Hermes had an additional interrupted attempt, excluded from scoring. Resource yields and the uncorrected Hermes run are excluded from the duration sum. The historical Pi routing pass included a read-only command review. Its separate longer-prefix probe passed only 4/7 and is outside the 54 checks.
- The minimum within active batch monitoring was 2437 MiB of estimated available physical memory, including reclaimable pages. A separate periodic monitor saw 4049.8 MiB of system-wide swap writes. This is traffic, not occupancy or a claim of model causality. Process and proxy checks cannot establish uninterrupted audio or network service.
- Integration was verified separately with real client processes, a scripted loopback upstream and a random file. Two more resource-protected starts were stopped before scoring. In the final batch, all three cache positions matched their entry state on release. At other times, newer live work was preserved in preference to older snapshots. No generated patch was applied to production.
- Evaluated snapshots were `53556e6` (initial) and `78f3f48` (revised). See the [recorded results](../benchmarks/results.json). [Reproduce the synthetic example](../scripts/try_handoff.py). The private tasks, model files and original transcripts are excluded. The public toy example demonstrates the mechanism only.
