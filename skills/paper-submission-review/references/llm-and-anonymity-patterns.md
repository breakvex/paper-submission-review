# LLM 写作严谨度与双盲/元数据清理指南

本文档为 `paper-submission-review` Skill 提供中英文**防御性弱结论识别对照**、**AI/Codex 残留特征词表**以及**安全去元数据操作命令**。

---

## 一、防御性弱结论排查（`LLM-01`）

LLM 辅助润色论文时，常为了“稳妥”在论点后追加逃避责任的弱结论，导致审稿人认为“作者自己都不信自己的实验/分析”。审查时需区分两种情况：

1. **应改写或删除的“空洞防御性套话”**：缺乏限定条件，纯粹削弱论断。
2. **应保留并精确化的“科学边界限定”**：明确指出在何种条件、数据集或假设下成立。

### 中文高频防御性/转折套话全表（`LLM-01` 重点排查）

除“直接弱化结论”的字眼外，LLM 还常成组输出“否定—转折—免责”句式，具体可归为以下 6 类：

| 类别 | 高频表达清单 | 问题诊断与改写策略 |
| :--- | :--- | :--- |
| **1. 弱化证明与说明效力** | `不能证明`、`并不能证明`、`不足以证明`、`不完全证明`、`无法证明`、`不证明`、`只能证明`、`不能说明`、`并不能说明`、`不足以说明`、`无法说明`、`只能说明` | 往往紧跟在实验结果后面“自我拆台”。若实验足以支撑，改用积极限定（“在 XX 设置下验证了……”）；若确有局限，写入专门讨论并给出机理原因。 |
| **2. 逃避判断与定论** | `不能确定`、`不能确认`、`不能断定`、`不能断言`、`不能认定`、`尚不能`、`不一定`、`不完全` | 在需要给出明确分析处含糊其辞。应替换为定量误差区间、统计显著性或具体适用边界。 |
| **3. 切断推论与等价关系** | `不意味着`、`并不意味着`、`不代表`、`并不代表`、`不等于`、`不等同于`、`不构成`、`不必然`、`不能推出`、`不能据此`、`不能视为`、`不能当作`、`不能把`、`不能简单` | 常见于“指标涨了，但并不意味着……”这类防御性甩锅。直接陈述**实测成立的结论**与**尚未验证的外推条件**即可。 |
| **4. 苛责单一证据 / 推脱责任** | `不能仅凭`、`不能只凭`、`不能仅靠`、`不能仅看`、`不能只看`、`不能做`、`不保证`、`不能保证`、`不能承诺`、`不是说` | 多用于人为叠甲（如“不能仅凭单一指标就认定……”）。若需要多指标佐证，直接呈现多指标结果，而非用免责句凑字数。 |
| **5. LLM 标志性纠偏转折句式** | `不是……而是……`、`并非……而是……`、`并不是`、`并非`、`并不`、`更准确地说` | LLM 最典型的“先立靶子再纠偏”模板腔（如“核心问题不是 X，而是 Y”、“更准确地说……”）。大部分场景删去前半句否定，**直接正面陈述 Y** 更紧凑有力。 |

> **防误报说明**：自动化脚本会直接扫描第 1–4 类明确的多字防御词组以及 `不是/并非……而是……`、`更准确地说` 等句式；对于 `不能`、`并非`、`并不是`、`并不` 这类两三字高频词，脚本仅在与 `证明/说明/代表/保证/确认/意味着` 等词组合时告警，其余语境（如“本方法不能处理遮挡”）需在语义审查时结合上下文判断是否属于防御性堆砌。

### 中英文对照改写示例

| 语种 | 常见防御性/弱化表达 | 问题诊断 | 建议修改方向 |
| :--- | :--- | :--- | :--- |
| **中文** | `不能证明` / `不足以证明` / `无法证明` | 在讨论中否定自身实验证据效力，显得结论无力。 | 改为具体机制或范围陈述：如“在 XX 数据集上的结果表明……；跨模态泛化尚需在 YY 场景进一步验证”。 |
| **中文** | `并不意味着` / `不代表` / `不等于` | 常见于“虽然提升了指标，但并不意味着……”，容易自相矛盾。 | 说明**实际测得的直接结论**以及**未验证的外推条件**。 |
| **中文** | `不能据此` / `不能仅凭` / `不能简单` | 空洞叠甲，且往往暗示论文自身指标选择不充分。 | 直接合并多维度指标或消融证据支撑论断，删除免责套话。 |
| **中文** | `不是 A，而是 B` / `更准确地说` | 典型 AI 辩证修辞模板，拉长句子且降低信息密度。 | 直接正面表述 B，仅在确有学术界常见误解需要澄清时保留对比。 |
| **中文** | `可能在一定程度上` / `或许可以` / `不一定` | 连续堆叠模糊副词，缺乏定量支撑。 | 用实验观测或消融结果替代（“使 XX 指标降低 1.4%，在……条件下尤为显著”）。 |
| **English** | `does not prove` / `cannot prove` / `insufficient to prove` | Overly defensive unless contrasting correlation vs. causality in an explicit limitation paragraph. | State precisely what the empirical evidence establishes and specify the remaining assumption. |
| **English** | `does not necessarily mean` / `does not imply` / `does not equate to` | Frequently weakens a takeaway right after presenting a result table. | Frame the exact scope: `"While X improves Y under setting S, generalization to Z remains untested."` |
| **English** | `cannot guarantee` / `might potentially` / `cannot be taken as` | Redundant double-hedging or disclaimers that undercut claims. | Replace with calibrated single qualifiers or concrete failure-mode analysis. |
| **English** | `merely suggests` / `to some extent` / `only shows that` | Vague filler that invites reviewers to question significance. | Quantify the effect size or specify the exact regime where the effect holds. |
| **English** | `beyond the scope of this work` | Acceptable for genuine future directions, **red flag** when used to excuse missing standard baselines or ablations. | Verify whether the omitted experiment is truly out-of-scope or actually required by reviewers. |

