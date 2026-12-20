"""项目配置：改这里即可，不用动业务代码。

STUDENT_ID 会决定全站访问前缀：http://127.0.0.1:3000/<STUDENT_ID>/
"""

STUDENT_ID = "249210317"        # 学号，同时决定访问前缀 /249210317/
STUDENT_NAME = "李雨昊"          # 姓名，展示在页脚

# 留言正文与昵称的长度上限
CONTENT_MAX_CHARS = 200
MAX_NICKNAME_LENGTH = 12

# 是否在启动时把旧数据库备份一份（表结构升级前）
BACKUP_DB_ON_MIGRATE = True
