# How to choose where to put a check

[中文对比](#中文对比) · [Setup](setup.md) · [Overview](../README.md)

This is a comparison of documented interfaces, reviewed 14 December 2026. Only Pi and Hermes were exercised in the project. The rows below describe design choices, with no performance ranking of third parties.

| Existing component | When to prefer it | What Agent Run Checks adds to that setup |
| --- | --- | --- |
| [Pi extensions](https://docs.pi.dev/latest/extensions) and [compaction](https://docs.pi.dev/latest/compaction) | Native execution blocking, UI interactions or a compact summary of a long conversation. | Shares the same preflight checks and test receipt format with a second client. Exact duplicate folding keeps the first matching read intact. |
| [Hermes hooks](https://hermesagent.com/docs/developer-guide/observer-hooks) and [providers](https://hermesagent.com/docs/integrations/providers) | Observe actual tool execution, block a call or modify the arguments in the host. | The bridge can work at the provider boundary. An adapter recognizes repeated Hermes receipts even as the ordinal changes. The host is still the authority on execution. |
| [OpenClaw repeat guard](https://docs.openclaw.ai/tools/loop-detection) | Native protection based on successive calls with matching tool and normalized arguments, including failures. | Adds result-sensitive detection for selected operations and a pattern that switches between file read and simple `cat`. This can miss calls with dynamic arguments or absent receipts. |
| [OpenAI Agents SDK guardrails](https://openai.github.io/openai-agents-python/guardrails/) | Define SDK-native checks on supported function tool inputs and outputs. | Works on Chat Completions requests without moving the agent into a new SDK. It cannot see hosted operations outside the messages. |
| [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence) | Need graph checkpoints, state history, durable workflows and recovery from a particular step. | A smaller handoff for a project owner who needs a short goal, file revision and remaining checks. It cannot restore a running process or graph node. |
| [LiteLLM proxy](https://docs.litellm.ai/docs/proxy/quick_start) | Serve multiple providers and manage their routes in a common API. | Can sit in front of a compatible route. It binds one model and run at a time and has no provider scheduler. |
| [Aider lint and test](https://aider.chat/docs/usage/lint-test.html) | Automatically run a fast coding feedback loop. | Adds an independent, operator-controlled receipt that becomes stale on tracked file changes. A model's own tests can remain useful as early feedback. |
| [SWE-bench evaluation](https://www.swebench.com/SWE-bench/guides/evaluation/) | Need a standardized benchmark with isolated patch evaluation. | Applies an independent check to a private continuing project. This repository makes no SWE-bench score claim. |
| [llama.cpp server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) | Reuse prompt computation on a compatible backend and measure prompt evaluation. | Checks a serialized history prefix and avoids some exact duplicated data. Actual token reuse needs backend metrics. |

### Why these three controls belong together

A tool **proposal**, an execution **receipt** and a passing **test** answer different questions. Blocking another read can save a step while leaving the bug untouched. A correct patch can still be followed by a stale test report. If a failure is intermittent, compare completed checks, repeat runs, blocked batches, tool errors, elapsed time, queue time and backend generation speed separately. Preserve the first failure, including any interrupted trials.

### What to operate privately

The shared code and examples can be audited and reused. Business-specific test cases, integration work, model routing, support, and the cost of maintaining reliable evaluations remain separate products or services. Under the [Apache License](https://www.apache.org/licenses/LICENSE-2.0), commercial reuse is permitted. Sections 3, 4 and 6 cover patent terms, redistribution obligations and trademarks. Distributors must supply the license, mark changed files, preserve applicable notices and handle attribution as required. The license offers no exclusive commercial position.

## 中文对比

最有价值的场景是一个旧工程在 Pi 和 Hermes 之间反复交接。工具是否真的做了事、当前文件是否就是刚验过的版本，这两件事可以用同一套记录说清楚。只用一个助手时，原客户端的钩子通常更方便。已有成熟任务编排服务时，可以直接引入验收模块。

| 需求 | 优先考虑 | 这套框架的取舍 |
| --- | --- | --- |
| 工具审批，拿到执行后的真实状态 | [Pi 扩展](https://docs.pi.dev/latest/extensions)、[Hermes 钩子](https://hermesagent.com/docs/developer-guide/observer-hooks) | 两端共用一套调用前判断。真正执行和审批留在客户端。 |
| 限制重复调用 | [OpenClaw](https://docs.openclaw.ai/tools/loop-detection) | 官方方案比较连续的同名同参数调用。这里对部分操作还核对返回内容，识别换工具读同一文件及 Hermes 改变计数的重复回执。参数不停变化或缺回执时可能漏判。 |
| 为指定函数做更细的输入输出检查 | [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/guardrails/) | 兼容已有对话协议，客户端未上报的内部操作无法观察。 |
| 保存整个工作流、恢复到某一步 | [LangGraph](https://docs.langchain.com/oss/python/langgraph/persistence) | 只交接目标、约束、进度和可核实的验收结果，无法恢复正在执行的进程。 |
| 多供应商调度、长上下文缓存 | [LiteLLM](https://docs.litellm.ai/docs/proxy/quick_start)、[llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) | 复用现有调度和推理服务。框架记录消息是否匹配，缓存命中和解码速度要看后端。 |
| 让模型边写边测，最后独立验收 | [Aider](https://aider.chat/docs/usage/lint-test.html)、[SWE-bench](https://www.swebench.com/SWE-bench/guides/evaluation/) | 助手自己跑的测试用于排错，项目方另外控制最终验收。已有工程改动后，旧结果自动降为待复验。 |

上述对照基于公开文档。第三方框架没有参与本次速度竞赛。判断效果要分别看完整交付、错误调用、等待、生成速度和返工。少调几十次工具也可能仍然交付失败。

**商业取舍。** [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0) 允许他人修改、商用和再分发。再分发须附许可、标注改动并保留适用声明，具体见第 4 条。第 3 条涉及专利授权，第 6 条涉及商标。公开代码便于他人检查和接入，也允许同行基于它提供服务。DeepSData 可以把长期价值放在私有工程验收题、部署、持续维护和对结果负责的服务上。公开包不提供客户工程、内部题库和生产凭据。
