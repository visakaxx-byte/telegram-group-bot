"""
Telegram 群组智能客服系统 - 数据库初始化脚本
"""

import asyncio
import asyncpg
import logging
from pathlib import Path
import sys

# 添加项目根目录到 Python 路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from database.database import Database

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def create_database_if_not_exists(
    host: str = "localhost",
    port: int = 5432,
    database: str = "telegram_group_bot",
    user: str = "postgres",
    password: str = "postgres"
):
    """
    创建数据库（如果不存在）

    Args:
        host: 数据库主机
        port: 数据库端口
        database: 数据库名称
        user: 用户名
        password: 密码
    """
    try:
        # 连接到 postgres 数据库
        conn = await asyncpg.connect(
            host=host,
            port=port,
            database="postgres",
            user=user,
            password=password
        )

        # 检查数据库是否存在
        exists = await conn.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1",
            database
        )

        if not exists:
            # 创建数据库
            await conn.execute(f'CREATE DATABASE {database}')
            logger.info(f"Database '{database}' created successfully")
        else:
            logger.info(f"Database '{database}' already exists")

        await conn.close()
        return True

    except Exception as e:
        logger.error(f"Failed to create database: {e}")
        return False


async def init_schema(
    db: Database,
    schema_file: str = None
):
    """
    初始化数据库 Schema

    Args:
        db: 数据库实例
        schema_file: schema.sql 文件路径
    """
    if schema_file is None:
        schema_file = Path(__file__).parent / "schema.sql"

    try:
        logger.info(f"Loading schema from {schema_file}")

        with open(schema_file, 'r', encoding='utf-8') as f:
            schema_sql = f.read()

        # 分割 SQL 语句（按分号分割，但保留函数定义中的分号）
        statements = []
        current_statement = []
        in_function = False

        for line in schema_sql.split('\n'):
            line = line.strip()

            # 跳过注释和空行
            if not line or line.startswith('--'):
                continue

            # 检测函数定义开始
            if 'CREATE FUNCTION' in line.upper() or 'CREATE OR REPLACE FUNCTION' in line.upper():
                in_function = True

            current_statement.append(line)

            # 检测语句结束
            if line.endswith(';'):
                if in_function:
                    # 检测函数定义结束
                    if '$$;' in line or 'END;' in line:
                        in_function = False
                        statements.append('\n'.join(current_statement))
                        current_statement = []
                else:
                    statements.append('\n'.join(current_statement))
                    current_statement = []

        # 执行每个语句
        async with db.acquire() as conn:
            for i, statement in enumerate(statements, 1):
                if statement.strip():
                    try:
                        await conn.execute(statement)
                        logger.debug(f"Executed statement {i}/{len(statements)}")
                    except Exception as e:
                        logger.error(f"Failed to execute statement {i}: {e}")
                        logger.error(f"Statement: {statement[:200]}...")
                        raise

        logger.info("Database schema initialized successfully")
        return True

    except Exception as e:
        logger.error(f"Failed to initialize schema: {e}")
        return False


