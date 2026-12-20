# Flask 数据库操作入门课：用 SQLite 保存留言

**适合对象：** 学过 Python 基础、正在学习 Flask 的初学者  
**建议课时：** 45–60 分钟  
**示例项目：** TreeHole 留言板

## 一、学完本课要会什么

学完后，你应该能够：

1. 说明 Flask、数据库驱动和 SQLite 各自做什么。
2. 连接 SQLite 数据库，并创建数据表。
3. 使用 SQL 完成增、查、改、删（CRUD）。
4. 在 Flask 请求中安全地读取和写入数据库。
5. 知道何时提交事务、如何关闭连接，以及怎样测试数据库接口。

## 二、先看数据从哪里流到哪里

```text
浏览器发出 HTTP 请求
        ↓
Flask 路由函数接收请求
        ↓
Python sqlite3 执行 SQL
        ↓
SQLite 读取或更新 treehole.db
        ↓
Flask 把结果转换为 JSON 返回浏览器
```

- **Flask** 负责 URL 路由、请求解析和 HTTP 响应。
- **SQLite** 负责长期保存数据；本项目的数据库是项目目录下的 `treehole.db` 文件。
- **sqlite3** 是 Python 自带的 SQLite 数据库驱动，负责让 Python 执行 SQL。
- **SQL** 是查询和修改关系型数据库的语言。

Flask 本身不是数据库，也不强制使用某一种数据库。本项目直接使用 Python 标准库 `sqlite3`，没有使用 ORM（例如 SQLAlchemy）。直接写 SQL 能帮助初学者看清数据库操作本身；项目扩大后，可以再学习 ORM 和数据库迁移工具。

## 三、认识表结构

TreeHole 使用一张 `messages` 表保存留言：

```sql
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content TEXT,
    time TEXT
);
```

可以把表想象成一张表格：

| 列名 | 用途 | 示例 |
|---|---|---|
| `id` | 每条留言的唯一编号 | `18` |
| `content` | 留言正文 | `今天辛苦了` |
| `time` | 留言时间 | `12/7/2026, 9:00:00 AM` |

`PRIMARY KEY` 表示主键；`AUTOINCREMENT` 让 SQLite 自动分配递增编号。`IF NOT EXISTS` 让程序重复启动时不会重复创建表。

> **注意：** `CREATE TABLE IF NOT EXISTS` 只会在表不存在时创建表，不会自动给已有表添加新列。表结构发生变化时，需要设计数据库迁移；不要认为改了建表 SQL 就会自动更新旧数据库。

## 四、连接数据库：一条请求用一个连接

在 Flask 中，不要在每个路由里反复复制连接代码，也不要把一个 SQLite 连接当成全局共享对象。本项目把当前请求使用的连接放在 Flask 的 `g` 对象中，并在请求结束时关闭：

```python
import sqlite3
from pathlib import Path
from flask import Flask, g

app = Flask(__name__)
project_dir = Path(__file__).resolve().parent
app.config["DATABASE"] = str(project_dir / "treehole.db")

def get_db():
    if "db" not in g:
        db = sqlite3.connect(app.config["DATABASE"])
        db.row_factory = sqlite3.Row
        g.db = db
    return g.db

@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()
```

- `g` 是 Flask 为当前应用上下文提供的临时存储，适合在同一次请求的多个函数间共享连接；它不是长期数据存储。
- `sqlite3.Row` 让查询结果既能按列名访问（`row["content"]`），也能方便地转成字典供 JSON 使用。
- `teardown_appcontext` 会在请求结束时运行清理函数，避免连接一直占用资源。
- 本项目用 `Path(__file__).resolve().parent / "treehole.db"` 定位数据库，让数据库位置不依赖启动命令所在的当前目录。

## 五、首次启动时创建表

`app.py` 在创建 Flask 应用时执行初始化：

```python
from contextlib import closing
import sqlite3

def initialize_database(database_path):
    with closing(sqlite3.connect(database_path)) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT,
                time TEXT
            )
        """)
```

这里使用 `closing` 确保初始化用的连接关闭。实际项目中，如果一次初始化包含多条需要一起成功或失败的写操作，应使用事务并明确处理提交和回滚。

## 六、CRUD：数据库最常见的四类操作

CRUD 是四个英文单词的缩写：

| 操作 | SQL | TreeHole 中的用途 |
|---|---|---|
| Create（新增） | `INSERT` | 发布留言 |
| Read（查询） | `SELECT` | 加载留言列表 |
| Update（更新） | `UPDATE` | 修改留言（当前项目尚未提供此 API） |
| Delete（删除） | `DELETE` | 删除留言 |

### 1. 查询留言：SELECT

```python
rows = get_db().execute(
    "SELECT * FROM messages ORDER BY id DESC"
).fetchall()

messages = [dict(row) for row in rows]
```

- `execute()` 执行 SQL。
- `fetchall()` 取回所有结果；只需要一条时可用 `fetchone()`。
- `ORDER BY id DESC` 按编号从大到小排列，让较新的留言排在前面。
- 转成字典后，Flask 可以通过 `jsonify(messages)` 返回 JSON 数组。

### 2. 新增留言：INSERT

```python
with get_db() as db:
    cursor = db.execute(
        "INSERT INTO messages (content, time) VALUES (?, ?)",
        (content, time),
    )
    new_id = cursor.lastrowid
```

`?` 是 SQL 参数占位符，第二个参数中的值会安全地绑定到占位符。**不要**用字符串拼接把用户输入直接写进 SQL：

```python
# 不安全：不要这样拼接 SQL
sql = f"INSERT INTO messages (content) VALUES ('{content}')"
```

