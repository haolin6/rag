# 知识切分 v2 - 2026-05-22

## 结论

项目原来的知识库是人工维护的 `chunks_v1.jsonl`。它可以支撑教学演示，但不能说成生产级自动 RAG 导入流水线。

本轮新增了一个低风险的“按章节切分”工具：

- 输入：本地 `.md` 或 `.txt` 原始文档目录。
- 输出：兼容现有加载器的 JSONL 知识片段文件。
- 保留字段：`chunk_id`、`domain`、`title`、`source`、`content`、`tags`。
- 新增元数据：`doc_id`、`section`、`chunk_version`。

## 使用方式

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\build_knowledge_chunks.py `
  --input-dir data\raw_knowledge\studentaid `
  --domain studentaid `
  --output-path data\knowledge\studentaid\chunks_v2.jsonl `
  --source-prefix https://example.source/studentaid `
  --max-chars 1400 `
  --overlap-chars 160 `
  --chunk-version v2
```

## 冒烟测试

使用 `.tmp\knowledge_chunk_smoke\sample.md` 做临时测试：

- 生成 3 个知识片段。
- 一级 Markdown 标题被识别为章节。
- 生成文件能被现有 `load_knowledge_chunks` 读取。
- 已处理 Windows/PowerShell 常见的 UTF-8 BOM 问题，读取编码使用 `utf-8-sig`。

## 面试可用说法

可以说：

> 之前知识库是人工精选片段，适合教学演示，但不是完整导入流水线。我补了一个按章节切分工具，可以从 Markdown 或 TXT 原文生成带 `doc_id`、`section`、`chunk_version` 的 `chunks_v2`。它还没有自动替换线上知识库；正确做法是先生成 v2，再跑检索评测和引用支持率对比，确认 v2 比 v1 更好之后再切默认。

## 当前边界

- 当前没有真实官网爬虫。
- 当前没有向量数据库。
- 当前只是从本地文件到 JSONL 知识片段的自动切分工具。
- 是否切换到 `chunks_v2` 必须以检索评测和人工抽查为准。
