# Connect a client and hand off work

[中文接入](#中文接入) · [Overview](../README.md)

## Isolated quick start

Run from the repository root. The example assumes a compatible local upstream listening on port 8080 with model ID `local-code`. Replace both the model ID and limits with the actual upstream values. Install with `python3 -m pip install .` for the console command, or use `python3 -m agent_run_checks` from source. Building the package requires setuptools 77 or later.

Review the [example plan](../examples/plan.json) and its [test code](../examples/invoice/test_invoice.py) before running them. Use a disposable checkout. Real deployments must keep the plan, notes and verification evidence outside the agent's write permissions. The demo below assumes a trusted operator shell.

```sh
umask 077
RUN_DIR="$(mktemp -d)"
python3 -B -m agent_run_checks verify --root examples/invoice \
  --plan examples/plan.json --receipt "$RUN_DIR/task.json" \
  --completed "Reviewed the quantity calculation" --pending "Review with the next operator"

python3 -B -m agent_run_checks resume --root examples/invoice \
  --plan examples/plan.json --receipt "$RUN_DIR/task.json"
```

Generate a fresh local token. Pass it privately to both the bridge and the selected client process. If the upstream needs a key, supply `ARC_UPSTREAM_KEY` **only** in the bridge process. Do not copy it into client settings. Keep the bridge and client outside untrusted shells that can read their environment.

```sh
export ARC_LOCAL_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
python3 -B -m agent_run_checks serve \
  --base-url http://127.0.0.1:8080/v1 --model local-code \
  --run invoice-pi-01 --port 18887 --coach en \
  --root examples/invoice --plan examples/plan.json \
  --receipt "$RUN_DIR/task.json" --checkpoint "$RUN_DIR/pi.json"
```

Use [Pi](https://docs.pi.dev/latest/models) or [Hermes](https://hermesagent.com/docs/integrations/providers) in a separate, disposable profile. Merge just the `run-checks` provider from [pi.models.json](../examples/pi.models.json) into Pi's `models.json` or from [hermes.config.yaml](../examples/hermes.config.yaml) into Hermes' `config.yaml`. Preserve existing providers. Select the provider and model in the client. Pi expects `$ARC_LOCAL_TOKEN` in this template. Hermes uses `api_key: "${ARC_LOCAL_TOKEN}"`. The example uses a 65,536-token context. One Hermes build tested here required at least 64,000 and stopped before sending a request with a 32,768-token example. Do not advertise a larger window than the backend can actually serve. A dedicated bridge may also receive auxiliary requests such as titles. Use a dedicated provider for auxiliary calls if handoff notes should stay out of them. Check the client's version and credential precedence if authorization fails.

```sh
pi --provider run-checks --model local-code
# Or use a separate bridge and scope for Hermes.
hermes chat --provider run-checks -m local-code
```

To switch agents or models, stop only this demo bridge, change `--run` and `--checkpoint`, and use a new client conversation. Keep the same verified root, plan and task receipt. Change the model ID and base URL in both endpoints as applicable. Clients send their usual history. The bridge inserts a bounded handoff at user priority before the first user message. Updating the file invalidates prior acceptance and may change the prompt prefix. Review pending notes after each verification.

## Interface and failure modes

| Option or signal | Interpretation |
| --- | --- |
| `--coach zh` or `--coach en` | Optional guidance for a leading text system message. Disabled by default. |
| `--allow-tool read` | Repeat for each allowed function name. The effective set is the intersection with the client's declarations. Use the client's own permission manager too. |
| `--reply-only` | Omit all function tools and reject unsolicited calls, including calls proposed after a text answer. No tool regeneration. |
| `--stop-repetition` | Opt in to ending an excessively repetitive visible answer before the first tool. Already streamed text stays visible. May flag formulas or intentionally repetitive prose. |
| `--guard-turns` | On a recognized short Chinese status or language follow-up, omit function tools for that turn. Also check exact denials in the same turn and English planning phrases at the opening of a Chinese reply. This is a narrow heuristic. Review false positives before enabling it. |
| `--protect-service NAME` | Repeat for each exact service name. Recognizes some direct lifecycle commands, including common shell wrappers. It cannot parse arbitrary scripts or replace host permissions. |
| `--no-retry` | Fail immediately on rejection. By default a disallowed complete proposal can be regenerated once. This can add a request and provider charges. |
| `--no-compact` | Preserve duplicate result text. Default folding only covers identical completed, simple whole-file reads of at least 2,048 characters. |
| `--checkpoint` | Optional hashes of request prefix and settings. Never use the same checkpoint for multiple writers. `prefix_messages` counts matching prior messages, not tokens. |
| `--receipt` | Trusted notes and verification records. `verify` runs the plan. `resume` and `serve` only read it. No tests are launched by the bridge. |
| `verify` exit codes | 0 passed, 1 failed, 2 unknown. Check stderr for usage errors. A missing executable or timeout yields unknown. |
| HTTP responses | 401 invalid key, 400 invalid request or wrong model, 409 another request owns the run, 422 rejected tool batch, 502 upstream or protocol failure. Upstream HTTP error codes pass through with sanitized messages. An already open stream can end with an error event. |

The bridge emits counts and times to standard error. `first_text_s` measures the first visible content ready for relay and `first_tool_s` the first approved tool fragment. They include bridge validation, exclude client rendering and can differ from server time to first token. If a compatible server returns timing fields, `new_tokens`, `cache_tokens`, `input_ms` and `decode_tps` come from that response. Missing fields stay null. A hidden retry can consume extra work not reported by the final upstream response. `repeat_at_chars` is an alarm on repeated sentences or sentence openings in recent visible prose. By default it is only a diagnostic. It is not a language or intent classifier.

Only single-choice Chat Completions with modern function calls are supported. SSE must use one JSON object per `data:` line, continuous zero-based tool indices, a finish reason and `[DONE]`. Maximum request and upstream response size is 24 MiB each. The held batch has a 16 MiB limit. The bridge binds to IPv4 loopback, disallows upstream redirects and ignores process proxy variables. Use the embedded library if your network requires its own transport. Respect your network policy.

**Trust boundary.** The bridge does not sandbox code, authorize side effects, track every filesystem dependency or validate full JSON Schema. The plan must cover all relevant files. Include immutable tests, lockfiles and configuration where necessary. Use a separate runner with resource limits and trusted test sources. Commands can write to disk. POSIX timeout cleanup targets the process group. Standard output and error are hashed through a temporary file. Treat handoff text as data. Operators are responsible for redaction and upstream access.

## 中文接入

1. 在独立的测试配置中操作。先看[示例计划](../examples/plan.json)和[测试代码](../examples/invoice/test_invoice.py)，再按上面的第一段命令验收和交接。正式使用时，把计划、回执和验收脚本放到助手没有写权限的位置。
2. 第二段命令会生成临时口令，服务和客户端需要获得同一份 `ARC_LOCAL_TOKEN`。只把上游密钥 `ARC_UPSTREAM_KEY` 交给服务进程。示例上游为本机 8080 端口，模型名 `local-code`、上下文及最大输出都按实际值改。中文引导用 `--coach zh`。
3. 将 [Pi](../examples/pi.models.json) 或 [Hermes](../examples/hermes.config.yaml) 中的 `run-checks` 加入独立配置，保留已有服务商。Pi 引用环境变量要带 `$`，Hermes 用 `api_key: "${ARC_LOCAL_TOKEN}"` 读取变量。这次验证的 Hermes 要求上下文至少 64,000，32,768 会在发出请求前失败。示例已设为 65,536，请核对上游真实容量。标题等辅助请求也可能发到同一服务，敏感交接时要给辅助功能单独配置服务商。选择这一项后，先让助手只读一个内容已知的临时文件，确认工具真的返回了内容。
4. 换助手或模型时沿用同一份工程、计划和验收回执，另开会话，换 `--run` 和 `--checkpoint`。服务端读取任务目标、约束、笔记和验收状态，用用户级消息传给模型。模型的上下文缓存不能跨模型搬运。只想用工具检查时可省略 `--plan` 和 `--receipt`。
5. 每个服务只允许一条在途请求，同时用两个客户端需分别指定端口、会话和检查点。回执由一个可信操作者更新。助手修改文件后运行 `verify`，退出码 0 为通过，1 为失败，2 表示证据不足或命令用法有误。换模型前可先执行 `resume` 核对。
6. 服务只监听本机，支持单选 Chat Completions 和标准流式函数调用。需要代理的网络请用库接口接入已有传输层。`--no-retry` 关闭自动重选，`--no-compact` 关闭大段重复读取的折叠。只在已隔离的目录执行审核过的命令。请保留客户端原有审批和权限。项目变更范围超出计划跟踪清单时，旧成绩可能无法反映真实状态。

只问进度或需要解释时，可以单独用 `--reply-only` 关闭本次服务的所有函数工具。检测到重复正文时，默认只记录出现位置。加 `--stop-repetition` 后，如果第一条工具调用还没交出去，服务会中止这一段并返回错误。已发送内容不会撤回。刻意重复的文章或表格可能误报，建议先看记录。客户端如果自动重试，还需在客户端限制重试次数。任意命令工具能执行什么由主机权限控制。

日志把首段可见文字、首个已批准工具、后端新读量、复用量、输入耗时和解码速度分开记录。前两项包含网关检查时间，不含客户端渲染。后端没提供的数据保留为空。重选消耗的额外推理未必出现在最终回执里。

要退出示例，在启动它的终端按 Ctrl+C，切回原服务商。以上步骤不会自动改写 Pi 或 Hermes 的日常配置。


## Working with an existing runner

Use this example if your runner already collects individual test results. The revision must represent the actual tracked inputs. A green result from an older revision cannot satisfy the required regression check.

已有测试系统可以直接传入当前代码版本和测试结果。示例中单元测试跑在新版上，回归测试只跑过旧版，所以还要补跑回归测试。

```python
from agent_run_checks import assess

result = assess(
    required=["unit", "regression"],
    receipts=[
        {"name": "unit", "revision": "r2", "ok": True},
        {"name": "regression", "revision": "r1", "ok": True},
    ],
    revision="r2",
)
assert result["status"] == "unknown"
assert result["missing"] == ["regression"]
```

## Optional checks in 0.2.0

Add options individually to the existing `serve` command. A single bridge has one active writer. Keep the operator's permission checks and separate the upstream key from the local client.

- `--guard-turns` recognizes a limited set of Chinese status and language follow-ups with prior conversation history. It can suppress tools on that turn, reject another identical proposal after a clear denial and check for repeated English planning phrases at the opening of a reply. It does not grade the accuracy of the answer. A forced tool choice, structured output and recognized literal tasks skip the language checks.
- A replacement can be requested at most once per bridge request before a reply is delivered. A tool batch is buffered until complete. An ambiguous English opening can add latency. A stream that already delivered reasoning frames cannot be silently restarted.
- `--protect-service NAME` can flag common direct stop and restart requests. Test on harmless dummy tools. The command parser cannot cover all shell syntax.
- [run_scheduled](../agent_run_checks/schedule.py) is a Python helper for a scheduler owner. Provide a unique ID, check current ownership and independently verify a new record for that run. An optional elapsed deadline attempts cooperative cancellation. An external action can still complete, so reconcile its outcome before any retry.

## 0.2.0 的可选检查

按需要给上面的 `serve` 命令添加参数。它们沿用客户端传来的思考强度和输出预算。请用独立配置测试。

- `--guard-turns` 识别部分简短中文追问。有上文时，“修好了吗”这一轮可以收起工具。“修好了吗？再跑一遍测试”仍会保留工具。它还会检查同一轮内已经被明确拒绝的相同操作，以及中文回复开头反复出现的英文计划语句。强制指定工具、结构化输出和识别出的逐字引用等任务会跳过语言检查。回答是否属实仍要看测试结果。
- 等待工具参数收齐或判断英文开头可能增加延迟。回复尚未发出时，最多可以要求模型重答一次。已经发送了推理片段的流式请求不会自动重来。
- `--protect-service NAME` 识别部分针对指定服务的停止和重启命令。多个服务分别指定。请用模拟工具测试，保留主机权限控制。
- [run_scheduled](../agent_run_checks/schedule.py) 供调度程序调用。每次运行使用单独的编号，核对任务归属和本次产生的结果。达到设定的等待时间后可以请求取消。外部操作可能已经成功，重试前先查目标端。

## Verify from source

```sh
python3 -B -m unittest discover -s tests -q
python3 -B scripts/build_demo.py
```

The tests use loopback sockets. The second command rebuilds the static demo data. 测试使用本机回环地址，第二行命令会重新生成演示数据。

## Rebuild Figure 1

Run `python3 -B scripts/build_figure.py` from the repository root. Python 3.9 or later reads the measurements in [adapters.json](../benchmarks/adapters.json) and writes English and Chinese SVG files for desktop and mobile to `demo/`. The plot uses no network or model calls. Each dot in panel c represents one reply. Vertical offsets separate overlapping observations without shifting their measured times.

## 复现图 1

在项目根目录运行 `python3 -B scripts/build_figure.py`。脚本使用 Python 3.9 或更高版本读取[汇总数据](../benchmarks/adapters.json)，在 `demo/` 中生成中英文桌面版和手机版 SVG。此过程无需联网或加载模型。图 c 中每个点代表一次回复，重叠的数据点只沿纵向错开，横坐标始终对应原始耗时。
