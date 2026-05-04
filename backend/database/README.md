# Telegram 群组智能客服系统 - 数据库模块

## 概述

本模块提供基于 asyncpg 的异步数据库操作，包括：
- 数据库连接池管理
- Schema 初始化
- CRUD 操作封装
- 数据仓库模式

## 文件结构

```
backend/database/
├── schema.sql          # 数据库 Schema 定义
├── database.py         # 数据库连接管理
├── repositories.py     # CRUD 操作封装
├── init_db.py         # 数据库初始化脚本
├── models.py          # SQLAlchemy 模型（已存在）
└── __init__.py        # 模块导出
```

## 数据库表结构

### 核心表

1. **groups** - 群组表
   - 存储 Telegram 群组信息
   - 字段：telegram_group_id, title, description, invite_link, member_count, status, bot_is_admin

2. **merchants** - 商家表
   - 存储商家用户信息
   - 字段：telegram_user_id, username, first_name, last_name, phone, language_code, status

3. **group_members** - 群组成员关系表
   - 关联群组和商家
   - 字段：group_id, merchant_id, role, joined_at, left_at, is_active

4. **messages** - 消息表
   - 存储所有群组消息
   - 字段：telegram_message_id, group_id, merchant_id, conversation_id, content, message_type, is_bot_message

5. **conversations** - 对话线程表
   - 追踪每个商家的对话上下文
   - 字段：group_id, merchant_id, status, mode, last_message_at, message_count

6. **tickets** - 工单表
   - 管理人工服务请求
   - 字段：conversation_id, status, priority, category, claimed_by, resolved_at

7. **knowledge_docs** - 知识库文档表
   - 存储 RAG 知识库内容
   - 字段：title, content, category, language, tags, vector_id

8. **system_logs** - 系统日志表
   - 记录系统操作日志
   - 字段：level, module, action, message, metadata

## 快速开始

### 1. 安装依赖

```bash
pip install asyncpg
```

### 2. 初始化数据库

```bash
cd backend/database
python init_db.py
```

或使用自定义配置：

```bash
python init_db.py --host localhost --port 5432 --database telegram_group_bot --user postgres --password your_password
```

### 3. 在代码中使用

```python
from database.database import init_database, close_database, db
from database.repositories import GroupRepository, MerchantRepository

# 初始化数据库连接
await init_database(
    host="localhost",
    port=5432,
    database="telegram_group_bot",
    user="postgres",
    password="postgres"
)

# 使用仓库进行操作
group_repo = GroupRepository(db)

# 创建群组
group_id = await group_repo.create(
    telegram_group_id=-1001234567890,
    title="测试群组",
    description="这是一个测试群组"
)

# 查询群组
group = await group_repo.get_by_id(group_id)
print(group)

# 更新群组
await group_repo.update(group_id, member_count=10)

# 关闭数据库连接
await close_database()
```

## 数据仓库 API

### GroupRepository（群组仓库）

```python
group_repo = GroupRepository(db)

# 创建群组
group_id = await group_repo.create(telegram_group_id, title, description, invite_link)

# 查询群组
group = await group_repo.get_by_id(group_id)
group = await group_repo.get_by_telegram_id(telegram_group_id)
groups = await group_repo.list_all(status="active", limit=100, offset=0)

# 更新群组
await group_repo.update(group_id, title="新标题", member_count=20)
await group_repo.update_member_count(group_id, 30)
await group_repo.set_bot_admin_status(group_id, True)

# 删除群组（软删除）
await group_repo.delete(group_id)
```

### MerchantRepository（商家仓库）

```python
merchant_repo = MerchantRepository(db)

# 创建商家
merchant_id = await merchant_repo.create(
    telegram_user_id=123456789,
    username="test_user",
    first_name="Test",
    last_name="User",
    phone="+1234567890",
    language_code="ru"
)

# 查询商家
merchant = await merchant_repo.get_by_id(merchant_id)
merchant = await merchant_repo.get_by_telegram_id(telegram_user_id)
merchants = await merchant_repo.list_all(status="active")

# 更新商家
await merchant_repo.update(merchant_id, notes="重要客户")

# 删除商家
await merchant_repo.delete(merchant_id)
```

### GroupMemberRepository（群组成员仓库）

```python
member_repo = GroupMemberRepository(db)

# 添加成员
member_id = await member_repo.add_member(group_id, merchant_id, role="member")

# 查询成员
member = await member_repo.get_member(group_id, merchant_id)
members = await member_repo.list_members(group_id, is_active=True)

# 更新成员
await member_repo.update_role(group_id, merchant_id, "admin")

# 移除成员
await member_repo.remove_member(group_id, merchant_id)
```

### MessageRepository（消息仓库）

```python
message_repo = MessageRepository(db)

# 创建消息
message_id = await message_repo.create(
    telegram_message_id=12345,
    group_id=1,
    merchant_id=1,
    conversation_id=1,
    content="你好，请问有什么可以帮助您？",
    message_type="text",
    is_bot_message=True
)

# 查询消息
message = await message_repo.get_by_id(message_id)
messages = await message_repo.list_by_conversation(conversation_id, limit=50)
messages = await message_repo.list_by_group(group_id, limit=100)

# 统计消息
count = await message_repo.count_by_conversation(conversation_id)
```

### ConversationRepository（对话仓库）

