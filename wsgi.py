"""PythonAnywhere / 任意 WSGI 服务器的入口文件。

PythonAnywhere 的 Web 配置里把 WSGI 文件指向本文件即可，
不需要改任何代码：应用本身的路径、数据库路径都基于项目目录计算。
"""

import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app import app as application  # noqa: E402

# PythonAnywhere 上 Web 进程只读挂载源码目录时，可把数据库放到可写目录：
#   export TREEHOLE_DB=/home/<用户名>/data/treehole.db
_db_override = os.environ.get("TREEHOLE_DB")
if _db_override:
    application.config["DATABASE"] = _db_override
