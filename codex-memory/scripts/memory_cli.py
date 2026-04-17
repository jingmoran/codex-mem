#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


VERSION = 1
ROOT_DIR = Path(__file__).resolve().parent.parent
MEMORY_DIR = ROOT_DIR / "memory"
ENTRY_DIR = MEMORY_DIR / "entries"
REPORT_DIR = MEMORY_DIR / "reports"
INDEX_PATH = MEMORY_DIR / "index.json"
CATEGORIES_PATH = MEMORY_DIR / "categories.json"

DEFAULT_CATEGORIES = {
    "user-preferences": {
        "description": "用户稳定偏好、习惯和风格要求。",
        "keywords": ["偏好", "习惯", "风格", "preference", "style"],
        "load_hint": "任务依赖用户习惯、表达方式或执行偏好时加载。",
    },
    "environment": {
        "description": "工作区路径、本地工具、运行环境和系统约束。",
        "keywords": ["环境", "目录", "路径", "workspace", "tooling"],
        "load_hint": "涉及路径、本地配置或环境约束时加载。",
    },
    "project-context": {
        "description": "项目级约束、约定、长期决策和仓库上下文。",
        "keywords": ["项目", "仓库", "约束", "repo", "project"],
        "load_hint": "任务明确落在某个项目或仓库内时加载。",
    },
    "workflows": {
        "description": "可复用流程、清单和标准执行套路。",
        "keywords": ["流程", "步骤", "清单", "workflow", "process"],
        "load_hint": "任务遵循固定步骤或可复用流程时加载。",
    },
    "corrections": {
        "description": "纠错结论、历史失误和防回归经验。",
        "keywords": ["纠错", "错误", "教训", "correction", "lesson"],
        "load_hint": "相似任务过去出现过错误或用户纠正时加载。",
    },
    "facts": {
        "description": "稳定事实、术语和背景知识。",
        "keywords": ["事实", "术语", "背景", "fact", "glossary"],
        "load_hint": "任务需要稳定背景知识或术语解释时加载。",
    },
    "prompts": {
        "description": "可复用提示词片段、消息模板和写作套路。",
        "keywords": ["提示词", "模板", "片段", "prompt", "template"],
        "load_hint": "任务适合复用提示模板或固定消息结构时加载。",
    },
    "temporary": {
        "description": "临时工作记忆，可后续晋升或归档。",
        "keywords": ["临时", "草稿", "便签", "temporary", "scratch"],
        "load_hint": "只有当前任务明确依赖最近短期上下文时才加载。",
    },
}

KIND_TO_CATEGORY = {
    "preference": "user-preferences",
    "habit": "user-preferences",
    "style": "user-preferences",
    "workspace": "environment",
    "config": "environment",
    "environment": "environment",
    "project": "project-context",
    "decision": "project-context",
    "workflow": "workflows",
    "process": "workflows",
    "checklist": "workflows",
    "correction": "corrections",
    "lesson": "corrections",
    "mistake": "corrections",
    "fact": "facts",
    "glossary": "facts",
    "prompt": "prompts",
    "snippet": "prompts",
    "temporary": "temporary",
}

STATUS_CHOICES = {"active", "tentative", "superseded", "archived"}
IMPORTANCE_CHOICES = {"low", "medium", "high", "critical"}
SCOPE_CHOICES = {"user", "project", "task"}
STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "that",
    "this",
    "from",
    "into",
    "have",
    "has",
    "should",
    "will",
    "then",
    "than",
    "当前",
    "这个",
    "那个",
    "需要",
    "可以",
    "以及",
    "进行",
    "相关",
    "要求",
    "使用",
    "继续",
    "全部",
    "然后",
    "因为",
    "已经",
    "以后",
    "现在",
    "我们",
}
SUMMARY_LIMIT = 36
TITLE_LIMIT = 24
DETAIL_LIMIT = 120
TAG_LIMIT = 3
TRIGGER_LIMIT = 3


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "-", value.strip().lower())
    slug = re.sub(r"-{2,}", "-", slug).strip("-")
    return slug or "memory"


def split_csv(value: str | None) -> list[str]:
    if not value:
        return []
    parts = re.split(r"[,，\n]+", value)
    return [part.strip() for part in parts if part.strip()]


