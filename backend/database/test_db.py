"""
数据库模块测试脚本
用于验证数据库连接和基本操作
"""

import asyncio
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from database.database import init_database, close_database, db
from database.repositories import (
    GroupRepository,
    MerchantRepository,
    GroupMemberRepository,
    MessageRepository,
    ConversationRepository
)


async def test_database():
    """测试数据库连接和基本操作"""

    print("=" * 60)
    print("Telegram 群组智能客服系统 - 数据库测试")
    print("=" * 60)

    try:
        # 1. 初始化数据库连接
        print("\n[1/7] 初始化数据库连接...")
        await init_database(
            host="localhost",
            port=5432,
            database="telegram_group_bot",
            user="postgres",
            password="postgres"
        )
        print("✓ 数据库连接成功")

        # 2. 健康检查
        print("\n[2/7] 执行健康检查...")
        is_healthy = await db.health_check()
        if is_healthy:
            print("✓ 数据库健康检查通过")
        else:
            print("✗ 数据库健康检查失败")
            return

        # 3. 测试群组操作
        print("\n[3/7] 测试群组操作...")
        group_repo = GroupRepository(db)

        group_id = await group_repo.create(
            telegram_group_id=-1001234567890,
            title="测试群组",
            description="这是一个测试群组"
        )
        print(f"✓ 创建群组成功，ID: {group_id}")

        group = await group_repo.get_by_id(group_id)
        print(f"✓ 查询群组成功: {group['title']}")

        await group_repo.update(group_id, member_count=5)
        print("✓ 更新群组成功")

        # 4. 测试商家操作
        print("\n[4/7] 测试商家操作...")
        merchant_repo = MerchantRepository(db)

        merchant_id = await merchant_repo.create(
            telegram_user_id=123456789,
            username="test_user",
            first_name="Test",
            last_name="User",
            language_code="ru"
        )
        print(f"✓ 创建商家成功，ID: {merchant_id}")

        merchant = await merchant_repo.get_by_id(merchant_id)
        print(f"✓ 查询商家成功: {merchant['username']}")

        # 5. 测试群组成员操作
        print("\n[5/7] 测试群组成员操作...")
        member_repo = GroupMemberRepository(db)

        member_id = await member_repo.add_member(group_id, merchant_id, role="member")
        print(f"✓ 添加成员成功，ID: {member_id}")

        members = await member_repo.list_members(group_id)
        print(f"✓ 查询成员列表成功，共 {len(members)} 人")

        # 6. 测试对话操作
        print("\n[6/7] 测试对话操作...")
        conversation_repo = ConversationRepository(db)

        conversation_id = await conversation_repo.create(group_id, merchant_id)
        print(f"✓ 创建对话成功，ID: {conversation_id}")

        conversation = await conversation_repo.get_by_id(conversation_id)
        print(f"✓ 查询对话成功，状态: {conversation['status']}")

        # 7. 测试消息操作
        print("\n[7/7] 测试消息操作...")
        message_repo = MessageRepository(db)

        message_id = await message_repo.create(
            telegram_message_id=12345,
            group_id=group_id,
            merchant_id=merchant_id,
            conversation_id=conversation_id,
            content="你好，这是一条测试消息",
            message_type="text",
            is_bot_message=False
        )
        print(f"✓ 创建消息成功，ID: {message_id}")

        messages = await message_repo.list_by_conversation(conversation_id)
        print(f"✓ 查询消息列表成功，共 {len(messages)} 条")

        # 清理测试数据
        print("\n[清理] 删除测试数据...")
        await member_repo.remove_member(group_id, merchant_id)
        await group_repo.delete(group_id)
        await merchant_repo.delete(merchant_id)
        print("✓ 测试数据清理完成")

        print("\n" + "=" * 60)
        print("✓ 所有测试通过！")
        print("=" * 60)

    except Exception as e:
        print(f"\n✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()

    finally:
        # 关闭数据库连接
        await close_database()
        print("\n数据库连接已关闭")


async def test_connection_only():
    """仅测试数据库连接"""

    print("测试数据库连接...")

    try:
        await init_database(
            host="localhost",
            port=5432,
            database="telegram_group_bot",
            user="postgres",
            password="postgres"
        )

        is_healthy = await db.health_check()

        if is_healthy:
            print("✓ 数据库连接成功！")

            # 查询数据库版本
            version = await db.fetchval("SELECT version()")
            print(f"\n数据库版本: {version}")

            # 查询表数量
            table_count = await db.fetchval(
                """
                SELECT COUNT(*)
                FROM information_schema.tables
                WHERE table_schema = 'public'
                """
            )
            print(f"数据库表数量: {table_count}")

        else:
            print("✗ 数据库连接失败")

    except Exception as e:
        print(f"✗ 连接错误: {e}")

    finally:
        await close_database()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="数据库测试脚本")
    parser.add_argument(
        "--mode",
        choices=["full", "connection"],
        default="full",
        help="测试模式: full=完整测试, connection=仅测试连接"
    )

    args = parser.parse_args()

    if args.mode == "connection":
        asyncio.run(test_connection_only())
    else:
        asyncio.run(test_database())
