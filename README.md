# 树洞 TreeHole · Flask + SQLite 匿名留言板

《Web 开发技术》期末大作业。在原 TreeHole 脚手架基础上完成以下二次开发：

| 作业要求 | 实现位置 |
| --- | --- |
| 点赞功能（按钮 + 数字，AJAX 无刷新） | `public/script.js` 的 `likeMessage()`；`app.py` 的 `/api/messages/<id>/like` |
| 数据库增加 `likes` 字段 | `app.py` 的 `CREATE TABLE` 与自动迁移逻辑 |
| 输入校验（昵称为空 / 内容为空时阻止发送） | `public/script.js` 的 `validate()`，同时后端二次校验 |
| 界面美化（全新设计，非原模板） | `public/style.css` 全部重写：夜色森林主题 + 极光/星点/萤火虫/流星动态壁纸、颗粒与暗角、吸顶磨砂导航、卡片跟随光标高光、点赞光点迸发 |
| 访问路径改为 `/<学号>` | `Blueprint(url_prefix="/" + STUDENT_ID)`，见 `app.py` |
| 记录留言者 IP 并解析省份 | `services/geo.py` + `messages.ip` / `messages.province` 字段 |
| 公网访问 | 本地 Flask + ngrok（见下文“对外演示”） |

## 一、目录结构

```text
TreeHoleFlaskTodo/
├── app.py                  # 应用工厂、建表/迁移、全部路由（挂在 /学号 下）
├── config.py               # ★ 学号、姓名、字数上限等配置
├── requirements.txt        # 依赖（仅 Flask）
├── treehole.db             # SQLite 数据库（含留言、点赞、IP、省份）
├── services/
│   └── geo.py              # IP 归属地查询（内网识别 + 双接口兜底 + 缓存）
├── public/                 # 前端静态资源
│   ├── index.html
│   ├── style.css           # 全部重写
│   └── script.js           # 校验、点赞、删除、渲染
├── tests/
│   └── test_app.py         # 接口验收测试
├── docs/                   # 课程配套讲义（非运行必需）
└── README.md
```

## 二、本地运行

```powershell
cd D:\大三上\web\期末大作业\TreeHoleFlaskTodo
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

打开 <http://127.0.0.1:3000/249210317/>。
访问根路径 `/` 会自动 302 跳转到 `/学号/`。

> 学号、姓名在 `config.py` 顶部修改，改完重启服务即可。

## 三、接口说明

所有接口都在 `/学号` 前缀下：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/messages` | 全部留言，按 `id` 倒序，含 `likes`、`province`、`ip_masked` |
| POST | `/api/messages` | 新增留言，body：`{"nickname":"晚风","content":"..."}` |
| POST | `/api/messages/<id>/like` | 点赞：`UPDATE messages SET likes = likes + 1 WHERE id = ?` |
| DELETE | `/api/messages/<id>` | 删除留言 |
| GET | `/api/meta` | 学号、字数上限等站点信息 |

数据库表结构：

```sql
CREATE TABLE messages (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    nickname TEXT    NOT NULL DEFAULT '匿名',
    content  TEXT    NOT NULL,
    time     TEXT    NOT NULL,
    likes    INTEGER NOT NULL DEFAULT 0,
    ip       TEXT    NOT NULL DEFAULT '',   -- 留言者真实 IP
    province TEXT    NOT NULL DEFAULT ''    -- 解析出的省份
);
```

已有旧库（只有 id/content/time 三列）在启动时会自动 `ALTER TABLE` 补列，并在升级前生成
`treehole.bak-时间戳.db` 备份，不需要手动删库。

## 四、IP 与省份

- 取 IP：优先读 `X-Forwarded-For`（ngrok / 反向代理会写入），否则用 `remote_addr`。
- 解析：`services/geo.py` 先排除内网/回环地址（标记为“本机”），再用 `ipwho.is`（https）
  查询，失败时自动回退 `ip-api.com`，结果按 IP 缓存，超时 2 秒；查询失败记为“未知”，
  绝不阻塞留言。
- 页面上只展示省份和一个打码 IP（如 `112.10.*.*`），完整 IP 只留在数据库里。

## 五、对外演示（ngrok）