def uniq(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result


def tokenize(text: str) -> list[str]:
    parts = re.split(r"[^a-z0-9\u4e00-\u9fff]+", text.lower())
    tokens: list[str] = []
    for part in parts:
        if not part:
            continue
        if re.search(r"[\u4e00-\u9fff]", part):
            tokens.append(part)
            max_window = min(4, len(part))
            for window in range(2, max_window + 1):
                for start in range(0, len(part) - window + 1):
                    tokens.append(part[start : start + window])
        elif len(part) > 1:
            tokens.append(part)
    return uniq(tokens)


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def default_categories_payload() -> dict[str, Any]:
    timestamp = now_utc()
    return {
        "version": VERSION,
        "updated_at": timestamp,
        "categories": {
            name: {
                **meta,
                "created_at": timestamp,
                "updated_at": timestamp,
            }
            for name, meta in DEFAULT_CATEGORIES.items()
        },
    }


def default_index_payload() -> dict[str, Any]:
    return {
        "version": VERSION,
        "updated_at": now_utc(),
        "entries": [],
    }


def ensure_store() -> None:
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    ENTRY_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    if not CATEGORIES_PATH.exists():
        write_json(CATEGORIES_PATH, default_categories_payload())

    if not INDEX_PATH.exists():
        write_json(INDEX_PATH, default_index_payload())

    categories = read_json(CATEGORIES_PATH, default_categories_payload())
    changed = False
    for name, meta in DEFAULT_CATEGORIES.items():
        if name not in categories["categories"]:
            categories["categories"][name] = {
                **meta,
                "created_at": now_utc(),
                "updated_at": now_utc(),
            }
            changed = True
        (ENTRY_DIR / name).mkdir(parents=True, exist_ok=True)

    if changed:
        categories["updated_at"] = now_utc()
        write_json(CATEGORIES_PATH, categories)


def load_categories() -> dict[str, Any]:
    ensure_store()
    return read_json(CATEGORIES_PATH, default_categories_payload())


def register_category(name: str, description: str = "", keywords: list[str] | None = None, load_hint: str = "") -> str:
    category = slugify(name)
    categories = load_categories()
    if category not in categories["categories"]:
        categories["categories"][category] = {
            "description": description or f"{category} 分类由脚本自动创建。",
            "keywords": uniq((keywords or []) + [category]),
            "load_hint": load_hint or f"任务明显与 {category} 相关时加载。",
            "created_at": now_utc(),
            "updated_at": now_utc(),
        }
        categories["updated_at"] = now_utc()
        write_json(CATEGORIES_PATH, categories)
    (ENTRY_DIR / category).mkdir(parents=True, exist_ok=True)
    return category


def infer_category(kind: str, title: str, tags: list[str], triggers: list[str]) -> str:
    if kind in KIND_TO_CATEGORY:
        return KIND_TO_CATEGORY[kind]

    haystack = " ".join([kind, title, *tags, *triggers]).lower()
    best_name = "temporary"
    best_score = 0
    for name, meta in load_categories()["categories"].items():
        score = 0
        for keyword in meta.get("keywords", []):
            key = keyword.lower()
            if key and key in haystack:
                score += 2 if len(key) > 2 else 1
        if score > best_score:
            best_name = name
            best_score = score
    return best_name


def split_entry(text: str) -> tuple[dict[str, Any], str]:
    match = re.match(r"^\ufeff?---\r?\n(.*?)\r?\n---\r?\n(.*)$", text, re.DOTALL)
    if not match:
        raise ValueError("记忆文件缺少 JSON frontmatter。")
    meta = json.loads(match.group(1))
    body = match.group(2)
    return meta, body


def extract_details(body: str) -> str:
    match = re.search(r"## Details\r?\n(.*?)(?:\r?\n## |\Z)", body, re.DOTALL)
    if match:
        return match.group(1).strip()
    return body.strip()


def render_entry(meta: dict[str, Any], details: str) -> str:
    applies = "\n".join(f"- {item}" for item in meta.get("triggers", [])) or "- 满足相同触发条件时复用。"
    evidence = [
        f"- 来源：{meta.get('source', 'manual')}",
        f"- 作用域：{meta.get('scope', 'user')}",
        f"- 重要性：{meta.get('importance', 'medium')}",
    ]
    if meta.get("supersedes"):
        evidence.append(f"- 替代旧记忆：{', '.join(meta['supersedes'])}")
    if meta.get("replaced_by"):
        evidence.append(f"- 已被替代：{', '.join(meta['replaced_by'])}")

    return (
        "---\n"
        f"{json.dumps(meta, ensure_ascii=False, indent=2)}\n"
        "---\n"
        f"# {meta['title']}\n\n"
        "## Summary\n"
        f"{meta['summary']}\n\n"
        "## Details\n"
        f"{details.strip() or '暂无补充细节。'}\n\n"
        "## Applies When\n"
        f"{applies}\n\n"
        "## Evidence\n"
        f"{chr(10).join(evidence)}\n"
    )


def write_entry(path: Path, meta: dict[str, Any], details: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_entry(meta, details), encoding="utf-8")


def load_entry(path: Path) -> tuple[dict[str, Any], str]:
    return split_entry(path.read_text(encoding="utf-8"))


def compose_entry_meta(
    *,
    title: str,
    summary: str,
    details: str,
    kind: str = "fact",
    category: str | None = None,
    category_description: str = "",
    tags: list[str] | None = None,
    triggers: list[str] | None = None,
    source: str = "manual",
    scope: str = "user",
    importance: str = "medium",
    status: str = "active",
    slug: str | None = None,
    supersedes: list[str] | None = None,
    entry_id: str | None = None,
) -> tuple[dict[str, Any], str]:
    clean_title = compact_text(strip_noise_phrases(title), TITLE_LIMIT)
    clean_summary = compress_summary(summary, fallback=clean_title)
    clean_tags = compress_terms(tags or [], fallback_text=f"{clean_title} {clean_summary}", limit=TAG_LIMIT)
    clean_triggers = compress_terms(triggers or [], fallback_text=f"{clean_title} {clean_summary}", limit=TRIGGER_LIMIT)
    normalized_kind = slugify(kind)
    normalized_category = register_category(
        category or infer_category(normalized_kind, clean_title, clean_tags, clean_triggers),
        description=category_description,
        keywords=clean_tags + clean_triggers,
    )
    timestamp = now_utc()
    title_slug = slugify(slug or clean_title)
    memory_id = entry_id or f"{timestamp[:10].replace('-', '')}-{title_slug}"
    meta = {
        "id": memory_id,
        "title": clean_title,
        "kind": normalized_kind,
        "category": normalized_category,
        "scope": scope,
        "importance": importance,
        "status": status,
        "summary": clean_summary,
        "tags": clean_tags,
        "triggers": clean_triggers,
        "source": source,
        "supersedes": uniq(supersedes or []),
        "replaced_by": [],
        "created_at": timestamp,
        "updated_at": timestamp,
    }
    return meta, details


def build_entry_meta(args: argparse.Namespace, *, entry_id: str | None = None) -> tuple[dict[str, Any], str]:
    return compose_entry_meta(
        title=args.title,
        summary=args.summary,
        details=args.details,
        kind=args.kind,
        category=args.category,
        category_description=args.category_description or "",
        tags=split_csv(args.tags),
        triggers=split_csv(args.triggers),
        source=args.source,
        scope=args.scope,
        importance=args.importance,
        status=args.status,
        slug=args.slug,
        supersedes=args.supersedes or [],
        entry_id=entry_id,
    )


def build_index() -> dict[str, Any]:
    ensure_store()
    payload = default_index_payload()
    entries: list[dict[str, Any]] = []

    for path in sorted(ENTRY_DIR.rglob("*.md")):
        meta, _ = load_entry(path)
        meta["category"] = register_category(meta.get("category", path.parent.name))
        meta["path"] = path.relative_to(ROOT_DIR).as_posix()
        meta["tags"] = meta.get("tags", [])
        meta["triggers"] = meta.get("triggers", [])
        meta["supersedes"] = meta.get("supersedes", [])
        meta["replaced_by"] = meta.get("replaced_by", [])
        entries.append(meta)

    entries.sort(key=lambda item: (item.get("updated_at", ""), item["id"]), reverse=True)
    payload["updated_at"] = now_utc()
    payload["entries"] = entries
    write_json(INDEX_PATH, payload)
    return payload


def load_index() -> dict[str, Any]:
    ensure_store()
    payload = read_json(INDEX_PATH, default_index_payload())
    if "entries" not in payload:
        return build_index()
    return payload


def find_entry(entry_id: str) -> tuple[dict[str, Any], Path]:
    for entry in load_index()["entries"]:
        if entry["id"] == entry_id:
            return entry, ROOT_DIR / entry["path"]
    raise KeyError(f"未找到记忆：{entry_id}")


def score_entry(entry: dict[str, Any], query: str) -> int:
    query_text = query.lower().strip()
    if not query_text:
        return 0

    fields = {
        "title": entry.get("title", "").lower(),
        "summary": entry.get("summary", "").lower(),
        "tags": " ".join(entry.get("tags", [])).lower(),
        "triggers": " ".join(entry.get("triggers", [])).lower(),
        "category": entry.get("category", "").lower(),
        "kind": entry.get("kind", "").lower(),
        "scope": entry.get("scope", "").lower(),
    }
    all_text = " ".join(fields.values())
    score = 0
    if query_text in all_text:
        score += 12

    for token in tokenize(query):
        if token in fields["title"]:
            score += 6
        if token in fields["summary"]:
            score += 5
        if token in fields["tags"]:
            score += 4
        if token in fields["triggers"]:
            score += 4
        if token in fields["category"]:
            score += 3
        if token in fields["kind"]:
            score += 2
        if token in fields["scope"]:
            score += 1

    score += {"critical": 4, "high": 3, "medium": 1, "low": 0}.get(entry.get("importance", "medium"), 0)
    if entry.get("status") != "active":
        score -= 3
    return score


def compact_text(text: str, limit: int) -> str:
    clean = re.sub(r"\s+", " ", text).strip()
    if len(clean) <= limit:
        return clean
    return clean[: max(0, limit - 1)].rstrip() + "…"


def strip_noise_phrases(text: str) -> str:
    clean = re.sub(r"\s+", " ", text).strip()
    replacements = [
        ("当前记忆项目的根目录是", "项目根目录："),
        ("当前项目的根目录是", "项目根目录："),
        ("这个记忆技能和数据都应放在当前仓库中，不写入全局 skill 目录。", "记忆技能与数据保存在当前仓库。"),
        ("这个记忆技能和数据都应放在当前仓库中，不写入全局 skill 目录", "记忆技能与数据保存在当前仓库。"),
        ("开始工作前先读取现有 skill 和记忆", "开始前先读 skill 和记忆"),
        ("Windows 下生成 openai.yaml 时要明确用 UTF-8", "Windows 生成 openai.yaml 用 UTF-8"),
        ("全部使用中文", "默认使用中文"),
    ]
    for old, new in replacements:
        clean = clean.replace(old, new)
    return clean.strip("。 ")


def compress_summary(text: str, *, fallback: str = "") -> str:
    base = strip_noise_phrases(text) or strip_noise_phrases(fallback) or fallback or text
    return compact_text(base, SUMMARY_LIMIT)


def compress_terms(values: list[str], *, fallback_text: str = "", limit: int = TAG_LIMIT) -> list[str]:
    result: list[str] = []
    for value in values:
        candidate = strip_noise_phrases(value)
        candidate = re.sub(r"[。；;，,]+$", "", candidate).strip()
        if not candidate:
            continue
        if len(candidate) > 12:
            continue
        if candidate in STOPWORDS:
            continue
        result.append(candidate)
    if not result and fallback_text:
        result = derive_keywords(strip_noise_phrases(fallback_text), limit=limit)
    return uniq(result)[:limit]


def compress_details(text: str, *, title: str = "") -> str:
    clean = re.sub(r"\s+", " ", text).strip()
    clean = re.sub(r"^来源任务：.*?(会话反思：|$)", "", clean)
    clean = re.sub(r"^会话反思：", "", clean).strip()
    clean = strip_noise_phrases(clean)
    if not clean:
        clean = title
    return compact_text(clean, DETAIL_LIMIT)


def derive_keywords(text: str, limit: int = 6) -> list[str]:
    clean = strip_noise_phrases(text)
    parts = [part.strip() for part in re.split(r"[^a-z0-9\u4e00-\u9fff]+", clean.lower()) if part.strip()]
    result: list[str] = []
    for part in parts:
        if part in STOPWORDS:
            continue
        if re.search(r"[a-z]", part):
            result.append(part)
            continue
        if re.search(r"[\u4e00-\u9fff]", part):
            part = re.sub(r"^[和与及并]", "", part)
            part = re.sub(r"[和与及并]$", "", part)
            if len(part) <= 1:
                continue
            if len(part) <= 10:
                result.append(part)
            else:
                chunks = [chunk for chunk in re.split(r"[和与及并在前后时下用将把的了]", part) if 1 < len(chunk) <= 8]
                if chunks:
                    result.extend(chunks[:2])
                else:
                    result.append(part[:8])
    return uniq(result)[:limit]


def guess_kind_from_text(text: str) -> str:
    lowered = text.lower().strip()
    prefix_rules = [
        (("偏好:", "偏好：", "习惯:", "习惯：", "风格:", "风格："), "preference"),
        (("纠错:", "纠错：", "错误:", "错误：", "教训:", "教训："), "correction"),
        (("流程:", "流程：", "步骤:", "步骤：", "清单:", "清单："), "workflow"),
        (("环境:", "环境：", "路径:", "路径：", "目录:", "目录：", "配置:", "配置："), "workspace"),
        (("项目:", "项目：", "约定:", "约定：", "决策:", "决策："), "project"),
        (("提示词:", "提示词：", "模板:", "模板："), "prompt"),
        (("事实:", "事实：", "术语:", "术语："), "fact"),
        (("临时:", "临时："), "temporary"),
    ]
    for prefixes, kind in prefix_rules:
        if lowered.startswith(prefixes):
            return kind
    keyword_rules = [
        (("偏好", "习惯", "风格"), "preference"),
        (("纠错", "错误", "教训"), "correction"),
        (("流程", "步骤", "清单"), "workflow"),
        (("环境", "路径", "目录", "配置"), "workspace"),
        (("项目", "仓库", "约定", "决策"), "project"),
        (("提示词", "模板"), "prompt"),
        (("临时", "待办"), "temporary"),
    ]
    for keywords, kind in keyword_rules:
        if any(keyword in lowered for keyword in keywords):
            return kind
    return "fact"


def strip_kind_prefix(text: str) -> str:
    return re.sub(r"^(偏好|习惯|风格|纠错|错误|教训|流程|步骤|清单|环境|路径|目录|配置|项目|约定|决策|提示词|模板|事实|术语|临时)\s*[:：]\s*", "", text).strip()


def iter_reflection_lines(notes: str) -> list[str]:
    lines = [line.strip() for line in re.split(r"\r?\n+", notes) if line.strip()]
    if len(lines) <= 1:
        lines = [item.strip() for item in re.split(r"[；;。]+", notes) if item.strip()]
    cleaned: list[str] = []
    for line in lines:
        candidate = re.sub(r"^\s*[-*•\d\.\)\(]+\s*", "", line).strip()
        if len(candidate) >= 4:
            cleaned.append(candidate)
    return cleaned


def build_reflection_candidates(args: argparse.Namespace) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for index, line in enumerate(iter_reflection_lines(args.notes), start=1):
        cleaned = strip_kind_prefix(line)
        kind_guess = guess_kind_from_text(line)
        summary = compress_summary(cleaned, fallback=cleaned)
        title = compact_text(strip_noise_phrases(cleaned), TITLE_LIMIT)
        tags = compress_terms(derive_keywords(cleaned, limit=TAG_LIMIT), fallback_text=cleaned, limit=TAG_LIMIT)
        triggers = compress_terms(derive_keywords(cleaned, limit=TRIGGER_LIMIT), fallback_text=cleaned, limit=TRIGGER_LIMIT)
        meta, details = compose_entry_meta(
            title=title,
            summary=summary,
            details=compress_details(f"来源任务：{args.task}\n\n会话反思：{cleaned}", title=title),
            kind=kind_guess,
            category=args.category,
            category_description=args.category_description or "",
            tags=tags,
            triggers=triggers,
            source=args.source,
            scope=args.scope,
            importance=args.importance,
            status=args.status,
            slug=f"reflect-{index}-{title}",
            supersedes=[],
        )
        candidates.append(
            {
                "meta": meta,
                "details": details,
                "reason": f"从会话反思中提取，类型推断为 {meta['kind']}，分类为 {meta['category']}。",
            }
        )
    return candidates


def save_report(prefix: str, content: str) -> Path:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORT_DIR / f"{now_utc()[:10].replace('-', '')}-{slugify(prefix)}.md"
    path.write_text(content, encoding="utf-8")
    return path


def filter_entries(entries: list[dict[str, Any]], args: argparse.Namespace) -> list[dict[str, Any]]:
    result = entries
    if args.category:
        result = [entry for entry in result if entry.get("category") == slugify(args.category)]
    if args.kind:
        result = [entry for entry in result if entry.get("kind") == slugify(args.kind)]
    if args.scope:
        result = [entry for entry in result if entry.get("scope") == args.scope]
    if args.tag:
        result = [entry for entry in result if args.tag in entry.get("tags", [])]
    return result


def load_ranked_matches(task: str, limit: int) -> list[tuple[int, dict[str, Any]]]:
    """根据任务描述返回按相关性排序的记忆候选。"""
    scored: list[tuple[int, dict[str, Any]]] = []
    for entry in load_index()["entries"]:
        score = score_entry(entry, task)
        if score > 0 and entry.get("status") == "active":
            scored.append((score, entry))
    scored.sort(key=lambda item: item[0], reverse=True)
    return scored[:limit]


def build_prepare_payload(task: str, limit: int) -> list[dict[str, Any]]:
    """构建任务启动前的精简记忆摘要，减少二次读取成本。"""
    payload: list[dict[str, Any]] = []
    for score, entry in load_ranked_matches(task, limit):
        _, path = find_entry(entry["id"])
        _, body = load_entry(path)
        payload.append(
            {
                "score": score,
                "id": entry["id"],
                "title": entry["title"],
                "category": entry["category"],
                "summary": entry["summary"],
                "details": compress_details(extract_details(body), title=entry["title"]),
                "path": entry["path"],
            }
        )
    return payload


def print_entries(entries: list[dict[str, Any]]) -> None:
    if not entries:
        print("没有命中的记忆。")
        return

    for entry in entries:
        print(f"[{entry['id']}] {entry['title']}")
        print(f"  分类={entry['category']} 类型={entry['kind']} 作用域={entry['scope']} 状态={entry['status']}")
        print(f"  路径={entry['path']}")
        print(f"  摘要={entry['summary']}")
        if entry.get("triggers"):
            print(f"  触发词={', '.join(entry['triggers'])}")


def command_bootstrap(_: argparse.Namespace) -> int:
    ensure_store()
    payload = build_index()
    categories = load_categories()["categories"]
    print(f"记忆库已初始化：{MEMORY_DIR}")
    print(f"分类数：{len(categories)}，索引条目数：{len(payload['entries'])}")
    return 0


def command_add(args: argparse.Namespace) -> int:
    meta, details = build_entry_meta(args)
    path = ENTRY_DIR / meta["category"] / f"{meta['id']}.md"
    write_entry(path, meta, details)
    build_index()
    print(f"已新增记忆：{meta['id']}")
    print(f"文件：{path}")
    return 0


def command_supersede(args: argparse.Namespace) -> int:
    _, old_path = find_entry(args.old_id)
    old_meta, old_body = load_entry(old_path)

    new_meta, details = build_entry_meta(args)
    new_meta["supersedes"] = uniq([args.old_id, *new_meta.get("supersedes", [])])
    new_path = ENTRY_DIR / new_meta["category"] / f"{new_meta['id']}.md"

    old_meta["status"] = "superseded"
    old_meta["updated_at"] = now_utc()
    old_meta["replaced_by"] = uniq([new_meta["id"], *old_meta.get("replaced_by", [])])

    write_entry(old_path, old_meta, extract_details(old_body))
    write_entry(new_path, new_meta, details)
    build_index()

    print(f"已替代记忆：{args.old_id} -> {new_meta['id']}")
    print(f"新文件：{new_path}")
    return 0


def command_reindex(_: argparse.Namespace) -> int:
    payload = build_index()
    print(f"索引已重建，共 {len(payload['entries'])} 条记忆。")
    return 0


def command_repair(_: argparse.Namespace) -> int:
    ensure_store()
    changed = False

    for path in sorted(ENTRY_DIR.rglob("*.md")):
        meta, body = load_entry(path)
        category = register_category(meta.get("category", path.parent.name))
        desired_dir = ENTRY_DIR / category
        desired_dir.mkdir(parents=True, exist_ok=True)
        if path.parent != desired_dir:
            new_path = desired_dir / path.name
            path.replace(new_path)
            path = new_path
            changed = True
        if meta.get("category") != category:
            meta["category"] = category
            meta["updated_at"] = now_utc()
            changed = True
        write_entry(path, meta, extract_details(body))

    payload = build_index()
    print(f"修复完成，共 {len(payload['entries'])} 条记忆。")
    if changed:
        print("检测到结构漂移，已规范化。")
    return 0


def command_categories(_: argparse.Namespace) -> int:
    categories = load_categories()["categories"]
    for name, meta in sorted(categories.items()):
        print(f"{name}: {meta['description']}")
        print(f"  关键词={', '.join(meta.get('keywords', []))}")
        print(f"  加载提示={meta.get('load_hint', '')}")
    return 0


def command_search(args: argparse.Namespace) -> int:
    entries = filter_entries(load_index()["entries"], args)
    if args.query:
        entries = [entry for entry in entries if score_entry(entry, args.query) > 0]
        entries.sort(key=lambda item: score_entry(item, args.query), reverse=True)
    entries = entries[: args.limit]

    if args.json:
        print(json.dumps(entries, ensure_ascii=False, indent=2))
    else:
        print_entries(entries)
    return 0


def command_recommend(args: argparse.Namespace) -> int:
    top_entries = load_ranked_matches(args.task, args.limit)

    if args.json:
        payload = [
            {
                "score": score,
                "id": entry["id"],
                "path": entry["path"],
                "title": entry["title"],
                "summary": entry["summary"],
                "category": entry["category"],
                "triggers": entry.get("triggers", []),
            }
            for score, entry in top_entries
        ]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    if not top_entries:
        print("没有足够强的命中项，可以先不额外加载记忆文件。")
        return 0

    print("建议优先加载这些记忆文件：")
    for score, entry in top_entries:
        print(f"- 分数={score} 文件={entry['path']}")
        print(f"  标题={entry['title']}")
        print(f"  摘要={entry['summary']}")
        if entry.get("triggers"):
            print(f"  命中触发词={', '.join(entry['triggers'])}")
    return 0


def command_prepare(args: argparse.Namespace) -> int:
    """输出任务启动前应加载的压缩记忆摘要。"""
    payload = build_prepare_payload(args.task, args.limit)
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    if not payload:
        print("未命中可复用记忆，可以直接开始任务。")
        return 0

    print("任务启动记忆摘要：")
    for item in payload:
        print(f"- [{item['category']}] {item['title']} (score={item['score']})")
        print(f"  摘要={item['summary']}")
        print(f"  细节={item['details']}")
        print(f"  文件={item['path']}")
    return 0


def command_reflect(args: argparse.Namespace) -> int:
    candidates = build_reflection_candidates(args)
    if not candidates:
        print("没有提炼出可写入的候选记忆。")
        return 0

    written: list[dict[str, Any]] = []
    for candidate in candidates:
        meta = candidate["meta"]
        details = candidate["details"]
        if args.write:
            path = ENTRY_DIR / meta["category"] / f"{meta['id']}.md"
            write_entry(path, meta, details)
            candidate["path"] = path.relative_to(ROOT_DIR).as_posix()
            written.append(candidate)

    if args.write:
        build_index()

    if args.json:
        payload = [
            {
                "id": item["meta"]["id"],
                "title": item["meta"]["title"],
                "kind": item["meta"]["kind"],
                "category": item["meta"]["category"],
                "summary": item["meta"]["summary"],
                "tags": item["meta"]["tags"],
                "triggers": item["meta"]["triggers"],
                "path": item.get("path"),
                "reason": item["reason"],
            }
            for item in candidates
        ]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("会话反思提炼结果：")
        for item in candidates:
            meta = item["meta"]
            print(f"- {meta['title']} [{meta['kind']} -> {meta['category']}]")
            print(f"  摘要={meta['summary']}")
            print(f"  标签={', '.join(meta['tags']) if meta['tags'] else '无'}")
            print(f"  触发词={', '.join(meta['triggers']) if meta['triggers'] else '无'}")
            print(f"  理由={item['reason']}")
            if args.write:
                print(f"  已写入={item.get('path', '未写入')}")

    if args.save_report:
        lines = [
            "# 会话反思报告",
            "",
            f"- 任务：{args.task}",
            f"- 写入记忆：{'是' if args.write else '否'}",
            "",
            "## 原始反思",
            args.notes.strip(),
            "",
            "## 候选记忆",
        ]
        for item in candidates:
            meta = item["meta"]
            lines.extend(
                [
                    f"### {meta['title']}",
                    f"- 类型：{meta['kind']}",
                    f"- 分类：{meta['category']}",
                    f"- 摘要：{meta['summary']}",
                    f"- 标签：{', '.join(meta['tags']) if meta['tags'] else '无'}",
                    f"- 触发词：{', '.join(meta['triggers']) if meta['triggers'] else '无'}",
                    f"- 理由：{item['reason']}",
                    "",
                ]
            )
        report_path = save_report("reflect", "\n".join(lines).rstrip() + "\n")
        print(f"反思报告：{report_path}")
    return 0


def command_audit(args: argparse.Namespace) -> int:
    entries = load_index()["entries"]
    findings: list[dict[str, Any]] = []
    duplicate_map: dict[str, list[dict[str, Any]]] = {}
    category_counts: dict[str, int] = {}

    for entry in entries:
        category_counts[entry["category"]] = category_counts.get(entry["category"], 0) + 1
        title_key = slugify(entry.get("title", ""))
        duplicate_map.setdefault(title_key, []).append(entry)

        if not entry.get("tags"):
            findings.append({"level": "warning", "id": entry["id"], "type": "missing-tags", "message": "缺少标签，检索命中率可能偏低。"})
        if not entry.get("triggers"):
            findings.append({"level": "warning", "id": entry["id"], "type": "missing-triggers", "message": "缺少触发词，按需加载效果会变差。"})
        if len(entry.get("summary", "")) > args.summary_limit:
            findings.append({"level": "warning", "id": entry["id"], "type": "long-summary", "message": f"摘要超过 {args.summary_limit} 个字符，建议压缩。"})
        if entry.get("status") == "active" and entry.get("replaced_by"):
            findings.append({"level": "warning", "id": entry["id"], "type": "replacement-drift", "message": "存在替代项但状态仍为 active，建议检查是否应标为 superseded。"})
        if entry.get("category") == "temporary":
            created = entry.get("created_at", "")
            if created:
                try:
                    created_at = datetime.fromisoformat(created.replace("Z", "+00:00"))
                    age_days = (datetime.now(timezone.utc) - created_at).days
                    if age_days >= args.stale_days:
                        findings.append({"level": "info", "id": entry["id"], "type": "stale-temporary", "message": f"临时记忆已存在 {age_days} 天，建议晋升或归档。"})
                except ValueError:
                    findings.append({"level": "warning", "id": entry["id"], "type": "bad-timestamp", "message": "时间格式异常，建议修复 created_at。"})

    for _, duplicates in duplicate_map.items():
        if len(duplicates) > 1:
            joined = ", ".join(item["id"] for item in duplicates)
            findings.append({"level": "info", "id": joined, "type": "duplicate-title", "message": "发现重复或近似标题，建议检查是否应合并或替代。"})

    sparse_categories = [name for name, count in sorted(category_counts.items()) if count == 1]
    audit = {
        "entries": len(entries),
        "findings": findings,
        "category_counts": category_counts,
        "sparse_categories": sparse_categories,
    }

    if args.json:
        print(json.dumps(audit, ensure_ascii=False, indent=2))
    else:
        print(f"记忆总数：{audit['entries']}")
        print("分类分布：")
        for name, count in sorted(category_counts.items()):
            print(f"- {name}: {count}")
        if sparse_categories:
            print(f"稀疏分类：{', '.join(sparse_categories)}")
        if not findings:
            print("未发现明显质量问题。")
        else:
            print("巡检结果：")
            for item in findings:
                print(f"- [{item['level']}] {item['type']} {item['id']} {item['message']}")

    if args.save_report:
        lines = [
            "# 记忆巡检报告",
            "",
            f"- 记忆总数：{audit['entries']}",
            "",
            "## 分类分布",
        ]
        for name, count in sorted(category_counts.items()):
            lines.append(f"- {name}: {count}")
        lines.extend(["", "## 巡检发现"])
        if not findings:
            lines.append("- 未发现明显质量问题。")
        else:
            for item in findings:
                lines.append(f"- [{item['level']}] {item['type']} {item['id']} {item['message']}")
        report_path = save_report("audit", "\n".join(lines).rstrip() + "\n")
        print(f"巡检报告：{report_path}")
    return 0


def command_compress(args: argparse.Namespace) -> int:
    changed = 0
    for path in sorted(ENTRY_DIR.rglob("*.md")):
        meta, body = load_entry(path)
        details = extract_details(body)

        new_title = compact_text(strip_noise_phrases(meta.get("title", path.stem)), TITLE_LIMIT)
        new_summary = compress_summary(meta.get("summary", ""), fallback=new_title)
        if meta.get("source") == "session-reflection":
            new_tags = derive_keywords(f"{new_title} {new_summary}", limit=TAG_LIMIT)
            new_triggers = derive_keywords(f"{new_title} {new_summary}", limit=TRIGGER_LIMIT)
        else:
            new_tags = compress_terms(meta.get("tags", []), fallback_text=f"{new_title} {new_summary}", limit=TAG_LIMIT)
            new_triggers = compress_terms(meta.get("triggers", []), fallback_text=f"{new_title} {new_summary}", limit=TRIGGER_LIMIT)
        new_details = compress_details(details, title=new_title)

        before = json.dumps(
            {
                "title": meta.get("title", ""),
                "summary": meta.get("summary", ""),
                "tags": meta.get("tags", []),
                "triggers": meta.get("triggers", []),
                "details": details,
            },
            ensure_ascii=False,
            sort_keys=True,
        )

        meta["title"] = new_title
        meta["summary"] = new_summary
        meta["tags"] = new_tags
        meta["triggers"] = new_triggers
        meta["updated_at"] = now_utc()

        after = json.dumps(
            {
                "title": new_title,
                "summary": new_summary,
                "tags": new_tags,
                "triggers": new_triggers,
                "details": new_details,
            },
            ensure_ascii=False,
            sort_keys=True,
        )

        if before != after:
            changed += 1
            if args.write:
                write_entry(path, meta, new_details)
            else:
                print(f"- {path.relative_to(ROOT_DIR).as_posix()}")
                print(f"  title: {new_title}")
                print(f"  summary: {new_summary}")
                print(f"  tags: {', '.join(new_tags) if new_tags else '无'}")
                print(f"  triggers: {', '.join(new_triggers) if new_triggers else '无'}")

    if args.write:
        build_index()
        print(f"已压缩 {changed} 条记忆。")
    else:
        print(f"预览完成，共 {changed} 条记忆可压缩。")
    return 0


def add_entry_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--title", required=True, help="记忆标题")
    parser.add_argument("--summary", required=True, help="短摘要，用于检索")
    parser.add_argument("--details", default="", help="补充细节")
    parser.add_argument("--kind", default="fact", help="记忆类型")
    parser.add_argument("--category", help="分类名，可留空让脚本自动推断")
    parser.add_argument("--category-description", help="新分类说明")
    parser.add_argument("--tags", default="", help="逗号分隔标签")
    parser.add_argument("--triggers", default="", help="逗号分隔触发词")
    parser.add_argument("--source", default="manual", help="记忆来源")
    parser.add_argument("--scope", default="user", choices=sorted(SCOPE_CHOICES), help="作用域")
    parser.add_argument("--importance", default="medium", choices=sorted(IMPORTANCE_CHOICES), help="重要性")
    parser.add_argument("--status", default="active", choices=sorted(STATUS_CHOICES), help="状态")
    parser.add_argument("--slug", help="自定义短 ID 后缀")
    parser.add_argument("--supersedes", action="append", default=[], help="被替代的旧记忆 ID，可重复传入")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Codex 中文记忆库 CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    bootstrap_parser = subparsers.add_parser("bootstrap", help="初始化记忆目录和默认分类")
    bootstrap_parser.set_defaults(func=command_bootstrap)

    add_parser = subparsers.add_parser("add", help="新增记忆")
    add_entry_arguments(add_parser)
    add_parser.set_defaults(func=command_add)

    supersede_parser = subparsers.add_parser("supersede", help="用新记忆替代旧记忆")
    supersede_parser.add_argument("--old-id", required=True, help="旧记忆 ID")
    add_entry_arguments(supersede_parser)
    supersede_parser.set_defaults(func=command_supersede)

    search_parser = subparsers.add_parser("search", help="检索记忆")
    search_parser.add_argument("--query", help="关键词或短语")
    search_parser.add_argument("--category", help="按分类过滤")
    search_parser.add_argument("--kind", help="按类型过滤")
    search_parser.add_argument("--scope", choices=sorted(SCOPE_CHOICES), help="按作用域过滤")
    search_parser.add_argument("--tag", help="按标签过滤")
    search_parser.add_argument("--limit", type=int, default=10, help="返回数量上限")
    search_parser.add_argument("--json", action="store_true", help="输出 JSON")
    search_parser.set_defaults(func=command_search)

    recommend_parser = subparsers.add_parser("recommend", help="根据任务推荐应加载的记忆")
    recommend_parser.add_argument("--task", required=True, help="原始任务描述")
    recommend_parser.add_argument("--limit", type=int, default=8, help="返回数量上限")
    recommend_parser.add_argument("--json", action="store_true", help="输出 JSON")
    recommend_parser.set_defaults(func=command_recommend)

    prepare_parser = subparsers.add_parser("prepare", help="输出任务启动前的压缩记忆摘要")
    prepare_parser.add_argument("--task", required=True, help="原始任务描述")
    prepare_parser.add_argument("--limit", type=int, default=5, help="摘要数量上限")
    prepare_parser.add_argument("--json", action="store_true", help="输出 JSON")
    prepare_parser.set_defaults(func=command_prepare)

    reflect_parser = subparsers.add_parser("reflect", help="根据任务反思自动提炼候选记忆")
    reflect_parser.add_argument("--task", required=True, help="本次任务描述")
    reflect_parser.add_argument("--notes", required=True, help="任务结束后的反思内容，可多条")
    reflect_parser.add_argument("--category", help="强制写入指定分类")
    reflect_parser.add_argument("--category-description", help="新分类说明")
    reflect_parser.add_argument("--source", default="session-reflection", help="来源标记")
    reflect_parser.add_argument("--scope", default="project", choices=sorted(SCOPE_CHOICES), help="作用域")
    reflect_parser.add_argument("--importance", default="medium", choices=sorted(IMPORTANCE_CHOICES), help="重要性")
    reflect_parser.add_argument("--status", default="active", choices=sorted(STATUS_CHOICES), help="状态")
    reflect_parser.add_argument("--write", action="store_true", help="直接写入记忆文件")
    reflect_parser.add_argument("--save-report", action="store_true", help="保存反思报告")
    reflect_parser.add_argument("--json", action="store_true", help="输出 JSON")
    reflect_parser.set_defaults(func=command_reflect)

    audit_parser = subparsers.add_parser("audit", help="巡检记忆质量并给出改进提示")
    audit_parser.add_argument("--stale-days", type=int, default=14, help="临时记忆多少天后视为陈旧")
    audit_parser.add_argument("--summary-limit", type=int, default=80, help="摘要长度告警阈值")
    audit_parser.add_argument("--save-report", action="store_true", help="保存巡检报告")
    audit_parser.add_argument("--json", action="store_true", help="输出 JSON")
    audit_parser.set_defaults(func=command_audit)

    compress_parser = subparsers.add_parser("compress", help="压缩现有记忆内容，减少冗余")
    compress_parser.add_argument("--write", action="store_true", help="直接写回文件")
    compress_parser.set_defaults(func=command_compress)

    reindex_parser = subparsers.add_parser("reindex", help="重建索引")
    reindex_parser.set_defaults(func=command_reindex)

    repair_parser = subparsers.add_parser("repair", help="修复结构并重建索引")
    repair_parser.set_defaults(func=command_repair)

    categories_parser = subparsers.add_parser("categories", help="查看分类及加载提示")
    categories_parser.set_defaults(func=command_categories)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