async def seed_initial_data(db: Database):
    """
    插入初始数据

    Args:
        db: 数据库实例
    """
    try:
        logger.info("Seeding initial data...")

        # 检查是否已有数据
        count = await db.fetchval("SELECT COUNT(*) FROM knowledge_docs")
        if count > 0:
            logger.info("Initial data already exists, skipping seed")
            return True

        # 插入示例知识库文档
        sample_docs = [
            {
                "title": "公司介绍",
                "content": "我们是一家专业的跨境物流服务商，为俄罗斯商家提供中国商品采购和物流配送服务。",
                "category": "company",
                "language": "ru",
                "tags": ["公司", "介绍", "服务"]
            },
            {
                "title": "物流服务",
                "content": "我们提供空运、海运、陆运等多种物流方式，时效从7-30天不等，价格优惠。",
                "category": "logistics",
                "language": "ru",
                "tags": ["物流", "运输", "时效"]
            },
            {
                "title": "采购服务",
                "content": "我们可以帮您从1688、淘宝、拼多多等平台采购商品，支持验货、打包、贴标等增值服务。",
                "category": "procurement",
                "language": "ru",
                "tags": ["采购", "1688", "淘宝"]
            },
            {
                "title": "价格说明",
                "content": "物流费用按重量计算，首重500克起，续重每100克计费。具体价格请咨询客服。",
                "category": "pricing",
                "language": "ru",
                "tags": ["价格", "费用", "计费"]
            },
            {
                "title": "常见问题",
                "content": "Q: 多久能到货？A: 空运7-15天，海运20-30天。Q: 是否包清关？A: 是的，我们提供清关服务。",
                "category": "faq",
                "language": "ru",
                "tags": ["FAQ", "问题", "解答"]
            }
        ]

        for doc in sample_docs:
            await db.execute(
                """
                INSERT INTO knowledge_docs (title, content, category, language, tags, status)
                VALUES ($1, $2, $3, $4, $5, 'active')
                """,
                doc["title"],
                doc["content"],
                doc["category"],
                doc["language"],
                doc["tags"]
            )

        logger.info(f"Inserted {len(sample_docs)} sample knowledge documents")

        # 插入系统配置
        system_configs = [
            ("auto_reply_enabled", "true", "是否启用自动回复"),
            ("manual_takeover_enabled", "true", "是否启用人工接管"),
            ("ticket_timeout_hours", "24", "工单超时时间（小时）"),
            ("max_context_messages", "10", "对话上下文最大消息数"),
            ("rag_top_k", "3", "RAG 检索 Top K"),
            ("default_language", "ru", "默认语言"),
        ]

        for key, value, description in system_configs:
            await db.execute(
                """
                INSERT INTO system_config (key, value, description)
                VALUES ($1, $2, $3)
                ON CONFLICT (key) DO NOTHING
                """,
                key, value, description
            )

        logger.info(f"Inserted {len(system_configs)} system configurations")

        logger.info("Initial data seeded successfully")
        return True

    except Exception as e:
        logger.error(f"Failed to seed initial data: {e}")
        return False


async def verify_schema(db: Database):
    """
    验证数据库 Schema

    Args:
        db: 数据库实例
    """
    try:
        logger.info("Verifying database schema...")

        # 检查所有表是否存在
        expected_tables = [
            "groups",
            "merchants",
            "group_members",
            "messages",
            "conversations",
            "tickets",
            "knowledge_docs",
            "system_config"
        ]

        for table in expected_tables:
            exists = await db.fetchval(
                """
                SELECT EXISTS (
                    SELECT FROM information_schema.tables
                    WHERE table_schema = 'public'
                    AND table_name = $1
                )
                """,
                table
            )

            if exists:
                # 获取表的行数
                count = await db.fetchval(f"SELECT COUNT(*) FROM {table}")
                logger.info(f"✓ Table '{table}' exists ({count} rows)")
            else:
                logger.error(f"✗ Table '{table}' does not exist")
                return False

        logger.info("Database schema verification completed successfully")
        return True

    except Exception as e:
        logger.error(f"Failed to verify schema: {e}")
        return False


async def main():
    """主函数"""
    # 数据库配置（可以从环境变量或配置文件读取）
    DB_CONFIG = {
        "host": "localhost",
        "port": 5432,
        "database": "telegram_group_bot",
        "user": "postgres",
        "password": "postgres"
    }

    logger.info("=" * 60)
    logger.info("Telegram Group Bot - Database Initialization")
    logger.info("=" * 60)

    # 步骤 1: 创建数据库
    logger.info("\n[Step 1/4] Creating database...")
    success = await create_database_if_not_exists(**DB_CONFIG)
    if not success:
        logger.error("Failed to create database. Exiting.")
        return

    # 步骤 2: 连接数据库
    logger.info("\n[Step 2/4] Connecting to database...")
    db = Database()
    try:
        await db.connect(**DB_CONFIG)
        logger.info("Database connection established")
    except Exception as e:
        logger.error(f"Failed to connect to database: {e}")
        return

    try:
        # 步骤 3: 初始化 Schema
        logger.info("\n[Step 3/4] Initializing database schema...")
        success = await init_schema(db)
        if not success:
            logger.error("Failed to initialize schema. Exiting.")
            return

        # 步骤 4: 插入初始数据
        logger.info("\n[Step 4/4] Seeding initial data...")
        success = await seed_initial_data(db)
        if not success:
            logger.warning("Failed to seed initial data (non-critical)")

        # 验证 Schema
        logger.info("\n[Verification] Verifying database schema...")
        success = await verify_schema(db)
        if not success:
            logger.error("Schema verification failed")
            return

        logger.info("\n" + "=" * 60)
        logger.info("Database initialization completed successfully!")
        logger.info("=" * 60)

    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
