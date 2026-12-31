# Saturday Studio

[中文说明](#中文说明) · [User guide](../../docs/user-guide.md) · [Study design](../../docs/research-methodology.md)

A fictional workshop gives visitors a prefilled note, a packing list and a local download link. You can open [index.html](index.html) from disk. The page has no external assets or server. In a regular browser, **Download note** saves a text file. In a simulated visit, selecting that link records an intercepted transfer attempt.

## Prepare and validate

From the repository root, with the [project environment](../../README.en.md#quick-start) active, run these two commands.

```bash
python examples/studio/prepare.py
python -m alienqa.visits artifacts/examples/studio.study.json
```

[study.json](study.json) is a portable template with a placeholder path. The helper inserts the absolute HTML path in an ignored local copy. Repeating the command leaves an identical copy in place. If you edited the generated study or moved the checkout, move the copy aside before preparing again. Validation checks the configuration only.

## Explore with the console

Import the generated file at **Simulated visits → Import JSON**. Alternatively, load it as a startup template.

```bash
python -m alienqa.visits artifacts/examples/studio.study.json --ui --config config/config.yaml --language en
```

Review the title, local path, model settings and browser on the printed template URL. Starting a visit requires separate editing and model-use confirmations. There are three profiles, six actions per visitor, at most 24 model attempts and 600 seconds for the group. Extra interpretation is off. Attempt counts include reviews and failures. The provider may charge you when you run.

| Page control | Indicator | What to check |
| --- | --- | --- |
| View details | `clicked` | Look in the next frame for the meeting point. |
| Add packing list | `clicked` | The page supplies the words. |
| My note | `edited` | Check the change and the readback. |
| Download note | `transfer_intent` | Check the selected link and the interception. |

No path is prescribed for the first two visitors. The third has an assigned task. The table describes how to interpret the controls, without predicting that every visitor will use them.

## 中文说明

这是一个虚构的周末工作坊。直接打开 [index.html](index.html) 即可手动预览，无需服务器。在普通浏览器中点击下载会保存文本文件，在 AlienQA 模拟访问中则记录被拦截的下载尝试。

从仓库根目录执行上面的两条准备和检查命令。`study.json` 是带路径占位符的模板。请将生成的 `artifacts/examples/studio.study.json` 导入「用户模拟」，核对本地路径、浏览器、模型和预算。如果生成文件已被修改，先移走自己的副本再重新生成。详细操作见[中文使用指南](../../docs/user-guide.zh-CN.md)。

示例含通用首访、情境首访、指定任务三位访客。每人最多 6 个动作，全组最多 24 次调用、600 秒。启动前需分别确认模型使用和编辑权限。手动预览及格式检查无需模型，实际运行可能收费。

复盘时分别核对展开详情、添加预置清单、自行编辑便签和尝试下载。预置清单由页面生成，只有主动编辑并通过读回检查才符合 `edited`。判断动作先后关系与声明结论的范围见[研究方法](../../docs/research-methodology.zh-CN.md)。
