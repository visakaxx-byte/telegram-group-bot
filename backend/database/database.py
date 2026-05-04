"""
Telegram 群组智能客服系统 - 数据库连接管理
使用 asyncpg 进行异步数据库操作
"""

import asyncpg
from typing import Optional
from contextlib import asynccontextmanager
import logging

logger = logging.getLogger(__name__)


class Database:
    """数据库连接池管理器"""

    def __init__(self):
        self.pool: Optional[asyncpg.Pool] = None
        self._config = {}

    async def connect(
        self,
        host: str = "localhost",
        port: int = 5432,
        database: str = "telegram_group_bot",
        user: str = "postgres",
        password: str = "postgres",
        min_size: int = 10,
        max_size: int = 20,
        command_timeout: float = 60.0,
        **kwargs
    ):
        """
        创建数据库连接池

        Args:
            host: 数据库主机
            port: 数据库端口
            database: 数据库名称
            user: 用户名
            password: 密码
            min_size: 最小连接数
            max_size: 最大连接数
            command_timeout: 命令超时时间（秒）
        """
        if self.pool:
            logger.warning("Database pool already exists, closing old pool")
            await self.close()

        self._config = {
            "host": host,
            "port": port,
            "database": database,
            "user": user,
            "password": password,
            "min_size": min_size,
            "max_size": max_size,
            "command_timeout": command_timeout,
            **kwargs
        }

        try:
            self.pool = await asyncpg.create_pool(**self._config)
            logger.info(f"Database pool created: {database}@{host}:{port}")
        except Exception as e:
            logger.error(f"Failed to create database pool: {e}")
            raise

    async def close(self):
        """关闭数据库连接池"""
        if self.pool:
            await self.pool.close()
            self.pool = None
            logger.info("Database pool closed")

    @asynccontextmanager
    async def acquire(self):
        """
        获取数据库连接（上下文管理器）

        Usage:
            async with db.acquire() as conn:
                result = await conn.fetch("SELECT * FROM groups")
        """
        if not self.pool:
            raise RuntimeError("Database pool not initialized. Call connect() first.")

        async with self.pool.acquire() as connection:
            yield connection

    async def execute(self, query: str, *args, timeout: Optional[float] = None):
        """
        执行 SQL 语句（INSERT, UPDATE, DELETE）

        Args:
            query: SQL 查询语句
            *args: 查询参数
            timeout: 超时时间

        Returns:
            执行结果状态字符串
        """
        async with self.acquire() as conn:
            return await conn.execute(query, *args, timeout=timeout)

    async def fetch(self, query: str, *args, timeout: Optional[float] = None):
        """
        查询多行数据

        Args:
            query: SQL 查询语句
            *args: 查询参数
            timeout: 超时时间

        Returns:
            List[asyncpg.Record]: 查询结果列表
        """
        async with self.acquire() as conn:
            return await conn.fetch(query, *args, timeout=timeout)

    async def fetchrow(self, query: str, *args, timeout: Optional[float] = None):
        """
        查询单行数据

        Args:
            query: SQL 查询语句
            *args: 查询参数
            timeout: 超时时间

        Returns:
            Optional[asyncpg.Record]: 查询结果（单行）
        """
        async with self.acquire() as conn:
            return await conn.fetchrow(query, *args, timeout=timeout)

    async def fetchval(self, query: str, *args, column: int = 0, timeout: Optional[float] = None):
        """
        查询单个值

        Args:
            query: SQL 查询语句
            *args: 查询参数
            column: 列索引
            timeout: 超时时间

        Returns:
            查询结果（单个值）
        """
        async with self.acquire() as conn:
            return await conn.fetchval(query, *args, column=column, timeout=timeout)

    async def executemany(self, query: str, args_list, timeout: Optional[float] = None):
        """
        批量执行 SQL 语句

        Args:
            query: SQL 查询语句
            args_list: 参数列表
            timeout: 超时时间
        """
        async with self.acquire() as conn:
            return await conn.executemany(query, args_list, timeout=timeout)

    async def transaction(self):
        """
        创建事务上下文

        Usage:
            async with db.acquire() as conn:
                async with conn.transaction():
                    await conn.execute("INSERT INTO ...")
                    await conn.execute("UPDATE ...")
        """
        async with self.acquire() as conn:
            async with conn.transaction():
                yield conn

    async def init_schema(self, schema_file: str):
        """
        初始化数据库 Schema

        Args:
            schema_file: schema.sql 文件路径
        """
        try:
            with open(schema_file, 'r', encoding='utf-8') as f:
                schema_sql = f.read()

            async with self.acquire() as conn:
                await conn.execute(schema_sql)

            logger.info(f"Database schema initialized from {schema_file}")
        except Exception as e:
            logger.error(f"Failed to initialize schema: {e}")
            raise

    async def health_check(self) -> bool:
        """
        健康检查

        Returns:
            bool: 数据库是否正常
        """
        try:
            result = await self.fetchval("SELECT 1")
            return result == 1
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return False


# 全局数据库实例
db = Database()


# ============================================================================
# 便捷函数
# ============================================================================

async def get_db() -> Database:
    """获取数据库实例（用于依赖注入）"""
    return db


async def init_database(
    host: str = "localhost",
    port: int = 5432,
    database: str = "telegram_group_bot",
    user: str = "postgres",
    password: str = "postgres",
    schema_file: Optional[str] = None
):
    """
    初始化数据库连接

    Args:
        host: 数据库主机
        port: 数据库端口
        database: 数据库名称
        user: 用户名
        password: 密码
        schema_file: schema.sql 文件路径（可选）
    """
    await db.connect(
        host=host,
        port=port,
        database=database,
        user=user,
        password=password
    )

    if schema_file:
        await db.init_schema(schema_file)

    # 健康检查
    if await db.health_check():
        logger.info("Database connection established and healthy")
    else:
        raise RuntimeError("Database health check failed")


async def close_database():
    """关闭数据库连接"""
    await db.close()