参数绑定能避免 SQL 注入，也能正确处理引号等特殊字符。请始终让 SQL 结构固定、让用户输入通过参数传入。

### 3. 修改留言：UPDATE

TreeHole 当前没有修改留言的路由，但数据库操作可以这样写：

```python
with get_db() as db:
    cursor = db.execute(
        "UPDATE messages SET content = ? WHERE id = ?",
        (new_content, message_id),
    )
    changed_rows = cursor.rowcount

if changed_rows == 0:
    # 没有找到对应 id
    ...
```

`WHERE` 条件非常重要：没有 `WHERE id = ?`，就可能把整张表的所有留言都更新。

### 4. 删除留言：DELETE

```python
with get_db() as db:
    cursor = db.execute(
        "DELETE FROM messages WHERE id = ?",
        (message_id,),
    )
    deleted_rows = cursor.rowcount

if deleted_rows == 0:
    # 没有找到对应 id
    ...
```

同样要确认 `WHERE` 条件正确，否则可能删除整张表的数据。`rowcount` 可以用来判断是否真的删除了记录。

## 七、把数据库操作接到 Flask 路由

一个 Flask API 通常把几件事串起来：解析请求、验证输入、执行 SQL、转换结果、返回 HTTP 响应。TreeHole 的新增接口采用这个顺序：

```python
from datetime import datetime
from flask import jsonify, request

@app.post("/api/messages")
def create_message():
    payload = request.get_json(silent=True)
    content = payload.get("content") if isinstance(payload, dict) else None

    if not isinstance(content, str) or not content:
        return jsonify(error="内容不能为空"), 400

    now = datetime.now()
    hour = now.hour % 12 or 12
    time = (
        f"{now.month}/{now.day}/{now.year}, "
        f"{hour}:{now.minute:02d}:{now.second:02d} "
        f"{'AM' if now.hour < 12 else 'PM'}"
    )

    try:
        with get_db() as db:
            cursor = db.execute(
                "INSERT INTO messages (content, time) VALUES (?, ?)",
                (content, time),
            )
            message_id = cursor.lastrowid
    except sqlite3.Error:
        app.logger.exception("Failed to create message")
        return jsonify(error="留言发送失败"), 500

    return jsonify(id=message_id, content=content), 200
```

状态码的入门含义：

- `200`：请求成功。
- `400`：客户端提交的数据不符合要求，例如内容为空。
- `404`：要查询或删除的记录不存在。
- `500`：服务器执行数据库操作时发生错误。

不要把数据库异常伪装成成功响应。记录异常日志，并返回合适的错误状态码和明确的响应内容。

## 八、事务：让一组写操作一起成功或失败

下面的写法中，`with db:` 是 SQLite 连接的事务上下文：

```python
with get_db() as db:
    db.execute(
        "INSERT INTO messages (content, time) VALUES (?, ?)",
        (content, time),
    )
```

成功退出时事务提交；发生异常时事务回滚。这样可以避免写操作只做了一半。

> `with db:` 管理事务，但**不会关闭连接**。连接仍由前面的 `close_db()` 在 Flask 应用上下文结束时关闭。

## 九、在测试中使用临时数据库

测试时不要把测试数据写进真实的 `treehole.db`。TreeHole 的 `create_app` 支持传入测试配置，现有测试为每次测试创建临时数据库：

```python
app = create_app({
    "TESTING": True,
    "DATABASE": "/tmp/treehole-test.db",
})
client = app.test_client()
```

通过 Flask 测试客户端可以直接测试 API，不必真的打开浏览器：

```python
response = client.post(
    "/api/messages",
    json={"content": "测试留言"},
)
assert response.status_code == 200

response = client.get("/api/messages")
assert response.json[0]["content"] == "测试留言"
```

运行项目测试：

```bash
python -m unittest discover -s tests -v
```

## 十、常见错误与检查方法

1. **数据库文件出现在意料之外的目录**：检查数据库路径；优先用 `Path(__file__)` 构造绝对路径，而不是依赖启动时的当前目录。
2. **写入数据后刷新就消失**：确认写操作是否在事务中成功提交，且读取和写入使用的是同一个数据库文件。
3. **修改建表 SQL 后旧数据库没变化**：`IF NOT EXISTS` 不会修改已存在的表，需要迁移旧表结构或在开发阶段谨慎重建测试数据库。
4. **SQL 查询结果不能直接返回 JSON**：将 `sqlite3.Row` 转成普通字典，例如 `[dict(row) for row in rows]`。
5. **用户输入导致 SQL 报错或存在安全风险**：用 `?` 占位符绑定参数，不能拼接 SQL。
6. **数据库锁定或资源未释放**：缩短事务时间，并确保请求结束时关闭连接。

## 十一、课堂练习

1. 查询留言总数，并把数量返回给客户端。
2. 为留言增加 `PUT /api/messages/<id>` 接口，使用 `UPDATE` 修改内容。
3. 删除不存在的 ID 时返回 `404`，并写测试验证。
4. 思考：如果留言还要保存用户昵称和更新时间，表结构需要增加哪些列？已有数据库如何升级？

## 本课总结

- Flask 处理 Web 请求，`sqlite3` 执行 SQL，SQLite 文件保存数据。
- CRUD 分别对应 `INSERT`、`SELECT`、`UPDATE`、`DELETE`。
- 使用 `g` 保存当前请求的连接，并在 `teardown_appcontext` 中关闭。
- 使用参数占位符传递用户输入；写操作通过事务提交或回滚。
- 测试要使用独立数据库，避免污染真实数据。
