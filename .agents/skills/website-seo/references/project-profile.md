# 目标网站档案模板

这是 `docs/seo-profile.md` 的唯一字段定义。首次接入只记录本次能确认的事实及来源、日期。未知用 `unknown`，需要负责人决策用 `needs_human_input`。已有项目可保留原结构，不要求在日常任务中补全模板。仅在获准时写文档，勿写密钥、支付资料、私人客户清单。档案中的权限记录不能代替当前授权。

```yaml
project:
  name: unknown
  production_url: unknown
  stage: unknown
  audience: unknown
  region_language: unknown
  primary_devices: [unknown]
  target_search_engines: [unknown] # 保留旧字段；按实际市场填引擎
  engine_priority_and_rationale: unknown
  actual_user_task: unknown
  main_conversion: unknown
  revenue_model: unknown
  first_user_channel: unknown
  competitors_and_evidence: unknown
tech:
  framework: unknown
  package_manager: unknown
  build_test_commands: unknown
  deployment_environment: unknown
  route_and_content_sources: unknown
content:
  main_topics: [unknown]
  content_types: [unknown]
  fact_sources: [unknown]
  forbidden_claims: [unknown]
seo:
  expected_public_routes: unknown
  protected_or_excluded_routes: unknown
  title_meta_system: unknown
  canonical_policy: unknown
  robots_policy: unknown
  sitemap_generator: unknown
  structured_data: unknown
  locale_policy: unknown
  existing_redirects_and_migration_scope: unknown
  current_index_and_gsc_availability: unknown # 旧字段，只代表 Google
  engine_evidence: # 每个目标引擎单独填一条
    - engine: unknown
      priority: unknown # P1 / P2 / observe
      region_devices: unknown
      site_property_and_access: unknown
      verified_crawler_or_diagnostics: unknown
      submission_method_quota_and_status: unknown
      actual_index_status_and_date: unknown
      performance_and_conversion_baseline: unknown
      report_scope: unknown
  mainland_connectivity_and_resources: unknown
  data_baseline_and_date: unknown
  priority_user_intents: [unknown]
  decision_evidence: unknown
ads:
  adsense_status: unknown
  ad_policy_notes: unknown
  ad_slots: unknown
  consent_or_privacy: unknown
operations:
  checkout_or_contact_flow: unknown
  tracking_and_privacy_scope: unknown
  permission_to_deploy: unknown
  acceptance_commands: unknown
  known_blockers: unknown
knowledge:
  kb_version_or_commit: unknown
  authoritative_source_urls: [unknown]
  last_verified: unknown
  feedback_file: docs/seo-feedback.md # 有真实候选且授权写入时才创建
```

## 读取旧档案

先查现有字段和证据。新字段缺失或只含占位值时读取旧值。两处事实不同则列出差异和来源，按项目当前证据核对，不能确定时保留双方。获准更新时只补已确认的内容，保留自定义字段、旧键和其他工具依赖，不整份重写。

| 旧版 playbook 字段 | 统一字段或处理 |
|---|---|
| `seo.target_search_engines`、`seo.primary_devices`、`seo.engine_priority_and_rationale` | 同名字段在 `project` 下 |
| `project.site_name`、`language`、`target_region` | `project.name` 和 `project.region_language`，语言、地区分别保留 |
| `project.monetization`、`seo.first_conversion` | 对照 `project.revenue_model`、`project.main_conversion`，首次转化与主要转化可能不同 |
| `tech.build_command`、`dev_command`、`test_command`、`lint_command` | `tech.build_test_commands`，保留命令用途、运行目录与限制 |
| `seo.target_user_intent`、`indexable_route_inventory`、`sitemap` | 对照 `seo.priority_user_intents`、`expected_public_routes`、`sitemap_generator`，区分公开与允许索引、文件地址与生成方式 |
| `seo.gsc_data`、`evidence_source_and_date` | 只把 Google 证据放入 Google 记录，其他来源按实际范围保存 |
| `seo.engine_evidence: unknown` | 还没有平台证据。填入事实时再使用上方逐引擎列表，不能把字符串当列表或测得的零值 |

按[目标市场选择引擎](search-engines.md)。同一页面在预览、内网和公开环境的访问与索引策略可不同，必要时另列[样本表](acceptance.md)。不能把未确定的价格、域名、流量或业务目标写成既定事实。
