# seo.md

版本 2.6 · 2026-12-31（Google 专项依据与分项复核日期见[来源记录](.agents/skills/website-seo/references/sources.md)）
职责：搜索流量知识、通用技术底座、Google 专项；其他引擎的官方差异见 [多搜索引擎手册](.agents/skills/website-seo/references/search-engines.md)。提供事实、红线、诊断流程。
不负责：通用 UI、项目事实、广告布局、执行提示词。

---

## 0. 使用边界

稳定基础知识优先使用本文；涉及当前功能、限制、政策、变更或事实判断时查最新官方原文，区分历史记录与现状。

需要外查：用户要求最新；需要 GSC/Analytics/日志/SERP/源码；涉及法律、平台政策、具体技术限制；本文与项目事实冲突。无真实站点数据时写 unknown，不猜搜索量、排名或流量。

怀疑本文过期：记录冲突点、链接、日期，回到本仓库集中更新。

先根据目标市场、语言、实际设备与引荐选择引擎：大陆中文站优先百度+必应，国际英文站通常 Google+必应；360、搜狗、Yandex/Yahoo/DuckDuckGo 等按市场需求配置。各引擎自己的官方说明优先；不能套用 Google 专属规则。

Google 专项核验的权威顺序：

1. Google Search Central 文档
2. Google Search Central Blog
3. Google Search Status Dashboard
4. web.dev / Chrome 性能资料
5. 当前站点一手数据
6. 可靠行业媒体和工具方研究

---

## 从搜索需求选到目标页

