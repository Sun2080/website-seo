# Website SEO · 2.2

一套给个人网站开发者和 Codex 使用的共享建站/SEO 工程规范。不是重新训练模型，不保证排名；通过简短的项目指令、按需加载的 Skill 和真实验收，减少重复讲解与无效开发。

## 文件

- [website.md](website.md)：通用网站质量、体验、安全、合规与广告底线。
- [seo.md](seo.md)：SEO 原理、通用底座、Google 专项与诊断原则。
- [playbook.md](playbook.md)：项目接入与工作流程。
- [website-seo Skill](.agents/skills/website-seo/SKILL.md)：可复制的 Codex 技能，含 [验收规范](.agents/skills/website-seo/references/acceptance.md)。
- [官方参考和变更](.agents/skills/website-seo/references/sources.md)：涉及当前规则时复核，而非盲用旧事实。
- [多搜索引擎手册](.agents/skills/website-seo/references/search-engines.md)：百度、必应、360、搜狗、Yandex、Yahoo、DuckDuckGo 的选择与验收。
- [项目档案模板](.agents/skills/website-seo/references/project-profile.md)：只记录目标项目已确认事实。

## 最省事的接入（Windows / Codex）

中央知识库维护单一稳定主干 main：[Sun2080/website-seo](https://github.com/Sun2080/website-seo)。安装前查看并确认 main 当前版本，或固定已审核的历史提交；不要依赖临时分支。通过 Codex 的 `$skill-installer` 安装已经检查的 `.agents/skills/website-seo`，或从已审核的本地克隆中将整个 `website-seo` 文件夹（包括 references）复制到目标项目 `.agents/skills/website-seo`。不需要安装额外依赖或全量读库。

若希望所有本地网站项目共享，放在用户级 `~/.agents/skills/website-seo`；项目级可指定版本。不要在两个层级重复安装同名技能。具体路径依照 [Codex Skill 文档](https://learn.chatgpt.com/docs/build-skills)。安装后通过 Skill 列表确认可见，必要时重新启动 Codex；未做本地验证不能宣称安装成功。

在每个目标网站现有 `AGENTS.md` 中合并下面几行（保留原有规则）：

```md
## SEO 与网站交付
涉及网站建设、页面、路由、内容、索引、迁移、性能或增长时使用 website-seo Skill。
先检查 docs/seo-profile.md 和已有 SEO，按目标市场、语言、设备及证据选择引擎，未知写 unknown。
各目标引擎独立验证抓取、提交和实际索引；未经授权不提交或更改平台设置。
只在明确授权的范围内修改。上线前执行实际项目验收；报告 PASS/FAIL/NOT_RUN/N/A，
不得将本地检查通过等同于搜索引擎已收录，也不保证排名。
```

首次对 Codex 发：

```text
使用 $website-seo，在当前网站项目接入 SEO 规范。先识别项目现状并创建或补齐 docs/seo-profile.md，
保留现有 AGENTS.md，列出代表性 URL/页面类型、用户任务和验收证据。
这次只做接入与只读审计，不部署、不全站改 URL，不改 robots 或全局 canonical。
```

后续普通开发可直接说：“使用 $website-seo，实现这个页面并按规范提交验收。”

## 项目反馈与持续维护

V2.1 新增 [反馈规范](.agents/skills/website-seo/references/feedback.md)。实际发现规则错误、漏检、冲突或反复出现的可复用阻塞时，让 Codex 在目标项目的 `docs/seo-feedback.md` 记录脱敏证据。正常授权提交时同步，不另开仓库，不为反馈擅自推送。只存在于本地的反馈还不能被远程看到；未同步则在验收报告交接。缺少反馈不证明没有缺陷。

已安装 V2.0/V2.1 的用户：从已审阅的 main 或固定的 V2.2 提交更新整个 Skill 文件夹（含 references），先比较版本并保留定制；确认仅一个作用域，刷新并检查 v2.2、enabled。旧项目档案兼容，新增未知字段即可，不自动改站或提交收录。GitHub 更新不自动同步各机器。

V2.2 将 Google 专属规则与共通规范分开，中文大陆站优先验证百度、必应；国际英文站通常 Google、必应；其余按市场及实际来源选用。

## 验证边界

2.2 提供文字规则、项目模板和可执行验收要求，不包含通用于全部框架的一键扫描器。由目标网站 Codex 按其技术栈落地自动检查，并实际运行。下载量、曝光、排名、购买和转化均须实测；没有数据就写未知，不猜测。原仓库无网站运行时可供测试。