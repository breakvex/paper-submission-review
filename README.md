# paper-submission-review

学术论文写作与投稿前全维度审查 Skill（支持 Antigravity / Claude Code / Codex / Cursor / Windsurf 等主流 Agent）。

覆盖 **6 大维度、25 项硬核检查**，内置只读自动化审计脚本（支持 `.tex` / `.bib` / `.pdf` / `.md` / 图片 / 补充材料 `.zip`）与 PDF 元数据安全清理工具。

---

## 一句话让你的 Agent 用起来

把下面这句话直接发给你的 AI Agent（Antigravity / Claude Code / Codex / Cursor 等）：

> **中文：**  
> `请帮我从 https://github.com/breakvex/paper-submission-review 安装 paper-submission-review 这个 skill（如环境缺少 pymupdf 请一并安装），安装完成后帮我全面审查当前目录的论文。`

> **English:**  
> `Install the paper-submission-review skill from https://github.com/breakvex/paper-submission-review (and install pymupdf if missing), then review the paper in the current workspace.`

---

## Agent / 开发者安装方式

> **给 Agent 的安装指引（When asked to install this skill）：**  
> 1. 优先尝试通用 CLI：`npx skills add breakvex/paper-submission-review -g`；若环境无 Node/`npx` 或需要针对特定 Agent 安装，请按下方目录结构直接克隆或复制 `skills/paper-submission-review/`。  
> 2. 源码、`.bib`、图片与 `.zip` 检查仅需 Python 3 标准库；如需深度解析/渲染 PDF，请安装 `pip install -r requirements.txt`（即 `pymupdf`）。

### 方式一：通用一键安装（推荐）

适用于 Claude Code、Codex、Cursor、Windsurf、Antigravity、GitHub Copilot 等支持 [Agent Skills](https://skills.sh/) 标准的工具：

```bash
npx skills add breakvex/paper-submission-review -g
pip install pymupdf
```

### 方式二：按 Agent 手动 / 脚本安装

- **Antigravity（作为全局 Plugin 安装，推荐）**：
  ```bash
  git clone https://github.com/breakvex/paper-submission-review.git ~/.gemini/config/plugins/paper-submission-review
  pip install -r ~/.gemini/config/plugins/paper-submission-review/requirements.txt
  ```
  或仅复制 Skill 到全局目录 `~/.gemini/config/skills/paper-submission-review/`（或项目根目录 `.agents/skills/paper-submission-review/`）。
- **Antigravity CLI（若已安装 `agy`）**：
  ```bash
  git clone https://github.com/breakvex/paper-submission-review.git
  agy plugin validate --strict ./paper-submission-review
  agy plugin install ./paper-submission-review
  ```
- **Claude Code**：将 `skills/paper-submission-review` 复制到 `~/.claude/skills/paper-submission-review/`（或项目 `.claude/skills/paper-submission-review/`）。
- **Codex / 通用 `.agents` 规范**：复制到 `~/.agents/skills/paper-submission-review/`（或项目 `.agents/skills/paper-submission-review/`）。
- **Cursor**：复制到项目 `.cursor/skills/paper-submission-review/`。

---

## 审查内容（6 大维度）

| 维度 | 核心审查点 |
| :--- | :--- |
| **1. 文字符号一致性 (`TXT`)** | 全文术语统一；公式符号/变量定义/字体样式一致（自动识别 `\mathbf` / `\bm` / 裸符号混用）；模型/数据集/基线专有名称大小写与连字符变体聚类排查。 |
| **2. 引用与交叉引用 (`CIT`)** | 联网核验参考文献真实性（防幻觉引用）；BibTeX 必填字段、重复标题/DOI、未保护缩写、`--`/`-` 统一性；`\label`/`\ref` 对应关系、硬编码编号排查、`Figure`/`Fig.` 混用；PDF 首引页与图表所在页距离检查。 |
| **3. 数据与图表表达 (`DAT`)** | 指标升降差值与正负方向（`↑`/`↓`）重算；LaTeX 表格同列小数精度统一性扫描；正文/表格/曲线三处数值一致；实验超参准确与异常值排查；PDF 渲染目检坐标轴标签、物理单位、图例与误差棒。 |
| **4. 投稿网站核对 (`SUB`)** | 投稿系统标题/摘要与 PDF 逐字一致；全文/附录/补充材料截止时间（含 AoE 时区）；作者顺序、共一/通讯标记与邮箱核对。 |
| **5. 排版格式与双盲匿名 (`FMT`)** | 页数上限与参考文献计页规则；LLM 使用声明与代码仓库链接合规性；**全链路双盲排查**（LaTeX 开关/注释/URL/路径、PDF Info/XMP/批注、PNG/JPEG/SVG 内嵌元信息、补充材料 `.zip` 隐藏 `.git`/`.DS_Store`）；表注上方/图注下方检查；矢量图优先与有效 DPI 检查。 |
| **6. LLM 写作严谨度与洁癖 (`LLM`)** | 排查中英文防御性弱结论与 AI 辩证模板腔（如 `不能证明`、`不足以证明`、`不能据此`、`不意味着`、`不代表`、`不等于`、`更准确地说`、`不是……而是……`、`does not prove`、`does not necessarily mean` 等）；深度清理 `codex` / `chatgpt` / `claude` / `gemini` / `TODO` / 高亮宏及文件元数据。 |

---

## 独立命令行用法（不通过 Agent 也可直接运行）

### 1. 论文自动化体检

```bash
python skills/paper-submission-review/scripts/audit_paper.py ./your_paper_dir \
  --anonymity-terms "Author Name,Lab Name,University" \
  --render-dir ./rendered_pages
```

常用参数：
- `--anonymity-terms`：自定义需要拦截的作者、实验室、学校或账号关键词（逗号分隔）。
- `--render-dir`：将含图表的 PDF 页面渲染为 PNG，便于视觉检查坐标轴、单位、图例与排版。
- `--format json`：输出结构化 JSON 报告。

### 2. 安全清理 PDF 元数据

默认另存为 `*_clean.pdf`，不会覆盖原文件：

```bash
python skills/paper-submission-review/scripts/clean_pdf_metadata.py paper.pdf --output paper_clean.pdf
```

---

## 仓库结构

```text
paper-submission-review/
├── README.md
├── LICENSE
├── requirements.txt
├── plugin.json
├── .claude-plugin/plugin.json
└── skills/paper-submission-review/
    ├── SKILL.md
    ├── references/
    │   ├── checklist-full.md
    │   └── llm-and-anonymity-patterns.md
    └── scripts/
        ├── audit_paper.py
        └── clean_pdf_metadata.py
```

## License

MIT
