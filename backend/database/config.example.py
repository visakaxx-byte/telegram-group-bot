"""
数据库配置文件示例
复制此文件为 config.py 并填入实际配置
"""

# 数据库配置
DATABASE_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "telegram_group_bot",
    "user": "postgres",
    "password": "postgres",
    "min_size": 10,  # 最小连接数
    "max_size": 20,  # 最大连接数
    "command_timeout": 60.0,  # 命令超时时间（秒）
}

# Schema 文件路径
SCHEMA_FILE = "schema.sql"

# 是否在启动时自动初始化数据库
AUTO_INIT_DB = True

# 是否在启动时插入示例数据
SEED_INITIAL_DATA = False
