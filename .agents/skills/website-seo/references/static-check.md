# 静态目录、关键链接与改版对比

在实际安装的 Skill 目录运行 [check_seo.py](../scripts/check_seo.py)。默认只读，使用 Python 3.10+ 标准库。只选已授权的静态构建输出目录。PHP、服务端渲染或网关改动请另用[响应样本](local-check.md)验收。

## 直接验收

```bash
python3 -B scripts/check_seo.py --static /work/site/dist
```

从 `/` 开始沿原始 HTML 的站内 `a href` 计算可达性，多页互相连接但都没有入口时也会报出。逐页检查非空且唯一的 title 和 H1、跨页同名、缺失的站内文件、HTML 片段和不可达页面。断链提示列出该页前五个异常目标首次出现的行和列，从 1 开始。这里的标题检查用于发现可疑重复，具体页面是否需要调整按网站业务判断。

默认基于 `https://example.test` 解析相对地址。有绝对链接时设置真实的 `origin`，只用于判断是否同源。不同协议、域名或有效端口算外链。脚本不发 HTTP 请求，不执行 JavaScript，不从网址拼接本地文件路径。

可选清单示例，保存为 `/work/private/rules.json` 或用 `-` 从标准输入传入。以下示例假设有首页、帮助页和管理页，站点处于预览阶段。

```json
{
  "origin": "https://example.test",
  "entries": ["/"],
  "expect": "noindex",
  "exclude": ["/admin.html"],
  "dynamic_routes": ["/login"],
  "pages": [
    {
      "path": "/",
      "contains": ["选择任务"],
      "links": ["/help/"],
      "link_targets": {
        "查看帮助": "/help/#start",
        "查询进度": "https://service.example/status/"
      }
    },
    {"path": "/help/", "expected_title": "使用帮助"}
  ]
}
```

```bash
python3 -B scripts/check_seo.py --static /work/site/dist /work/private/rules.json
```

| 字段 | 判断范围 |
|---|---|
| `entries` | 一个或多个实际入口，默认 `["/"]`。如只导出子站，按导出目录根路径填写。 |
| `allow_orphans` | 允许独立存在的页面路径数组，仅免除指定页的可达性检查。这些页不充当全站入口。 |
| `allow_shared_h1` | 默认 false。确认不同日期、分页等需要复用主标题时可设为 true。仍要求每页有一个非空 H1，继续检查跨页 title 重复。 |
| `exclude` | 精确列出不在本次范围的 HTML 页面，跳过读取和分析，汇总单列数量。排除页不会成为到达其他页的通道。排除配置没有任何访问控制作用。 |
| `dynamic_routes` | 由应用程序处理的精确路径数组，链接单独计数。另查真实响应。 |
| `expect` | 可选 `noindex` 或 `indexable`，只检查源 HTML 的 meta 是否声明禁止索引。可用 `agents` 指定指令适用的爬虫。未指定预期而发现通用禁止索引指令时为 NOT_RUN。不指定爬虫只看通用规则。仅靠响应头控制的页面请用响应样本。 |
| `pages` | 给部分页面添加预期，仍检查整个目录。每项含 `path`，可选 `expect` 覆盖全局，也可加 `expected_title`、`contains`、`links`、`link_targets`、`jsonld` 和下列页面选项。该页面消失会报错。 |
| `canonical` | 全局可用 `"self"`，单页可覆盖为 `"self"` 或站内绝对路径。检查源 HTML 声明及同站静态目标，目标缺失、禁止索引或再次指向其他地址会报错。跨站、带查询、动态或未读全的目标另验。无明确预期时仍检查已发现的声明冲突和 JSON-LD 语法。 |
| `pages[].crawl` | 布尔值。任一页声明后从构建根读取 `robots.txt`，检查指定页及预期 `indexable` 的页面。禁止索引页依赖爬虫读取时填 true。 |
| `pages[].in_sitemap` | 布尔值，需提供 `origin`。任一页声明后读取根目录的 `sitemap.xml`，核对必含或排除，并检查已解析页面中的禁止索引和非首选页是否被列入。未精确匹配到已解析静态页的本站地图地址记 `sitemap_targets` 待核，包括别名、动态路径和其他资源，需要另查真实响应。 |

例如公开站可对照 `{"origin":"https://example.test","expect":"indexable","canonical":"self","pages":[{"path":"/","jsonld":true,"crawl":true,"in_sitemap":true}]}`。要有对应的源 HTML、robots 和地图才有完整证据。未启用后两项时，不读取这两个控制文件。即使有 `expect` 也不能推断站点可抓取。文件超限、无法读取或超出脚本解析范围时按缺口处理。详细支持范围见[响应样本手册](local-check.md)。

静态页面配置用从 `/` 开始的路径，支持中文或 UTF-8 百分号编码，不能带查询或片段。只将非隐藏目录下的普通 `.html`、`.htm` 文件作为页面。单页与控制文件各限 4 MiB，须为 UTF-8。根目录 `.well-known/` 内的普通文件仅用于目标存在性核对。带 download 属性或常见下载扩展名的空文件会报错，版本、实际内容和安装结果另验。跳过符号链接等非常规条目并标为 `NOT_RUN`。检查文件存在性时忽略查询，`/help/`、`/help`、`/help/index.html` 在存在相应目录首页时可对应同一文件。支持 `index.htm`。扩展名重写和应用路由另验。

