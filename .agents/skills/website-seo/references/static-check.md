# 静态目录、关键链接与改版对比

在实际安装的 Skill 目录运行 [check_seo.py](../scripts/check_seo.py)。默认只读，使用 Python 3.10+ 标准库。只选已授权的静态构建输出目录。PHP、服务端渲染或网关改动请另用[响应样本](local-check.md)验收。

## 直接验收

```bash
python3 -B scripts/check_seo.py --static /work/site/dist
```

从 `/` 开始沿原始 HTML 的站内 `a href` 计算可达性，多页互相连接但都没有入口时也会报出。逐页检查非空且唯一的 title 和 H1、跨页同名、缺失的站内文件、HTML 片段和不可达页面。断链提示列出该页前五个异常目标首次出现的行和列，从 1 开始。这里的标题检查用于发现可疑重复，具体页面是否需要调整按网站业务判断。

默认基于 `https://example.test` 解析相对地址。有绝对链接时设置真实的 `origin`，只用于判断是否同源。不同协议、域名或有效端口算外链。脚本不发 HTTP 请求，不执行 JavaScript，不从网址拼接本地文件路径。

可选清单示例，保存为 `rules.json` 或用 `-` 从标准输入传入。以下示例假设有首页、帮助页和管理页，站点处于预览阶段。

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
python3 -B scripts/check_seo.py --static /work/site/dist rules.json
```

| 字段 | 判断范围 |
|---|---|
| `entries` | 一个或多个实际入口，默认 `["/"]`。如只导出子站，按导出目录根路径填写。 |
| `allow_orphans` | 允许独立存在的页面路径数组，仅免除指定页的可达性检查。这些页不充当全站入口。 |
| `allow_shared_h1` | 默认 false。确认不同日期、分页等需要复用主标题时可设为 true。仍要求每页有一个非空 H1，继续检查跨页 title 重复。 |
| `exclude` | 精确列出不在本次范围的 HTML 页面，跳过读取和分析，汇总单列数量。排除页不会成为到达其他页的通道。排除配置没有任何访问控制作用。 |
| `dynamic_routes` | 由应用程序处理的精确路径数组，链接单独计数。另查真实响应。 |
| `expect` | 可选 `noindex` 或 `indexable`，只检查源 HTML 的 meta 是否声明禁止索引。可用 `agents` 指定指令适用的爬虫。没有传预期时不判断索引。仅靠响应头控制的页面请用响应样本。 |
| `pages` | 给部分页面添加预期，仍检查整个目录。每项含 `path`，可选 `expect` 覆盖全局，也可加 `expected_title`、`contains`、`links`、`link_targets`。该页面消失会报错。 |

静态页面配置用从 `/` 开始的路径，支持中文或 UTF-8 百分号编码，不能带查询或片段。只读取非隐藏目录下的普通 `.html`、`.htm` 文件，单页上限 4 MiB，须为 UTF-8。跳过符号链接等非常规条目并标为 `NOT_RUN`。检查文件存在性时忽略查询，`/help/`、`/help`、`/help/index.html` 在存在相应目录首页时可对应同一文件。支持 `index.htm`。扩展名重写和应用路由另验。片段核对 HTML 的 `id` 和旧式 `a name`，保留 `#top`。不检查资源加载、CSS 或脚本生成的入口。

## 关键链接

`links` 检查某个站内地址是否出现。`link_targets` 按清单中从 1 开始的顺序给出 `link_target[1]` 等结果。以上例为准，如果两个按钮的网址互换，两个目标仍然存在，但两项对应关系都会失败。

- 按原始 `a` 文本精确匹配，合并连续空白。普通行内标签可拆分文字，忽略脚本、模板、SVG 和标记隐藏的装饰文字。只比对文字和 href，图标按钮、无障碍名称、可见性、跳转终点和实际操作仍用浏览器验证。
- 相同文字的每个链接都要符合预期。若同名入口本来就去不同页面，请选能唯一识别任务的文字，或沿用网站分区测试。
- 预期可填站内绝对路径或无凭据的 HTTP(S) 完整网址。解析实际链接时使用页面的 base，比较时保留查询、片段、大小写敏感的路径与尾斜杠。显式的目标配对比静态文件存在性检查更严格。

## 保存和比较

有权保存本机结果时，将改版前的 `--json` 输出重定向到私有目录的新文件。完整报告含静态页面路径，不放在构建目录，不推送。只读任务可以在内存里接收标准输出。

```bash
python3 -B scripts/check_seo.py --static /work/site/dist rules.json --json > before.json
python3 -B scripts/check_seo.py --static /work/site/dist rules.json --baseline before.json
```

使用同一站点、模式、预期和样本顺序。基线保存检查结果和预期摘要，不含正文、查询、响应头或预期文字。工具核对模式与预期摘要，无法仅靠相同规则证明两次检查来自同一网站。比较时不要把输出重定向回输入文件。

- `new`、`remaining`、`resolved`、`unverified` 分别列出新增、仍存在、已解决、未能复核的检查项。按页面或样本、检查名和爬虫区分。坏链接按源页和失败目标对照，同一页换了一个坏目标可同时出现新增和已解决。
- `added_pages` 和 `removed_pages` 单列静态页增减。移除页面、未读到正文、未再次验证的旧问题都不能证明已修复。核对迁移和退休页时另测实际响应。
- 退出码 0 表示所测范围通过，1 表示发现失败，2 表示输入或基线无效，3 表示无明确失败但检查不完整或仍有旧问题未能复核。HTTP、浏览器和平台证据按[验收规范](acceptance.md)补充。

实现分为[源 HTML 解析](../scripts/seo_html.py)、[目录检查](../scripts/static_site.py)和[结果对比](../scripts/audit_report.py)。安装时保留整个 scripts 目录。