本机已把 ngrok 装在 `E:\ngrok\`，里面有 `ngrok.exe` 和双击即用的 `启动隧道.bat`。

1. 注册 <https://ngrok.com>，在后台（Dashboard → Your Authtoken）复制 Authtoken。
2. 只做一次的授权：

   ```powershell
   E:\ngrok\ngrok.exe config add-authtoken <你的 token>
   ```

3. 启动网站：双击项目根目录的 `启动服务.bat`（等价于 `python app.py`）。
4. 再双击 `E:\ngrok\启动隧道.bat`（等价于 `E:\ngrok\ngrok.exe http 3000`），
   窗口里 `Forwarding` 后面那行就是公网地址。
5. 在地址末尾加上 `/249210317/` 访问，例如
   `https://xxxx-xx-xx.ngrok-free.app/249210317/`（首次会看到 ngrok 提示页，点
   “Visit Site”）。
6. 把这个地址发给同学留言，页面就会显示各自来自哪个省。
7. 免费版地址每次重启隧道都会变，演示前重新复制一次即可。

## 六、测试

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

覆盖：`/学号/` 首页与静态资源、根路径跳转、增删查、空值/超长校验、点赞自增并持久化、
点赞不存在的留言返回 404。测试使用临时数据库，不会污染 `treehole.db`。

## 七、常见问题

- **CSS 不见了**：页面用的是相对路径 `static/style.css`，必须访问 `/学号/`（带结尾斜杠），
  不要直接双击打开 `public/index.html`。
- **点赞后刷新又变回去**：确认后端 `likes = likes + 1` 已 `commit()`；本项目的点赞值存在
  SQLite 里，刷新后会重新查询数据库。
- **省份显示“本机”**：用 `127.0.0.1` 打开时本来就是内网地址，属正常；公网通过 ngrok
  访问才会显示真实省份。
- **省份显示“未知”**：归属地接口超时或被拦截，重试即可，不影响留言本身。
## 八、云端部署（关掉电脑也能访问）

ngrok 依赖本机进程，关机就断。要真正长期可访问，把项目部署到云端 PaaS：

### Render（免费，作业选做项）

1. 项目根目录已备好 ender.yaml 与 Procfile，equirements.txt 里已加
   gunicorn（Windows 上会被自动跳过，不影响本地开发）。
2. 代码推到 GitHub 仓库（不要提交 .venv）。
3. Render 控制台 → **New + → Web Service** → 连接该仓库，Language 选 Python。
   - Build Command：pip install -r requirements.txt
   - Start Command：gunicorn app:app --bind 0.0.0.0: + 平台注入的 PORT
4. 部署完成后访问 https://<服务名>.onrender.com/249210317/。
5. 也可以直接用 Blueprint：**New + → Blueprint**，选择仓库，Render 会读取
   ender.yaml 自动建好服务。

### 需要注意的三点

- **免费实例会休眠**：约 15 分钟无人访问会挂起，下一个人打开要等 30~60 秒冷启动。
- **文件系统是临时的**：重新部署或实例重启后 	reehole.db 会被重置。作业允许这种情况；
  为了让页面不至于空白，seeds.py 会在数据库为空时自动写入 7 条不同省份的示例留言，
  用环境变量 SEED_DEMO=0 可关闭。
- **真实 IP 仍然可用**：Render 会带 X-Forwarded-For，_client_ip() 取第一个地址，
  省份解析照常工作。
## 九、PythonAnywhere 长期部署（免费、无需绑卡、不休眠）

线上地址：<https://liyuhe.pythonanywhere.com/249210317/>

1. 注册 <https://www.pythonanywhere.com> 的 Beginner（免费）账号，不需要信用卡。
2. **Consoles → Bash**：

   `ash
   git clone https://github.com/liyuhe315/notes.git treehole
   cd treehole
   pip3 install --user Flask
   `

3. **Web → Add a new web app → Manual configuration → Python 3.13**：

   - Source code：/home/<用户名>/treehole
   - Working directory：/home/<用户名>/treehole
   - Virtualenv：留空（依赖已装在用户目录）

4. 编辑 **WSGI configuration file**（/var/www/<用户名>_pythonanywhere_com_wsgi.py），
   清空后只保留：

   `python
   import sys
   sys.path.insert(0, "/home/<用户名>/treehole")
   from wsgi import application
   `

5. 回到 Web 页面点 **Reload**，访问 https://<用户名>.pythonanywhere.com/249210317/。

说明：免费账号需要每 3 个月在 Web 页面点一次 “Run until 1 month from today” 续期；
SQLite 数据库就在项目目录里，可以持久保存（不像 Render 会重置）。