每个文件在一轮内选一个核对地址，优先用 `pages[].path`，其次用 `entries`、`allow_orphans`，最后用默认文件路径。相对链接、robots、canonical 与 sitemap 按该地址检查。例如要求 `/index.html` 自指时，声明 `/` 会失败。额外入口的 `declared_path` 仅核对文件是否存在。需逐个核对多个别名时分清单执行或使用 HTTP 样本。

片段核对 HTML 的 `id` 和旧式 `a name`，保留 `#top`。不检查资源加载、CSS 或脚本生成的入口。

## 关键链接

`links` 检查某个站内地址是否出现。`link_targets` 按清单中从 1 开始的顺序给出 `link_target[1]` 等结果。以上例为准，如果两个按钮的网址互换，两个目标仍然存在，但两项对应关系都会失败。

- 按原始 `a` 文本精确匹配，合并连续空白。普通行内标签可拆分文字，忽略脚本、模板、SVG 和标记隐藏的装饰文字。`aria-hidden` 不会关闭链接，链接自身或上层带此属性仍核对 href 和配对。同名链接仅有带此属性的子元素提供文字时，仍用该文字核对。只比对文字和 href，图标按钮、无障碍名称、可见性、跳转终点和实际操作仍用浏览器验证。
- 相同文字的每个链接都要符合预期，包括缺失 href 的同名 a 元素。若同名入口本来就去不同页面，请选能唯一识别任务的文字，或沿用网站分区测试。
- 预期可填站内绝对路径或无凭据的 HTTP(S) 完整网址。解析实际链接时使用页面的 base，比较时保留查询、片段、大小写敏感的路径与尾斜杠。显式的目标配对比静态文件存在性检查更严格。

## 保存和比较

有权保存本机结果时，将改版前的 `--json` 输出重定向到已准备好的私有目录的新文件。完整报告含静态页面路径和目标摘要，放在 Skill、网站仓库及构建目录之外，不推送。只读任务可以在内存里接收标准输出。

```bash
python3 -B scripts/check_seo.py --static /work/site/dist /work/private/rules.json --context demo-preprod --json > /work/private/before.json
python3 -B scripts/check_seo.py --static /work/site/dist /work/private/rules.json --context demo-preprod --baseline /work/private/before.json
```

在两条命令之间切换到改后产物。使用同一站点、环境、模式、预期和样本顺序。`--context` 可选，填写不含秘密且稳定的站点与环境代号，只参与摘要。它不验证网站身份；不同构建的提交号和取样时间另记。基线保存检查结果和预期摘要，不含正文、查询、响应头或预期文字。工具核对模式与预期摘要，无法仅靠相同规则证明两次检查来自同一网站。比较时不要把输出重定向回输入文件。

- `new`、`remaining`、`resolved`、`unverified` 分别列出新增、仍存在、已解决、未能复核的检查项。按页面或样本、检查名和爬虫区分。坏链接按源页和完整目标的摘要对照，保留查询、片段与下载条件。定位文件时仍忽略查询。旧下载目标为空时，仅删除 `download` 属性无法解除失败，必须重新核到原目标且文件非空。仅再次核对原目标通过才列为已解决。删掉按钮、改成脚本或换另一个网址时旧目标待核；另一个坏目标计新增。一个页面可以同时有已修复和待核目标。
- `added_pages` 和 `removed_pages` 单列静态页增减。移除页面、未读到正文、未再次验证的旧问题都不能证明已修复。同版滚动使用最新完整报告时，未复核项继续保留，直到同一信号得到复核。旧页先前通过、恢复后仍通过时不会虚报修复。
- 经确认的链接替换、迁移、退休或规则变化，先对照旧入口和实际交付，记录决定并保留旧报告，再独立建立新基线。v2.6 可继续读取正式 v2.5 的 `website-seo/2` 基线，仍校验范围、预期和逐项结果。不直接混用 v2.4 或定版前的 v2.5 草稿结果。可用新版工具重测旧产物。没有旧产物时只报告当前情况及历史缺口。
- `coverage.assessed_pages` 和文本摘要显示各信号已判定页数（含失败，`index` 只指源 HTML meta）。以 `status` 和 `comparison.unverified` 结合逐项结果判断。退出码 0 表示所测范围通过，1 表示发现失败，2 表示输入或基线无效，3 表示无明确失败但检查不完整或仍有旧问题未能复核。HTTP、浏览器和平台证据按[验收规范](acceptance.md)补充。

实现分为[抓取规则与站点地图](../scripts/seo_crawl.py)、[网址和 HTTP Link 解析](../scripts/seo_urls.py)、[源 HTML 解析](../scripts/seo_html.py)、[目录检查](../scripts/static_site.py)和[结果对比](../scripts/audit_report.py)。安装时保留整个 scripts 目录。
