# AlienQA

[中文](README.md) · [English](README.en.md) · [使用指南](docs/user-guide.zh-CN.md) · [研究方法](docs/research-methodology.zh-CN.md) · [更新记录](CHANGELOG.md)

**发现只有产品内部人员才觉得理所当然的地方。**

AlienQA 是一个在本机运行的开源浏览器测试工具。你可以让它检查功能反馈，也可以让有不同背景的模拟访客独立探索，观察他们是否理解页面、在哪里犹豫、会不会主动迈出下一步。

例如，一个活动页能正常下载行程单，访客却可能没找到集合地点。常规扫描可以检查下载控件，模拟访问可以观察初次来访的人如何找信息、是否改写行程和尝试保存。两种结果都能回到截图查证。

## 先选一个问题

| 你要了解什么 | 入口与目标 | 主要证据 |
| --- | --- | --- |
| 控件是否有效？操作反馈是否符合预期？ | **常规扫描**。使用测试网址，也可提供源码辅助定位或使用静态构建产物 | `analysis.html` 中的技术异常、预期落差、截图和可用的回放证据 |
| 新访客看懂了吗？他们选择了什么，何时离开？ | **用户模拟**（`/visits`）。使用自包含 HTML 或授权的静态测试网址 | `visits.html` 中的逐步选择、操作前预期、执行结果、退出原因和独立复盘 |
| 改版后，哪些访客自行编辑或尝试保留结果？ | 在**用户模拟**中启用**业务价值评估**，预先定义研究问题和指标 | 按访问类型分组的动作记录、证据帧和 `assessment.json`，可对照两组访问 |

## 快速开始

在 macOS 或 Linux 上使用 Python 3.11+，从仓库根目录安装依赖。只检查示例配置时，无需运行被测应用或登录模型账号。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e . -c requirements-dev.lock
```

### 先试一个不调用模型的例子

[周末工作坊示例](examples/studio/README.md)随 Git 仓库提供。可直接打开 [index.html](examples/studio/index.html)，观察预填便签、添加清单和手动改写有何区别。以下命令生成带本机绝对路径的配置，并离线检查格式。

```bash
python examples/studio/prepare.py
python -m alienqa.visits artifacts/examples/studio.study.json
```

预期输出包含 `"mode": "validation_only"` 和 `"visitors": 3`。此时尚未访问目标，也没有生成访客行为。

### 运行浏览器

```bash
export PLAYWRIGHT_BROWSERS_PATH="$PWD/.venv/browsers"
python -m playwright install chromium
python -m alienqa --ui
```

打开 [本机控制台](http://127.0.0.1:5000)，在设置页配置文本与视觉模型。默认角色见 [config/config.yaml](config/config.yaml)。可用 `DEEPSEEK_API_KEY` 和 `DASHSCOPE_API_KEY` 提供相应密钥。实际运行会向配置的模型发送资料和截图，可能产生费用。请使用合成数据并先核对调用上限。

- **用户模拟**。进入 [用户模拟](http://127.0.0.1:5000/visits)，导入 `artifacts/examples/studio.study.json`，在「执行与限制」中选择 Chromium，检查页面、角色和预算。示例启用了文本编辑，需单独确认本次权限。可以只运行当前访客，也可以运行全部访客。
- **常规扫描**。在首页填入已启动的测试应用网址，例如 `http://localhost:3000`，选择 Playwright Chromium 并设置动作数和时间预算。扫描可能实际填写和提交表单，请使用可重置的测试环境。源码项目请先启动开发服务器。

## 模拟访客能做什么

| 能力 | 如何使用 |
| --- | --- |
| 设计不同起点 | 每组 1–12 位访客。可设通用首访、情境首访、指定任务或自述回访。旧画像可保留为未分类。初始目的可以留空 |
| 独立探索 | 每人使用新浏览器，按当前屏幕选择点击、滚动、选项、预设搜索词或结束访问。访客和独立观察者都看不到评估问题及指标 |
| 自行编辑 | 仅在授权的本地合成 HTML 上单独启用。普通文本框可追加、替换、清空或保留。读回核对写入，截断、页面改写及拒绝分开记录 |
| 区分选择与执行 | 已识别的外跳、复制、下载或提交尝试会被拦截。报告区分主动选择、已执行动作、技术中断和预算停止 |
| 对照版本 | 冻结访问配置，按姓名配对，检查画像和指令变化。每项指标每次访问最多计一次，额外模型解读默认关闭 |

**如何理解一次尝试？** 访客添加页面预设清单，说明它选择了这个功能。只有自行写入且读回符合条件，才计入 `edited`。随后选择下载，记录为 `transfer_intent`。这组动作可用于安排下一轮用户研究，无法证明真实用户会下载、购买或联系你。详见[实验设计与证据解读](docs/research-methodology.zh-CN.md)。

