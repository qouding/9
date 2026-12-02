# 字段字典与数据布局

## 1. `result.json`

| 字段 | 类型 | 含义与填写规则 |
|---|---|---|
| `case_id` | string | 与输入案例完全一致，不自行生成 |
| `status` | enum | `success`、`partial`、`unable_to_judge`、`blocked` |
| `status_reason` | string | 非成功状态必填；说明已完成范围、阻断原因和接管点 |
| `result` | object/string/array/null | 任务主结果或笔记入口；不替代原始合同字段 |
| `sources` | array | 实际材料的 `source_id`、文件名、路径、SHA-256 和角色 |
| `uncertainties` | array | 不确定项、影响字段及 `open/resolved/human_review_required` 状态 |
| `change_records` | array | 每次实质修改的真实时间、执行者、动作和影响 |
| `field_notes` | object | 合同字段到笔记 ID 数组的映射；`record_note.py` 根据 `contract_fields` 自动维护 |
| `run_metadata` / `_literature_audit` | object | 审计字段的稳定副本；当合同声明 `status`、`sources` 等同名字段时，以这里的审计值为准；合同声明 `run_metadata` 时使用 `_literature_audit` |
| 其他字段 | 任意 | `output_contract` 的必填字段原样保留在顶层；可选字段有真实答案时提供，否则省略；类型、组合约束和嵌套结构由最终校验器检查 |

`status` 等审计字段与原始合同字段同名时，不牺牲合同字段：该字段按合同填写，运行状态读取 `run_metadata.status`（若 `run_metadata` 本身属于合同，则读取 `_literature_audit.status`），来源和不确定项同理。每个合同答案字段必须具有 `field_notes` 映射或字段内非空 `evidence_ids`，包括表示“未发现项目”的空数组；`case_id` 除外。合同明确声明 `null` 类型时，可用 `null` 表示未报告，但仍须映射到带检索范围的笔记。

低文本页面若不妨碍任务完成，也必须在不确定项中用 `affected_pages: [{"source_id": "S001", "physical_page": 3}]` 明确登记，或提供该页真实视觉证据；否则不能标记 `success`。可选 OCR 未执行但原生文本充足不视为未读。

## 2. `notes.jsonl`

每行一个独立 JSON 对象，不使用 JSON 数组包裹。推荐按论文阅读顺序排列，ID 为 `N0001`、`N0002`……。

| 字段 | 必填 | 含义 |
|---|---|---|
| `note_id` | 是 | 全案例唯一笔记 ID |
| `type` | 是 | `paper_card`、`section_summary`、`knowledge_point`、`task_answer`、`limitation`、`negative_result`、`method_condition`、`translation`、`verification` |
| `title` | 是 | 可独立检索的明确标题 |
| `content` | 是 | 字符串或字段化对象；保留条件、单位和限定语 |
| `claim_status` | 是 | `supported`、`inferred`、`uncertain`、`not_reported`、`conflicting` |
| `section_path` | 是 | 从顶层到当前层级的原文章节路径；无显式章节时使用已说明的功能单元 |
| `evidence_ids` | 是 | 支持该笔记的证据 ID 数组；直接事实、推断和冲突不得为空 |
| `aliases` | 否 | 缩写、全称、中英文与同义表述 |
| `tags` | 否 | 稳定、可复用的主题标签 |
| `answer_paths` | 否 | 精确答案条目路径数组，如 `main_findings[0]`、`result.value`；自动补齐顶层字段映射，不改变答案对象结构 |
| `canonical_key` | 知识点必填 | `主体｜关系｜客体｜关键条件`，用于同一来源范围内的语义去重；跨论文可复用但须分别保留证据 |
| `search_scope` | 未报告时必填 | 为判定未报告而检查的章节、附录和物理页范围 |
| `uncertainty_ids` | 否 | 关联 `result.uncertainties` |
| `human_review_required` | 否 | 图表、OCR、复杂公式或语义存疑时设为 `true` |

`paper_card` 推荐使用以下 `content` 子字段：`research_question`、`study_objects_or_data`、`methods_and_assumptions`、`main_findings`、`conclusions`、`limitations`、`negative_results`。没有信息的字段写“未报告”并配套检索范围，不猜测。

## 3. `evidence.jsonl`

每行一个证据对象，ID 为 `E0001`、`E0002`……。

| 字段 | 必填 | 含义 |
|---|---|---|
| `evidence_id` | 是 | 全案例唯一证据 ID |
| `source_id` | 是 | 对应 `result.sources` 和提取目录 |
| `locator.physical_page` | 是 | 从 PDF 首页起算的 1 基物理页码 |
| `locator.printed_page` | 否 | 作者/出版方印刷页码；未确认时为 `null` |
| `locator.kind` | 是 | `paragraph`、`heading`、`figure`、`table`、`equation`、`data_field`、`appendix`、`page`、`image` |
| `locator.section_path` | 是 | 证据所在原文章节路径 |
| `locator.block_id` | 推荐 | `extract_pdf.py` 生成的坐标块 ID |
| `locator.figure_table_equation_label` | 视类型 | 如 `Fig. 2`、`Table 1`、`Eq. (4)`，按原文 |
| `locator.bbox` | 可选 | 页面坐标 `[xMin,yMin,xMax,yMax]`，单位点 |
| `quote` | 通常必填 | 原文逐字片段；不得翻译或修补语法 |
| `excerpt_context` | 推荐 | 引文的上下文及其支持关系 |
| `visual_verified` | 纯视觉证据必填 | 只有实际查看渲染页面后才设 `true` |
| `supports` | 推荐 | 该证据支持的论断简述 |

## 4. `section_map.json`

- `sections[]`：`section_id`、可选 `source_id`、`title`、`section_path`、`start_physical_page`、`end_physical_page`、`source_block_id`、`summary_note_ids`。多来源材料建议始终填写 `source_id`。
- `page_label_map[]`：物理页区间与印刷页标签的已确认映射及其依据。
- `reading_order_notes[]`：双栏、跨页表格、公式或 OCR 的顺序修正与残余问题。

## 5. `answer_coverage.json`

- `items[].answer_path`：合同字段、数组索引或对象属性的明确路径。
- `field_note_ids`：从字段级 `field_notes` 继承的笔记链接。
- `direct_evidence_ids`：答案条目内直接携带的证据链接。
- `item_note_ids`：通过精确 `answer_paths` 挂到该条目的笔记。
- `field_evidence_ids`：对象答案根级携带、作用于整个字段的证据链接，不与条目级证据混淆。
- `linkage_granularity`：`item`、`field` 或 `none`；`field` 仍需逐条人工语义复核。
- `unresolved_answer_paths`：笔记声明但当前答案中不存在的条目路径；成功状态不允许存在。
- `semantic_review_required`：始终为 `true`，防止把机器链接检查误当作科学正确性证明。

## 6. `run_manifest.json`

记录实际 Python/工具版本、case/task 路径与哈希、来源哈希、命令、开始/结束时间、真实耗时和限制。未测量的值写 `null`，不得估算后冒充实测。平台记录的模型请求数和正式评测分数不由本 Skill 自行填报。
