# DeepSData · Qwen4-35B-A3B Speed and Response Quality

English · [简体中文](README.zh-CN.md) · [DeepSData website](https://www.deepsdata.com/en/) · [Data services](#about-deepsdata)　|　[Setup](docs/setup.md) · [Comparison data](benchmarks/adapters.json) · [Related tools](docs/comparison.md) · [Framework evaluation](docs/benchmark.md) · [Interactive results](https://huggingface.co/spaces/DeepSData/DeepSData-Qwen4-35B-A3B-Speed-and-Response-Quality)

We asked Pi and Hermes to fix bugs, edit code and run tests in two existing projects. Both adapters used the same Qwen4-35B-A3B Q6 base on a 64 GiB Mac Studio.

**Speed.** With Pi LoRA, the median first response arrived in 2.80 s versus 3.17 s with Fable-5. Engineering throughput rose from 95.41 to 100.86 tokens/s (+5.7%).

**Response quality.** A blind review of 24 Chinese reply pairs found no clear winner. Pi LoRA won 7 pairs, Fable-5 won 8 and 9 tied. On 32 prompts that needed only an answer, Pi LoRA selected a tool 7 times versus 13 for Fable-5.

**Our choice.** We kept Pi LoRA on this Mac. It completed both turns in three of four runs. Fable-5 stopped in the first turn every time. Neither adapter passed every acceptance check in a run.

The included Agent Run Checks framework catches repeated tool calls, resumes interrupted tasks and checks whether tests cover the current code. You can explore the results and examples offline. Repeating the inference runs requires your own base model and LoRA weights.

![Fable-5 and Pi LoRA took 3.17 and 2.80 seconds to respond and generated 95.41 and 100.86 tokens per second. They selected tools on 13 and 7 of 32 answer-only prompts respectively. Both turns were completed in 0/4 and 3/4 runs. Neither passed a complete task.](docs/adapters-en.png)

**Figure 1. Two LoRA adapters on the same Q6 base.** Panels show (a) first response for each matched task, (b) decoding throughput, (c) all 12 Chinese replies per group with medians and (d) tool choices and engineering outcomes. These measurements predate the framework.

[Vector PDF](docs/adapters-en.pdf) · [SVG](demo/figure-en.svg) · [Mobile figure](demo/figure-en-mobile.svg) · [Plotting script](scripts/build_figure.py)

## Response times

| Median time | Fable-5 | Pi LoRA | Time saved |
| --- | ---: | ---: | ---: |
| First text or tool fragment on an engineering task | 3.17 s | **2.80 s** | 0.37 s |
| Complete short Chinese answer in Pi | 2.06 s | **2.02 s** | 0.04 s |
| Complete short Chinese answer in Hermes | 3.86 s | **3.76 s** | 0.10 s |

First response time starts when the request goes to the inference server with the model resident and the prompt cache empty. Each client also supplied 12 pairs of non-streaming Chinese replies, excluding startup. Chinese decoding rose from 79.06 to 89.98 tokens/s, yet the difference in time to a complete answer was at most a tenth of a second per client by this measure.

## Engineering results and tool selection

| Task | Fable-5 | Pi LoRA |
| --- | ---: | ---: |
| Cache recovery checks passed in Pi | 12/21 | 12/21 |
| Cache recovery checks passed in Hermes | 12/21 | **20/21** |
| Session routing checks passed in each client | 47/54 | 47/54 |
| Tool selected on an answer-only prompt, lower is better | 13/32 | **7/32** |
| Correct tool and arguments on an explicit request | 8/8 | 8/8 |
| Preferred Chinese reply in 24 blinded comparisons | 8 | 7 |

The largest difference came from the Hermes cache task. Pi LoRA fixed all nine original failures and broke one existing short-code behavior, a net gain of eight passing checks. The unmodified session router already passed 47 checks. Neither adapter improved that result with the usual cache settings.

Tool probes recorded the first selection without executing it. A single assistant reviewed anonymized pairs of Chinese answers. Nine pairs tied. The sample provides little basis for preferring either adapter on Chinese prose.

## How the adapters work

Both [LoRA](https://arxiv.org/abs/2106.09685) adapters leave the Q6 base weights intact. For each targeted projection, it computes an update through a pair of smaller matrices and adds the result to the base output. Pi LoRA changes only the query and value projections in the last attention block. The Fable-5 coding adapter used here covers all 40 blocks.

| Loaded adapter | Fable-5 | Pi LoRA |
| --- | ---: | ---: |
| GGUF file size | 95.66 MiB | **201 KiB** |
| Blocks affected | 40 | 1 |
| Projections affected | 220 | 2 |
| Source rank / alpha | 32 / 32 | 8 / 16 |
| Adapter weights | FP16 | FP16 |

We used the existing AtomicChat Pi LoRA and the adapter from the Fable-5 coding distillation release. File sizes refer to the adapters alone. Both configurations still need the base model and the KV cache. This comparison cannot isolate the effect of adapter size on speed.

<details>
<summary>Hardware, controls and measurements</summary>

- December 13, 2026. Mac Studio with 64 GiB of unified memory. Local Qwen4-35B-A3B UD-Q6_K_XL base, BF16 Engram, Q8_0 KV cache, all expert layers on GPU, MTP with one draft token. Three slots shared a 262,144-token window.
- Each request enabled one adapter at scale 1. The engineering runs used thinking off, temperature 0.25, top_p 0.95, top_k 20 and seed 73129. We matched the first request for each client and task, then let each run proceed independently.
- Each adapter ran each of two tasks once in each client. Throughput divides total tokens after the first token of each response by total decode time. Excluding six requests that overlapped other work left 193 Fable-5 requests and 161 Pi LoRA requests. These figures do not measure three-way throughput or a full context window.
- The prompt sets contained eight answer-only questions, two explicit actions and six Chinese short-answer questions. Each ran with two seeds in both clients. [Per-run results, file hashes and timings](benchmarks/adapters.json).

</details>

## Tool checks before and after the revision

The speed figures above compare adapters. We evaluated the framework separately by replaying the same tool requests and results.

| Offline replay | Earlier behavior | Revised behavior |
| --- | --- | --- |
| Hermes searches with only a changing duplicate count | Allowed all 5 | **Held the fourth** |
| Pi reads from the same line with increasing overlap | Allowed all 11 | **Held from the fifth** |
| Changed results and sequential pages | Allowed 5 searches and 11 reads | Allowed all |
| Tool list hidden on status or language follow-ups | 0/10 | **6/10** |
| Tools retained for explicit action requests | 10/10 | 10/10 |

The last two rows compare `--guard-turns` off and on in 0.2.0. A separate engineering evaluation recorded one full pass in four historical runs and none in four framework runs. Some runs ended early. The results do not establish a higher completion rate or shorter task times. [Field report](docs/benchmark.md)

### A short repair at maximum reasoning effort

On December 14, each client used Pi LoRA through the local gateway to repair the same order-total bug. Elapsed time includes startup, file reads, the edit, tests and a Chinese answer. The two runs were sequential.

| Client | Full repair and reply | Decode rate | Status follow-up | Original tests |
| --- | ---: | ---: | ---: | ---: |
| Pi | 7.80 s | 103.3 tokens/s | 1.68 s | 3/3 |
| Hermes | 13.90 s | 103.6 tokens/s | 2.89 s | 3/3 |

Neither client invoked a tool on either follow-up. Only Pi LoRA ran this short task, so it cannot establish which adapter performs better at maximum effort.

## Run the example

The repository includes a small order calculator. From the project root, run the following command with Python 3.9 or later. The example works in a temporary directory and uses only the standard library. It requires no model or API key.

```sh
python3 -B scripts/try_handoff.py
```

<details>
<summary>Example output and source files</summary>

An order contains three items at 125 cents each and two at 50 cents each. The total should be 475 cents. The script creates a copy of the project and introduces a bug that adds the two unit prices without accounting for quantity. The result is 175 cents.

The original test checks that an empty order costs zero. Both implementations satisfy that condition. A second test reproduces the error by placing several units of each item in the order.

| Stage | Output | Interpretation |
| --- | --- | --- |
| Run both tests with the faulty formula | `failed` | The empty-order test passes. The quantity test fails. |
| Correct the formula and read the previous results | `unknown` | The file has changed. Neither test has a result for the current revision. |
| Run both tests on the corrected code | `passed` | The current revision passes both checks in the verification plan. |

The middle step is the point at which another agent might take over. The earlier failure still explains how to reproduce the bug. It tells the next developer nothing about whether the edit fixed it. The `unknown` state distinguishes an unverified change from a test that ran and failed.

The [calculation](examples/invoice/invoice.py), [test cases](examples/invoice/test_invoice.py), and [verification plan](examples/plan.json) are included in the repository. To compare the outcomes in a browser, open `demo/index.html` from an extracted copy.

</details>

<details>
<summary>Integration with Pi, Hermes and existing projects</summary>

Projects with an established test suite can start with revision checks alone. On macOS or Linux, the following commands create a temporary record for the example project and then read it as the next agent would.

```sh
RUN_DIR="$(mktemp -d)"
python3 -B -m agent_run_checks verify --root examples/invoice \
  --plan examples/plan.json --receipt "$RUN_DIR/task.json" \
  --completed "Reviewed the order total" --pending "Decide whether to add discount tests"

python3 -B -m agent_run_checks resume --root examples/invoice \
  --plan examples/plan.json --receipt "$RUN_DIR/task.json"
```

In this example, `resume` returns `true` for `revision_matches`. The working files match the tested revision. Both checks passed according to `acceptance`, and `operator_notes` still lists one open question.

That question concerns discounts. The tests cover an empty order and the total for an order with multiple quantities. Neither exercises a discount rule. If the project requires discounts at checkout, the maintainer needs to add a test for the discounted total and include it in the plan.

To inspect tool calls before execution, follow the [setup guide](docs/setup.md) and add the provider to a separate [Pi](examples/pi.models.json) or [Hermes](examples/hermes.config.yaml) profile. Each local bridge serves one model and handles one active request at a time. When switching clients or models, keep the project directory, plan, and task record. Give the new conversation its own run ID and checkpoint.

Once the full arguments arrive, the bridge checks tool availability, required parameters, and signs of repeated work. If any proposal fails, the bridge withholds the entire batch. If no part of the reply has been sent to the client, the bridge may ask the model for one replacement. Buffering the arguments and requesting a replacement can both add latency. The client and host remain responsible for tool permissions and approvals.

</details>

<details>
<summary>How tool checks and handoff records work</summary>

### Recognizing repeated work

During an initial trial involving a long conversation, Hermes made 60 requests to the model in its first turn. The same search appeared in 53 of them. Inspection of the recorded responses revealed a small difference between otherwise identical results. The tool incremented a counter in each duplicate-result notice. Our earlier implementation compared the complete messages and treated each new count as a change in the search results.

The revised check retains the search arguments and the reference to the earlier result. It disregards the changing ordinal only when the notice matches the complete format used by Hermes. In a replay of the saved responses, the check recognized three equivalent results and held the fourth search before execution. In a control sequence where the results changed each time, it allowed all five proposals.

Repeated file reads present a related problem. Reading successive pages of a file can look similar to starting at the same line and extending the range by a few lines each time. The check considers the starting position, the range, and the content already returned. In a replay of 11 Pi requests, it detected excessive overlap on the fifth read. In a second sequence that advanced to the next page each time, it allowed all 11 reads.

These replays establish how the checks respond to a recorded sequence. A live run is required to observe what the model does after a call is withheld.

### Transferring a task between agents

The project maintainer defines a plan with the goal, constraints, tracked files, and test commands. The `verify` command computes a revision identifier from the plan and the contents of the tracked files. It then runs each test and records its exit status, duration, and a SHA-256 digest of its output. If the tracked inputs change during verification, the run stops to prevent results from different revisions being combined.

The `resume` command compares the working files with the saved record. Results for an unchanged revision remain available to the next agent. After an edit to a tracked file, the new revision requires another test run. If the plan itself changes, the tool rejects the record from the previous plan.

For example, a maintainer can record the changes Pi completed and the questions that remain open. Hermes can read that record in a new conversation and continue the same task. The agents can use different models because they share a task record. Whether a new session can reuse a prompt cache depends on the inference server.

### Handling follow-up questions in Chinese

A request for a progress report calls for different behavior from a request to run another test. With `--guard-turns` enabled, the bridge recognizes a limited set of short Chinese follow-ups when prior conversation history is available. For a question such as “问题解决了吗？” (“Has the issue been resolved?”), it omits the tool list for that turn so the model can answer from the existing record. A request that also asks for a new test run retains access to the tools.

The same option can withhold an identical proposal after an explicit permission denial in the current turn. If a Chinese answer opens with repeated English planning phrases, the bridge can request a replacement before the reply reaches the client. It preserves the reasoning effort and output budget supplied by the client. These checks cover specific patterns and cannot establish the factual accuracy of a reply.

</details>

## About DeepSData

[DeepSData](https://www.deepsdata.com/en/) helps researchers and engineering teams find, assess and prepare datasets. For a Chinese response quality study like this one, a team might need paired replies from the same prompts, anonymous sample IDs and a record of how reviewers handled ties. We can help define the sample, document its sources and prepare the data for review.

For recurring work, we build databases and custom agents that extract fields, match records, flag exceptions and generate reports. To discuss a project, send the intended use, required fields, coverage and acceptance criteria to <contact@deepsdata.com>.

[Dataset library](https://www.deepsdata.com/en/library) · [Custom datasets](https://www.deepsdata.com/en/products.html) · [Database services](https://www.deepsdata.com/en/services.html) · [Custom agents](https://www.deepsdata.com/en/agents.html) · [Contact us](https://www.deepsdata.com/en/contact.html)

## Maintenance and support

The scope of verification depends on the files and tests in the plan. Include configuration files, dependency locks, and build scripts when they affect the result. Run reviewed commands in an isolated checkout and keep the plan, trusted tests, and verification records outside the agent's write permissions.

This repository distributes the framework, examples and aggregate measurements. Obtain model and adapter weights separately.

DeepSData maintains this project under the [Apache License 2.0](LICENSE). Retain the applicable [notices](NOTICE) when redistributing it. To [report an issue](https://github.com/deepsdata/DeepSData-Qwen4-35B-A3B-Speed-and-Response-Quality/issues), include the client version, a minimal reproduction, and the expected result. Remove credentials and private code before submitting.
