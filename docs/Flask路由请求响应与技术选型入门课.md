# Flask 路由、请求与响应：入门课及后端技术选型

- **适合对象：** 学过 Python 基础、了解 HTTP 和 HTML/JavaScript 基础的初学者
- **建议课时：** 60–90 分钟
- **示例项目：** TreeHole 留言板

## 一、学习目标

学完后，你应该能够：

1. 解释浏览器请求如何经过 Flask 路由并变成 HTTP 响应。
2. 设计简单路由，并区分路径参数、查询参数、请求体和请求头。
3. 解析 JSON 请求、验证输入并返回合适的状态码。
4. 使用 Flask 测试客户端验证接口。
5. 结合业务和团队情况，比较 Flask/Python 与 Node.js/Express 技术路线。

## 二、先分清几个概念

- **HTTP**：浏览器和服务器之间交换请求与响应的协议。
- **路由（route）**：把“HTTP 方法 + URL 路径”映射到一段处理代码。
- **请求（request）**：客户端发送的方法、路径、请求头和数据。
- **响应（response）**：服务器返回的状态码、响应头和内容。
- **Flask**：Python Web 框架，负责路由、请求上下文和响应构造。

一次典型交互如下：

```text
浏览器 fetch()
  → HTTP 请求（方法、URL、headers、body）
  → Flask 匹配路由
  → 路由函数读取并验证请求
  → 调用业务逻辑/数据库
  → Flask 返回状态码、headers 和 body
  → 浏览器读取 JSON 并更新页面
```

## 三、Flask 路由：什么请求由哪个函数处理

一个 Flask 路由由路径和 HTTP 方法共同决定：

```python
from flask import Flask, jsonify

app = Flask(__name__)

@app.get("/")
def index():
    return "欢迎来到 TreeHole"

@app.get("/api/messages/<int:message_id>")
def get_message(message_id):
    return jsonify(id=message_id)
```

- `@app.get("/")` 表示处理 `GET /`。
- `@app.get("/api/messages/<int:message_id>")` 中的 `message_id` 是路径参数，`int` 转换器会把它转换成整数。
- 常见转换器有 `string`（默认）、`int`、`float`、`path`、`uuid`。
- 路径参数通常表示资源身份，例如 `/api/messages/42` 中的 `42`。

TreeHole 当前的删除路由是：

```python
@app.delete("/api/messages/<message_id>")
def delete_message(message_id):
    ...
```

它没有使用 `int` 转换器，因此函数收到的是字符串；数据库查询后再判断记录是否存在。这让当前路由能对不存在的留言返回项目定义的 JSON `404` 错误。

### HTTP 方法通常代表什么

| 方法 | 常见用途 | TreeHole 示例 |
|---|---|---|
| `GET` | 读取资源，不应修改数据 | `GET /api/messages` |
| `POST` | 新建资源或执行操作 | `POST /api/messages` |
| `PUT` | 整体替换资源 | 可用于完整更新一条留言 |
| `PATCH` | 部分更新资源 | 可用于只修改留言内容 |
| `DELETE` | 删除资源 | `DELETE /api/messages/42` |

Flask 路由默认处理 `GET`；也可以用 `@app.post(...)`、`@app.put(...)`、`@app.delete(...)` 等装饰器，或用 `@app.route(..., methods=[...])` 指定方法。

### 路径参数和查询参数不是一回事

```text
/api/messages/42?include_time=true
```

- `42` 是路径参数，用来定位留言。
- `include_time=true` 是查询参数，用来调整查询方式。

Flask 查询参数可通过 `request.args` 获取：

```python
from flask import request, jsonify

@app.get("/api/messages")
def list_messages():
    limit = request.args.get("limit", default=20, type=int)
    return jsonify(limit=limit)
```

请求 `/api/messages?limit=10` 时，`limit` 的值是整数 `10`。用户可以手动修改 URL，因此仍需检查参数范围，例如拒绝负数或设置最大值。

生成 URL 时，优先使用 `url_for()`，避免在多个地方硬编码路径：

```python
from flask import url_for

message_url = url_for("get_message", message_id=42)
```

