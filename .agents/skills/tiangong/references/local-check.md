# 用少量样本复现技术 SEO 问题

[check_seo.py](../scripts/check_seo.py) 可选，使用 Python 3.10+ 标准库。默认离线，不安装依赖、不写报告、不递归抓取、不向搜索引擎提交。项目已有等价测试时优先沿用。以下命令从实际 Skill 目录运行，也可用脚本绝对路径。

## 离线核对

将测试框架取到的首跳状态、完整响应头、原始 HTML 与预期放进 UTF-8 JSON。文件名可自定，或以 `-` 读标准输入。以下为虚构的完整样本，可保存到临时目录作为 `/work/private/sample.json` 验证工具。只读任务用管道传值。不得将 Cookie、令牌、私有地址、用户数据或原始生产响应写入共享文件。

```json
{
  "origin": "https://example.test",
  "agents": ["Baiduspider", "Bingbot"],
  "robots": "User-agent: *\nDisallow: /private/",
  "sitemap": "<urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\"><url><loc>https://example.test/</loc></url></urlset>",
  "pages": [
    {
      "path": "/", "expect": "indexable", "canonical": "self",
      "expected_title": "换算工具", "contains": ["输入长度"], "link_targets": {"使用说明": "/guide"},
      "links": ["/guide"], "in_sitemap": true, "jsonld": true,
      "status": 200, "headers": {"Content-Type": "text/html; charset=utf-8"},
      "html": "<title>换算工具</title><link rel='canonical' href='/'><script type='application/ld+json'>{\"@context\":\"https://schema.org\",\"@type\":\"WebPage\"}</script><label>输入长度<input></label><a href='/guide'>使用说明</a>"
    },
    {
      "path": "/preview", "expect": "noindex",
      "status": 200, "headers": {"X-Robots-Tag": "noindex"}, "html": "<title>预览</title>"
    },
    {"path": "/private/", "expect": "protected", "status": 403},
    {"path": "/old", "expect": "redirect", "location": "/", "status": 301, "headers": {"Location": "/"}},
    {"path": "/gone", "expect": "gone", "status": 410}
  ]
}
```

```bash
python3 -B scripts/check_seo.py /work/private/sample.json --json
```

示例预期退出 0。给第一个样本的 `headers` 也加上 `"X-Robots-Tag": "noindex"`，则该页 `index` 失败，预览仍通过。`headers: {}` 表示已检查且没有相关头，没取到时省略该字段。重复头用字符串数组，保留各行的爬虫作用域。`html` 使用响应源文，不要填浏览器执行 JS 后的 DOM。

## 从本机测试服务取样

只在获准运行本地测试时使用。检查端口确属目标项目，逐个核对路径为安全、无副作用的 GET，避免生产代理、退出登录、发送、购买和管理动作。在已授权的私有目录准备 `/work/private/plan.json`，只填预期，不能混入离线响应。

```json
{
  "origin": "https://example.test",
  "agents": ["Baiduspider", "Bingbot"],
  "pages": [
    {"path": "/", "expect": "indexable", "canonical": "self", "links": ["/guide"], "in_sitemap": true},
    {"path": "/preview", "expect": "noindex"}
  ]
}
```

```bash
python3 -B scripts/check_seo.py /work/private/plan.json --local http://127.0.0.1:8000
```

仅连接显式指定的 `127.0.0.1` HTTP 端口，使用本机 Host。按清单请求首跳，不用系统代理、不登录、不跟随重定向或网页链接。需要核对抓取时同时读取 `/robots.txt`，指定任一 `in_sitemap` 时读取 `/sitemap.xml`。每份正文读取上限 4 MiB，要求未压缩的 UTF-8。默认只读 200 正文，声明 `forbidden` 后也检查该样本的其他状态正文。其他编码、鉴权、定制站点地图路径等场景用项目已有工具取证后离线传入。`origin` 仅用于解析相对地址和对照期望，从不向它发请求。本地响应受 Host 或环境影响时分环境报告。

## 支持范围