### 顺带排查的高频 AI 套话（建议视情况润色）
- 英文高频词：`delve into`, `testament to`, `rich tapestry`, `pivotal role`, `underscore the importance`, `meticulously designed`, `holistic framework`, `evolving landscape`, `in the realm of`, `it is worth noting that`（连续多段高频出现时尤需改写）。
- 结构性痕迹：连续多段以完全对称的 `Furthermore, ... Moreover, ... Additionally, ...` 开头，或大量非必要粗体短语列表。

---

## 二、AI / Codex / 审阅残留特征排查（`LLM-02`）

`audit_paper.py` 会扫描**正文 + LaTeX `%` 注释 + `.bib` + 代码 + PDF 元数据 + 压缩包**：

1. **工具与模型名称残留**：
   - `codex`, `openai`, `chatgpt`, `gpt-3`, `gpt-4`, `gpt-5`, `o1`, `o3`, `claude`, `anthropic`, `gemini`, `antigravity`, `copilot`, `cursor`, `windsurf`, `deepseek`, `qwen`, `kimi`, `llama`（若论文研究对象本身就是评测某个大模型，需人工区分“实验对象”与“源码注释/元数据残留”）。
2. **对话模板与占位符残留**：
   - `as an ai`, `language model`, `here is the revised`, `sure, i can`, `certainly!`, `feel free to`, `let me know if`, `TODO`, `FIXME`, `XXX`, `CHECKME`, `TBD`, `???`, `INSERT CITATION`, `INSERT FIGURE`。
3. **审改高亮与批注宏残留**：
   - `\textcolor{red}`, `\color{red}`, `\textcolor{blue}`, `\hl{`, `\sout{`, `\todo{`, `\note{`, `\comment{`, `\marginpar{`, `changes` / `todonotes` 宏包。
4. **PDF 与源文件元数据泄漏**：
   - PDF Info 字典：`Author`, `Creator`（如含用户名/特定构建脚本）、`Producer`, `Title`, `Subject`, `Keywords`。
   - PDF XMP XML 流：往往与 Info 字典不同步，**只改 `\hypersetup{pdfauthor={}}` 不一定清空 XMP 或第三方插图自带的 XMP**。
   - PDF Annotations：批注作者姓名、审改批注气泡、高亮注释。

---

## 三、双盲匿名常见盲区（`FMT-04`）

- **LaTeX 模板开关**：确认 `[review]` 已开启，`\iclrfinalcopy` / `\cvprfinalcopy` / `\eccvfinal` / `preprint` / `final` 未启用。
- **独立插图 PDF/PNG/SVG**：使用 Adobe Illustrator、Inkscape、Matplotlib、Draw.io、PowerPoint 导出的图可能携带系统用户名、文件路径或作者属性；Matplotlib 图例或标题可能意外写出内部项目代号。
- **自引措辞**：避免写 `"In our previous work [12], we proposed..."`，在双盲阶段应统一使用第三人称 `"Prior work [12] proposed..."`。
- **补充材料 ZIP**：压缩前务必剔除 `.git/`、`.github/`、`.vscode/`、`__pycache__/`、`.DS_Store`、`wandb/`、`mlruns/` 以及日志中含 `/home/<username>/` 或 `C:\Users\<username>\` 的运行路径。

---

## 四、安全清理元数据操作

### 1. 使用内置脚本清理 PDF（默认输出新文件，不直接覆盖原稿）

```powershell
python "<skill_dir>/scripts/clean_pdf_metadata.py" "paper.pdf" --output "paper_clean.pdf"
```

清理后再用 `audit_paper.py` 复检：

```powershell
python "<skill_dir>/scripts/audit_paper.py" "paper_clean.pdf"
```

### 2. 若系统装有 `exiftool` / `qpdf` 时的补充核验

- 检查图片/PDF 元信息：`exiftool figure.png` 或 `pdfinfo paper_clean.pdf`
- 剥离 PNG 文本元块时，可配合 `--strip-png` 参数或在重新导出时关闭 ICC/注释/作者信息写入。