`get_message` 是路由函数名。路由调整后，使用 `url_for()` 的代码通常不必逐处改写 URL。

## 四、请求数据：客户端把什么交给服务器

Flask 的 `request` 对象表示当前请求。常用数据位置如下：

| 数据位置 | Flask 读取方式 | 例子 |
|---|---|---|
| 路径参数 | 路由函数参数 | `/users/42` |
| 查询参数 | `request.args` | `?page=2` |
| JSON 请求体 | `request.get_json()` | `{"content":"你好"}` |
| HTML 表单 | `request.form` | 登录表单字段 |
| 请求头 | `request.headers` | `Authorization` |
| 上传文件 | `request.files` | 图片或附件 |

### 读取 JSON

前端通常这样发送 JSON：

```javascript
fetch("/api/messages", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ content: "大家好" })
});
```

Flask 可以这样解析和验证：

```python
from flask import request, jsonify

@app.post("/api/echo")
def echo():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="请求内容必须是 JSON 对象"), 400

    content = payload.get("content")
    if not isinstance(content, str) or not content.strip():
        return jsonify(error="content 不能为空"), 400

    return jsonify(received=content), 200
```

- `request.get_json()` 按 JSON 解析请求体；客户端应发送 `Content-Type: application/json`。
- `silent=True` 会在解析失败时返回 `None`，不会自动抛出解析异常，所以路由需要自行验证类型和必填字段。
- 输入验证应在写数据库或执行业务操作之前完成。

### 读取表单和请求头

```python
username = request.form.get("username", "")
authorization = request.headers.get("Authorization")
```

文件上传通常从 `request.files` 读取。上传文件需要限制大小和类型；客户端提供的文件名不可信，不能直接当服务器路径使用。

## 五、响应数据：服务器如何回答

Flask 视图函数可以返回字符串、模板或响应对象。JSON API 通常使用 `jsonify()`：

```python
return jsonify(id=42, content="大家好"), 200
```

也可以返回 JSON 列表：

```python
return jsonify([
    {"id": 42, "content": "大家好"},
    {"id": 41, "content": "早上好"},
])
```

常见状态码：

| 状态码 | 含义 | 常见场景 |
|---|---|---|
| `200 OK` | 请求成功 | 查询成功、更新成功 |
| `201 Created` | 资源已创建 | 创建留言成功 |
| `204 No Content` | 成功但没有响应正文 | 删除成功且不返回 JSON |
| `400 Bad Request` | 请求数据不合法 | JSON 缺字段、内容为空 |
| `401 Unauthorized` | 未认证 | 用户没有登录或令牌无效 |
| `403 Forbidden` | 无权执行 | 已登录但无权限 |
| `404 Not Found` | 资源不存在 | 指定 ID 没有对应留言 |
| `500 Internal Server Error` | 服务端错误 | 数据库或未预期异常 |

TreeHole 当前 POST 接口成功时返回 `200`，删除不存在的留言时返回 `404`。设计新建资源的 REST API 时，通常可以使用 `201 Created`；最重要的是接口对前端保持清晰、一致的约定。

给响应添加自定义 Header：

```python
response = jsonify(status="ok")
response.headers["X-App-Name"] = "TreeHole"
return response, 200
```

**每条路由都必须结束请求并返回响应。** 不要让处理函数在某些分支中意外返回 `None`，也不要把数据库异常包装成成功响应。

## 六、把 TreeHole 的 API 串起来

当前项目提供以下接口：

```text
GET    /api/messages       查询所有留言
POST   /api/messages       新增留言
DELETE /api/messages/<id>  删除一条留言
```

以新增接口为例：

1. 浏览器发送 JSON 请求体。
2. Flask 匹配 `POST /api/messages`。
3. `request.get_json()` 读取请求体。
4. 路由验证 `content` 是非空字符串。
5. 数据库执行参数化 `INSERT`。
6. Flask 用 `jsonify()` 返回新留言 JSON；错误时返回对应状态码。

前端根据 HTTP 响应判断成功或失败：

```javascript
const response = await fetch("/api/messages", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ content: "大家好" })
});

const result = await response.json();
if (!response.ok) {
  throw new Error(result.error || "请求失败");
}
```