```python
conversation_repo = ConversationRepository(db)

# 创建对话
conversation_id = await conversation_repo.create(group_id, merchant_id)

# 查询对话
conversation = await conversation_repo.get_by_id(conversation_id)
conversation = await conversation_repo.get_by_group_and_merchant(group_id, merchant_id)
conversations = await conversation_repo.list_active(limit=100)

# 更新对话
await conversation_repo.update_status(conversation_id, "resolved")
await conversation_repo.update_mode(conversation_id, "manual")
await conversation_repo.increment_message_count(conversation_id)

# 统计对话
stats = await conversation_repo.get_stats()
```

### TicketRepository（工单仓库）

```python
ticket_repo = TicketRepository(db)

# 创建工单
ticket_id = await ticket_repo.create(
    conversation_id=1,
    group_id=1,
    merchant_id=1,
    priority="high",
    category="pricing",
    description="客户询问价格"
)

# 查询工单
ticket = await ticket_repo.get_by_id(ticket_id)
tickets = await ticket_repo.list_pending(limit=50)
tickets = await ticket_repo.list_by_staff("staff_001")

# 认领工单
await ticket_repo.claim(ticket_id, "staff_001")

# 解决工单
await ticket_repo.resolve(ticket_id, "staff_001", "已回复客户")

# 超时工单
await ticket_repo.mark_timeout(ticket_id)

# 统计工单
stats = await ticket_repo.get_stats()
```

### KnowledgeRepository（知识库仓库）

```python
knowledge_repo = KnowledgeRepository(db)

# 创建文档
doc_id = await knowledge_repo.create(
    title="物流服务介绍",
    content="我们提供空运、海运、陆运等多种物流方式...",
    category="logistics",
    language="ru",
    tags=["物流", "运输", "时效"]
)

# 查询文档
doc = await knowledge_repo.get_by_id(doc_id)
docs = await knowledge_repo.list_by_category("logistics")
docs = await knowledge_repo.search("物流", limit=10)

# 更新文档
await knowledge_repo.update(doc_id, content="更新后的内容")

# 删除文档
await knowledge_repo.delete(doc_id)
```

### SystemConfigRepository（系统配置仓库）

```python
config_repo = SystemConfigRepository(db)

# 设置配置
await config_repo.set("auto_reply_enabled", "true", "是否启用自动回复")

# 获取配置
value = await config_repo.get("auto_reply_enabled")

# 获取所有配置
configs = await config_repo.get_all()

# 删除配置
await config_repo.delete("old_config_key")
```

## 数据库连接管理

### 基本用法

```python
from database.database import Database

db = Database()

# 连接数据库
await db.connect(
    host="localhost",
    port=5432,
    database="telegram_group_bot",
    user="postgres",
    password="postgres",
    min_size=10,
    max_size=20
)

# 执行查询
result = await db.fetchrow("SELECT * FROM groups WHERE id = $1", 1)
results = await db.fetch("SELECT * FROM groups LIMIT 10")
value = await db.fetchval("SELECT COUNT(*) FROM groups")

# 执行更新
await db.execute("UPDATE groups SET member_count = $1 WHERE id = $2", 10, 1)

# 批量执行
await db.executemany(
    "INSERT INTO messages (content, group_id) VALUES ($1, $2)",
    [("消息1", 1), ("消息2", 1), ("消息3", 1)]
)

# 使用事务
async with db.acquire() as conn:
    async with conn.transaction():
        await conn.execute("INSERT INTO ...")
        await conn.execute("UPDATE ...")

# 健康检查
is_healthy = await db.health_check()

# 关闭连接
await db.close()
```

## 环境变量配置

创建 `.env` 文件：

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=telegram_group_bot
DB_USER=postgres
DB_PASSWORD=postgres
DB_MIN_POOL_SIZE=10
DB_MAX_POOL_SIZE=20
```

在代码中使用：

```python
import os
from dotenv import load_dotenv

load_dotenv()

await init_database(
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", 5432)),
    database=os.getenv("DB_NAME", "telegram_group_bot"),
    user=os.getenv("DB_USER", "postgres"),
    password=os.getenv("DB_PASSWORD", "postgres")
)
```

## 注意事项

1. **连接池管理**：使用连接池可以提高性能，建议设置合理的 min_size 和 max_size
2. **事务处理**：涉及多个表操作时，使用事务确保数据一致性
3. **错误处理**：所有数据库操作都应该有适当的错误处理
4. **索引优化**：schema.sql 中已包含常用索引，根据实际查询需求可以添加更多索引
5. **数据迁移**：修改 Schema 时，建议使用数据库迁移工具（如 Alembic）

## 性能优化建议

1. 使用连接池复用连接
2. 批量操作使用 `executemany`
3. 合理使用索引
4. 避免 N+1 查询问题
5. 使用 `EXPLAIN ANALYZE` 分析慢查询

## 故障排查

### 连接失败

```python
# 检查数据库是否运行
await db.health_check()

# 查看连接池状态
print(f"Pool size: {db.pool.get_size()}")
print(f"Pool free: {db.pool.get_idle_size()}")
```

### 查询超时

```python
# 设置查询超时
result = await db.fetchrow("SELECT * FROM groups WHERE id = $1", 1, timeout=5.0)
```

### 死锁问题

```python
# 使用较短的事务
async with db.acquire() as conn:
    async with conn.transaction():
        # 尽快完成操作
        await conn.execute("...")
```

## 测试

```bash
# 运行数据库测试
pytest backend/tests/test_database.py -v
```

## 相关文档

- [系统设计文档](../../docs/SYSTEM_DESIGN.md)
- [asyncpg 官方文档](https://magicstack.github.io/asyncpg/)
- [PostgreSQL 文档](https://www.postgresql.org/docs/)
