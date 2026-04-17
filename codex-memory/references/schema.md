# 记忆结构说明

## 目标

记忆条目以 Markdown 作为事实源，方便人直接读和改；`memory/index.json` 只是派生索引，可以随时重建。

## 目录结构

```text
memory/
  categories.json
  index.json
  reports/
  entries/
    <分类名>/
      <记忆ID>.md
```

## 条目格式

每条记忆都是一个 Markdown 文件，开头使用 JSON frontmatter：

```md
---
{
  "id": "20260414-memory-in-repo",
  "title": "记忆系统保存在仓库内",
  "kind": "preference",
  "category": "user-preferences",
  "scope": "project",
  "importance": "high",
  "status": "active",
  "summary": "当前项目要求把记忆技能和记忆数据都放在仓库目录中。",
  "tags": ["memory", "repo"],
  "triggers": ["项目目录", "skill路径"],
  "source": "user",
  "supersedes": [],
  "replaced_by": [],
  "created_at": "2026-04-14T00:00:00Z",
  "updated_at": "2026-04-14T00:00:00Z"
}
---
# 记忆系统保存在仓库内

## Summary
当前项目要求把记忆技能和记忆数据都放在仓库目录中。

## Details
用户明确指定项目目录为 C:\files\codes\myprojects\codex-mem，并要求在该目录内实现。
```

## 核心字段

- `id`：唯一标识
- `title`：记忆标题
- `kind`：记忆类型，例如 `preference`、`correction`、`workflow`、`fact`、`workspace`
- `category`：分类名，也是所属目录
- `scope`：通常为 `user`、`project` 或 `task`
- `importance`：`low`、`medium`、`high`、`critical`
- `status`：`active`、`tentative`、`superseded`、`archived`
- `summary`：用于检索和快速理解的短摘要
- `tags`：简短标签
- `triggers`：触发加载的词或短语
- `source`：信息来源，例如 `user`
- `supersedes`：本条替代了哪些旧记忆
- `replaced_by`：哪些新记忆替代了本条
- `created_at` / `updated_at`：UTC 时间

## 分类注册表

`memory/categories.json` 保存每个分类的：

- 分类说明
- 检索关键词
- 加载提示
- 创建和更新时间

如果出现了新分类，必须注册进去，不能只靠目录名隐式存在。`memory_cli.py` 会在 `add`、`repair`、`reindex` 时自动补齐。

## 索引规则

`memory/index.json` 是检索缓存。以下情况应重建：

- 手工新增或修改了记忆文件
- 新增或重命名了分类
- 执行了 `supersede`
- 发现结构异常或路径不一致

使用：

```powershell
python .\scripts\memory_cli.py reindex
```

## 报告目录

`memory/reports/` 用来保存：

- `reflect` 生成的会话反思报告
- `audit` 生成的质量巡检报告

这些报告不是记忆事实源，但有助于回顾系统是如何持续演化的。