`fetch()` 遇到 `400` 或 `500` 时通常仍会正常完成 Promise；前端应检查 `response.ok` 或 `response.status`，不能只判断有没有网络异常。

## 七、使用测试客户端验证路由

Flask 的 `test_client()` 可以模拟 HTTP 请求，不必手动打开浏览器：

```python
response = client.post(
    "/api/messages",
    json={"content": "测试留言"},
)

assert response.status_code == 200
assert response.get_json()["content"] == "测试留言"
```

还应覆盖错误路径，例如缺少 `content` 时是否返回 `400`，删除不存在的 ID 时是否返回 `404`。本项目的测试位于 `tests/test_app.py`，运行命令：

```bash
python -m unittest discover -s tests -v
```

## 八、Flask/Python 与 Node.js/Express：先公平比较

先注意比较对象并不完全同层：

- **Flask** 是 Python Web 框架。
- **Node.js** 是 JavaScript 运行时；企业项目通常还会搭配 Express、Fastify 或 NestJS 等 Web 框架。
- 因此下文比较的是 **Python + Flask** 与 **Node.js + Express（常搭配 TypeScript）** 两条常见路线，而不是把 Flask 和 Node.js 当成同类产品。

同一个“按 ID 读取留言”路由，两边写法大致如下：

```python
# Flask
@app.get("/api/messages/<int:message_id>")
def get_message(message_id):
    return jsonify(id=message_id), 200
```

```javascript
// Node.js + Express
app.get("/api/messages/:id", (req, res) => {
  const id = Number(req.params.id);
  return res.status(200).json({ id });
});
```

Express 读取 JSON 还需先注册内置中间件：

```javascript
app.use(express.json());
```

Flask 的常用请求数据入口是 `request.args`、`request.form`、`request.get_json()`；Express 中对应常见入口是 `req.query`、`req.body`、`req.params`。Express 通过 `res.status(...).json(...)` 返回 JSON；Flask 通常用 `jsonify(...)` 和状态码元组。

### 路线对比

| 维度 | Python + Flask | Node.js + Express / TypeScript |
|---|---|---|
| 语言 | Python；语法简洁，适合脚本、自动化、数据处理 | JavaScript 或 TypeScript；可与浏览器前端共享语言和类型定义 |
| 框架风格 | Flask 核心精简，项目结构和扩展由团队选择 | Express 核心精简，依赖中间件组合；TypeScript、NestJS 等可提供更多结构 |
| I/O 并发 | 常规 Flask 部署基于 WSGI，由 WSGI Server 配置 worker/thread；Flask 支持 async 视图，但仍是一请求占用一个 worker 的请求周期 | Node 事件循环擅长协调非阻塞 I/O；CPU 密集同步代码会阻塞事件循环，需要拆分或交给 Worker/后台服务 |
| 生态优势 | 数据分析、机器学习、科学计算、自动化和 Python 服务端库丰富 | Web、实时通信、前端工具链和 npm 生态丰富 |
| 常见代价 | 需要选定 WSGI 部署方案、worker 配置；团队需统一 Flask 扩展和项目规范 | 异步控制流、Promise 和错误处理需统一规范；CPU 重任务需要额外处理 |
| 适合场景示例 | 团队以 Python 为主；数据/AI 服务；普通 JSON API、内部工具、课程项目 | 团队以 JS/TS 为主；前后端共用类型；BFF、实时 I/O 服务、WebSocket 应用 |

这些是倾向，不是限制。Node.js 并不自动保证高吞吐；Flask 也不意味着无法扩展。数据库、缓存、网络调用、部署配置、代码质量和工作负载都可能比框架本身更影响实际表现。

### 关于“同步”和“异步”的重要边界

- Node.js 利用事件循环处理大量非阻塞 I/O，但某个请求若执行很重的同步 CPU 任务，会占住事件循环，影响其他请求。
- Flask 默认是 WSGI 应用。Flask 支持 `async def` 视图，但 async 主要让单个请求里的多个 I/O 等待可以并发；它不会自动把一个 WSGI worker 变成可同时处理无限请求的 async server。
- Flask 项目可通过多个 WSGI worker、反向代理和横向扩展来服务生产流量。若应用主要依赖异步任务、长连接或 WebSocket，应评估 ASGI 框架/适配器或其它适合该负载的方案。
- CPU 密集型任务不应只靠更换 Web 框架解决；可考虑任务队列、独立计算服务、缓存或 Worker 进程。

