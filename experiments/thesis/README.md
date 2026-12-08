# 毕设指南条件恢复实验

基础实验组及其可配置对照共用一个运行器、事实接口、证据支持判定、计量与评分。代码可从独立目录执行。运行只需要配置指定的来源包、规则库、标准病例和 llama.cpp 本机服务。代码不读取工程历史输出。指南原文、研究用病例、答案、模型文件及逐例请求由使用者本地提供。

## 安装和验证

Python 3.11 及以上。安装 `requirements.txt`。本机 llama.cpp 服务须提供 `/props`、`/v1/models`、`/v1/chat/completions/input_tokens` 和 `/v1/chat/completions`。运行器固定服务的模型别名、模板、上下文和报告的模型文件。供多个作业使用同一模型时，配置同一把文件锁。

```bash
cd experiments/thesis
python -m pip install -r requirements.txt
python -B tests/test_recovery.py
python -B tools/prepare_development.py demo-work --model YOUR_SERVED_MODEL_ALIAS
python -B run.py validate --config demo-work/config.yaml
python -B run.py experiment --config demo-work/config.yaml --run-id demo01
python -B run.py check demo-work/runs/demo01
python -B run.py evaluate demo-work/runs/demo01
python -B run.py report demo-work/runs/demo01
```

示例只编造一个演示规则，不包含任何临床指南、病例或评价答案。没有参考值时，评价和报告仍导出执行状态与成本。实测版本及结果见 [集中排障汇总](PRESSURE_REPORT.md)。

## 来源包与建库

每条输入来源记录包含 `id, source, version, section_id, parent_id, page, original_text`。完成原文绑定的记录另含 `unit`，其中 `binding` 对应源记录、实际 PDF 页和父级，`spans` 为指定来源角色的原文，`grades` 按行绑定评级。真实指南的 PDF 路径可传给导入器，校验页上的正文词汇与来源身份并记录原件摘要。表头、跨页、脚注、例外、无印刷单位和不同评级的组合依赖可追溯的原文绑定和编校；导入器不宣布自动理解这些规则。来源包不能混入病例、患者答案或病例应恢复的条件。

```bash
python -B run.py source-import bound-records.json sources.json --pdf authorized-source.pdf
python -B run.py library-draft SOURCE_RECORD_ID ACTION draft.json --config experiment.yaml
python -B run.py library-update reviewed.json new-catalog.json --base catalog.json --config experiment.yaml
```

审批后的 `reviewed.json` 是数组，每项含 `record, goal, reviewer, note, structured`。`structured` 含赋值 `status: ok`、`population, action, grade, logic, other_actions, conditions`。行动和条件引用明确 span。`logic` 支持条件标识、括号及 `and/or`，否定条件用明确的布尔谓词或比较关系。编校者须检查适用范围、否定和阈值关系。模型草稿自带 `REVIEW_REQUIRED` 标记，不能由运行器激活。增量导出有父库摘要和逐项审阅记录；在新配置指向新版本，已运行批次不改写。在线定位只依据当前检索片段、来源元数据和行动问题，目录键做来源级关联。

## 数据接口

标准目录包括 `runtime.json`、`broker.json`、`references.json` 和可选 `fields.json`。导入先检查字段、角色和时点。合法临床材料由保管方完成投影，未获准取回的标志不进入模型。源记录标识只属于来源包及评价参考。

