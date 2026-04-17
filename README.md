# codex-mem

一个面向 Codex 的持久化记忆项目，用来把用户偏好、项目约束、纠错经验和可复用流程沉淀为可检索、可压缩、可演化的长期记忆。

## 项目目标

- 让 Codex 在多轮会话之间保留稳定记忆
- 按任务按需加载相关记忆，减少无效上下文
- 支持纠错替代、反思沉淀、质量巡检和内容压缩
- 作为全局 skill 对所有 agent 生效

## 目录结构

```text
codex-mem/
├─ README.md
└─ codex-memory/
   ├─ SKILL.md
   ├─ agents/
   ├─ memory/
   ├─ references/
   └─ scripts/
```

说明：

- `codex-memory/SKILL.md`：技能说明和工作流
- `codex-memory/scripts/memory_cli.py`：记忆系统命令行入口
- `codex-memory/memory/entries/`：实际记忆条目
- `codex-memory/memory/index.json`：检索索引
- `codex-memory/references/`：结构与维护规则

## 常用命令

在项目根目录运行：

```powershell
python .\codex-memory\scripts\memory_cli.py prepare --task "当前任务"
python .\codex-memory\scripts\memory_cli.py search --query "关键词"
python .\codex-memory\scripts\memory_cli.py add --title "标题" --summary "摘要" --details "细节"
python .\codex-memory\scripts\memory_cli.py reflect --task "本次任务" --notes "偏好：...；纠错：...；流程：..." --write
python .\codex-memory\scripts\memory_cli.py audit --save-report
python .\codex-memory\scripts\memory_cli.py compress --write
```

## 当前工作方式

- 新任务开始前优先用 `prepare` 生成压缩记忆摘要
- 执行任务时遵循已命中的用户偏好和项目约束
- 任务结束后用 `reflect` 提炼新经验
- 定期用 `audit` 和 `compress` 维护记忆质量

## 全局生效

当前 skill 已通过全局目录链接生效：

```text
C:\Users\jingm\.codex\skills\codex-memory
```

该路径指向本仓库内的 `codex-memory`，因此只维护这一份源码和记忆数据即可。

## 相关文件

- [技能说明](./codex-memory/SKILL.md)
- [结构说明](./codex-memory/references/schema.md)
- [维护规则](./codex-memory/references/maintenance.md)
