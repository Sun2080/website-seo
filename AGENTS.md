# Website SEO 维护

这里维护建站知识和可独立安装的 `.agents/skills/website-seo`。网站开发与本库维护分开。维护时核准仓库内的 Skill 路径，避免误用用户级同名旧版。以 `main` 为稳定主干，保留已有改动。

- 入口保持简短。档案字段只在 [模板](.agents/skills/website-seo/references/project-profile.md) 定义，验收条件只在 [验收规范](.agents/skills/website-seo/references/acceptance.md) 定义。涉及外部规则核对原始来源、日期和适用引擎。
- 规则变更保留反例和正常对照。改动工具或安装内容后，从根目录运行 `python3 -B -m unittest discover -s tests -v`。改动本机请求逻辑再运行 `python3 -B tests/loopback.py -v`，只用合成样本。变更安装清单或版本时同步 README，检查独立副本。
- 网站反馈按[反馈规范](.agents/skills/website-seo/references/feedback.md)核实、去重和脱敏。样本通过只代表所测范围。
- 本库开发不包含更新全局安装、修改其他项目、发布或平台提交。按当前指令确认各动作和目标。
- 用户问“查 SEO 版本”或哪些站已接入时，按 [多站盘点](README.md#7-多站盘点)运行 `python3 -B tools/skill_inventory.py`，只查本机清单。区分启用版本、项目约定与实际执行，标出冲突和未核实项。不要自动扩大目录、安装、改站或提交私有清单。
