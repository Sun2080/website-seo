# 官方来源与更新记录

重点复核日期：Google 2026-12-23；多引擎 2026-12-28（北京时间）。本文件为入口，不复制整个网站。规则可能变化；遇到政策、功能、具体数字或账户设置时查原文，注明检查日期及适用范围。

| 主题 | 官方来源 / 更新关注点 |
|---|---|
| Google 基础与内容价值 | [Search Essentials](https://developers.google.com/search/docs/essentials)、[有用内容](https://developers.google.com/search/docs/fundamentals/creating-helpful-content)、[Spam Policies](https://developers.google.com/search/docs/essentials/spam-policies)。AI 也需遵守反垃圾政策。 |
| 变化记录 | [Google Search 文档变化](https://developers.google.com/search/updates)、[更新状态](https://status.search.google.com/)。FAQ 富结果 2026-05-07 起不再展示，随后文档移除；FAQ 对用户仍有价值。 |
| Googlebot | [Googlebot 文档](https://developers.google.com/search/docs/crawling-indexing/googlebot)、[字节说明](https://developers.google.com/search/blog/2026/03/crawler-blog-post)。支持类型常规前 2 MB、PDF 前 64 MB；10 月更正包含响应头，外部资源分别计算。 |
| AI 搜索 | [生成式 AI 搜索指南](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide)（页面标注 2026-12-02 更新）。基础 SEO、独特价值、技术可发现性和索引仍重要；Google Search 不把 llms.txt 当特殊信号。不制造同义批量页面或特殊 AI schema；核实 Search Console 的纳入/控制设置、AI 性能报告是否对本站可用。 |
| 抓取索引 | [JS SEO](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics)、[canonical](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls)、[网站迁移](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes)。索引资格≠索引结果，迁移避免无关跳转。 |
| G04 与公共配置（2026-12-28 复核） | 旧范围只看路由新增和修改，会遗漏统一注入的 HTTP 头。对照 Google [最低技术条件](https://developers.google.com/search/docs/essentials/technical)、[禁止索引](https://developers.google.com/search/docs/crawling-indexing/block-indexing)、[robots meta 与 HTTP 头](https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag)、[robots.txt 规则](https://developers.google.com/crawling/docs/robots-txt/robots-txt-spec)，改动响应链时也检查旧页面。 |
| G05～G07 样本核对（2026-12-28 复核） | Google [首选地址及 HTTP Link](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls)、[站点地图](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap)、[结构化数据](https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data)。[脚本](local-check.md)只验证声明与预期的部分一致性。 |
| v2.3 解析边界（2026-12-28） | 对照 WHATWG [HTML 解析](https://html.spec.whatwg.org/multipage/parsing.html)、[MIME 类型](https://mimesniff.spec.whatwg.org/)、[URL](https://url.spec.whatwg.org/) 和 [Sitemaps 协议](https://www.sitemaps.org/protocol.html)，修正重复属性、非 HTML 响应、地址等价和重复 loc 的误判。Google [页面元数据](https://developers.google.com/search/docs/crawling-indexing/valid-page-metadata)与[首选地址说明](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls)要求核对 head 位置和替代属性。其他引擎单独核实。 |
| 结构化数据 | [Google 搜索呈现文档](https://developers.google.com/search/docs/appearance/structured-data/search-gallery)。适用资格与 schema.org 语法分别验证。 |
| 测量 | [搜索效果报告](https://support.google.com/webmasters/answer/7042828)、[URL Inspection](https://support.google.com/webmasters/answer/9012289)、[Web Vitals](https://web.dev/articles/vitals)。实验室与现场、实时测试与索引记录、点击与转化分开。 |
| Codex | [AGENTS.md 指南](https://learn.chatgpt.com/docs/agent-configuration/agents-md)、[Skills](https://learn.chatgpt.com/docs/build-skills)。项目规则短；复用方法放 Skill，按需读取资料。用户级及项目级技能范围不同，勿同名重复。 |

## 多引擎来源

百度、Bing、360、搜狗、Yandex、Yahoo、DuckDuckGo 官方入口、可读范围、执行与回归样例集中于 [多搜索引擎手册](search-engines.md)。按需加载。重点核查百度 2026-12-08 [AI 建站搜索助手](https://ziyuan.baidu.com/wiki/3570)、2026-09-15 [AI 流量分析](https://ziyuan.baidu.com/wiki/3519)、[Bing 指南](https://www2.bing.com/webmasters/help/Webmaster-Guidelines-30fba23a)、[IndexNow](https://www.bing.com/indexnow/getstarted)。可读公告不等于本站登录可用，禁止自动安装、授权和提交。

## 更新流程

每月或重要变化时查原始来源，记录旧句、变化、影响、核验日期、来源链接，只有影响项目开发决策才改规则。Google 以外的平台按实际目标引擎官方资料独立核实，不把 Google 行为照搬到百度等。若官方与经验冲突，区分政策、技术要求、启发式建议和站点实测，不捏造唯一标准。
