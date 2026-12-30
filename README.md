# Website SEO · 2.6

给网站开发者和 Codex 共用的建站与 SEO 指导。网站端用独立 Skill 做功能取舍、约束开发范围、验证交付。中央仓库按需只读审查一个或多个网站的成果、方向和效率。

## 直接告诉 Codex 要做什么

| 在哪里说 | 可以这样说 | 做到哪一步 |
|---|---|---|
| 网站项目 | 这个需求值得新建页面吗？先评估 | 比较用户任务、现有替代、风险和维护成本，给出取舍，不动代码 |
| 网站项目 | 按本站目标继续开发 | 按[持久开发原则](playbook.md#持久开发怎样做取舍)自主选方案，按实际效果验收，目标达到后收尾 |
| 中央仓库 | 查 SEO 版本 | 只做[多站盘点](#7-多站盘点)，不展开业务审查 |
| 中央仓库 | 检查所有网站的开发进展，看看有没有跑偏、浪费 token | 按[开发审查](review.md)核对登记站点，先报需介入的事项，投入未知就保留未知 |
| 中央仓库 | 严格审查指定网站的开发成果，给我纠偏提示词 | 只查指定站点，核对反例、实际交付与未验项，提供可复制的短文，不代发 |
| 中央仓库 | 给所有网站增加一条开发原则 | 根据授权[同步开发原则](playbook.md#同步开发原则)，保留业务例外，核对实际加载 |

多站审查由 Codex 在用户请求时执行，只在对话中简报。无后台、定时巡查、经验收集或站点定期上报。

## 文件

- [website.md](website.md)：通用网站质量、体验、安全、合规与广告底线。
- [seo.md](seo.md)：SEO 原理、通用底座、Google 专项与诊断原则。
- [playbook.md](playbook.md)：项目接入与工作流程。
- [review.md](review.md) 供中央仓库审查进度、方向、效率与纠偏，无需复制到网站。
- [website-seo Skill](.agents/skills/website-seo/SKILL.md)：可复制的 Codex 技能，含 [验收规范](.agents/skills/website-seo/references/acceptance.md)。
- [官方参考和变更](.agents/skills/website-seo/references/sources.md)：涉及当前规则时复核，而非盲用旧事实。
- [多搜索引擎手册](.agents/skills/website-seo/references/search-engines.md)：百度、必应、Google、360、搜狗、Yandex、Yahoo、DuckDuckGo 的选择与验收。
- [项目档案模板](.agents/skills/website-seo/references/project-profile.md)：只记录目标项目已确认事实。
- [页面实测](.agents/skills/website-seo/references/page-review.md)覆盖工具、导航、数据表、产品与教程的操作和界面验收。
- [样本检查](.agents/skills/website-seo/references/local-check.md)提供离线和本机 HTTP 两种用法，附可运行示例。
- [静态目录与改版对比](.agents/skills/website-seo/references/static-check.md)核对标题、可达性、链接目标和改动前后的问题。

## 快速开始

**推荐方式：把下面的提示词直接发给 Codex，让它自动操作。** 不需要手动逐个下载文件。

**v2.6** 沿用 G01～G14，补充功能取舍、持久开发边界和按需审查。安装前核对 [main 主干](https://github.com/Sun2080/website-seo/tree/main) 或指定提交的实际版本。GitHub 更新不会自动同步本机 Skill。

- [安装](#1-安装)：首次使用。
- [使用](#2-使用)：新建网站、已有网站和 SEO 验收。
- [更新](#3-更新)：已经安装旧版，升级到最新版。
- [停用、卸载和恢复](#4-停用卸载和恢复)：不再使用或回退旧版。
- [手动操作（Windows / Ubuntu）](#5-手动操作windows--ubuntu)：不用安装器也可以完成。
- [验证与故障排查](#6-验证与故障排查)：确认真正加载正确版本。
- [多站盘点](#7-多站盘点)可在中央仓库查询各站启用的版本、接入规则和升级影响。

## 1. 安装

### 1.1 选择安装范围

| 范围 | 安装目录（目录下直接包含 SKILL.md） | 适用情况 |
| --- | --- | --- |
| 用户级（推荐个人开发者） | `~/.agents/skills/website-seo/` | 同一台机器、同一用户的多个网站共用 |
| 项目级 | `<网站项目根目录>/.agents/skills/website-seo/` | 团队协作、随项目版本管理、固定已审核版本 |

用户级安装通常只需一次，不必在每个网站重复复制。Windows 的 `~` 对应执行 Codex 的用户主目录，例如 `C:\Users\你的用户名`；Ubuntu 例如 `/home/ubuntu`。WSL、虚拟机、远程开发机、不同系统用户和云端工作环境各有自己的文件系统，需要在**实际运行 Codex 的环境**安装。不要把自己的本地路径误当成其他电脑的路径。

Codex 会从当前工作目录向仓库根目录查找项目级技能。不同作用域中同名技能可能同时出现，不会自动合并。因此本项目建议只保留一个实际生效的安装；对于已随项目提交的 Skill，先确认项目维护者同意迁移，再清理重复的副本。共享仓库里的 Skill 不应因为个人使用全局版本而被擅自删除。

### 1.2 首次安装（复制到 Codex）

打开实际开发机上的 Codex 会话，发送：

```text
请使用 $skill-installer，从 https://github.com/Sun2080/website-seo 的 main 主干
安装 .agents/skills/website-seo 到当前用户的 ~/.agents/skills/website-seo。
先检查用户级、当前项目级以及旧安装目录是否已有同名 Skill；已有则不要覆盖，
报告位置并按 README 的更新流程处理。安装时确认源提交和目录内容；完整复制
SKILL.md、references 和 scripts 下的全部文件，不自动执行网站检查。
若使用安装器脚本，显式将 --dest 指定为用户主目录下的 .agents/skills（父目录），
避免落入不同的默认安装位置。若安装器不可用，从已审核的仓库克隆手动复制整个 Skill。
安装完核对实际路径、源提交、文件完整性和版本，并验证 Codex 是否已识别且启用。
只安装 Skill，不修改任何网站项目、不部署、不提交搜索引擎收录。
```

如果安装器要求批准网络访问或写入目标目录，请核对实际操作后授权。手动复制见第 5 节。阅读规则无需额外依赖，可选检查脚本使用 Python 3.10+ 标准库。

若要安装到**当前网站项目**而非全局目录，把上述提示词中的目标路径改成项目根目录下的 `.agents/skills/website-seo`，并明确安装为项目级。首次安装后开启新会话，必要时重启 Codex。

### 1.3 v2.6 的目录结构

```text
website-seo/
├── SKILL.md
├── references/
│   ├── acceptance.md
│   ├── feedback.md
│   ├── local-check.md
│   ├── page-review.md
│   ├── project-profile.md
│   ├── search-engines.md
│   ├── sources.md
│   └── static-check.md
└── scripts/
    ├── audit_report.py
    ├── check_seo.py
    ├── seo_crawl.py
    ├── seo_html.py
    ├── seo_urls.py
    └── static_site.py
```

本版有 9 个 Markdown 文件和 6 个 Python 文件。可选检查的入口是 `scripts/check_seo.py`，其余五个模块供入口调用。完整复制 Skill 目录。中央仓库的 tools、测试和维护文档无需安装到网站。

## 2. 使用

### 2.1 首次接入一个网站

先进入**目标网站自己的仓库**。打开 Codex 新会话并发送以下提示词。

```text
使用 $website-seo，在当前网站项目接入 SEO 规范。
先确认该 Skill 的实际加载路径和版本，读取与当前任务有关的规则。
识别技术栈、真实页面、目标市场、语言、设备、现有 SEO 和构建验证方式。
保留现有 AGENTS.md，合并网站与运维分工、SEO 工作约束，创建或补齐 docs/seo-profile.md。
未知信息写 unknown；给出代表性页面、用户任务和验收证据。
此次只允许修改接入文档和做只读审计，不修改业务代码，不部署，不迁移 URL，
不更改 robots 或全局 canonical，不向搜索引擎提交收录。
```

建议在目标网站已有的 `AGENTS.md` 中合并以下内容，保留它原有的其他规则：

```md
## SEO 与网站交付
持久开发在既定目标内自主选方案。扩项或重构前核对真实任务、现有替代和维护成本。反复无新证据时换方法，目标完成即收尾。
服务器事务交给运维，通用服务优先复用。改定位、商业模式或恢复已取消功能由所有者决定。
未经明确要求，不自建整站或数据库备份、主机监控告警、流量统计等系统。保留业务功能、应用安全和发布回退措施。
涉及网站建设、页面、路由、内容、索引、迁移、性能或增长时，使用 website-seo Skill。
先读取 docs/seo-profile.md 和现有 SEO，按真实目标市场、语言、设备选择搜索引擎，未知写 unknown。
按实际生效的 references/acceptance.md 核验适用项，保留项目自己的设备和验收范围。
各目标引擎独立验证实际抓取、提交、索引。未经授权不对外提交或更改平台设置。
只在明确授权的范围修改；报告 PASS / FAIL / NOT_RUN / N/A，区分本地、预发布和生产结果。
仅对可复现的共享规则缺陷按 references/feedback.md 处理。不收集开发经验，不虚构流量、排名或收入。
```

项目档案使用[模板](.agents/skills/website-seo/references/project-profile.md)，记录各网站自己的情况。按[网站与运维分工](website.md#网站与运维分工)保留本站业务例外。若入口和开发目录各自加载不同的指令，两处都应能读到开发边界。规则与项目已有约束相冲突时，先报告冲突，不擅自覆盖。

### 2.2 日常使用（以下提示词任选其一）

**新建网站或开发页面：**

```text
使用 $website-seo，按当前项目的目标用户、搜索意图、网站体验和 SEO 规则，
实现本次功能并执行适用验收，提供实际命令和证据。不要擅自部署。
```

**给现有网站做 SEO 检查：**

```text
使用 $website-seo，只读审计当前网站。按目标市场检查代表性页面、
搜索可见性、索引边界、内链、结构化数据、性能和用户体验。
列出问题、证据、优先级和建议，不修改代码、不提交搜索引擎。
```

**开发结束验收：**

```text
使用 $website-seo，按照当前 Skill 的 acceptance.md 执行适用验收；
记录构建、测试和浏览器检查的实际结果，
区分本地检查、生产访问、搜索引擎真实抓取和索引。
输出 PASS / FAIL / NOT_RUN / N/A、阻塞和下一步，不伪造数据。
```

桌面客户端可通过技能选择器寻找 website-seo；CLI/IDE 可尝试 `/skills` 或 `$website-seo`。具体入口随客户端版本而异，也可以明确用自然语言要求加载安装好的 Skill。模型可能自动选择技能，但不要依赖每次自动触发。纯后端且不涉及网页展示或抓取的任务无须加载。

### 2.3 国内站和国际站

| 网站 | 一般优先验证 | 其他平台 |
| --- | --- | --- |
| 中文大陆站 | 百度、必应 | 360、搜狗等，按实际用户与来源选择 |
| 国际英文站 | Google、必应 | Yahoo、DuckDuckGo 等，按目标地区和数据选择 |
| 特定市场、多语言站 | 按每个市场单独决定 | 例如俄语市场的 Yandex |

有实际数据时以用户、设备、地区和来源调整优先级，不因服务器所在地区直接判断目标市场。详情见 [多搜索引擎手册](.agents/skills/website-seo/references/search-engines.md)。

### 2.4 核对模板或服务器配置变更

在网站项目中可以这样请求。即使 URL 没变，也能检查响应头是否意外改变了搜索可见性。

```text
使用 $website-seo，按现有项目约定验收本次公共模板变更。选一个已有公开页和一个预览页，
对照预期检查首跳状态、原始 HTML、响应头、canonical、内链和索引指令。
优先复用项目测试，有本地响应样本时可离线运行 check_seo.py，按目标爬虫分别给结论。
缺少的浏览器或平台证据单列，不访问生产、不提交收录、不放开预览。
```

[脚本用法与完整示例](.agents/skills/website-seo/references/local-check.md)包含预期通过和故意触发失败的对照。默认离线，只有显式指定本机测试端口才会发请求。

### 2.5 静态站检查与改版对比

在已安装的 Skill 目录运行。第一条无需准备清单。后两条用私有目录中的清单和一个新的报告文件对比改版前后产物。请替换示例路径和站点环境代号，在两条命令之间切换构建，报告放在 Skill、网站仓库和构建目录之外。

```bash
python3 -B scripts/check_seo.py --static /work/site/dist
python3 -B scripts/check_seo.py --static /work/site/dist /work/private/rules.json --context demo-preprod --json > /work/private/before.json
python3 -B scripts/check_seo.py --static /work/site/dist /work/private/rules.json --context demo-preprod --baseline /work/private/before.json
```

工具沿站内链接核对页面和片段，检查缺失或重复的标题与 H1，列出从指定入口无法到达的页面。用 `link_targets` 指定“查看帮助”应去哪个地址，能发现两个入口互换网址的问题。见[清单、例外和结果说明](.agents/skills/website-seo/references/static-check.md)。动态站可给响应样本加同样的链接预期，直接比较两次响应检查。

### 2.6 严格复核一次交付

```text
使用 $website-seo 在当前项目只读复核。先写出能推翻交付结论的具体反例，
再对照改前有价值的入口与未改动的正常样本。分别核业务结果和搜索证据，
列实测、影响、未验范围、修复优先级及复验方法。有事实依据再建议扩量。
不修改文件、不访问生产、不登录平台、不提交收录。
```

## 3. 更新

**从正式 v2.5 更新**时安装清单不变。v2.6 保留原检查规则和报告格式，可沿用同一范围、上下文和预期的正式 v2.5 完整基线。反向使用新版报告前应升级旧工具。项目已有档案中的历史验证版本和样本按原样保留。

**从 v2.4 更新**时完整替换目录，保留旧报告。新版 `website-seo/2` 校验模式、预期、上下文与逐项结果，旧版基线需用新版重测旧样本。2026-12-30 定版前的 v2.5 工作区报告也需重测，旧目标摘要无法还原查询与下载条件。旧的本机摘要仍展示，不能用一次新样本通过冲销旧失败。

管理多个网站时，先在中央仓库做[升级预检](#7-多站盘点)，更新后用同一提交核验。只查版本无需发送下面的更新提示词。

### 3.1 已安装的用户（复制到 Codex）

```text
请将当前使用的 website-seo Skill 从 https://github.com/Sun2080/website-seo
的 main 主干更新至最新已审核版本。先识别实际运行环境、现有加载位置、作用域、
版本和重复安装，检查 main 的新提交及变更。先保存完整旧版备份至所有 Skill 扫描目录之外；
如有本地定制，比较差异并保留，未解决的冲突先报告，不能静默覆盖。
完整替换将要升级的 Skill 文件夹（包括 references 和 scripts），不要只更新 SKILL.md 或叠加旧文件。
保留原有适用的安装范围，只验证本 Skill，不改动其他 Skill。检查新版本、
提交、文件与源的一致性，刷新技能列表并确认真正加载且启用；
必要时提示我开启新会话。若安装失败，恢复旧版。只升级 Skill，不改网站业务代码、不部署。
```

如果没有新版，直接报告当前版本与提交，不必重装。安装器通常拒绝覆盖已存在的目标目录；先在临时目录获取完整新版、验证后再备份并替换，可避免混入旧版文件。备份不要留在 `.agents/skills` 或其他扫描目录内。

想固定某个经过审核的历史版本时，使用指定 Git 提交而非 main，记录提交 SHA；之后再按计划升级。对于普通个人开发，统一使用 main 即可。

### 3.2 已有网站同步接入规范

只更新 Skill 不会自动改写各网站的 `AGENTS.md` 和档案。v2.0 / v2.1 项目可能仍固定 G01～G12。v2.2 原有 G01～G14 编号不变，旧档案可直接按[字段映射](.agents/skills/website-seo/references/project-profile.md)读取。需要更新接入文档时在**目标网站会话**中发送以下提示词。

```text
检查当前网站 AGENTS.md 中关于 website-seo 的版本和验收范围。
将旧版引用更新到当前已验证的 Skill，核对 G01～G14 的适用范围。
补充 docs/seo-profile.md 中的目标市场、搜索引擎、真实可达性和各平台证据字段；
保留其他项目规则、自定义约束和已有事实，不知道的填 unknown。
只修改接入文档，不改业务代码、不部署、不更改索引策略。
完成后报告修改、版本、来源提交和验证结果。
```

若采用项目级安装，应在每个需要更新的项目中执行第 3.1 节并由维护者正常审核提交。其他机器不会因此自动更新用户级 Skill。

## 4. 停用、卸载和恢复

### 4.1 暂时停用（保留文件）

如客户端支持技能启用开关，可关闭 website-seo。也可按 [官方 Skill 文档](https://learn.chatgpt.com/docs/build-skills) 编辑用户 Codex 配置文件（默认 `~/.codex/config.toml`）：

```toml
[[skills.config]]
name = "website-seo"
enabled = false
```

这是按名称停用所有同名副本；若只停用一个副本，改用 `path` 指向该副本 SKILL.md 的绝对路径，不要在同一配置项同时指定 name 和 path。保留其他配置；检查匹配项及其顺序后重启 Codex。恢复使用时将对应设置改回 enabled = true 或仅移除该停用项。需要停用的范围以实际选择和配置为准。

### 4.2 卸载（复制到 Codex）

```text
请卸载当前环境中由我安装的 website-seo Skill。先检查实际加载路径、
用户级和当前项目级是否同时存在，明确卸载范围。仅将已确认的目标 Skill 文件夹
移出所有技能扫描目录，保存到独立备份目录并记录原路径；
不删除其他 Skill、项目代码、网站数据库、GitHub 中央仓库或其他用户的文件。
若项目级副本已经纳入版本控制，先报告影响，不直接删团队共享文件。
刷新 Skill 列表，验证已卸载的副本不再出现；若仍有其他副本则报告实际情况。
先保留备份，以便需要时恢复。
```

如果以后彻底不再使用，可在相关网站中单独移除 AGENTS.md 对 website-seo 的依赖；保留仍有价值的项目 SEO 规则、档案、历史反馈和网页 SEO 实现。卸载技能不等于撤销网站以前的改动，也不会删除已经生成的网站、路由或收录记录。确认无需回退后，再自行删除备份。

### 4.3 回退 / 恢复

从备份目录找出原版本，先将当前版本备份移出扫描目录，再把所选旧版的整个 `website-seo` 文件夹恢复到原安装位置。检查是否存在停用设置，重新开启 Codex 会话，确认加载路径和版本。若项目 AGENTS.md 仍要求新版才有的验收项，需单独处理版本差异；不要声称旧版包含新版检查。

## 5. 手动操作（Windows / Ubuntu）

不想使用 Skill Installer 时，可用文件管理器或 Git。以下步骤针对用户级安装；若需项目级，替换为目标网站项目根目录下的 `.agents/skills`，并检查是否会与用户级副本重复。

### 5.1 下载并核对源

在 GitHub 点击 **Code → Download ZIP** 并解压，或在已安装 Git 的终端运行：

**Windows PowerShell：**

```powershell
$work = Join-Path $env:TEMP ("website-seo-" + [guid]::NewGuid().ToString())
git clone --branch main --single-branch https://github.com/Sun2080/website-seo.git $work
if ($LASTEXITCODE -ne 0) { throw "Clone failed" }
git -C $work rev-parse HEAD
$src = Join-Path $work ".agents/skills/website-seo"
$dest = Join-Path $HOME ".agents/skills/website-seo"
Get-ChildItem -LiteralPath $src -Recurse -File
Get-Content -LiteralPath (Join-Path $src "SKILL.md") -TotalCount 12
```

**Ubuntu / Linux Bash：**

```bash
work=$(mktemp -d)
git clone --branch main --single-branch https://github.com/Sun2080/website-seo.git "$work/repo"
git -C "$work/repo" rev-parse HEAD
src="$work/repo/.agents/skills/website-seo"
dest="$HOME/.agents/skills/website-seo"
find "$src" -type f
head -n 12 "$src/SKILL.md"
```

克隆或检查失败时停止，不进行后续复制。核对版本、提交和第 1.3 节的实际文件结构；正式安装前审阅规则。ZIP 方式可把源路径理解为解压后的 `.agents/skills/website-seo`，并在 GitHub 查看对应提交。

### 5.2 首次安装

确认用户级、项目级和旧版目录没有冲突后，在**同一终端**继续执行。目标已存在时停止，不覆盖。

**Windows PowerShell：**

```powershell
if (Test-Path -LiteralPath $dest) { throw "Already installed; follow update steps" }
if (-not (Test-Path -LiteralPath (Join-Path $src "SKILL.md"))) { throw "Invalid source" }
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dest) | Out-Null
Copy-Item -LiteralPath $src -Destination $dest -Recurse -ErrorAction Stop
Get-ChildItem -LiteralPath $dest -Recurse -File
```

**Ubuntu / Linux Bash：**

```bash
if [ -e "$dest" ] || [ -L "$dest" ]; then
  echo "Already installed; follow update steps"
elif [ -f "$src/SKILL.md" ] && [ -d "$src/references" ]; then
  mkdir -p "$(dirname "$dest")" && cp -R "$src" "$dest" && find "$dest" -type f
else
  echo "Invalid source"
fi
```

也可用文件管理器复制整个 `website-seo` 文件夹到相应 skills 父目录。不要使用管理员或 root 权限安装到另一用户的主目录。无需保留临时克隆才能使用该 Skill。

### 5.3 手动更新

1. 按第 5.1 节下载新版并审核。确认实际已加载的旧版目录，比较旧版和新版本地定制差异。
2. 暂停正在使用该 Skill 的任务。将原目录完整移动到扫描目录之外的备份位置，例如 Windows 的 `%USERPROFILE%\website-seo-backups\`、Ubuntu 的 `~/website-seo-backups/`，在其下用日期和版本区分备份。项目共享副本先确认维护授权。
3. 在原安装位置执行第 5.2 节的复制操作；若原来采用项目级或其他安装路径，调整 dest 为该确定的路径，不要额外安装一份。
4. 检查新旧差异和全部文件；可使用 `git diff --no-index` 比较新源和已安装目录（返回 1 代表发现差异），必要时检查文件哈希。自定义修改先审查再合并，不要直接覆盖。完成第 6 节验证；失败则将新版移出、恢复旧版。
5. 对现有网站执行第 3.2 节的文档接入检查。

### 5.4 手动卸载

在文件管理器中找到实际加载的 Skill 目录。Windows 可在地址栏打开 `%USERPROFILE%\.agents\skills`，Ubuntu 打开 `~/.agents/skills`（隐藏目录需要显示隐藏文件）。项目级另查项目根目录的 `.agents/skills`。**只把经确认的 website-seo 文件夹移动至扫描目录之外的备份文件夹**，不要删除整个 skills 目录。开启新会话，确认该副本不再加载。若曾按第 4.1 节停用，恢复安装时记得检查停用配置。

## 6. 验证与故障排查

新会话中可发送以下只读验证提示词：

```text
请检查 website-seo Skill 是否在当前环境被 Codex 实际识别并启用。
报告来源/提交（若可核实）、实际加载路径、SKILL.md 版本、完整 references 和 scripts 清单，
以及是否存在同名副本或停用配置。明确调用 $website-seo，并只读检查
acceptance.md 和 search-engines.md，确认当前版本的验收范围和大陆/国际站引擎规则。
不要修改任何项目或网站，不要伪造验证结果。
```

| 现象 | 处理 |
| --- | --- |
| 技能列表没有 website-seo | 检查实际运行环境、用户主目录、目录嵌套和文件权限；重开会话，必要时重启客户端。 |
| 显示旧版本或重复出现 | 检查项目级、用户级、旧安装器默认位置（如 ~/.codex/skills）和实际列出的路径。不要假设同名技能自动覆盖。 |
| 安装器报目标已存在 | 按第 3 节更新，不强行覆盖；备份必须移出扫描目录。 |
| 已更新文件仍没使用新版验收 | 核对是否实际加载旧副本、有停用项或项目 AGENTS.md 仍锁定旧版；按第 3.2 节处理。 |
| 缺少引用或脚本 | 对照所选版本的文件清单，从同一个已审核提交完整复制 Skill 目录，不拼接不同版本。 |
| GitHub 无法访问 | 使用可信的已审核本地克隆或 ZIP，不从不明镜像执行安装代码。 |
| 只看到技能存在，没有版本/启用证据 | 明确加载并检查实际文件；不能将目录存在当成安装验收通过。 |

验收报告至少包含：安装范围、真实路径、版本、可确认的来源提交、文件完整性、是否识别/启用、是否有同名冲突。没有实际环境的检查就标 NOT_RUN；已安装不代表已执行网站验收。

## 7. 多站盘点

在中央仓库配置一次本机清单，以后直接告诉 Codex **“查 SEO 版本”**。也可以运行第一条命令。盘点只读安装、项目约定和本机验收摘要，不改站、不访问网站、不读取历史会话。

```bash
python3 -B tools/skill_inventory.py
python3 -B tools/skill_inventory.py preflight --ref HEAD
python3 -B tools/skill_inventory.py verify --ref HEAD
```

| 用法 | 能确认什么 |
|---|---|
| 默认盘点 | 查看各站安装和启用的副本、版本、同名冲突、项目规则位置、可能过时的引用及各登记范围最近一次有记录的检查。 |
| `preflight` | 列出哪些站会受用户级升级影响，以及目标新增、本机多出和内容不同的文件。未找到匹配的旧提交时先核实本机差异。 |
| `verify` | 升级后逐站核对同一用户级路径是否唯一启用、安装文件是否与目标逐字节一致。项目约定单列，安装核验通过仍可能有旧规则。 |

`HEAD` 指本地当前提交。实际升级请把两处 `HEAD` 换成同一份已审核提交的 SHA。用 `preflight --ref worktree` 可以预演工作区改动。工具不拉取远端，匹配到的提交仅证明文件相同。独立安装的网站需要单独核对其副本。

### 本机清单

在中央仓库根目录保存 `sites.local.json`。下例为虚构路径，按本机项目填写。该文件已由 Git 忽略。只登记同意管理的站，其他项目即使能发现用户级 Skill 也不会进入本次盘点。

```json
{
  "sites": [
    {"root": "/work/www/alpha.test"},
    {"root": "/work/www/beta.test", "workdir": "web"},
    {"root": "/work/www/gamma.test", "workdir": ".local/repo-*/dev"}
  ]
}
```

- `root` 填绝对路径。开发目录不同才填相对路径 `workdir`。允许一个 `*`，须唯一匹配站内目录。缺失、越界或多个匹配时跳过该站并说明原因。
- 没有清单时可用 `--discover /work/www` 盘点获准父目录的直接子目录及其 `web` 入口，跳过隐藏目录和链接。该次范围替代清单，不自动登记。也可用 `--config 文件名` 指定另一份清单。
- [盘点脚本](tools/skill_inventory.py)使用 Python 3.10+、Git 和本机 Codex CLI。通过 [App Server](https://learn.chatgpt.com/docs/app-server) 的 `skills/list` 刷新清单，不发起模型任务。查不到清单或使用 `--offline` 时只报告文件证据，启用状态记 `NOT_RUN`。
- 从登记入口到开发目录逐层检查 [AGENTS 约定](https://learn.chatgpt.com/docs/agent-configuration/agents-md)，同层优先读非空的 `AGENTS.override.md`。不跟随符号链接的指令文件。按常见写法区分要求、停用和一般提及，提示版本与验收范围。特殊措辞、其他目录和自定义指令文件需另核。脚本只检查内容和语法，不执行被盘点的代码。明确引用不证明某次任务执行过验收。
- `--json` 输出逐站结果，含本机路径，请勿公开。退出码 0 表示所选检查通过，1 表示发现明确失败，2 表示输入或对照版本异常，3 表示检查未完成。另列的规则提示请在目标网站按授权处理。

### 按范围保留检查摘要

普通 `check_seo.py` 默认只向终端输出。在中央仓库获准记录检查时可改用 [record_check.py](tools/record_check.py)。它运行**中央仓库工作区**的检查工具，按登记入口和开发目录区分站点，只在本机 `.seo-local/` 为本次范围更新私有摘要。

```bash
python3 -B tools/record_check.py --site /work/www/beta.test --static /work/www/beta.test/web/public --context beta-preview
python3 -B tools/record_check.py --site /work/www/alpha.test /work/private/samples.json --context alpha-local
python3 -B tools/skill_inventory.py
```

使用登记的绝对路径 `root`。静态目录须在所选站点内。离线样本和本机服务的归属由调用人核准。可加 `--config` 指定本机清单。预期、基线和输出选项同上。首次运行与之后重新验收使用相同命令。

- 同站按模式、预期与 `--context` 分组，静态检查还区分构建目录，本机 HTTP 还区分端口。摘要含站点与范围摘要值、执行时间、中央库版本、模式、页面数、历史最大页数、分项计数及未复核状态。失败项只留站内样本、检查项与爬虫组合的摘要标识，断链则用源页、完整目标和下载条件的组合摘要。盘点仅显示待核数量，不存网址、正文、头或原始参数。完整报告按需另存。`sites.local.json` 和 `.seo-local/` 均被 Git 忽略。
- `last_check.status` 是最近一次有记录的结果，`ranges` 列出各范围，`combined` 汇总。小样本通过不会覆盖其他范围失败。同范围页数减少、用另一页替换失败页或暂时读不到时也保留历史失败，直至对应样本与检查项复验通过。断链须在原页面重新核到原目标，其他页面的同名文件或其他正常链接不能替代。没有已知失败时，缺口、范围缩小和不可核实的并存记录会使汇总为 NOT_RUN。单独损坏的记录标 invalid，先核实原件，输入错误不覆盖旧记录。
- `summary.passed` 只计所有登记范围均通过的站，`attention` 统计有失败、缺口或记录异常的站。未登记执行仍为未知。摘要代表当时的样本，无法确定同一 URL 的实际内容、业务交付、全站覆盖或真实收录。改版和问题定位另用完整基线。盘点命令的退出码仍只描述安装核验。
- 带完整基线首次登记时，摘要会继承尚未复核的旧失败。旧报告中丢失的通过证据只记为待核。多进程可以同时扫描，保存时依次读取、合并和替换摘要。Windows 使用 `.seo-local/.write.lock` 协调写入。
- 开发目录变更后单独计算。v2.4 旧摘要只读保留，汇总中单列。范围永久退休时由负责人确认替代和遗留问题，再按授权将对应摘要移到扫描目录外单独留档，不能为了汇总通过而清掉失败。

## 项目反馈与持续维护

仅在共享规则有可复现的错误、漏检或冲突时，按[反馈规范](.agents/skills/website-seo/references/feedback.md)核对反例和正常对照。获准后才在目标项目的 `docs/seo-feedback.md` 记录脱敏证据。无候选不建文件、不汇报空项，不为反馈单独推送。

V2.2 将 Google 专属规则与共通规范分开，覆盖百度、必应等多个引擎。中央库只维护 main；更新前依据官方资料和真实项目反馈审核，更新后各开发环境按第 3 节同步。没有实质变化则不为版本号而升级。

平台操作参考：[Codex 官方 Skill 文档](https://learn.chatgpt.com/docs/build-skills) · [官方 Skill Installer 实现](https://github.com/openai/codex/blob/main/codex-rs/skills/src/assets/samples/skill-installer/scripts/install-skill-from-github.py)。本文以 2026-12-28 核对的规则为准，客户端功能与目录可能随版本变化。

## 维护者验证

在中央库根目录运行离线回归。改动本机请求逻辑时再运行第二条 HTTP 实测，使用临时环回端口和合成数据，结束后关闭。

```bash
python3 -B -m unittest discover -s tests -v
python3 -B tests/loopback.py -v
```

正式交付前检查 Git 实际包含的文件。用目标提交创建独立副本，在副本内重新运行离线回归，并逐文件核对第 1.3 节的安装清单。不要把工作区的未跟踪模块补进验证副本。

## 验证边界

脚本只检查清单中的部分信号。浏览器交互、完整跳转链、权限、真实抓取、收录和转化仍需在目标项目按授权取证。安装和更新只改变 Skill 文件，不会自动改站、发布、登录平台或提交收录。中央库没有网站运行时，回归样本不能证明任何实际网站已经通过验收。
