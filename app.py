"""树洞 TreeHole —— Flask + SQLite 匿名留言板（课程期末大作业）

功能：
  1. 昵称 + 留言，200 字上限，前后端双重校验
  2. 点赞（AJAX 局部更新，likes 字段持久化，刷新不丢）
  3. 记录留言者 IP 并解析所在省份，页面上以标签展示
  4. 全站挂在 /<学号> 前缀下（Blueprint url_prefix 实现）

运行：python app.py  →  http://127.0.0.1:3000/<学号>/
"""

from __future__ import annotations

import logging
import os
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from flask import (
    Blueprint,
    Flask,
    current_app,
    g,
    jsonify,
    redirect,
    request,
    send_from_directory,
    url_for,
)

import config
import seeds
from services import geo

PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_DATABASE = Path(os.environ.get("TREEHOLE_DB") or (PROJECT_DIR / "treehole.db"))
PUBLIC_DIR = PROJECT_DIR / "public"

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS messages (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    nickname TEXT    NOT NULL DEFAULT '匿名',
    content  TEXT    NOT NULL,
    time     TEXT    NOT NULL,
    likes    INTEGER NOT NULL DEFAULT 0,
    ip       TEXT    NOT NULL DEFAULT '',
    province TEXT    NOT NULL DEFAULT ''
)
"""

# 老库升级时需要补的列：列名 -> 建列语句片段
MIGRATION_COLUMNS = {
    "nickname": "nickname TEXT NOT NULL DEFAULT '匿名'",
    "likes": "likes INTEGER NOT NULL DEFAULT 0",
    "ip": "ip TEXT NOT NULL DEFAULT ''",
    "province": "province TEXT NOT NULL DEFAULT ''",
}


def _now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _client_ip() -> str:
    """取真实客户端 IP：经过 ngrok / 反向代理时真实 IP 在 X-Forwarded-For 里。"""
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or ""


def _row_to_dict(row: sqlite3.Row) -> dict:
    item = dict(row)
    item["likes"] = int(item.get("likes") or 0)
    item["ip_masked"] = geo.mask_ip(item.get("ip") or "")
    # 完整 IP 不下发到前端，只给打码版本，避免泄露留言者隐私
    item.pop("ip", None)
    return item


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, static_folder=str(PUBLIC_DIR), static_url_path="/static")
    app.config.from_mapping(
        DATABASE=str(DEFAULT_DATABASE),
        STUDENT_ID=config.STUDENT_ID,
        STUDENT_NAME=config.STUDENT_NAME,
        CONTENT_MAX_CHARS=config.CONTENT_MAX_CHARS,
        MAX_NICKNAME_LENGTH=config.MAX_NICKNAME_LENGTH,
    )
    app.json.ensure_ascii = False  # 让 JSON 直接输出中文
    if test_config:
        app.config.update(test_config)

    # ---------------- 数据库 ----------------
    def get_db() -> sqlite3.Connection:
        if "db" not in g:
            db = sqlite3.connect(app.config["DATABASE"])
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            g.db = db
        return g.db

    @app.teardown_appcontext
    def close_db(exception=None):  # noqa: ANN001
        db = g.pop("db", None)
        if db is not None:
            db.close()

    def initialize_database() -> None:
        path = Path(app.config["DATABASE"])
        path.parent.mkdir(parents=True, exist_ok=True)

        with closing(sqlite3.connect(path)) as db:
            existing = {
                row[1]
                for row in db.execute("PRAGMA table_info(messages)").fetchall()
            }

            if not existing:
                db.executescript(CREATE_TABLE_SQL)
            else:
                missing = {k: v for k, v in MIGRATION_COLUMNS.items() if k not in existing}
                if missing:
                    if config.BACKUP_DB_ON_MIGRATE and path.exists():
                        backup = path.with_suffix(f".bak-{datetime.now():%Y%m%d%H%M%S}.db")
                        backup.write_bytes(path.read_bytes())
                        app.logger.info("表结构升级前已备份数据库 → %s", backup.name)
                    for column, ddl in missing.items():
                        db.execute(f"ALTER TABLE messages ADD COLUMN {ddl}")
            db.commit()

    initialize_database()
    # 云端首次启动（或数据库被重建）时补几条示例留言，避免页面空白
    # 测试环境下不填充，保证用例从空库开始
    if not test_config:
        with closing(sqlite3.connect(app.config["DATABASE"])) as probe:
            if not probe.execute("SELECT COUNT(*) FROM messages").fetchone()[0]:
                seeds.seed_if_empty(app.config["DATABASE"], app.logger)

    # ---------------- 路由（全部挂在 /学号 下） ----------------
    treehole = Blueprint(
        "treehole",
        __name__,
        static_folder=str(PUBLIC_DIR),
        static_url_path="/static",
    )

    @treehole.get("/")
    def index():
        return send_from_directory(treehole.static_folder, "index.html")

    @treehole.get("/api/meta")
    def meta():
        return jsonify(
            student_id=app.config["STUDENT_ID"],
            student_name=app.config["STUDENT_NAME"],
            max_content=app.config["CONTENT_MAX_CHARS"],
            max_nickname=app.config["MAX_NICKNAME_LENGTH"],
        )

    @treehole.get("/api/messages")
    def list_messages():
        rows = get_db().execute(
            "SELECT id, nickname, content, time, likes, ip, province "
            "FROM messages ORDER BY id DESC"
        ).fetchall()
        return jsonify([_row_to_dict(row) for row in rows])

    @treehole.post("/api/messages")
    def create_message():
        payload = request.get_json(silent=True) or {}
        content = (payload.get("content") or "").strip()
        nickname = (payload.get("nickname") or "").strip()

        if not nickname:
            return jsonify(error="请先填写昵称"), 400
        if not content:
            return jsonify(error="留言内容不能为空"), 400
        if len(nickname) > app.config["MAX_NICKNAME_LENGTH"]:
            return jsonify(error="昵称太长了"), 400
        if len(content) > app.config["CONTENT_MAX_CHARS"]:
            return jsonify(error=f"留言最多 {app.config['CONTENT_MAX_CHARS']} 字"), 400

        ip = _client_ip()
        _country, province = geo.lookup(ip)
        created_at = _now_text()

        db = get_db()
        cursor = db.execute(
            "INSERT INTO messages (nickname, content, time, likes, ip, province) "
            "VALUES (?, ?, ?, 0, ?, ?)",
            (nickname, content, created_at, ip, province),
        )
        db.commit()

        row = db.execute(
            "SELECT id, nickname, content, time, likes, ip, province FROM messages WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
        return jsonify(_row_to_dict(row)), 201

    @treehole.delete("/api/messages/<int:message_id>")
    def delete_message(message_id: int):
        db = get_db()
        cursor = db.execute("DELETE FROM messages WHERE id = ?", (message_id,))
        db.commit()
        if cursor.rowcount == 0:
            return jsonify(error="留言不存在或已删除"), 404
        return jsonify(success=True, id=message_id)

    @treehole.post("/api/messages/<int:message_id>/like")
    def like_message(message_id: int):
        """点赞接口：likes = likes + 1，返回最新赞数给前端局部更新。"""
        db = get_db()
        cursor = db.execute(
            "UPDATE messages SET likes = likes + 1 WHERE id = ?", (message_id,)
        )
        db.commit()
        if cursor.rowcount == 0:
            return jsonify(error="留言不存在"), 404

        likes = db.execute(
            "SELECT likes FROM messages WHERE id = ?", (message_id,)
        ).fetchone()["likes"]
        return jsonify(success=True, id=message_id, likes=int(likes or 0))

    app.register_blueprint(treehole, url_prefix="/" + str(app.config["STUDENT_ID"]))

    # 根路径友好跳转到 /学号/
    @app.get("/")
    def root():
        return redirect(url_for("treehole.index"))

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    @app.after_request
    def add_headers(response):
        # 便于 ngrok 之外的反向代理识别真实 IP
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        return response

    return app


app = create_app()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    print(f"树洞已启动： http://127.0.0.1:3000/{config.STUDENT_ID}/")
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 3000)), debug=False)