按[价值判断](website.md#何时扩展何时维护旧页)确定用户要办的事。把常用查询、对应页面、首屏操作、完成结果串起来。区分真实查询、用户原话和模拟词。数据不足保留未知。

| 查询示例 | 页面取舍 | 直达页面后复核 |
|---|---|---|
| “箱子体积怎么算”“CBM 计算器” | 同一计算任务，优先给已有工具补齐单位、算例和相关入口 | 输入长宽高及件数，换单位后复核总量 |
| “按体积重和实重生成货代询价单” | 先看现有工具能否带入询价。确有独立输入和成品需求时再试专门流程 | 从搜索直接进入也能完成，导出件不含内部成本 |

内网按约定保留访问限制和禁止索引，验证标题、摘要、正文、链接与真实任务是否一致。公开后在授权范围内按引擎和同一观察窗口区分展示、点击、任务完成与回访。曝光增加但任务完成下降时先复核查询意图、入口变化和计数口径，不据单一数字扩页。缺观察条件不自行接入统计。

## 1. 核心模型

Google Search 流程：发现 URL → 抓取 → 渲染 → 索引 → 展示。

Google 的[最低技术条件](https://developers.google.com/search/docs/essentials/technical)包括 Googlebot 能访问、HTTP 返回 200、存在可索引内容。满足条件也可能未被收录。其他引擎按各自规则判断。

项目建议核对以下质量项。H1、结构化数据或特定页面布局不能单独决定索引资格。

- 可发现：HTML 内链、导航、主题入口、sitemap 或外部链接能发现 URL。
- 可抓取：Googlebot 不被 robots、CDN、防火墙、登录、错误状态码、JS 阻断。
- 可理解：标题、正文、首选 URL、内链和实际使用的结构化数据语义一致。
- 有帮助：解决用户任务，有步骤、判断、经验、证据、数据、示例或结论。

Google 不保证抓取、索引、排名、AI Overview 或 Discover 展示。不要承诺。

---

## 2. 内容质量

People-first 判断：

- 有明确受众和主任务。
- 开头回答核心问题。
- 读者看完能做决定、执行步骤或理解限制。
- 有第一手经验、专业深度或可信来源。
- 标题、正文、结论一致。
- 读者不需要立刻回 Google 搜同一问题。

E-E-A-T 是质量自查，不是单一排名分数。Trust 最重要。

- Who：谁写/审，是否需作者、组织、资质。
- How：内容来自实测、访谈、公开资料、数据分析、AI 辅助还是项目经验。
- Why：帮助用户，还是只为排名或广告。

红线：

- 不编造实测、截图、案例、客户、作者经验、流量、排名、收益。
- 不只改年份或发布日期。
- 不批量发布低原创相似页面。
- 不按关键词列表机械扩写。
- 不写与网站主题无关的流量内容。
- 不做只为承载广告的低价值页面。

---

## 3. 搜索意图和页面结构

关键词是意图入口，不是密度任务。

流程：

1. 判断任务：学习、比较、购买、排错、找工具、找定义。
2. 判断页面类型：教程、产品、服务、案例、工具、文档、清单、对比。
3. 确定主问题，只补真正影响用户完成任务的子问题。
4. 用自然语言覆盖同义表达。
5. 检查站内是否已有同意图页面。

页面标准：

- title：主题 + 独特价值，不堆词，不多页重复。
- H1：页面主标题，与 title 同意即可。
- description：自然摘要，写给用户。
- 开头 1-3 段回答核心问题。
- H2/H3 按用户问题组织。
- 视任务选择定义、步骤、判断标准、限制、例子、FAQ 或下一步。工具和导航优先展示可用入口。
- 关键事实有来源。
- 商业页给真实价格、范围、交付物、退款/售后边界。
- 旧文实质更新才更新日期；同时更新事实、截图、链接、结论和 schema。

---

## 4. 内链

推荐结构：Hub → Cluster → Conversion / Reference。

- Hub 链核心 Cluster。
- Cluster 回链 Hub。
- Cluster 之间上下文互链。
- 锚文本说明目标页价值。
- 新内容发布时，从相关且适合的页面加自然入口；无硬性链接数量。
- 重要页面不要只靠 sitemap 被发现。
- 需被发现的孤立页面补进导航、Hub 或相关文章，再按收录策略决定是否列入 sitemap。
- 不堆无关“相关阅读”。

---

## 5. 抓取和索引（共通及 Google 专属标注）

排查顺序：

1. URL 是否存在并返回 200。
2. 是否被 robots.txt 阻止抓取。
3. 原始 HTML、渲染后 meta 和所有 HTTP `X-Robots-Tag` 中是否有通用或目标爬虫专属的 `noindex`。
4. canonical 是否指向别处。
5. 是否有可索引文本。
6. 核心内容是否依赖登录、地区、cookie、交互或 JS。
7. 是否有内链入口。
8. sitemap 是否包含需要索引的 URL。
9. 各目标引擎的 URL 检查/抓取诊断、实际索引与已验证爬虫日志（Google 用 GSC，其他按专项手册）。

规则：

- Google 等引擎的 robots.txt 主要控制抓取，不可靠阻止索引；实际解释核对各平台。
- 按目标引擎官方支持方法移除索引，例如 Google 可用 `noindex` 或访问控制。
- [Google 的 noindex](https://developers.google.com/search/docs/crawling-indexing/block-indexing) 需要 Googlebot 能抓取到对应指令。模板、构建、反向代理和 CDN 都可能改变响应。即使路由没变，也要核对已有公开页与预览页的预期差异。
- 不误阻断目标引擎的关键资源抓取；各引擎指令按支持独立核验。
- 链接用真实 `<a href>`。
- 初始 HTML / SSR 尽量包含核心标题、正文、主要链接。
- 交互后才出现的内容不承载核心 SEO 信息。

[Google 移动优先索引](https://developers.google.com/search/docs/crawling-indexing/mobile/mobile-sites-mobile-first-indexing)以智能手机爬虫取得的内容为重要依据。按目标站授权对照桌面与移动响应的正文、链接、资源和指令。页面界面只验电脑时，移动抓取证据不足单列待核。

Googlebot 文件大小（Google 专项，不能套给其他爬虫）

- Googlebot 用于 Google Search 时，常规资源上限为首 2 MB（包含 HTTP 响应头），PDF 为 64 MB；2026-10-29 官方澄清响应头口径。超过限制不等于整页拒绝，后续字节可能未被处理。
- CSS/JS 分别抓取，不计入父 HTML 的 2MB，但每个资源本身也受限制。
- 不要靠传输压缩绕过抓取预算；区分未压缩内容和网络传输大小，参考官方说明。
- 关键元素尽早出现：title、meta、canonical、主内容、主要内链、结构化数据。

---

## 6. Canonical / Sitemap / Robots

Canonical：

- 按项目策略声明首选 URL，核对 HTML 和 [HTTP Link](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls) 中的 canonical，避免不同层给出冲突目标。
- canonical 目标应 200、可索引、有内容。
- 不要全站 canonical 到首页。
- 多语言/多地区按真实等价关系设计 canonical 和互相对应的 hreflang；不能把不同语言页面一概 canonical 到默认语言。Google 最终可能选择不同 canonical，声明不等于实际索引选择。
- 分页、筛选、排序、站内搜索先判断是否有独立用户任务、内容和需求；不把每种参数组合自动放入索引。

Sitemap：

- 放希望索引的重要 canonical URL。
- 不放 noindex、重定向、404、参数噪声页面。
- sitemap 是发现辅助，不保证索引。

Robots：

- 不轻易改 robots.txt。
- 不阻断核心页面、CSS、JS、关键图片。
- 不用 robots 隐藏敏感信息。
- 移除索引按目标引擎官方机制处理，不仅依靠 robots block。

状态码可帮助定位问题。301/308 表示永久迁移，302/307 表示临时跳转，404/410 可用于确实不存在或已清退的内容，5xx 表示服务器端故障。200 后仍需检查实际内容。页面看起来像错误提示、空白或缺失时，Google 可能判为[软 404](https://developers.google.com/crawling/docs/troubleshooting/http-status-codes)。

### 迁移与退出

1. 切换前汇总旧路由、真实入口、外部引用、历史查询及下载文件，区分保留、等价迁移、合并和无替代退休。评估协议、域名、子域、路径、参数、语言和设备版本，多个变更尽量拆开验证。仅换托管商也要复查 DNS、TLS、CDN 和访问策略。
2. 用旧清单验证首跳、逐跳位置和最终任务，检查空参数、尾斜杠、深层入口和有代表性的 404。旧页逐一指向内容等价的新页。同步更新绝对链接、首选页、语言关联和站点地图；核对测试期访问控制在目标环境是否符合预期。
3. 预留旧域名、证书、旧配置和可逆切换方案。核心路径错误、权限异常或真实服务失败时先评估暂停和恢复，按权限处理。切换后分别看旧入口剩余访问、错误率、新页抓取和索引替换、任务完成。不能仅凭几天的排名波动回滚，也不能新站可访问就撤掉旧域。
4. 按[各平台手册](.agents/skills/website-seo/references/search-engines.md)复核百度改版范围、Google 地址更改适用性与建议保留时间。平台操作需另行授权。

---

## 7. 结构化数据 / 媒体 / 页面体验

Schema：

- 优先 JSON-LD。
- 只标记页面可见、真实、相关内容。
- 按目标引擎各自支持类型判断富结果；Google 下文为专项。
- 不标记虚假评价、不可见 FAQ、无关实体、过期信息。
- Google 使用 Rich Results Test、GSC；Schema Markup Validator 验证通用语法。其他引擎按官方支持与实际工具核验。

按当前 Google 搜索呈现文档选择确实适用的类型，如 `Article`、`BreadcrumbList`、`Product`、`VideoObject`、`SoftwareApplication`。schema.org 合法类型不等于 Google 富结果资格。2026-05-07 起 Google 不再展示 FAQ 富结果，随后删除相关文档；保留对用户有用的 FAQ，不为这个富结果新加 `FAQPage`。

图片/视频：重要图片用 `<img>` 或 `<picture>`；文件名、alt、caption、上下文说明意义；设置尺寸；关键图片可允许 `max-image-preview:large`；真实可见视频可用 `VideoObject`。

CWV：关注真实用户 75 分位。LCP ≤ 2.5s，INP ≤ 200ms，CLS ≤ 0.1。性能不能替代内容质量，也不能成为删除必要内容的理由。

---

## 8. AI Features（Google 专项）

截至 2026-12-23 查阅 Google 12 月版 AI 搜索优化指南：

- 基础 SEO 与独特、实用、准确的非同质化内容仍是核心。AI 展示需要可索引、有摘要资格；当前指南还列出 Search Console 的生成式 AI 功能纳入设置，是否可见以实际账号为准。控制展示属于业务策略，不擅自切换。
- Google Search 不使用 `llms.txt` 作为特殊优化信号；其他服务是否用它需单独查证。没有专用 AI schema、AI sitemap；不为了所谓 GEO 强拆内容或大量生成同义关键词页。
- 让页面提供真实工具、来源、例子、独有数据或经验。能用现有页面完整回答的意图不拆成多个薄页。
- 若 Search Console 提供生成式 AI 性能报告和 Insights，核对实际报告维度、覆盖范围和日期再分析；不可用即 unknown，不能用 Web 总点击推算 AI 专属流量，也不跨报表重复相加。
- `noindex`、摘要控制、AI 功能控制及 Google-Extended 的适用范围不同；按最新官方说明核对具体效果，不用单一开关代替全部控制。

---

## 9. Spam Policies / AI 内容

P0/P1 风险：

- scaled content abuse / site reputation abuse / expired domain abuse
- doorway pages / link spam / cloaking / sneaky redirects
- hidden text / keyword stuffing / scraped content
- machine-generated traffic / misleading functionality / back button hijacking / thin affiliate

处理：停止生成；合并、重写、删除、noindex 或停止发布；列历史问题清单；不建议灰色短测。

AI 内容：AI 可辅助研究、提纲、初稿、代码示例、翻译、检查遗漏；必须人工编辑、核查来源、补项目事实和经验；禁止批量无审查发布、编造经验、隐瞒不确定性、旧资料包装成最新事实。

---

## 10. GSC 和算法更新（Google 专项）

参照 [Google 流量下降排查](https://developers.google.com/search/docs/monitor-debug/debugging-search-traffic-drops)逐项缩小范围。先保留异常起点、绝对变化、原始口径及一组未改的对照页，减少同时改动的变量。

| 现象 | 先核对 | 能区分不同原因的证据 |
|---|---|---|
| 站内访问骤降，平台点击稳定 | 报表完整性、时区、同意设置、统计脚本和入口跳转 | 同窗口服务端请求与分析事件是否一起变化，过滤内部访问和机器人 |
| 整站或整类模板曝光骤降 | 发布、主机和 CDN 故障，抓取统计、页面索引、安全问题及人工处置报告 | 抽旧页与新页，核状态、robots、头、正文、canonical。仅一类模板受损时先还原其差异 |
| 改版后旧 URL 下跌 | 映射、重定向链、语言或域名变化、Google 选用的首选页 | 将旧新入口成对观察，找出没有被新页承接的任务及点击 |
| 曝光相近但点击率下降 | 同一查询、设备、市场、位置区间与结果样式 | 检查品牌词占比和标题摘要变化，不凭总体平均位置重写全站 |
| 索引稳定但展示变少 | 查询需求、季节、内容时效、竞争和搜索类型 | 同星期、同比和相近意图未改页对照，必要时参考 Google Trends |
| 点击正常但交付减少 | 到达、开始、完成、重试、实际接收各步骤 | 用安全样例复现损失步骤，排除事件漏报和重复计数 |

算法更新日期以 [Google Search Status Dashboard](https://status.search.google.com/) 当期记录为准。Core update 不等于站点被处罚。完成后通常先观察至少一周，再结合相同时间范围、查询、页面、地区和设备分段判断；不要把相关性说成因果。报表缺失、数据延迟、未披露查询都不是零流量。站点改版应记录真实上线时间，验证旧 URL 与内容等价的目标和 HTTP 跳转链，拒绝无关批量跳转。

Baidu/Bing 等按自己的报表覆盖、市场、设备、日期独立观察；实际索引与点击不能用其他引擎报告代替。大陆站还要区分大陆真实访问、平台抓取和服务故障。

业务衡量：搜索展示、点击、真实用户完成任务、购买或询盘分别记录；不能用排名、点击或点击率代替收入。

---

## 11. 中央更新

涉及目标引擎抓取、收录、AI、提交或内容规则变更时，按需核对原文、适用引擎和日期。只更新有实质影响的条目，不安排固定巡查。


## 12. 官方依据与验收入口

- [Google 文档变更记录](https://developers.google.com/search/updates)
- [AI 搜索优化指南](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide)
- [Googlebot](https://developers.google.com/search/docs/crawling-indexing/googlebot) / [字节限制的说明及 10 月更正](https://developers.google.com/search/blog/2026/03/crawler-blog-post)
- [Google Search Essentials](https://developers.google.com/search/docs/essentials) / [Spam Policies](https://developers.google.com/search/docs/essentials/spam-policies)
- [指定 canonical](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls) / [URL 迁移](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes)
- [Search Console 搜索效果](https://support.google.com/webmasters/answer/7042828)
- 交付门槛见 [可复用 Skill 的检查规范](.agents/skills/website-seo/references/acceptance.md)。
