import contextlib
import datetime
import difflib
import json
import re
import sqlite3
import time
from pathlib import Path

VALID_MEMORY_CATEGORIES = {
    "约定与羁绊",
    "情绪与心事",
    "目标与计划",
    "偏好与习惯",
    "重要经历",
    "特意叮嘱",
    "其他",
}

INTERNAL_SOURCES: tuple[str, ...] = ("interview_weakness",)

QUERY_STOPWORDS = {
    "今天", "明天", "昨天", "刚才", "现在", "以后", "以前", "时候", "时间",
    "一个", "一下", "一点", "一些", "这个", "那个", "这些", "那些", "这里", "那里",
    "什么", "怎么", "怎样", "为什么", "为啥", "哪里", "哪个", "多少", "有没有",
    "觉得", "感觉", "以为", "知道", "明白", "理解", "好像", "似乎", "应该", "可能",
    "其实", "但是", "不过", "因为", "所以", "如果", "虽然", "然后", "而且", "或者",
    "就是", "不是", "没有", "可以", "能够", "已经", "正在", "一直", "还是", "也是",
    "真的", "确实", "非常", "特别", "比较", "有点", "有些", "太棒", "还好", "没事",
    "东西", "事情", "问题", "意思", "地方", "样子", "办法", "情况",
    "你好", "您好", "早安", "晚安", "中午", "晚上", "早上", "哈哈", "哈哈哈",
    "好的", "好吧", "嗯嗯", "谢谢", "感谢", "抱歉", "对不起", "辛苦", "加油",
    "我们", "你们", "他们", "自己", "对方", "大家", "别人", "帮我", "帮忙",
    "看看", "聊聊", "说说", "问问", "记得", "记住", "忘记", "忘了",
}

_CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")
_ASCII_WORD_RE = re.compile(r"[a-z0-9]{2,}")
_CJK_PARTICLE_SPLIT_RE = re.compile(r"[的了吗呢吧啊呀哦嘛哇]+")


def now_cst_date() -> str:
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)).strftime("%Y-%m-%d")


def normalize_mem_text(s: str) -> str:
    return re.sub(r"[\s，。！？、,.!?;；:：\"'“”‘’（）()【】\[\]#-]+", "", s.lower())


def tokenize_for_index(text: str) -> str:
    """轻量中文 2-gram/3-gram + 英文词切分，让 SQLite FTS5 原生支持中文检索"""
    if not text:
        return ""
    low = text.lower()
    tokens: list[str] = list(_ASCII_WORD_RE.findall(low))
    for run in _CJK_RUN_RE.findall(low):
        for seg in _CJK_PARTICLE_SPLIT_RE.split(run):
            n = len(seg)
            if n == 0:
                continue
            if n == 1:
                tokens.append(seg)
                continue
            tokens.extend(seg[i : i + 2] for i in range(n - 1))
            if 3 <= n <= 4:
                tokens.append(seg)
            elif n > 4:
                tokens.extend(seg[i : i + 3] for i in range(n - 2))
    return " ".join(tokens)


def extract_query_tokens(text: str, extra_stopwords: set[str] | None = None) -> list[str]:
    """提取去噪后的检索词元，防止普通闲聊误召回"""
    if not text:
        return []
    stop = QUERY_STOPWORDS | (extra_stopwords or set())
    low = text.lower()
    raw: list[str] = [w for w in _ASCII_WORD_RE.findall(low) if w not in stop]
    for run in _CJK_RUN_RE.findall(low):
        for seg in _CJK_PARTICLE_SPLIT_RE.split(run):
            n = len(seg)
            if n < 2:
                continue
            if n <= 4 and seg not in stop:
                raw.append(seg)
            raw.extend(seg[i : i + 2] for i in range(n - 1) if seg[i : i + 2] not in stop)
    seen: set[str] = set()
    out: list[str] = []
    for tok in raw:
        if tok not in seen:
            seen.add(tok)
            out.append(tok)
    return out[:16]