- `runtime.json` 为病例数组，含匿名 `case`、`task=biopsy_applicability`、`goal`、已见 `candidate_rule={text,conditions}`、来源 `corpus={source,version}`、`section_query`、`visible`、`tool_fields`、`fact_budget`、`decision_at` 和 `provenance`。完整初始证据如已明确给出表达式，可附在 `candidate_rule.expression`。可选 `context` 逐项含 `text, observed_at, provenance`，时间需要明确时区。
- `broker.json` 映射病例匿名键到实际可返回的字段。值为 `{value,source,unit,observed_at,provenance}`。首屏 `source=initial_authorized`，工具值 `source=authorized_tool_result`。字段从首屏省略即未知；明确否定用布尔 false。多次有来源的不同观测保留为冲突。已知量纲的换算保留 `original_measurement`。
- `fields.json` 将新增字段映射到 `[unit, description]`，已有标准字段的含义不能被覆盖。临床数据使用 `approved_t1_projection`，已确证字段都须有来源、单位和不晚于决策的观察时间。工程模拟使用 `synthetic_development`。
- `references.json` 只在独立评价加载，所需字段为 `expected, record, expression, omitted_atoms`。没有具备资格的评价参考时只做运行与成本诊断。可选分层标签用于锁后聚合。

```bash
python -B run.py adapt standardized-export imported-dataset --format typed
python -B run.py adapt authorized-projection imported-t1 --format approved-projection
```

## 运行和排障

配置支持 `react, reread, verify, directed, oracle_a, oracle_b`。仅核验组发出完整性状态，定向组送回遗漏引文。Oracle A 给完整源规则，Oracle B 还预给合法可取得事实。共同预算、终止、模型契约和评分沿同一入口执行。

```bash
python -B run.py validate --config experiment.yaml
python -B run.py smoke --config experiment.yaml --run-id smoke
python -B run.py experiment --config experiment.yaml --run-id trial
python -B run.py debug --config experiment.yaml --case ANON_CASE --run-id debug
python -B run.py resume runs/trial
python -B run.py retry runs/trial --case ANON_CASE --arm directed
python -B run.py check runs/trial
python -B run.py evaluate runs/trial --output runs/trial/scoring-rev2.json
python -B run.py evaluate runs/trial
python -B run.py report runs/trial
```

- 已完成槽不会被续跑覆盖。进程或服务中断后，已计量响应按请求指纹复用。只有发送意图的请求保留为成本未知，重发使用新请求 ID。
- 已封存的模型格式错误或截断槽可用 `retry` 独立重跑并保留历史。改变模型、源码、源包、规则库或运行输入时创建新 run ID。
- 格式修复仅处理外层 JSON 围栏与不参与派发的槽名。模型裁定和 FactCheck 改判在评价分列。连续截断、非法工具及无有效终态均进入审计。固定重读组不参加定向告警计数。
- 每个阶段的真实生成输入输出、原生计数、重试、未计量请求、路径耗时和患者事实使用量分别记录。目录旁的 `offline_cost.json` 可保存本批建库阶段的成本，评价时单列。
- 源文件、目录、模型、运行参照锁、病例内容及临床标签各自按授权保管。临床准确性和未见规则泛化需另行正式评价。

## 复现与发布

公开目录只含代码、配置样例、完全虚构的测试和脱敏聚合报告。真实工程开发压力数据、指南原文、编校目录、逐例请求、标签及模型文件保存在受权环境。源码更新后，推荐从独立工作目录生成 demo 并实跑。

## 条件表和核验反馈实验

[正式对照模板](formal_comparisons.yaml) 固定同一来源与患者证据合同下的两项对照。具备独立适配数据后配置实际路径。`treatments` 给自定义组指定 `base`、`condition_table` 与 `factcheck_feedback`。两个开关随运行清单冻结，原 `reread` 与 `directed` 仍分别默认关闭、打开条件表，两者默认使用终态拦截。

- 以固定重读和定向恢复分别打开与关闭条件表。组内的首次请求只相差条件表。
- 以 `directed_on` 和 `directed_feedback` 比较终态拦截与有界反馈，共享显式条件表。规则已核且仍缺许可字段时，反馈只提示可能取得的相关证据。是否真有值由实际工具返回决定。继续使用原事实预算和同一个终态检查。
- 已有支持状态明确时屏蔽事实请求。模型仍索取无关事实时，最多增加一次禁用工具的裁定请求。最终原始提议、事实返回、反馈前终态及拒绝均保留。
