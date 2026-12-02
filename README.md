# Evidence-Grounded Literature Notes

面向真实科学论文阅读任务的 Agent Skill。目标是先完整回答案例合同，再生成与论文章节对齐、字段完整、逐条回链原文且可检索复用的结构化笔记。

## 核心改进

- **合同优先**：保留 `case_id`、全部必填字段和实际提供的可选字段，支持列表、字段映射、本地 `$ref`、`allOf` 及常见 JSON Schema 约束；轻量中期检查点先保存当前最佳答案，完整渲染和校验只在最终执行一次。
- **答案逐条覆盖**：每个答案字段必须通过 `field_notes` 或嵌套 `evidence_ids` 回链；可选 `answer_paths` 将笔记精确挂到数组项/对象子项；`answer_coverage.json` 区分条目证据、条目笔记、字段级证据和无链接，并把语义复核留给人工。
- **细粒度证据**：引文同时匹配物理页与坐标块；跨块文本必须拆分。冲突需两个独立锚点，未报告需检索范围，OCR 笔记需人工复核标记。
- **有界执行**：PDF 原生解析先落盘；OCR 默认关闭，可按页启用，并受页数、单命令和全局时限约束，每完成一页即保存。
- **事务写入与恢复**：恢复和最终校验核对 case、任务与来源哈希，输入变化不会被静默复用；单条笔记及证据经锚点核验后统一提交，普通写入异常会回滚。
- **诚实降级**：缺料、加密、扫描页、预算耗尽均可形成结构合规的 `partial`/`blocked` 结果，不强迫伪装成功。
- **真实对照**：对照工具拒绝未通过最终校验或输入哈希不同的运行，不虚构 Benchmark 或人工质量分。

## 依赖

- Python 3.10+，脚本仅使用标准库；
- Poppler：`pdftotext`、`pdfinfo`、`pdftoppm`；
- 可选 Tesseract OCR，语言包取决于实际安装；
- 无网络服务、私有文件或未说明的手工依赖。

评测时将整个目录安装为 `/skills/weekly-skill`。本地使用时可把命令中的该路径替换为实际目录。

## 最小流程

```bash
python /skills/weekly-skill/scripts/scaffold_case.py \
  --case /input/case.json --task /input/task.md \
  --input-dir /input --output /app/output --work /app/work

python /skills/weekly-skill/scripts/extract_pdf.py /input/实际论文.pdf \
  --doc-id S001 --output /app/work/extracted/S001 \
  --work /app/work --ocr never --deadline-seconds 240

python /skills/weekly-skill/scripts/search_source.py "关键词" \
  --extracted /app/work/extracted/S001
```

阅读真实页文本后，用一个 JSON 文件描述笔记及其逐字证据，并事务式登记：

```bash
python /skills/weekly-skill/scripts/record_note.py \
  --case /input/case.json --output /app/output \
  --input /app/work/note.json --extracted /app/work/extracted/S001
```

中期可用 `save_answers.py` 轻量保存当前最佳答案；完成全部合同答案和 `section_map.json` 后，再执行一次完整最终化：

```bash
python /skills/weekly-skill/scripts/save_answers.py \
  --case /input/case.json --output /app/output --answers /app/work/answers.json

python /skills/weekly-skill/scripts/finalize_case.py \
  --case /input/case.json --output /app/output \
  --answers /app/work/answers.json --status success \
  --extracted /app/work/extracted/S001
```

部分完成、无法判断或缺料时使用相应非成功状态。`--final` 校验允许这些诚实状态；`--require-success` 才额外要求完整、已回链的答案。

完整工作流见 [SKILL.md](SKILL.md)。[references/minimal_example.md](references/minimal_example.md) 中的材料与结果均为明确标记的虚构接口演示，不是正式案例答案。

## 文件说明