def clean_tags(tags) -> list[str]:
    if isinstance(tags, str):
        parts = re.split(r"[,，、;；\s]+", tags)
    elif isinstance(tags, list):
        parts = [str(x) for x in tags]
    else:
        return []
    out: list[str] = []
    seen: set[str] = set()
    for p in parts:
        t = p.strip().lstrip("#")[:20]
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out[:8]


class MemoryRAGStore:
    """轻量 SQLite + FTS5 长期记忆库（100% 兼容既有 memories.db / eva_memories.db 表结构）"""

    def __init__(self, db_path: Path, bot_name: str = "Una", user_nickname: str = "你"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.bot_name = bot_name
        self.user_nickname = user_nickname
        self.extra_stopwords = {bot_name.lower(), user_nickname.lower(), "una", "eva"}
        self.fts_enabled = False
        self._init_db()

    @contextlib.contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path, timeout=15)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_db(self):
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    content TEXT NOT NULL,
                    importance INTEGER NOT NULL DEFAULT 3,
                    category TEXT NOT NULL DEFAULT '其他',
                    feeling TEXT NOT NULL DEFAULT '',
                    tags TEXT NOT NULL DEFAULT '[]',
                    source TEXT NOT NULL DEFAULT 'autonomous',
                    pinned INTEGER NOT NULL DEFAULT 0,
                    created_date TEXT NOT NULL DEFAULT '',
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL,
                    last_recalled_at INTEGER NOT NULL DEFAULT 0,
                    recall_count INTEGER NOT NULL DEFAULT 0,
                    embedding BLOB DEFAULT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_memories_user_rank
                ON memories(user_id, pinned DESC, importance DESC, updated_at DESC)
                """
            )
            conn.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            try:
                conn.execute(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
                        memory_id UNINDEXED,
                        user_id UNINDEXED,
                        content_tok,
                        tags_tok,
                        feeling_tok,
                        category_tok,
                        tokenize='unicode61'
                    )
                    """
                )
                self.fts_enabled = True
                mem_cnt = int(conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0])
                fts_cnt = int(conn.execute("SELECT COUNT(*) FROM memories_fts").fetchone()[0])
                if mem_cnt > 0 and fts_cnt != mem_cnt:
                    conn.execute("DELETE FROM memories_fts")
                    for r in conn.execute("SELECT id, user_id, content, tags, feeling, category FROM memories").fetchall():
                        try:
                            raw_t = json.loads(r["tags"] or "[]")
                            row_tags = [str(x) for x in raw_t] if isinstance(raw_t, list) else []
                        except Exception:
                            row_tags = []
                        self._sync_fts(
                            conn,
                            int(r["id"]),
                            str(r["user_id"]),
                            str(r["content"] or ""),
                            row_tags,
                            str(r["feeling"] or ""),
                            str(r["category"] or "其他"),
                        )
            except sqlite3.OperationalError:
                self.fts_enabled = False

    def _row_to_dict(self, row: sqlite3.Row) -> dict:
        try:
            tags = json.loads(row["tags"] or "[]")
            if not isinstance(tags, list):
                tags = []
        except Exception:
            tags = []
        return {
            "id": int(row["id"]),
            "user_id": row["user_id"],
            "content": row["content"],
            "importance": int(row["importance"]),
            "category": row["category"],
            "feeling": row["feeling"] or "",
            "tags": tags,
            "source": row["source"] or "autonomous",
            "pinned": bool(row["pinned"]),
            "date": row["created_date"] or "",
            "created_at": int(row["created_at"]),
            "updated_at": int(row["updated_at"]),
            "last_recalled_at": int(row["last_recalled_at"]),
            "recall_count": int(row["recall_count"]),
        }

    def _sync_fts(
        self,
        conn: sqlite3.Connection,
        mem_id: int,
        user_id: str,
        content: str,
        tags: list[str],
        feeling: str,
        category: str,
    ):
        if not self.fts_enabled:
            return
        conn.execute("DELETE FROM memories_fts WHERE memory_id = ?", (mem_id,))
        conn.execute(
            """
            INSERT INTO memories_fts(memory_id, user_id, content_tok, tags_tok, feeling_tok, category_tok)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                mem_id,
                user_id,
                tokenize_for_index(content),
                tokenize_for_index(" ".join(tags)),
                tokenize_for_index(feeling),
                tokenize_for_index(category),
            ),
        )

    def migrate_from_legacy_json(self, memory_store: dict) -> int:
        """首次启动时兼容迁移早期 memory.json 中的 core_memories 与 notes"""
        if not isinstance(memory_store, dict):
            return 0
        with self._connect() as conn:
            if conn.execute("SELECT value FROM meta WHERE key = 'migrated_legacy_v1'").fetchone():
                return 0
        imported = 0
        core_map = memory_store.get("core_memories")
        for uid, items in (core_map.items() if isinstance(core_map, dict) else ()):
            for item in items if isinstance(items, list) else []:
                if isinstance(item, dict) and item.get("content"):
                    try:
                        imp = int(item.get("importance") if item.get("importance") is not None else 3)
                    except (TypeError, ValueError):
                        imp = 3
                    try:
                        ts_val = int(item.get("ts") or time.time())
                    except (TypeError, ValueError):
                        ts_val = int(time.time())
                    res = self.save_memory(
                        user_id=uid,
                        content=item.get("content", ""),
                        importance=imp,
                        category=item.get("category") or "其他",
                        feeling=item.get("feeling") or "",
                        tags=item.get("tags") or [],
                        source="migrated",
                        created_date=item.get("date") or now_cst_date(),
                        custom_ts=ts_val,
                    )
                    imported += int(res["status"] in ("saved", "updated"))
        notes_map = memory_store.get("notes")
        for uid, notes in (notes_map.items() if isinstance(notes_map, dict) else ()):
            for note in notes if isinstance(notes, list) else []:
                s = str(note or "").strip()
                if s:
                    res = self.save_memory(
                        user_id=uid,
                        content=s,
                        importance=5,
                        category="特意叮嘱",
                        feeling=f"{self.user_nickname}特意叮嘱{self.bot_name}牢记的事。",
                        source="pinned_note",
                        pinned=True,
                    )
                    imported += int(res["status"] in ("saved", "updated"))
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO meta(key, value) VALUES ('migrated_legacy_v1', ?)",
                (str(int(time.time())),),
            )
        return imported

    def save_memory(
        self,
        user_id: str,
        content: str,
        importance: int = 3,
        category: str = "其他",
        feeling: str = "",
        tags=None,
        source: str = "autonomous",
        pinned: bool = False,
        created_date: str | None = None,
        custom_ts: int | None = None,
    ) -> dict:
        content = " ".join(str(content or "").split()).strip()[:180]
        feeling = " ".join(str(feeling or "").split()).strip()[:140]
        category = str(category or "其他").strip()
        if category not in VALID_MEMORY_CATEGORIES:
            category = "其他"
        tag_list = clean_tags(tags) or (extract_query_tokens(content, self.extra_stopwords)[:5] if content else [])
        try:
            imp = max(1, min(5, int(importance)))
        except Exception:
            imp = 3
        if not content:
            return {"status": "empty", "id": None, "importance": imp}
        if imp < 3 and not pinned:
            return {"status": "skipped", "id": None, "importance": imp, "content": content}

        now_ts = int(custom_ts or time.time())
        date_str = created_date or now_cst_date()
        norm_new = normalize_mem_text(content)

        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, content, importance, category, feeling, tags, pinned, source FROM memories "
                "WHERE user_id = ? ORDER BY updated_at DESC LIMIT 300",
                (user_id,),
            ).fetchall()
            matched = None
            matched_norm_old = ""
            new_is_internal = source in INTERNAL_SOURCES
            for r in rows:
                old_src = str(r["source"] or "autonomous")
                if new_is_internal != (old_src in INTERNAL_SOURCES):
                    continue
                if new_is_internal and old_src != source:
                    continue
                norm_old = normalize_mem_text(r["content"])
                if not norm_old:
                    continue
                shorter = min(len(norm_new), len(norm_old))
                if (shorter >= 10 and (norm_new in norm_old or norm_old in norm_new)) or (
                    difflib.SequenceMatcher(None, norm_new, norm_old).ratio() >= 0.82
                ):
                    matched = r
                    matched_norm_old = norm_old
                    break

            if matched is not None:
                mem_id = int(matched["id"])
                merged_imp = max(int(matched["importance"]), imp)
                merged_pin = 1 if (matched["pinned"] or pinned) else 0
                try:
                    old_tags = json.loads(matched["tags"] or "[]")
                    if not isinstance(old_tags, list):
                        old_tags = []
                except Exception:
                    old_tags = []
                merged_tags = clean_tags(old_tags + tag_list)
                merged_feeling = feeling or (matched["feeling"] or "")
                # 短碎片不覆写更完整的老记忆正文；保留更强分类（如“特意叮嘱”或非“其他”）
                if len(norm_new) < len(matched_norm_old) and norm_new in matched_norm_old:
                    merged_content = str(matched["content"])
                else:
                    merged_content = content
                old_cat = str(matched["category"] or "其他")
                if (category == "其他" and old_cat != "其他") or (old_cat == "特意叮嘱" and not pinned):
                    merged_category = old_cat
                else:
                    merged_category = category
                conn.execute(
                    """
                    UPDATE memories
                    SET content = ?, importance = ?, category = ?, feeling = ?, tags = ?,
                        pinned = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        merged_content,
                        merged_imp,
                        merged_category,
                        merged_feeling,
                        json.dumps(merged_tags, ensure_ascii=False),
                        merged_pin,
                        now_ts,
                        mem_id,
                    ),
                )
                self._sync_fts(conn, mem_id, user_id, merged_content, merged_tags, merged_feeling, merged_category)
                return {
                    "status": "updated",
                    "id": mem_id,
                    "importance": merged_imp,
                    "category": merged_category,
                    "content": merged_content,
                    "feeling": merged_feeling,
                    "tags": merged_tags,
                    "pinned": bool(merged_pin),
                }

            cur = conn.execute(
                """
                INSERT INTO memories(
                    user_id, content, importance, category, feeling, tags,
                    source, pinned, created_date, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    content,
                    imp,
                    category,
                    feeling,
                    json.dumps(tag_list, ensure_ascii=False),
                    source,
                    1 if pinned else 0,
                    date_str,
                    now_ts,
                    now_ts,
                ),
            )
            mem_id = int(cur.lastrowid)
            self._sync_fts(conn, mem_id, user_id, content, tag_list, feeling, category)
            return {
                "status": "saved",
                "id": mem_id,
                "importance": imp,
                "category": category,
                "content": content,
                "feeling": feeling,
                "tags": tag_list,
                "pinned": bool(pinned),
            }

    @staticmethod
    def _excl_clause(
        exclude_sources: set[str] | tuple[str, ...] | list[str] | None,
        col: str = "source",
    ) -> tuple[str, list[str]]:
        if not exclude_sources:
            return "", []
        srcs = [str(s).strip() for s in exclude_sources if str(s).strip()]
        if not srcs:
            return "", []
        placeholders = ",".join("?" for _ in srcs)
        return f" AND {col} NOT IN ({placeholders})", srcs

    def count_memories(
        self,
        user_id: str,
        exclude_sources: set[str] | tuple[str, ...] | None = INTERNAL_SOURCES,
    ) -> int:
        clause, extra = self._excl_clause(exclude_sources)
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT COUNT(*) AS c FROM memories WHERE user_id = ?{clause}",
                [user_id, *extra],
            ).fetchone()
            return int(row["c"]) if row else 0

    def count_all_memories(
        self,
        exclude_sources: set[str] | tuple[str, ...] | None = INTERNAL_SOURCES,
    ) -> int:
        clause, extra = self._excl_clause(exclude_sources)
        where = f" WHERE 1=1{clause}" if clause else ""
        with self._connect() as conn:
            row = conn.execute(f"SELECT COUNT(*) AS c FROM memories{where}", extra).fetchone()
            return int(row["c"]) if row else 0

    def latest_user_id(
        self,
        exclude_sources: set[str] | tuple[str, ...] | None = INTERNAL_SOURCES,
    ) -> str:
        clause, extra = self._excl_clause(exclude_sources)
        where = f" WHERE 1=1{clause}" if clause else ""
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT user_id FROM memories{where} ORDER BY updated_at DESC LIMIT 1",
                extra,
            ).fetchone()
            return str(row["user_id"]) if row and row["user_id"] else ""

    def distinct_user_count(
        self,
        exclude_sources: set[str] | tuple[str, ...] | None = INTERNAL_SOURCES,
    ) -> int:
        clause, extra = self._excl_clause(exclude_sources)
        where = f" WHERE 1=1{clause}" if clause else ""
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT COUNT(DISTINCT user_id) AS cnt FROM memories{where}",
                extra,
            ).fetchone()
            return int(row["cnt"]) if row else 0

    def get_resident_memories(
        self,
        user_id: str,
        limit: int = 12,
        exclude_sources: set[str] | tuple[str, ...] | None = INTERNAL_SOURCES,
    ) -> list[dict]:
        clause, extra = self._excl_clause(exclude_sources)
        with self._connect() as conn:
            pinned_rows = conn.execute(
                f"SELECT * FROM memories WHERE user_id = ? AND pinned = 1{clause} "
                "ORDER BY importance DESC, updated_at DESC LIMIT 16",
                [user_id, *extra],
            ).fetchall()
            resident = [self._row_to_dict(r) for r in pinned_rows]
            remain = max(0, limit - len(resident))
            if remain > 0:
                other_rows = conn.execute(
                    f"SELECT * FROM memories WHERE user_id = ? AND pinned = 0{clause} "
                    "ORDER BY importance DESC, updated_at DESC LIMIT ?",
                    [user_id, *extra, remain],
                ).fetchall()
                resident.extend(self._row_to_dict(r) for r in other_rows)
            return resident

    def get_recent_memories(
        self,
        user_id: str,
        limit: int = 8,
        exclude_sources: set[str] | tuple[str, ...] | None = INTERNAL_SOURCES,
    ) -> list[dict]:
        clause, extra = self._excl_clause(exclude_sources)
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM memories WHERE user_id = ?{clause} ORDER BY updated_at DESC LIMIT ?",
                [user_id, *extra, limit],
            ).fetchall()
            return [self._row_to_dict(r) for r in rows]

    def get_memories_by_source(self, user_id: str, source: str, limit: int = 12) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM memories WHERE user_id = ? AND source = ? "
                "ORDER BY importance DESC, updated_at DESC LIMIT ?",
                (user_id, source, limit),
            ).fetchall()
            return [self._row_to_dict(r) for r in rows]

    def delete_memories_by_source(self, user_id: str, source: str) -> int:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id FROM memories WHERE user_id = ? AND source = ?",
                (user_id, source),
            ).fetchall()
            if not rows:
                return 0
            ids = [int(r["id"]) for r in rows]
            placeholders = ",".join("?" for _ in ids)
            conn.execute(f"DELETE FROM memories WHERE id IN ({placeholders})", ids)
            if self.fts_enabled:
                conn.execute(f"DELETE FROM memories_fts WHERE memory_id IN ({placeholders})", ids)
            return len(ids)

    def _score_candidate(
        self,
        item: dict,
        query_lower: str,
        q_tokens: list[str],
        bm25_rel: float,
        now_ts: int,
    ) -> tuple[float, int, int]:
        combined = " ".join(
            tokenize_for_index(s)
            for s in (item["content"], " ".join(item["tags"]), item["category"], item["feeling"])
        )
        matched = sum(1 for t in q_tokens if t in combined)
        tag_hits = sum(
            1
            for tag in item["tags"]
            if len(tag) >= 2 and (tag.lower() in query_lower or any(t == tag.lower() for t in q_tokens))
        )
        age_days = max(0.0, (now_ts - item["updated_at"]) / 86400.0)
        score = (
            bm25_rel * (1.0 + 0.15 * item["importance"])
            + 1.8 * tag_hits
            + 0.35 * min(matched, 6)
            + 0.25 / (1.0 + age_days / 30.0)
        )
        return score, matched, tag_hits

    def search_memories(
        self,
        user_id: str,
        query: str,
        limit: int = 6,
        exclude_ids: set[int] | None = None,
        category: str = "",
        strict_gate: bool = True,
        touch_recall: bool = False,
        exclude_sources: set[str] | tuple[str, ...] | None = INTERNAL_SOURCES,
    ) -> list[dict]:
        exclude_ids = exclude_ids or set()
        query = (query or "").strip()
        query_lower = query.lower()
        category = category.strip() if category in VALID_MEMORY_CATEGORIES else ""
        q_tokens = extract_query_tokens(query, self.extra_stopwords)
        excl_plain, excl_vals = self._excl_clause(exclude_sources, col="source")
        excl_alias, _ = self._excl_clause(exclude_sources, col="m.source")

        if not q_tokens:
            if category and not strict_gate:
                with self._connect() as conn:
                    rows = conn.execute(
                        f"SELECT * FROM memories WHERE user_id = ? AND category = ?{excl_plain} "
                        "ORDER BY pinned DESC, importance DESC, updated_at DESC LIMIT ?",
                        [user_id, category, *excl_vals, limit],
                    ).fetchall()
                res = [self._row_to_dict(r) for r in rows if int(r["id"]) not in exclude_ids]
                if touch_recall and res:
                    self._touch_recalled([m["id"] for m in res])
                return res
            return []

        now_ts = int(time.time())
        candidates: list[tuple[dict, float]] = []
        total_docs = 0
        with self._connect() as conn:
            row_cnt = conn.execute(
                f"SELECT COUNT(*) AS cnt FROM memories WHERE user_id = ?{excl_plain}",
                [user_id, *excl_vals],
            ).fetchone()
            total_docs = int(row_cnt["cnt"]) if row_cnt else 0
            if self.fts_enabled:
                safe_terms = [t for t in (re.sub(r"[^a-z0-9\u4e00-\u9fff]", "", x) for x in q_tokens) if t]
                if safe_terms:
                    match_expr = " OR ".join(f'"{t}"' for t in safe_terms)
                    sql = (
                        "SELECT m.*, bm25(memories_fts, 0.0, 0.0, 1.0, 2.2, 0.5, 0.8) AS rank_val "
                        "FROM memories_fts JOIN memories m ON m.id = memories_fts.memory_id "
                        f"WHERE memories_fts MATCH ? AND m.user_id = ?{excl_alias}"
                    )
                    params: list = [match_expr, user_id, *excl_vals]
                    if category:
                        sql += " AND m.category = ?"
                        params.append(category)
                    sql += " ORDER BY rank_val LIMIT 30"
                    try:
                        for r in conn.execute(sql, params).fetchall():
                            item = self._row_to_dict(r)
                            if item["id"] not in exclude_ids:
                                candidates.append((item, max(0.1, -float(r["rank_val"] or 0.0))))
                    except sqlite3.OperationalError:
                        pass

            if not candidates:
                sql = f"SELECT * FROM memories WHERE user_id = ?{excl_plain}"
                params = [user_id, *excl_vals]
                if category:
                    sql += " AND category = ?"
                    params.append(category)
                sql += " ORDER BY updated_at DESC LIMIT 500"
                for r in conn.execute(sql, params).fetchall():
                    item = self._row_to_dict(r)
                    if item["id"] in exclude_ids:
                        continue
                    hay = f"{item['content']} {' '.join(item['tags'])} {item['feeling']} {item['category']}".lower()
                    hits = sum(1 for t in q_tokens if t in hay)
                    if hits > 0:
                        candidates.append((item, float(hits) * 1.1))

        scored: list[dict] = []
        for item, bm25_rel in candidates:
            score, matched, tag_hits = self._score_candidate(item, query_lower, q_tokens, bm25_rel, now_ts)
            if strict_gate:
                raw_core = f"{item['content']} {' '.join(item['tags'])}".lower()
                exact_2 = any(len(t) >= 2 and t in raw_core for t in q_tokens)
                exact_3 = any(len(t) >= 3 and t in raw_core for t in q_tokens)
                # 兼容小库/高频词（DF >= N/2 时 SQLite FTS5 IDF 被截断为 1e-6 -> bm25_rel==0.1）
                idf_clamped_exact = (total_docs <= 8 and exact_2) or (bm25_rel <= 0.11 and exact_3)
                direct_hit = matched == 1 and ((bm25_rel >= 0.45 and exact_2) or idf_clamped_exact)
                if not (tag_hits >= 1 or matched >= 2 or direct_hit):
                    continue
            item["score"] = round(score, 2)
            scored.append(item)

        scored.sort(key=lambda m: (m["score"], m["importance"], m["updated_at"]), reverse=True)
        top = scored[:limit]
        if touch_recall and top:
            self._touch_recalled([m["id"] for m in top])
        return top

    def _touch_recalled(self, mem_ids: list[int]):
        now_ts = int(time.time())
        with self._connect() as conn:
            conn.executemany(
                "UPDATE memories SET last_recalled_at = ?, recall_count = recall_count + 1 WHERE id = ?",
                [(now_ts, mid) for mid in mem_ids],
            )

    def delete_memory(
        self,
        user_id: str,
        mem_id: int,
        *,
        exclude_sources: set[str] | tuple[str, ...] | None = INTERNAL_SOURCES,
    ) -> dict | None:
        clause, extra = self._excl_clause(exclude_sources)
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT * FROM memories WHERE id = ? AND user_id = ?{clause}",
                [int(mem_id), user_id, *extra],
            ).fetchone()
            if not row:
                return None
            item = self._row_to_dict(row)
            conn.execute("DELETE FROM memories WHERE id = ? AND user_id = ?", (int(mem_id), user_id))
            if self.fts_enabled:
                conn.execute("DELETE FROM memories_fts WHERE memory_id = ?", (int(mem_id),))
            return item

    def forget_by_query(
        self,
        user_id: str,
        query: str,
        *,
        exclude_sources: set[str] | tuple[str, ...] | None = INTERNAL_SOURCES,
    ) -> dict | None:
        """自然语言删记忆：支持直接按编号或按关键词定位最匹配的一条并删除（默认隔离 INTERNAL_SOURCES）"""
        q = (query or "").strip()
        m = re.fullmatch(r"#?(\d+)", q)
        if m:
            return self.delete_memory(user_id, int(m.group(1)), exclude_sources=exclude_sources)
        hits = self.search_memories(user_id, q, limit=1, strict_gate=False, exclude_sources=exclude_sources)
        if not hits:
            return None
        return self.delete_memory(user_id, hits[0]["id"], exclude_sources=exclude_sources)

    def format_items_for_prompt(self, items: list[dict]) -> str:
        lines: list[str] = []
        for m in items:
            stars = "★" * max(3, min(5, m["importance"]))
            pin_mark = "[永存]" if m["pinned"] else ""
            line = f"- [#{m['id']}][{stars}]{pin_mark}[{m['category']}][{m['date']}] {m['content']}"
            if m["feeling"]:
                line += f"（{self.bot_name}当时的心声：{m['feeling']}）"
            lines.append(line)
        return "\n".join(lines)
