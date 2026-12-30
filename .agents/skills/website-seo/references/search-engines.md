# 多搜索引擎实施手册 · 2.6

核验日为 2026-12-28（北京时间）。先按目标市场选用，做通用验收。下列公开资料不代表任何实际账号已具备资格。各平台功能、配额和权限以当期官方及本站实际账号为准。

## 1. 按受众选择市场和引擎

| 目标用户 | 推荐起点 | 第二梯队/观察 |
|---|---|---|
| 中国大陆中文站、PC 工具/导航/业务站 | Baidu + Bing，按实际设备与搜索来源确定先后 | 360、搜狗；Google 保持兼容 |
| 中国大陆中文移动站 | Baidu 优先，Bing 也纳入 | 360、搜狗与实际访问来源 |
| 国际英文站 | Google + Bing（通常 Google 优先） | Yahoo、DuckDuckGo；按市场、来源调整 |
| 俄语/俄罗斯及相关市场 | 核查当地 Yandex、Google、Bing 需求 | 仅做有证据的额外引擎 |
| 多语言、多市场 | 逐市场选择语言、页面、设备、引擎 | 数据按市场、引擎独立观察 |

服务器所在地不决定目标市场。市场参考：[Statcounter 中国](https://gs.statcounter.com/search-engine-market-share/all/china)、[全球](https://gs.statcounter.com/search-engine-market-share)、[中国桌面](https://gs.statcounter.com/search-engine-market-share/desktop/china)、[中国移动](https://gs.statcounter.com/search-engine-market-share/mobile/china)。2026-11 样本呈现百度中国总体领先、必应中国桌面端领先、Google 全球领先。统计的是样本网站获得的搜索引荐访问，不是全网查询次数、覆盖用户或本站收入（[口径](https://gs.statcounter.com/faq)）；不凭异常份额决定新市场。社媒、站内搜索、小程序和 AI 引用另看。

项目档案记录地区/语言、设备、P1/P2 引擎及理由、目标页面、站长账号属性、证据日期、权限与报表可用性。不清楚记 unknown，先做通用技术验收。

## 2. 各市场通用的检查

- 公开页面有实际 HTTP 响应、稳定 URL、文本 HTML、清晰标题、真实内链、可用内容和资源。工具可客户端计算，核心说明与入口不依赖点击或登录。面向大陆要测实际大陆线路和目标设备，移动浏览器及微信按项目渠道范围选用。覆盖字体、CDN、JS、下载或支付等关键资源。
- 核对 DNS、HTTPS、状态码、robots、meta/header、canonical、sitemap、链接、重定向、原始 HTML 与渲染。各引擎支持的指令、结构化数据、抓取限制可能不同。curl 指定 UA 仅能模拟请求，不能证明真实搜索引擎访问；证据来自平台诊断或身份验证过的日志。
- 禁止伪装内容；响应式 HTML 优先；已有 PC/mobile 独立地址按真实映射核验，不一概跳首页。敏感、预览数据须用访问控制；不要假定所有引擎对 noindex、canonical、hreflang 或 robots 的解释相同。
- Sitemap 只保留应索引、正常可达的首选公开 URL；实质变化才更新 lastmod。迁移按旧新等价映射，正确状态码和链接。提交需要另行授权；提交成功、发现、抓取、索引、曝光、点击、转化是不同阶段。

单文件上限也要分引擎核对。例如 [Google Sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap) 每份最多 50,000 个网址、未压缩 50 MB，[360 帮助](https://www.so.com/help/help_3_3.html) 写明 50,000 个网址、10 MB。共用文件时按目标平台较严限制拆分。站长后台接收和解析结果单独记录。

## 3. 百度 Baidu（大陆站第一梯队）

**入口**：[搜索资源平台](https://ziyuan.baidu.com/)（首页可能跳转 zy.baidu.com）、[普通收录](https://ziyuan.baidu.com/linksubmit)、[抓取诊断](https://ziyuan.baidu.com/crawltools)、[死链提交](https://ziyuan.baidu.com/badlink/index)。

- 核对域名/协议、站点属性和账号资格；按实际支持方式验证所有权、配额与权限。不能把 .com、香港服务器、无 ICP 备案简单判断为一定不收录或一定收录。备案及行业资质按项目、当前法规与平台规则另行确认。
- 抓取：从原始 HTML 确认标题、正文、功能说明、主要真实链接。优先 SSR/SSG 或可直接读取的输出；以授权的抓取诊断、抓取异常、Robots、抓取频次及已验证日志举证。诊断页面目前仅展示前 200 KB 是**工具显示范围，不是百度网页抓取上限**；不要套用 Google 的 2 MB/PDF 限制；当前使用次数以实际界面为准。
- 提交：常规网站用普通收录，按当前账号支持选择手动、Sitemap、API 等方式，核验配额和响应。真实新增/变更与退休 URL 分开；死链提交是高影响操作，仅确认已退休且无等价替代的自有 URL 并获授权后使用，不能提交临时故障、竞品或私有 URL。被拒时查错误原因，不盲目重试；提交成功不保证索引。
- 迁移时先查[网站改版帮助](https://ziyuan.baidu.com/wiki/106)。对有等价去向的 URL 按百度流程核对 301，验证新旧站。按实际变更选主域、站点或目录级范围，主域可能包括未改版的子站。授权后才通知，跟踪替换条数和新旧站索引变化，保留旧站跳转能力。通用工具接受 308 并不能证明满足百度改版流程。
- 内容：标题正文与实际功能一致；拒绝虚假下载/播放、诱导关注、假按钮、低质采集和堆词。移动落地页保证内容、操作顺畅，不强制 APP 跳转、无故展开/登录、遮挡正文或功能。参考[质量指南](https://ziyuan.baidu.com/college/articleinfo?id=2947)、[移动体验白皮书](https://ziyuan.baidu.com/college/articleinfo?id=3018)、[违规问题解读](https://ziyuan.baidu.com/college/articleinfo?id=3247)（历史资料，部分本次仅索引摘要可读；精确广告比例、位置与最新适用页型须再核，不当成所有站的通用阈值）。软件页下载入口应与真实版本状态一致。
- 数据：实际可用的索引量、流量与关键词、抓取频次、抓取诊断/异常、站点日志、分析/转化独立记录；缺失 NOT_RUN，site: 仅辅助抽样，不以结果数当精确索引量。
- 新功能：[2026-12-08 AI 建站搜索助手公告](https://ziyuan.baidu.com/wiki/3570)与[百度收录 Skill](https://ziyuan.baidu.com/webopen/index)面向 Agent 生成的 HTML 资源，提供诊断、修改辅助和上报；官方示例 WorkBuddy/豆包，Codex 兼容、账号资格与配额未验证。传统站点走常规入口。**不默认安装外部 Skill、不执行脚本、不登录授权、不上报**；只有明确授权才查官方支持范围，先只读诊断，再审核改动。上报前核对已部署主页面和子页面范围，排除未授权、测试与私有地址。提交不保证收录或排名。
- AI 流量：[2026-09-15 公告](https://ziyuan.baidu.com/wiki/3519)说明逐步提供引用、曝光和点击；[报表入口](https://ziyuan.baidu.com/aiflow/index)存在，实际账号开通、数据覆盖及口径未知。不得由传统点击推算 AI 引用。

## 4. 必应 Bing（全球及大陆均适用）

**入口**：[Bing Webmaster Tools](https://www.bing.com/webmasters/)、[Webmaster Guidelines](https://www2.bing.com/webmasters/help/Webmaster-Guidelines-30fba23a)、[URL Inspection](https://www.bing.com/webmasters/help/url-inspection-55a30305)、[Search Performance](https://www.bing.com/webmasters/help/search-performance-c680da36)。

- 正确站点属性；核验 Bingbot（[身份验证方法](https://www2.bing.com/webmasters/help/how-to-verify-bingbot-3905dc26)）；检查日志、robots、防火墙、错误、重复和低价值 URL；实时检查与索引记录分开，Google 工具不能替代。
- 使用真实链接、更新的 Sitemap、有意义内容；授权后提交 Sitemap。IndexNow（[官方接入](https://www.bing.com/indexnow/getstarted)、[协议](https://www.indexnow.org/documentation)）向参与引擎通知新增、实质更新、删除的 URL。先排查 CMS/CDN 已有集成防重复；按自身域名、内容版本去重及限流，仅提交变化。查响应、记录错误和有限重试，遇 429 降频；成功通知不等于索引。禁止提交预览、私密、未授权 URL；不推断 Google 或百度已收到。按官方所有权 key 文件验证要求设置，业务/API 密钥不进仓库或客户端；真实发请求和集成另行授权。
- 按实际可用搜索效果、URL 检查、索引、爬虫异常和转化取证。Search Performance 可能覆盖多搜索界面，不能简单相加。Bing [AI Performance 官方预览](https://blogs.bing.com/webmaster/2026/2/Introducing-AI-Performance-in-Bing-Webmaster-Tools-Public-Preview/)提供引用指标，不代表自然排名；须确认实际可用及统计范围。
- Guidelines 覆盖传统和 AI 搜索。拒绝低质批量 URL、操纵排名、隐藏文本和虚假标记；用清晰、准确、可操作内容。不捏造特殊 AI schema 或保证引用。
- [2026-06-16 AI 可见性报告](https://blogs.bing.com/search/2026/6/New-AI-Visibility-Insights-in-Bing-Webmaster-Tools-Intents-Topics-Citation-Share-Compare/)里的 Citation Share 衡量同一检索查询下本站所占引用比例。没有点击与任务记录时，不能据此估算获客。

### 已公告的 Bing AI 使用偏好切换

按[微软 2026-10-30 公告](https://blogs.bing.com/search/2026/10/your-content-your-choice-clearer-preferences-for-training-and-grounding/)复核。先查当前站点是否依赖 `NoArchive` / `NoCache`，让内容负责人分别决定模型训练和生成回答时使用内容的范围。下列日期针对微软，工具不自动设置或验证这些偏好。

- 2027-02-01 起随重新抓取逐步生效。AI Training 可按 robots.txt 的站点或路径设置，页面设置优先。AI Grounding 控制生成回答时引用内容的范围，在页面设置。新偏好不改变传统 Bing 搜索资格，也不放开抓取。微软说明检测到站点使用新偏好后将忽略站上残留的旧偏好，混用前先核对整站。
- 需要延续旧限制的站点应在 2027-03-01 前完成切换，此后旧标签对这两种用途失效。仅 2026-12-15 已使用旧标签的站点适用临时过渡。若要保留 Grounding 限制，还需在 Bing Webmaster Tools 登记临时偏好，逐页以重抓发现新设置或 2027-09-30 中较早者为止。训练没有对应临时设置。实际资格、界面和抓取时间另核。

## 5. Google（按市场选用）

- 2026-12-30 补核 [Google robots.txt 规则](https://developers.google.com/crawling/docs/robots-txt/robots-txt-spec)。只处理前 500 KiB。重要抓取规则应在此范围内，疑似截断时核对实际文件和平台诊断。

- 查 [Googlebot](https://developers.google.com/search/docs/crawling-indexing/googlebot) 与[移动优先索引](https://developers.google.com/search/docs/crawling-indexing/mobile/mobile-sites-mobile-first-indexing)。核对智能手机爬虫可取得的正文、链接、指令、结构化数据和必要资源。桌面浏览器能看见的内容，若移动响应缺失，应单列抓取风险。设备验收仍依项目范围，不自行扩展界面开发。
- 对大 HTML 结合[抓取字节说明](https://developers.google.com/search/blog/2026/03/crawler-blog-post)检查首段是否有关键正文与链接。常规支持类型前 2 MB，PDF 前 64 MB，按未压缩计，响应头占额度，外部资源各自计算。工具体积告警只能提示风险。核查真实响应，不拿它推算百度或 Bing。
- 对照[重复页合并](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls)，比对重定向、canonical、站点地图和站内入口。Search Console [网址检查](https://support.google.com/webmasters/answer/9012289)中用户声明和 Google 选择的首选页分列，实时测试与上次索引记录分列。个别首选页不一致先核正文差异和信号冲突。
- [迁站指南](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes)建议尽量长期维持旧 URL 跳转，通常至少一年。跨域或子域迁移核验新旧属性与旧域各变体，跳转生效后再按授权使用[地址更改工具](https://support.google.com/webmasters/answer/9370220)。同域内路径变化、HTTP 升 HTTPS、同域 www 切换或只换托管商无需该工具。
- 流量异常先按[下跌诊断](https://developers.google.com/search/docs/monitor-debug/debugging-search-traffic-drops)确认数据完整、搜索类型和受影响时间。查页面索引、抓取统计、安全问题、人工处置、发布记录及[搜索服务状态](https://status.search.google.com/)，用未改页面和同期需求作对照。AI 搜索能力及报告口径查[官方来源](sources.md)，不要在日报里把不同覆盖范围相加。

## 6. 其他引擎（按业务优先级）

| 引擎 | 官方入口 | 最小动作/证据 |
|---|---|---|
| 360搜索 | [站长平台简介](https://www.so.com/help/help_3_16.html)、[验证](https://www.so.com/help/help_3_8.html)、[sitemap](https://www.so.com/help/help_3_3.html)、[收录标准](https://www.so.com/help/help_3_1.html) | 核验当期入口，授权验证、提交有效 Sitemap、观察索引及引荐；帮助文档可查但后台未验证。不使用[已下线 ping/外链管理](https://www.so.com/help/help_3_17.html)。 |
| 搜狗 | [资源平台](https://zhanzhang.sogou.com/) | 公开页列站点验证、资源提交、索引查询；按账号核验，登录和实际功能未测试；不虚构接口或排名。 |
| Yandex | [收录指南](https://yandex.com/support/webmaster/en/robot-workings/robot)、[新/更新页面通知](https://www.yandex.com/support/webmaster/en/robot-workings/new-changed)、[Sitemap](https://yandex.com/support/webmaster/en/controlling-robot/sitemap) | 目标地域需要时核实站点、Sitemap、URL 状态、抓取统计及可用重新抓取/IndexNow；提交须授权、资源合法公开。 |
| Yahoo | [官方帮助](https://help.yahoo.com/kb/search/meta-tags-robotstxt-yahoo-search-sln2213.html) | 文档提到 Slurp 和 Bing 爬虫，先完善通用底座及 Bing；验证实际 Yahoo 展现和来源，不保证同步。 |
| DuckDuckGo | [搜索来源](https://duckduckgo.com/duckduckgo-help-pages/results/sources)、[DuckDuckBot](https://duckduckgo.com/duckduckgo-help-pages/results/duckduckbot) | 传统网页及图片多来源于 Bing，服务有自有爬虫和索引；按需观察真实结果，不臆造提交 API 或保证排名同步。 |

## 7. 回归、验收与观察

按[验收规范](acceptance.md) G01–G14；各目标引擎独立取证，不在本地判定线上已收录。

| engine / priority | environment | sample / intended index | raw HTML / crawler evidence | ownership / console | discovery submission | actual index / date | clicks/conversion | gate / reason |
|---|---|---|---|---|---|---|---|---|
| synthetic Baidu / P1 | preprod | /tool / indexable after release | market, device, HTTP, HTML, rendering & resources checked | not authorized | NOT_RUN | unknown | unknown | G13 预发布 PASS，线上爬虫与大陆生产线路 NOT_RUN（未发布） |
| synthetic Bing / P1 | production | /tool / indexable | inspector evidence | verified | accepted | not indexed | unknown | G14 提交 PASS，平台观察为未索引，保留检查日期并跟进 |

以上是虚构示例，不是实际项目测试。未部署/未授权则线上数据 NOT_RUN，区分本地门槛与发布后观察；实际索引需要时间，并非要求发布前取得收录。P1 在当前阶段的关键门槛缺证据单列阻塞；上线后才可取得的实际爬虫、索引证据作为后续观察；不要为取得数据而放开预览。

以下用于人工推演。

1. 英语美国站未选择百度：Google/Bing 优先，百度专项 N/A，不因无百度后台判失败。
2. 大陆中文工具站只有 GSC 通过截图：Baidu/Bing 实际索引仍 unknown，G13/14 按证据 NOT_RUN，不能判全部通过。
3. 百度抓取诊断前 200 KB：不能当成该引擎网页字节上限；关键正文不完整时先修必要源 HTML，以真实诊断复核。
4. 中文导航原 HTML 仅 loading、关键链接依赖 JS：G03 按实际响应和渲染判，不能凭浏览器最终载入推断百度抓取正确。
5. 预览、登录页、私有 API：不提交，不为测试拆除访问控制；先修正意外暴露。
6. IndexNow 200，未索引：提交可 PASS；索引状态独立记录，不宣称已索引。
7. 正确清退、无等价内容的 404：G02/G08 按预期 PASS，不一律跳首页、不推断全站降权。
8. 中英文站同一主机：按每站用户市场选引擎，不按 IP；不把不同语言页面全 canonical 到英文主页。
9. 百度/必应 AI 报表缺数据：unknown，不以传统流量推算引用、不重复加总。
10. 历史资料记载 API/配额，后台不可见：记录来源日期与限制，真实提交 NOT_RUN，不照搬老接口或自动重试。

11. 同域 `/old` 改为 `/new` 与旧域整体迁移分开处理。前者只核实际等价映射和引用更新，后者还要查新旧属性、域名续费、证书和各平台改版范围。
12. 只保留 Bing 旧标签并打算长期限制训练，列出切换决策和期限。没用过旧标签的站点不凭此申请临时过渡。

涉及当期政策时核对适用引擎官方规则，仅记录影响决策的变化，不因样本份额自动重构网站。先小范围验证、保留旧版本和真实证据。