- `path` 是唯一站内请求路径，以斜杠开头，非 ASCII 字符需 URL 编码。可含查询，不含片段。对照用的 `location`、`links` 和 `canonical` 填站内路径，首选地址还可填 `self`。例如 `/帮助` 和 `/%E5%B8%AE%E5%8A%A9` 在地址比较时等价。比较时统一主机名大小写、默认端口和百分号编码大小写，保留路径大小写、内部连续斜杠、尾斜杠、显式空查询与空片段、参数顺序和编码分隔符。请求路径不能含点段，HTML 相对链接解析会处理点段和编码点段。`///guide.test` 按跨主机地址解析。空 href、含凭据、非标准协议写法、缩写 IP 和可能丢失信息的国际化主机转换不支持。本机请求的路径与查询需事先按浏览器规则编码，例如查询值中的单引号写成 `%27`。需要改写请求时会在发起任何 GET 前拒绝清单。特殊 URL、不同域迁移和跨域首选地址另验。
- `agents` 填目标爬虫名称列表。多个爬虫共用同一份响应，逐个核对 robots.txt 和 meta、X-Robots-Tag 的 noindex/none 声明。没有指定时只看通用规则 `*`，可能漏掉专属限制。JSON 每行的 `agent` 标明核对范围，null 表示该项与爬虫无关。脚本不会模拟 UA 或证明引擎支持该指令。
- `indexable` 面向 HTML 页面，核对 200、唯一非空 title、未声明禁止索引、允许抓取。未指定 `contains` 且只有标题、没有可确认的正文文字时，`body_text` 为 NOT_RUN。只有“加载中”等占位文字仍可能通过，关键页应指定具体内容。`noindex` 核对 200 和禁止索引声明，如依赖爬虫读取它，加 `"crawl": true`。PDF 等非 HTML 资源的禁止索引只看响应头。
- 需要 HTML 时，明确返回 `text/plain` 等不匹配类型或类型冲突，`content_type` 判 FAIL。此时不解析正文中的标签，依赖这些标签的检查记 NOT_RUN。真实 HTTP 200 缺少类型或需要解析 XHTML 时，另行取证。离线样本省略 Content-Type 时兼容已有 `html` 输入，只核对给出的源文，不证明服务器返回了正确的类型。
- 建议为关键页指定 `expected_title` 和 `contains`。前者核对完整标题，后者要求原始文本包含列出的每个片段，合并连续空白。用稳定的任务文字识别错误返回的登录页或空壳。排除标题、脚本、样式、模板、iframe 后备内容、textarea 预填值及常见 `hidden`、`aria-hidden="true"` 子树。常见段落和换行保留间隔，行内加粗不切断词语。按 HTML 处理非空元素的自闭合斜线，例如 `<script/>` 后面的标记要到脚本结束后才能生效。仅处理常见省略结束标签的结构。复杂错嵌套、CSS、JS 和可操作性须用浏览器另验。
- `protected` 核对 401/403，指定 `location` 时检查 302/303/307 登录跳转。`redirect` 要求 301/308 和预期 `location`。`gone` 核对 404/410。同一清单中已知跳转形成循环、到达错误终点时，`redirect_chain` 失败。缺终点时只判已有首跳，单独把每一跳和终点列为样本才能核对链路。最终任务是否等价另验。
- 可在任意响应样本添加 `"forbidden": ["SYNTHETIC_ONLY"]`，把该虚构标记预置于测试数据。检查未经渲染的完整正文，包括注释和脚本。命中判 FAIL，没取到正文判 NOT_RUN。只做区分大小写的字面匹配，不能证明权限、缓存或其他数据安全。禁止填写真实秘密。
- `canonical` 要求普通首选地址声明，核对 head 中的 link 与常规 HTTP Link 头。按引用上下文处理带引号的参数和 `anchor`。空引用 `anchor=""` 指当前网址。目标缺状态、索引指令或声明解析证据时，不据此解除旧失败。即使未指定预期，发现冲突声明也会报错。已知目标为非索引页、错误状态或再次指向别处时检查 `canonical_target`。清单外目标未验。正文开始后的标签，以及带 hreflang、lang、media 或 type 的 HTML 替代声明不能单独满足这一预期。此检查采用保守的项目标准，各引擎如何采纳仍要[单独核实](sources.md)。同一 HTML 标签的重复属性保留第一项。
- `links` 对照原始 `a href`。`jsonld` 可指定是否应有 JSON-LD，发现时检查 JSON 对象或数组语法，拒绝重复键及 NaN 等非标准常量。语义、事实、链接目标状态与渲染后结果另验。
- `robots` 只对照通配组或指定爬虫的同名组，支持普通路径前缀、最长匹配、同长允许优先。对照中文和 UTF-8 百分号编码，保留编码分隔符。目标组含通配符、结束锚点或超出支持范围的规则时为 NOT_RUN。按 [Google 的规则](https://developers.google.com/crawling/docs/robots-txt/robots-txt-spec)仅对 `Googlebot` 取前 500 KiB。截断发生在有效指令中间时为 NOT_RUN。其他组按完整样本比对，各引擎规则和真实文件获取情况另核。
- `sitemap` 只处理单个非空 XML urlset。标准命名空间和简化的无命名空间样本可用。按 [Sitemaps 协议](https://www.sitemaps.org/protocol.html)，单份 urlset 超过 50,000 条或 UTF-8 未压缩大小超过 52,428,800 字节记 FAIL。特定引擎更严的限制另核。本机与静态模式仍受 4 MiB 读取限制，未读全、地图索引和 DTD 记 NOT_RUN。`in_sitemap` 用 true 要求列入，false 要求排除。每个 url 必须有唯一的直接 loc，图片等扩展元素另计。loc 缺失、重复或无效时整份地图记 FAIL，涉及该地图的样本判断记 NOT_RUN。不同条目重复同一网址触发本工具的去重检查 `sitemap_unique`。跨源地图在此单站工具中标 NOT_RUN，不能用其他站的地图证明已排除本站私有页。提供站点地图时自动核对非索引样本和指定其他首选地址的样本是否被误列，也核对本次发现的错误状态、noindex 或非首选页。清单外页面、分片、lastmod 和完整协议另验。
- 选择 `Googlebot` 且 UTF-8 HTML 源文达到 2,000,000 字节时，`googlebot_size` 提醒另验（NOT_RUN）。这个保守提示不计算实际响应头大小，不判断关键内容是否超出[引擎的实际处理范围](search-engines.md)。未提示也不能据此判定全部内容已抓取。

## 读懂结果

文本输出列出问题，`--json` 逐项返回。样本从 1 编号，0 表示清单整体。退出 0 表示本次所测信号通过，1 表示存在 FAIL，2 表示输入或解析错误，3 表示仅有证据缺口 NOT_RUN 和可能的通过项。缺口与失败并存时返回 1。

`coverage.assessed_pages` 统计给出 PASS 或 FAIL 的不同样本页数，多个爬虫和同页多条配对只计一次。`index` 指索引指令，`text` 指声明的正文片段，`location` 和 `redirect_chain` 分别指首跳与已知链。数字为 0 表示没有相应判定。它不代表整页通过，逐项证据看 `checks`，范围外任务见 `coverage.outside_scope`。例如只给出 403 状态没有 `forbidden` 时，状态可通过，正文检查数量仍为 0。

**多页标题。** 在响应清单顶层加 `"check_headings": true`，检查每个 `indexable` 和 `noindex` HTML 样本的 title 和 H1 是否唯一、非空，并比较跨页重复。有意复用 H1 时加 `"allow_shared_h1": true` 仅关闭跨页 H1 比较。包含 PDF 的清单请单独拆分。默认不启用跨页标题比较。

**关键操作。** `link_targets` 把每个链接的文字与指定目标逐一配对。支持站内绝对路径和完整 HTTP(S) 网址，含查询与片段，外站只比对地址。样本、静态目录和本机模式都可用。文字、重复入口及限制见[关键链接与改版对比](static-check.md)。`--baseline` 也可对比同清单的两次响应检查。建议用稳定的 `--context demo-preprod` 区分站点和环境，示例见同页的保存和比较。

按[验收规范](acceptance.md)补齐其他证据。工具不判全站通过、真实可索引性、实际抓取或收录，不代替浏览器与站长平台。
