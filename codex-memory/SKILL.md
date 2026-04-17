---
name: codex-memory
description: 面向多轮会话的持久化记忆技能，用于记录用户偏好、项目约束、环境配置、纠错经验、可复用流程和长期事实，并在新任务开始前按需检索和加载相关记忆。除闲聊、纯一次性小问答、翻译或简单复述外，默认在绝大多数实际任务开始时自动使用，包括编码、改代码、读写文件、分析数据、制定方案、生成文档、排查问题、延续项目上下文、接收用户新偏好或纠错、以及任务结束需要沉淀经验时。对所有 agent 都应优先作为启动前的记忆准备层使用，不要求用户显式提及。
---

# Codex Memory

## 概述

使用这个技能，把反复出现的信息沉淀成可复用记忆，而不是每次重新摸索。记忆条目保持人类可读，索引由脚本自动重建，并且始终只加载和当前任务相关的内容。

默认策略：除明显不需要长期记忆的极小请求外，不等待用户手动提 `$codex-memory`，而是在进入实质工作前自动使用本技能准备记忆摘要。

## 标准工作流

1. 任务开始前，先根据用户请求生成压缩记忆摘要：

```powershell
python .\scripts\memory_cli.py prepare --task "<当前用户请求>"
```

2. 只读取 `prepare` 或 `recommend` 命中的少量记忆，不要默认通读整个 `memory/`。

3. 完成任务后，判断这次会话是否产生了值得长期保存的信息：
- 用户明确要求记住的内容
- 稳定的偏好、习惯、配置
- 项目级约束和固定决策
- 可复用流程
- 会影响后续行为的纠错结论

4. 如果有，立即写入记忆；如果没有，不强行记录。
5. 如果本次任务信息较多，先用 `reflect` 自动提炼候选记忆，再决定是否写入。

## 写入新记忆

新增长期记忆时使用 `add`：

```powershell
python .\scripts\memory_cli.py add `
  --kind preference `
  --category user-preferences `
  --title "记忆系统保存在仓库内" `
  --summary "当前项目要求把记忆技能和记忆数据都放在仓库目录中，而不是全局目录。" `
  --details "用户明确指定项目目录为 C:\\files\\codes\\myprojects\\codex-mem，并要求在该目录内实现。"
```

任务结束后批量提炼时使用 `reflect`：

```powershell
python .\scripts\memory_cli.py reflect `
  --task "本次做了什么" `
  --notes "偏好：以后全部使用中文；纠错：不要把 skill 写到全局目录；流程：开始前先 recommend" `
  --write `
  --save-report
```

## 纠错与自我修正

旧记忆被新规则替代时，不要直接删除，使用 `supersede`：

```powershell
python .\scripts\memory_cli.py supersede `
  --old-id "<旧记忆ID>" `
  --title "更新后的规则" `
  --summary "新的规则摘要" `
  --details "说明为什么旧规则失效，以及以后应遵循的新行为。"
```

这样可以保留演化历史，减少重复犯错。

## 按需加载

- 已知关键词时，使用 `search`
- 面向新任务做预加载时，优先使用 `prepare`
- 只想看路径和匹配分数时，使用 `recommend`
- 分类不够时，允许创建新分类，并让脚本自动加入索引

常用命令：

```powershell
python .\scripts\memory_cli.py search --query "代码风格"
python .\scripts\memory_cli.py prepare --task "当前任务"
python .\scripts\memory_cli.py search --category corrections --limit 5
python .\scripts\memory_cli.py reflect --task "..." --notes "..." --write
python .\scripts\memory_cli.py audit --save-report
python .\scripts\memory_cli.py compress --write
python .\scripts\memory_cli.py categories
python .\scripts\memory_cli.py repair
python .\scripts\memory_cli.py reindex
```

## 分类扩展规则

- 默认优先使用已有分类
- 如果已有分类会导致检索噪声过大，或无法准确表达新的长期知识，再创建新分类
- 新分类创建后，必须带上简短描述、关键词和加载提示
- 结构漂移或手工修改后，运行 `repair` 或 `reindex`

## 额外参考

按需阅读，不要默认全部加载：

- 修改存储结构、元数据字段或索引逻辑时，读取 `references/schema.md`
- 判断信息是否该晋升、归档、替代或拆分类时，读取 `references/maintenance.md`
- 需要理解会话反思与质量巡检的用途时，优先看上面的 `reflect` 和 `audit` 命令示例

## 判断标准

只有当一条信息能在未来节省时间、避免重复犯错、保存用户意图，或者稳定影响后续任务时，才值得写入长期记忆。保持摘要短、触发词明确、内容可复用。