## 怎么读结果

**模拟访问**从 `visits.html` 的停止原因开始，按帧核对访客当时能看到的内容和实际结果。启用评估后可以导出 `assessment.json`。截图和自述可能含有原文。示例页面离线运行，模型调用仍会把输入发送给所选提供方。

### 常规扫描里的“俺寻思之力”

外部用户会带着自己的经验猜测点击后会发生什么。AlienQA 把操作前的预期与操作后的反馈放在一起，即使团队觉得某项行为符合设计，你也能看到访客为什么觉得意外。

**常规扫描**关注 JavaScript 异常、HTTP 5xx、表单反馈缺失和前后不一致等问题。默认对操作前的两次预期采样取并集，保留来源和分歧。内部说明可用于定位或后续调查，不提前提供给预期模型。零发现只说明本次探索没有产生发现。

在 `analysis.html` 中，每条发现默认采信。可以逐项调整、补充备注、导出决定或生成只含当前采信项的最终报告。离线选择保存在当前浏览器，不会回写扫描目录中的 `review.json`。如需把决定保存到扫描记录，请在本机控制台或 `--review-run` 审阅。标为「按设计」的发现仍保留在分析报告中。显式选择 `confirmed` 报告时，按扫描记录中的采信决定筛选。

## 进阶用法

### 语言支持

控制台和报告支持中文与英文，默认中文。可在启动时选择英文。

```bash
python -m alienqa --language en --ui
python -m alienqa --language en --url http://localhost:3000 --browser chromium --artifacts-dir artifacts/english-run
python -m alienqa --language en --help
```

语言选择依次采用 `--language`、模型配置中 `llm.language`、`ALIENQA_LANGUAGE` 和默认中文。控制台保存每次运行的语言。访客画像里的语言只影响这位访客的表达，页面文案和历史记录保留原文。

### 使用现有 Codex 登录

也可复用本机官方 Codex CLI 已有的 ChatGPT 登录。安装 CLI 并完成 `codex login` 后，可用项目提供的配置启动。

```bash
python -m alienqa --config config/codex.yaml --ui
```

示例配置为各模型角色提供独立提示词和图片输入。请确保配置中的模型对你的账号可用；调用消耗该账号额度，金额可能无法取得。接口和支持差异见[Codex 登录通道说明](docs/engineering/codex-login-provider.md)。

### 用命令行扫描应用

命令行可通过环境变量读取密钥，用 `--config PATH` 选择角色配置。控制台保存的设置不会自动用于命令行。下面的命令会实际扫描应用并调用模型。

```bash
python -m alienqa --url http://localhost:3000 --browser chromium --max-actions 10 --artifacts-dir artifacts/my-run
```

报告保存在 `artifacts/my-run/analysis.html`，可直接阅读。每次扫描请使用新目录。

需要登录时，先在测试环境手动登录并保存会话。会话文件仅供常规扫描使用，请妥善保管。

```bash
python -m alienqa --login https://example.com --session-out config/session.json
python -m alienqa --url https://example.com --browser chromium --storage-state config/session.json --artifacts-dir artifacts/private-run
```

用下面的命令重新打开已有结果，添加决定和备注。

```bash
python -m alienqa --review-run artifacts/my-run
```

更多参数见 `python -m alienqa --help`。源码输入、启动命令和重放说明见[开发指南](docs/engineering/developer-guide.md)。

### 交给编程助手

> 阅读 AlienQA 使用指南，先离线校验工作坊配置。列出访客能看到的资料、要观察的动作、模型调用上限和可能的外部影响。得到运行授权后再开始，把实际动作、访客自述和未确认的结果分开汇报。

## 范围与文档

AlienQA 仍处于实验阶段，主要操作主页面 DOM。复杂 iframe、Shadow DOM 和长流程可能漏掉。模拟访问的网址模式只适合授权的可重置静态测试环境，同源 GET 也可能改变服务端状态。预算按调用次数和时间限制，费用可能未知。

- [使用指南](docs/user-guide.zh-CN.md)与[研究方法](docs/research-methodology.zh-CN.md)介绍首次运行、对照和结论边界。
- [模拟访问技术说明](docs/engineering/simulated-visits.md)列出 JSON 配置、角色输入、事件和执行限制。
- [开发指南](docs/engineering/developer-guide.md)、[开源应用测试](docs/engineering/open-source-applications.md)和[兼容与发布状态](docs/engineering/compatibility-and-release.md)记录工程实现及测试范围。
- [早期项目分析](docs/engineering/project-status-2026-10-02.md)和 [MVP 工程计划](docs/engineering/mvp-planbooks/README.md)保留设计背景。

本项目采用 [MIT License](LICENSE)。第三方依赖与示例项目遵循各自的许可证。
