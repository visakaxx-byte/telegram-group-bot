# 数据库模块创建完成

## 已创建文件清单

### 核心文件

1. **schema.sql** (13KB)
   - 完整的数据库 Schema 定义
   - 包含 8 张核心表：groups, merchants, group_members, messages, conversations, tickets, knowledge_docs, system_logs
   - 包含所有索引、约束、触发器

2. **database.py** (7.1KB)
   - 数据库连接池管理器
   - 提供 asyncpg 异步操作封装
   - 包含 execute, fetch, fetchrow, fetchval, transaction 等方法
   - 全局数据库实例 `db`

3. **repositories.py** (29KB)
   - 8 个数据仓库类，提供完整的 CRUD 操作
   - GroupRepository - 群组管理
   - MerchantRepository - 商家管理
   - GroupMemberRepository - 成员关系管理
   - MessageRepository - 消息管理
   - ConversationRepository - 对话管理
   - TicketRepository - 工单管理
   - KnowledgeRepository - 知识库管理
   - SystemConfigRepository - 系统配置管理

4. **init_db.py** (11KB)
   - 数据库初始化脚本
   - 自动创建数据库（如果不存在）
   - 执行 Schema 初始化
   - 插入示例数据（可选）
   - 支持命令行参数

### 辅助文件

5. **README.md** (11KB)
   - 完整的使用文档
   - API 参考
   - 代码示例
   - 最佳实践

6. **test_db.py** (5.9KB)
   - 数据库测试脚本
   - 验证连接和基本操作
   - 支持两种测试模式：full / connection

7. **config.example.py** (581B)
   - 配置文件示例
   - 包含数据库连接参数

8. **requirements.txt** (40B)
   - 依赖包列表：asyncpg>=0.29.0

## 数据库表结构

### 1. groups（群组表）
- 存储 Telegram 群组信息
- 主键：id
- 唯一键：telegram_group_id
- 索引：status, telegram_group_id

### 2. merchants（商家表）
- 存储商家用户信息
- 主键：id
- 唯一键：telegram_user_id
- 索引：username, status, telegram_user_id

### 3. group_members（群组成员关系表）
- 关联群组和商家
- 主键：id
- 唯一约束：(group_id, merchant_id)
- 外键：group_id → groups.id, merchant_id → merchants.id

### 4. messages（消息表）
- 存储所有群组消息
- 主键：id
- 索引：group_id, merchant_id, conversation_id, created_at
- 外键：group_id, merchant_id, conversation_id

### 5. conversations（对话线程表）
- 追踪每个商家的对话上下文
- 主键：id
- 唯一约束：(group_id, merchant_id)
- 索引：status, mode, last_message_at

### 6. tickets（工单表）
- 管理人工服务请求
- 主键：id
- 索引：status, priority, claimed_by
- 外键：conversation_id, group_id, merchant_id

### 7. knowledge_docs（知识库文档表）
- 存储 RAG 知识库内容
- 主键：id
- 索引：category, language, status
- 支持全文搜索（GIN 索引）

### 8. system_logs（系统日志表）
- 记录系统操作日志
- 主键：id
- 索引：level, module, created_at
- 支持 JSONB 元数据

## 快速开始

### 1. 安装依赖

```bash
cd /Users/gary/Desktop/telegram-group-bot/backend/database
pip install -r requirements.txt
```

### 2. 初始化数据库

```bash
# 使用默认配置（localhost:5432, postgres/postgres）
python init_db.py

# 使用自定义配置
python init_db.py --host localhost --port 5432 --database telegram_group_bot --user postgres --password your_password
```

### 3. 测试数据库连接

```bash
# 仅测试连接
python test_db.py --mode connection

# 完整测试（包含 CRUD 操作）
python test_db.py --mode full
```

### 4. 在代码中使用

```python
from database.database import init_database, close_database, db
from database.repositories import GroupRepository, MerchantRepository

# 初始化
await init_database(
    host="localhost",
    port=5432,
    database="telegram_group_bot",
    user="postgres",
    password="postgres"
)

# 使用仓库
group_repo = GroupRepository(db)
group_id = await group_repo.create(
    telegram_group_id=-1001234567890,
    title="测试群组"
)

# 关闭连接
await close_database()
```

## 核心特性

### 1. 异步操作
- 基于 asyncpg，性能优异
- 支持连接池管理
- 自动重连机制

### 2. 数据仓库模式
- 清晰的职责分离
- 易于测试和维护
- 统一的错误处理

### 3. 完整的 CRUD 操作
- 创建（Create）
- 读取（Read）
- 更新（Update）
- 删除（Delete）
- 批量操作
- 统计查询

### 4. 事务支持
```python
async with db.acquire() as conn:
    async with conn.transaction():
        await conn.execute("INSERT INTO ...")
        await conn.execute("UPDATE ...")
```

### 5. 健康检查
```python
is_healthy = await db.health_check()
```

## 与现有代码的关系

项目中已存在基于 SQLAlchemy 的模型文件（models.py），新创建的 asyncpg 版本提供了以下优势：

1. **更高性能**：asyncpg 是纯异步的，性能优于 SQLAlchemy
2. **更轻量级**：无需 ORM 层，直接操作 SQL
3. **更灵活**：可以根据需要选择使用 SQLAlchemy 或 asyncpg
4. **互补性**：两者可以共存，SQLAlchemy 用于复杂查询，asyncpg 用于高性能操作

## 下一步建议

1. **配置管理**：创建 config.py 文件（基于 config.example.py）
2. **环境变量**：使用 .env 文件管理敏感配置
3. **迁移工具**：考虑使用 Alembic 进行数据库迁移
4. **监控日志**：集成日志系统，记录数据库操作
5. **性能优化**：根据实际使用情况调整连接池参数

## 文件路径

所有文件位于：`/Users/gary/Desktop/telegram-group-bot/backend/database/`

## 技术栈

- **数据库**：PostgreSQL 15+
- **驱动**：asyncpg 0.29.0+
- **Python**：3.10+
- **架构模式**：Repository Pattern

---

**创建时间**：2026-05-05
**状态**：✅ 完成
