"""首次启动（或云端重建数据库）时写入的示例留言。

云端免费实例的文件系统是临时的，重新部署后 treehole.db 会被重置，
这里在数据库为空时自动补几条不同省份的留言，保证演示时页面不是空白。
用环境变量 SEED_DEMO=0 可以关掉这个行为。
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

DEMO_MESSAGES = [
    ("拾光的猫", "期末周的第 9 天，图书馆四楼的灯还亮着。有人陪着我一起熬夜，就没那么难熬了。", "浙江省", "112.10.34.21", 8),
    ("阿橘", "今天终于把拖了三周的实验报告交了。出门时下着小雨，食堂的糖醋里脊居然是热的。", "江苏省", "49.77.18.6", 15),
    ("三分糖", "第一次一个人去看了场电影，散场时天已经黑了。原来一个人也可以很好。", "广东省", "119.29.44.130", 23),
    ("南山的风", "考研倒计时 6 天，背不进去单词。但我还是想上岸，想看看不一样的风景。", "四川省", "171.88.51.9", 31),
    ("失眠的鲸鱼", "凌晨两点给妈妈打了电话，她没问我为什么哭，只说“回来吧，家里给你留着饭”。", "山东省", "58.56.77.203", 46),
    ("小满", "答辩完了，老师说“做得不错”。走出教学楼的那一刻，天空正好放晴。", "北京市", "106.121.9.88", 12),
    ("老树洞", "在这里说一句：谢谢每一个愿意听的人。树洞不会回复，但它一直在这里。", "湖北省", "111.60.3.47", 5),
]


def seed_if_empty(db_path: str | Path, logger=None) -> int:
    """数据库为空时写入示例留言，返回写入条数。"""
    if os.environ.get("SEED_DEMO", "1") == "0":
        return 0

    path = Path(db_path)
    with closing(sqlite3.connect(path)) as db:
        total = db.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        if total:
            return 0

        base = datetime.now() - timedelta(minutes=13 * len(DEMO_MESSAGES))
        rows = []
        for i, (nickname, content, province, ip, likes) in enumerate(DEMO_MESSAGES):
            when = (base + timedelta(minutes=13 * i)).strftime("%Y-%m-%d %H:%M:%S")
            rows.append((content, when, nickname, likes, ip, province))

        db.executemany(
            "INSERT INTO messages (content, time, nickname, likes, ip, province) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            rows,
        )
        db.commit()

    if logger:
        logger.info("数据库为空，已写入 %d 条示例留言", len(rows))
    return len(rows)