| 文件 | 用途 |
|---|---|
| `SKILL.md` | 触发条件、合同优先工作流、时间预算、异常处理和完成定义 |
| `scripts/common.py` | 合同解析、类型检查、哈希、多文件异常回滚及审计字段工具 |
| `scripts/scaffold_case.py` | 初始化/恢复输出，发现材料并保留全部合同字段 |
| `scripts/extract_pdf.py` | 页文本、坐标块、标题候选和有界 OCR |
| `scripts/extract_text.py` | 将 UTF-8 文本材料适配为同一证据布局 |
| `scripts/search_source.py` | 在写笔记前检索原文块并取得准确块 ID |
| `scripts/read_source.py` | 按页/块读取相邻上下文，并限制输出字符预算 |
| `scripts/prepare_sections.py` | 从真实标题候选生成须人工确认的章节映射草稿 |
| `scripts/save_answers.py` | 轻量保存中期合同答案，不执行完整渲染或校验 |
| `scripts/coverage_report.py` | 生成逐答案条目的链接粒度与人工复核清单 |
| `scripts/record_note.py` | 事务式登记笔记与证据，立即核验引文并建立答案映射 |
| `scripts/render_notes.py` | 确定性生成可读 Markdown 与证据登记表 |
| `scripts/search_notes.py` | 按关键词、类型、章节和状态检索笔记及证据 |
| `scripts/finalize_case.py` | 合并合同答案、记录实测时间、渲染并最终校验 |
| `scripts/validate_output.py` | 动态合同、Schema、证据、来源、状态和文档新鲜度校验 |
| `scripts/compare_outputs.py` | 比较两个输入一致且最终校验通过的真实运行 |
| `scripts/self_test.py` | 无外部依赖的虚构回归案例，覆盖合同、提取、证据、最终化、对照和异常 |
| `scripts/preflight.py` | 不提交地检查语法、资源限制、文档入口、GitHub 路径和预置输出禁用 |
| `schemas/` | 结果、笔记和证据的 JSON Schema；动态合同由校验器处理 |
| `references/` | 字段字典、证据规范、分任务方法、质量复核和接口示例 |

## 输出与状态

`result.json` 的原始合同字段始终位于顶层。审计元数据通常也在顶层；若合同声明了同名字段（如 `status`），则审计值保存在 `run_metadata`，避免覆盖原合同字段；若合同本身声明 `run_metadata`，审计值改存 `_literature_audit`。`field_notes` 记录答案字段到笔记 ID 的映射。

结构化主记录为 `notes.jsonl` 和 `evidence.jsonl`；`notes.md` 是答案优先的确定性可读快照；`answer_coverage.json` 展开答案条目并区分 `item`、`field` 和 `none` 链接粒度。`validation_report.json` 检查主记录、可读文档和覆盖图的新鲜度，区分机器检查与人工检查，不把引文匹配当作语义正确性的证明。

## 适用范围与限制

适用于科学 PDF 及 UTF-8 文本材料的章节总结、论文卡片、知识点提取、原文问答、翻译、参数提取和复核记录。复杂排版、公式密集、图像承载核心结论或扫描材料需要额外视觉复核。OCR 可能误识别上下标、希腊字母、负号、表格列和科学计数法。

跨论文综合、外部事实核验和计算复现只有在任务明确授权且实际执行后才能写入。未测量值保持 `null`，不估算冒充实测。

## 验证与维护

当前版本：`5.1.0`。运行 `python /skills/weekly-skill/scripts/self_test.py` 可执行无外部依赖的合成回归。开发自测覆盖动态合同、组合 Schema、可选字段、输入变化、字段名冲突、缺料、答案覆盖图、错误锚点、视觉冲突、OCR、超时、非法 JSONL、事务恢复与最终化；这些是合成样例的功能测试，不是正式 Benchmark 成绩，也不预测平台得分。

修改后运行 `python /skills/weekly-skill/scripts/preflight.py --run-tests`，再执行真实 PDF 端到端回归并同步更新 SKILL、字段字典与示例。Preflight 不提交文件。不得纳入正式测试答案、隐藏案例、平台白板或预制 `result.json`/`notes.jsonl` 输出。

`GITHUB_URL.txt` 仅包含[本题独立公开目录](https://github.com/qouding/my-one/tree/main/product-arena-06-6d8cf72b)。运行工作流不访问该仓库。