## 九、企业界如何做后端技术选型

成熟团队通常不会只问“哪个框架跑分最高”，而是综合以下约束：

1. **业务负载**：CRUD API、实时通信、批处理、文件/图像处理、机器学习推理，哪个才是主要工作？
2. **现有团队能力**：团队熟悉什么语言？招聘、代码审查、值班和交接成本如何？
3. **组织已有平台**：公司是否已有标准容器镜像、部署流水线、认证、日志、监控、密钥管理和安全扫描？
4. **依赖与集成**：要接哪些数据库、云服务、消息系统、SDK、数据/AI 工具？关键依赖是否稳定、可维护？
5. **非功能要求**：吞吐、尾延迟、可用性、扩展方式、合规、审计和数据驻留要求是什么？
6. **全生命周期成本**：开发速度只是其中一部分；还要算测试、升级、漏洞修复、部署、运维和长期维护。
7. **用代表性原型验证**：用真实依赖和相近数据量测 p95/p99 延迟、吞吐、CPU/内存、失败恢复和开发周期；不要只用 hello-world 基准决定。
8. **制定平台规范并允许有依据的例外**：统一依赖管理、API 规范、观测与安全基线；不同团队确有不同负载时，允许架构评审后的例外，避免每个服务随意另起一套技术栈。

### 一个实用的初筛方法

- 团队主力是 Python，项目要接数据科学/机器学习库，API 负载普通：先评估 Flask 或团队标准的 Python Web 框架。
- 团队主力是 TypeScript，已有 Node 平台，希望共享前后端类型或构建实时 I/O：先评估 Node.js 路线。
- 业务核心是高并发 WebSocket、长连接或 async I/O：先定义具体并发、延迟和部署要求，再比较 Node、ASGI 等方案；不要只因为“Flask 是同步”或“Node 是异步”就直接下结论。
- 业务核心是 CPU 密集计算：先考虑任务隔离与计算架构，Web 层使用 Python 或 Node 并不能单独解决阻塞问题。
- 两条路线都能满足要求时，优先选择团队已能稳定部署、监控、排障和招聘的路线。

## 十、TreeHole 项目的选型思考

TreeHole 是一个小型课程留言板，主要功能是静态页面、JSON API 和 SQLite CRUD。Python + Flask 足以清晰展示 Web 后端基础；此前的 Node.js + Express 也完全可以实现同样的功能。

本项目切换到 Flask 的直接原因是教学目标变为 Flask/Python，不是因为 Flask 在所有场景下都优于 Node.js。技术选型要服从课程目标和项目约束。

无论采用哪条路线，生产部署都不能只把开发服务器暴露到公网。Flask 应使用合适的 WSGI Server/平台；Node.js 也需要可靠的进程管理、反向代理或容器平台、日志监控和安全配置。

## 本课总结

- 路由由 HTTP 方法和路径共同确定。
- 路径参数、查询参数、请求体和请求头来源不同，应按用途读取并验证。
- API 响应由状态码、响应头和响应体组成；前后端都要明确处理错误状态。
- Flask 与 Express 都能构建常见 Web API；Node.js 是运行时，Express 是框架。
- 企业选型看业务负载、团队能力、生态、运维、安全和总成本，并用代表性原型验证。

## 官方资料

- [Flask Quickstart：Routing、HTTP Methods、Request Data](https://flask.palletsprojects.com/en/stable/quickstart/)
- [Flask Async/Await 与性能说明](https://flask.palletsprojects.com/en/stable/async-await/)
- [Flask Production Deployment](https://flask.palletsprojects.com/en/stable/deploying/)
- [Express Routing](https://expressjs.com/en/guide/routing/)
- [Express Middleware](https://expressjs.com/en/guide/using-middleware/)
- [Node.js：Don't Block the Event Loop](https://nodejs.org/en/learn/asynchronous-work/dont-block-the-event-loop)
