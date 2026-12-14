---
title: Qwen4-35B-A3B Speed and Response Quality
emoji: 🧭
colorFrom: green
colorTo: blue
sdk: static
app_file: index.html
license: apache-2.0
short_description: Pi LoRA vs Fable-5 · Pi & Hermes · 24 Chinese reply pairs
tags:
- qwen4
- lora
- agents
- coding
- evaluation
- tool-calling
---

# DeepSData · Qwen4-35B-A3B Speed and Response Quality

[English](#english) · [简体中文](#简体中文) · [DeepSData website](https://www.deepsdata.com/en/) · [数聚天成官网](https://www.deepsdata.com/) · [GitHub](https://github.com/deepsdata/DeepSData-Qwen4-35B-A3B-Speed-and-Response-Quality) · [Source ZIP / 源码下载](https://huggingface.co/spaces/DeepSData/DeepSData-Qwen4-35B-A3B-Speed-and-Response-Quality/resolve/main/DeepSData-Qwen4-35B-A3B-Speed-and-Response-Quality-0.2.0.zip?download=true)

## English

**Pi LoRA returned the first response 0.37 s sooner and generated output 5.7% faster on engineering tasks.** One AI reviewer compared 24 anonymized pairs of Chinese replies. Pi LoRA won 7, Fable-5 won 8 and 9 tied. The sample gives no clear quality winner.

Explore the measured results and replay tool checks in your browser. The source package includes Agent Run Checks, examples and tests. Model weights are separate.

![First response time, generation rate, short Chinese replies and engineering outcomes on Qwen4-35B-A3B](figure-en.svg)

| December 13, 2026 | Fable-5 | Pi LoRA |
| --- | ---: | ---: |
| First response on engineering tasks, including tool calls | 3.17 s | **2.80 s** |
| Engineering output | 95.41 tokens/s | **100.86 tokens/s** |
| Short Chinese replies | 79.06 tokens/s | **89.98 tokens/s** |
| Complete Chinese reply in Pi | 2.06 s | 2.02 s |
| Complete Chinese reply in Hermes | 3.86 s | 3.76 s |
| Tool selected on an answer-only prompt | 13/32 | **7/32** |
| Preferred in blind review of Chinese replies | 8/24 | 7/24 |
| Completed both turns | 0/4 | **3/4** |
| Passed all acceptance checks | 0/4 | 0/4 |

Each adapter ran two tasks in each client with thinking off. Response times are medians. Separate tool probes stopped at selection. The Mac Studio used 64 GiB of unified memory, MTP, BF16 Engram and Q8_0 KV cache. Three slots shared 262,144 tokens. Each request used one FP16 adapter. Pi LoRA modifies the final block’s Q and V projections in a 201 KiB file. The Fable-5 adapter spans 40 blocks and occupies 95.66 MiB.

In **App**, select **Overview**, **Response time**, **Reply quality**, **Engineering** or **LoRA setup** to compare adapters. **Framework** shows a separate offline replay. The revised checks held the fourth repeated search and allowed all five searches that returned new results.

The **Tool calls**, **Handoff** and **Acceptance** examples below the charts use precomputed results. Compare **Same file every time** with **File changes on read 3**, then compare **No edits since the test** with **File edited after the test**. The order calculator illustrates three outcomes with **Before the fix**, **Edited, no retest** and **Verified fix**.

### Reproducing the checks

The source archive (`DeepSData-Qwen4-35B-A3B-Speed-and-Response-Quality-0.2.0.zip`) in **Files** includes the examples and test commands. From the extracted project directory, run the following commands with Python 3.9 or later.

```sh
python3 -B -m agent_run_checks demo
python3 -B scripts/try_handoff.py
```

The first command reproduces the unchanged-file case. The second runs the tests on a temporary copy of the order calculator. The [setup guide](https://github.com/deepsdata/DeepSData-Qwen4-35B-A3B-Speed-and-Response-Quality/blob/main/docs/setup.md) covers integration with Pi and Hermes.

The examples demonstrate individual checks. In a separate framework evaluation, none of four runs met all acceptance criteria. The [field report](https://github.com/deepsdata/DeepSData-Qwen4-35B-A3B-Speed-and-Response-Quality/blob/main/docs/benchmark.md) documents the conditions and results.

### About DeepSData

[DeepSData](https://www.deepsdata.com/en/) helps researchers and engineering teams find, assess and prepare datasets. For a Chinese response quality study like this one, a team might need paired replies from the same prompts, anonymous sample IDs and a record of how reviewers handled ties. We can help define the sample, document its sources and prepare the data for review.

For recurring work, we build databases and custom agents that extract fields, match records, flag exceptions and generate reports. To discuss a project, send the intended use, required fields, coverage and acceptance criteria to <contact@deepsdata.com>.

[Dataset library](https://www.deepsdata.com/en/library) · [Custom datasets](https://www.deepsdata.com/en/products.html) · [Database services](https://www.deepsdata.com/en/services.html) · [Custom agents](https://www.deepsdata.com/en/agents.html) · [Contact us](https://www.deepsdata.com/en/contact.html)

## 简体中文

**Pi LoRA 的首次响应中位数缩短了 0.37 秒，工程任务的生成速度提高了 5.7%。** 同一名评阅助手对 24 组中文短答做了匿名比较。Pi LoRA 胜 7 组，Fable-5 胜 8 组，9 组持平，中文回复质量尚未分出高下。

在线演示可直接查看实测数据、回放工具调用。源码包包含 Agent Run Checks 框架、示例及测试。复测推理速度需自备模型与适配器权重。

![Qwen4-35B-A3B 两种 LoRA 的首次响应、生成速度、中文回复和工程结果](figure-zh-CN.svg)

| 2026 年 12 月 13 日实测 | Fable-5 | Pi LoRA |
| --- | ---: | ---: |
| 工程首次响应，含工具指令 | 3.17 秒 | **2.80 秒** |
| 工程生成速度 | 95.41 token/s | **100.86 token/s** |
| 中文短答生成速度 | 79.06 token/s | **89.98 token/s** |
| Pi 收到整句中文回复 | 2.06 秒 | 2.02 秒 |
| Hermes 收到整句中文回复 | 3.86 秒 | 3.76 秒 |
| 只需回答却选择工具 | 13/32 | **7/32** |
| 中文短答盲评胜出 | 8/24 | 7/24 |
| 完成两轮工作 | 0/4 | **3/4** |
| 整项验收通过 | 0/4 | 0/4 |

每版在 Pi 和 Hermes 各执行两项工程，关闭思考。计时取中位数。工具选择另测，未实际执行。测试使用 64 GiB Mac Studio、MTP、BF16 Engram、Q8_0 会话缓存，三个位置共享 262,144 token。两版采用 FP16 适配器，每次仅启用一份。Pi LoRA 只调整最后一层的 Q、V 投影，约 201 KiB。Fable-5 涉及 40 层，约 95.66 MiB。

**App** 中可切换“实测概览”“响应时间”“回复质量”“工程验收”和“LoRA 配置”。上述数据比较两份适配器。“框架效果”单独展示同一组请求在检查规则修订前后的变化。重复搜索在第 4 次被拦截，结果发生变化的 5 次搜索均允许执行。

页面下方的“文件读取”“任务交接”和“代码验收”演示使用预先生成的记录。对比“文件未变更”与“第三次读取时文件变更”，或切换“测试后未修改”与“测试后已修改”，可以查看同一条规则如何处理不同版本。计价示例依次展示“修复前”“修复后未复测”和“修复后已复测”的判定结果。

### 本地复现

**Files** 中的源码压缩包 `DeepSData-Qwen4-35B-A3B-Speed-and-Response-Quality-0.2.0.zip` 附有示例工程和测试命令。解压后，在项目根目录使用 Python 3.9 或更高版本执行以下命令。

```sh
python3 -B -m agent_run_checks demo
python3 -B scripts/try_handoff.py
```

第一条命令复现文件内容未发生变化时的检查过程。第二条命令在临时目录中执行计价测试。Pi 与 Hermes 的配置方法见[中文接入指南](https://github.com/deepsdata/DeepSData-Qwen4-35B-A3B-Speed-and-Response-Quality/blob/main/docs/setup.md#中文接入)。

本页示例用于说明单项检查的工作原理。在单独开展的框架评测中，四次运行均未满足全部验收条件。运行环境、分项结果及中断原因见[工程评测报告](https://github.com/deepsdata/DeepSData-Qwen4-35B-A3B-Speed-and-Response-Quality/blob/main/docs/benchmark.zh-CN.md)。

### 关于数聚天成 DeepSData

[数聚天成 DeepSData](https://www.deepsdata.com/) 为科研和工程团队提供数据集检索、来源核验、清洗、标注与定制交付服务。以本项目的中文回复盲评为例，团队需要将同一问题下的两份回答配对，隐去模型名称，并单独记录平局。我们可以协助制定抽样和验收标准，整理评测样本，交付字段字典、来源说明和质检记录。

对需要定期更新的数据，我们还提供数据库建设和智能体定制服务，将字段提取、记录匹配、异常筛查和报表生成纳入日常工作流程。业务咨询请联系 <contact@deepsdata.com>，建议注明数据用途、必需字段、覆盖范围和验收要求。

[公开数据集库](https://www.deepsdata.com/library) · [数据集定制](https://www.deepsdata.com/products.html) · [数据库服务](https://www.deepsdata.com/services.html) · [智能体定制](https://www.deepsdata.com/agents.html) · [联系我们](https://www.deepsdata.com/contact.html)

© 2026 DeepSData · [Apache-2.0](https://github.com/deepsdata/DeepSData-Qwen4-35B-A3B-Speed-and-Response-Quality/blob/main/LICENSE) · [NOTICE](https://github.com/deepsdata/DeepSData-Qwen4-35B-A3B-Speed-and-Response-Quality/blob/main/NOTICE)
