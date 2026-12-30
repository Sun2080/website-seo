# Website SEO 维护

这里维护建站与 SEO 指导、AI 开发边界，按需独立审查网站。维护时用仓库内的 `.agents/skills/website-seo`，核准路径，避免误用用户级同名旧版。以 `main` 为稳定主干，保留已有改动。

- 入口保持简短。档案字段只在 [模板](.agents/skills/website-seo/references/project-profile.md) 定义，验收条件只在 [验收规范](.agents/skills/website-seo/references/acceptance.md) 定义。涉及外部规则核对原始来源、日期和适用引擎。
- 规则变更保留反例和正常对照。改动工具或安装内容后，从根目录运行 `python3 -B -m unittest discover -s tests -v`。改动本机请求逻辑再运行 `python3 -B tests/loopback.py -v`，只用合成样本。变更安装清单或版本时同步 README，检查独立副本。
- 仅对可复现的规则缺陷按[反馈规范](.agents/skills/website-seo/references/feedback.md)核实、去重和脱敏。不收集网站经验，不设定期汇报。
- 本库开发不包含更新全局安装、修改其他项目、发布或平台提交。按当前指令确认各动作和目标。
- 用户问“查 SEO 版本”或哪些站已接入时，按 [多站盘点](README.md#7-多站盘点)运行 `python3 -B tools/skill_inventory.py`，只查本机清单。区分启用版本、项目约定与实际执行，标出冲突和未核实项。不要自动扩大目录、安装、改站或提交私有清单。
- 用户问开发进展、偏航、效率、token 浪费、严格审查或纠偏时，按[开发审查](review.md)只读核对指定范围。先报需要用户介入的事。只要提示词就给可复制的短文，不代发、不改站。
- 用户要求给网站加通用原则时按[规则同步](playbook.md#同步开发原则)执行。只讨论或规划时不实施。
