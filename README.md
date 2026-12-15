<a href="https://www.deepsdata.com/en/"><img src="demo/logo-brand-en.png" width="224" alt="DeepSData"></a>

# DeepSData AgentKit for Pi and Hermes

**English** · [简体中文](README.zh-CN.md) &nbsp; | &nbsp; [Download ZIP](https://github.com/deepsdata/DeepSData-AgentKit/archive/refs/heads/main.zip) · [Connect Pi or Hermes](docs/setup.md) · [DeepSData](https://www.deepsdata.com/en/)

**Catch repeated tool calls, hand off unfinished work and verify the code that actually ships.**

Suppose Pi fixes an order total and Hermes picks up the task. An earlier test passed, but the price calculation has changed. AgentKit compares the working files with the revision in the test record. Hermes gets the task notes and a clear answer about which tests need to run again.
**Model benchmark**　[Qwen4-35B-A3B Speed and Response Quality | Pi LoRA vs. Fable-5](https://huggingface.co/spaces/DeepSData/Qwen4-35B-A3B-Benchmark). Compare first response, tokens per second, Chinese replies and coding results on the same Q6 model. Both adapters were tested without AgentKit.

## Try it offline

[Download the source and examples](https://github.com/deepsdata/DeepSData-AgentKit/archive/refs/heads/main.zip), extract the ZIP and open a terminal in the folder containing `quickstart.py`. Python 3.9 or later is the only requirement. No installation, model or API key is needed.

```sh
python3 quickstart.py
```

On Windows, use `py -3 quickstart.py`. The example works on a temporary copy. It holds a repeated read, catches an incorrect total, rejects stale test results and runs both tests on the fix. The last line should read **`PASS  2/2 tests passed on the corrected revision.`**

Open `demo/index.html` to inspect the same example in a browser. To use your own project, start with the [test plan](examples/plan.json) and [setup guide](docs/setup.md). The Python import stays `agent_run_checks`. Installing the package adds both `agentkit` and `agent-run-checks`.

## Which calls did the checks catch?

We replayed tool proposals with the results that each client had already seen. The controls used changing search results and consecutive pages of a file.

| Offline replay | Earlier behavior | Revised behavior |
| --- | --- | --- |
| Hermes searches with only a changing duplicate count | Allowed all 5 | **Held the fourth** |
| Pi reads from the same line with increasing overlap | Allowed all 11 | **Held from the fifth** |
| Changed results and sequential pages | Allowed 5 searches and 11 reads | Allowed all |
| Tool list hidden on status or language follow-ups | 0/10 | **6/10** |
| Tools retained for explicit action requests | 10/10 | 10/10 |

The last two rows compare `--guard-turns` off and on in 0.2.0. A separate engineering evaluation recorded one full pass in four historical runs and none in four framework runs. Some runs ended early. The results do not establish a higher completion rate or shorter task times. [Field report](docs/benchmark.md)

## Inspect the test record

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

[DeepSData](https://www.deepsdata.com/en/) helps research and engineering teams find and verify datasets, prepare custom collections and build databases. We also develop agents for recurring work such as matching records, checking data quality and preparing reports. Contact <contact@deepsdata.com>.

[Dataset library](https://www.deepsdata.com/en/library) · [Custom datasets](https://www.deepsdata.com/en/products.html) · [Database services](https://www.deepsdata.com/en/services.html) · [Custom agents](https://www.deepsdata.com/en/agents.html) · [Contact us](https://www.deepsdata.com/en/contact.html)

## Maintenance and support

The scope of verification depends on the files and tests in the plan. Include configuration files, dependency locks, and build scripts when they affect the result. Run reviewed commands in an isolated checkout and keep the plan, trusted tests, and verification records outside the agent's write permissions.

DeepSData maintains this project under the [Apache License 2.0](LICENSE). Retain the applicable [notices](NOTICE) when redistributing it. To [report an issue](https://github.com/deepsdata/DeepSData-AgentKit/issues), include the client version, a minimal reproduction, and the expected result. Remove credentials and private code before submitting.
