# Telegram 群组智能客服系统 - 系统设计文档

## 1. 项目概述

### 1.1 项目定位
- **独立新仓库**：`telegram-group-bot`
- **本地路径**：`/Users/gary/Desktop/telegram-group-bot`
- **远程仓库**：`git@github.com:visakaxx-byte/telegram-group-bot.git`

### 1.2 核心目标
从"主动外联系统"转型为"群组智能客服系统"，降低封号风险，提高转化质量。

### 1.3 业务模式
1. 业务员手动建联商家
2. 创建 Telegram 群组并拉商家进群
3. 将 Bot 加入群组（设为管理员）
4. Bot 自动回复商家提问
5. 商家主动请求人工服务
6. 客服通过前端接管对话

---

## 2. 技术架构

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                    前端层（React + Vite）                    │
│  - 群组管理  - 对话管理  - 工单中心  - 数据统计             │
└────────────────────────┬────────────────────────────────────┘
                         │ WebSocket + REST API
┌────────────────────────▼────────────────────────────────────┐
│                   业务逻辑层（FastAPI）                      │
│  - GroupManager（群组管理）                                  │
│  - MessageProcessor（消息处理）                              │
│  - ConversationManager（对话管理）                           │
│  - TicketManager（工单管理）                                 │
│  - RAGEngine（知识检索）                                     │
│  - Translator（多语言）                                      │
└────────────────────────┬────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────┐
│                      数据存储层                              │
│  - PostgreSQL  - Redis  - ChromaDB  - LLM API              │
└────────────────────────┬────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────┐
│                  Telegram Bot 层（Telethon）                 │
│  - 事件监听  - 消息发送  - 成员管理  - 置顶消息             │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 技术选型

| 层级 | 技术栈 | 说明 |
|------|--------|------|
| **Bot 客户端** | Telethon + 官方 Bot Token | 零封号风险，未来可切换用户账号 |
| **后端** | FastAPI + Python 3.10+ | 异步高性能 |
| **前端** | React + Vite + Zustand + shadcn/ui | 复用现有组件库 |
| **数据库** | PostgreSQL 15 | 独立数据库 `telegram_group_bot` |
| **缓存** | Redis 7 | 会话缓存、消息队列 |
| **向量库** | ChromaDB | RAG 知识检索 |
| **LLM** | Doubao (豆包) | 对话生成、翻译 |
| **部署** | 本地开发（Mac Mini） | 生产环境后续决定 |

---

## 3. 核心功能

### 3.1 MVP 功能清单

**核心功能：**
- ✅ 群组管理（创建/查看群组列表）
- ✅ Bot 自动回复（基于 RAG + Reply Chain）
- ✅ 消息记录（所有群组消息入库）
- ✅ 对话线程追踪（每个商家独立的对话上下文）
- ✅ 人工服务请求（商家主动请求）
- ✅ 工单管理（待认领/超时处理）
- ✅ 人工接管回复（通过 Bot 账号发送）

**增强功能：**
- ✅ 欢迎新成员（ChatAction 事件）
- ✅ 成员管理（查看群组成员列表、活跃度）
- ✅ 消息编辑/删除审计
- ✅ 智能等待（检测用户正在输入）
- ✅ 内联按钮（FAQ、转人工按钮）
- ✅ 多语言支持（中俄英）
- ✅ 数据统计（群组活跃度、回复率、转化率）

### 3.2 核心流程

#### 流程 1：群组初始化
```
1. 业务员手动创建 Telegram 群组
2. 业务员拉商家进群
3. 业务员把 Bot 加入群组并设为管理员
4. Bot 触发 ChatAction 事件
5. 系统自动同步群组信息和成员列表
6. Bot 发送并置顶服务说明消息
```

#### 流程 2：Bot 自动回复
```
1. 商家在群内发消息
2. Bot 接收 NewMessage 事件
3. 判断是否需要回复：
   - 被 @ → 回复
   - 回复 Bot 消息 → 回复
   - 检测到提问 → 回复
   - 请求人工 → 创建工单，不回复
   - 已转人工 → 不回复
   - 普通闲聊 → 不回复
4. 保存消息到数据库
5. 获取对话上下文（通过 reply_to_message_id 追踪）
6. RAG 生成回复
7. Bot 发送回复（带 reply_to + @ mention）
```

#### 流程 3：人工服务请求
```
1. 商家在群内或私聊 Bot："我要人工客服"
2. Bot 回复："已为您转接人工客服，请稍候..."
3. 创建 service_ticket（status='pending', timeout_at=now+5分钟）
4. WebSocket 推送通知到客服前端
5. 在线客服点击"认领"
6. 工单状态改为 'assigned'
7. 对话线程标记为 'transferred_to_human'
8. Bot 停止自动回复该商家
```

#### 流程 4：人工接管回复
```
1. 客服在前端查看商家的完整对话历史（群组 + 私聊）
2. 客服在前端输入回复内容
3. 后端通过 Bot 账号发送消息（带标识：【人工客服 张三】）
4. 商家看到的仍是 Bot 在回复
5. 客服可以选择"恢复自动回复"
```

#### 流程 5：工单超时处理
```
1. 定时任务每分钟检查一次
2. 找到 status='pending' 且 timeout_at < now 的工单
3. Bot 自动回复："抱歉，当前客服繁忙，请稍后再试或继续向我提问。"
4. 工单状态改为 'timeout'
5. WebSocket 通知前端
```

---

## 4. 数据库设计

### 4.1 核心表结构

```sql
-- 1. 群组表
CREATE TABLE groups (
    id SERIAL PRIMARY KEY,
    group_id BIGINT UNIQUE NOT NULL,
    group_name VARCHAR(200),
    group_type VARCHAR(20) DEFAULT 'supergroup',
    bot_username VARCHAR(50),
    member_count INT DEFAULT 0,
    status VARCHAR(20) DEFAULT 'active',
    service_message_id BIGINT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- 2. 群组成员表
CREATE TABLE group_members (
    id SERIAL PRIMARY KEY,
    group_id INT REFERENCES groups(id) ON DELETE CASCADE,
    telegram_user_id BIGINT NOT NULL,
    username VARCHAR(50),
    first_name VARCHAR(100),
    last_name VARCHAR(100),
    is_bot BOOLEAN DEFAULT FALSE,
    joined_at TIMESTAMP DEFAULT NOW(),
    last_active_at TIMESTAMP,
    message_count INT DEFAULT 0,
    is_active BOOLEAN DEFAULT TRUE,
    UNIQUE(group_id, telegram_user_id)
);

-- 3. 群组消息表
CREATE TABLE group_messages (
    id SERIAL PRIMARY KEY,
    group_id INT REFERENCES groups(id) ON DELETE CASCADE,
    message_id BIGINT NOT NULL,
    telegram_user_id BIGINT,
    member_id INT REFERENCES group_members(id),
    direction VARCHAR(10) CHECK (direction IN ('incoming', 'outgoing')),
    content TEXT,
    reply_to_message_id BIGINT,
    mentioned_user_ids BIGINT[],
    message_type VARCHAR(20) DEFAULT 'text',
    is_bot_message BOOLEAN DEFAULT FALSE,
    is_human_reply BOOLEAN DEFAULT FALSE,
    staff_user_id INT,
    sent_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(group_id, message_id)
);

-- 4. 私聊消息表
CREATE TABLE private_messages (
    id SERIAL PRIMARY KEY,
    telegram_user_id BIGINT NOT NULL,
    message_id BIGINT NOT NULL,
    direction VARCHAR(10) CHECK (direction IN ('incoming', 'outgoing')),
    content TEXT,
    reply_to_message_id BIGINT,
    message_type VARCHAR(20) DEFAULT 'text',
    is_bot_message BOOLEAN DEFAULT FALSE,
    is_human_reply BOOLEAN DEFAULT FALSE,
    staff_user_id INT,
    sent_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(telegram_user_id, message_id)
);

-- 5. 对话线程表
CREATE TABLE conversation_threads (
    id SERIAL PRIMARY KEY,
    group_id INT REFERENCES groups(id) ON DELETE CASCADE,
    telegram_user_id BIGINT NOT NULL,
    member_id INT REFERENCES group_members(id),
    channel VARCHAR(20) DEFAULT 'group',
    status VARCHAR(20) DEFAULT 'active',
    message_count INT DEFAULT 0,
    last_message_at TIMESTAMP,
    last_bot_reply_at TIMESTAMP,
    transferred_to_human BOOLEAN DEFAULT FALSE,
    transferred_at TIMESTAMP,
    assigned_staff_id INT,
    context_summary TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(group_id, telegram_user_id, channel)
);

-- 6. 人工服务工单表
CREATE TABLE service_tickets (
    id SERIAL PRIMARY KEY,
    thread_id INT REFERENCES conversation_threads(id) ON DELETE CASCADE,
    telegram_user_id BIGINT NOT NULL,
    channel VARCHAR(20),
    status VARCHAR(20) DEFAULT 'pending',
    assigned_staff_id INT,
    requested_at TIMESTAMP DEFAULT NOW(),
    assigned_at TIMESTAMP,
    timeout_at TIMESTAMP,
    closed_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

-- 7. 客服账号表
CREATE TABLE staff_users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    display_name VARCHAR(100),
    email VARCHAR(100),
    status VARCHAR(20) DEFAULT 'online',
    last_active_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

-- 8. Bot 账号表
CREATE TABLE bot_accounts (
    id SERIAL PRIMARY KEY,
    bot_token VARCHAR(200) UNIQUE NOT NULL,
    username VARCHAR(50) UNIQUE NOT NULL,
    display_name VARCHAR(100),
    api_id INT NOT NULL,
    api_hash VARCHAR(100) NOT NULL,
    status VARCHAR(20) DEFAULT 'active',
    is_connected BOOLEAN DEFAULT FALSE,
    last_heartbeat TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

-- 9. 知识库文档表
CREATE TABLE knowledge_docs (
    id SERIAL PRIMARY KEY,
    doc_type VARCHAR(50) CHECK (doc_type IN (
        'company_info', 'service_details', 'faq',
        'case_study', 'greeting_template', 'objection_handling'
    )),
    title VARCHAR(200),
    content TEXT,
    metadata JSONB,
    embedding_id VARCHAR(100),
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- 索引
CREATE INDEX idx_group_messages_group_user ON group_messages(group_id, telegram_user_id);
CREATE INDEX idx_group_messages_sent_at ON group_messages(sent_at DESC);
CREATE INDEX idx_group_messages_reply_to ON group_messages(reply_to_message_id);
CREATE INDEX idx_private_messages_user ON private_messages(telegram_user_id);
CREATE INDEX idx_private_messages_sent_at ON private_messages(sent_at DESC);
CREATE INDEX idx_conversation_threads_group ON conversation_threads(group_id);
CREATE INDEX idx_conversation_threads_user ON conversation_threads(telegram_user_id);
CREATE INDEX idx_service_tickets_status ON service_tickets(status);
CREATE INDEX idx_service_tickets_staff ON service_tickets(assigned_staff_id);
```

---

## 5. 模块设计

### 5.1 Bot 客户端模块 (`backend/bot/`)

**职责：**
- 连接 Telegram Bot API
- 监听事件（NewMessage, ChatAction, UserUpdate）
- 发送消息（Reply Chain + @ Mention）
- 管理群组（获取成员、置顶消息）

**核心类：**
```python
class TelegramBotClient:
    async def start(bot_token, api_id, api_hash)
    async def send_group_message(group_id, content, reply_to, mention_user)
    async def send_private_message(user_id, content, reply_to)
    async def pin_message(group_id, message_id)
    async def get_group_members(group_id) -> List[Member]
```

### 5.2 群组管理模块 (`backend/group/`)

**职责：**
- 同步群组信息
- 管理成员列表
- 发送/更新置顶消息

**核心类：**
```python
class GroupManager:
    async def sync_group(group_id) -> Group
    async def sync_members(group_id) -> List[Member]
    async def update_member_activity(member_id)
    async def send_service_notice(group_id) -> int
    async def pin_service_notice(group_id, message_id)
```

### 5.3 消息处理模块 (`backend/message/`)

**职责：**
- 判断是否需要回复
- 追踪对话上下文
- 协调 RAG 生成回复
- 检测人工服务请求

**核心类：**
```python
class MessageProcessor:
    async def process_message(event) -> Optional[str]
    async def should_reply(message) -> bool
    async def get_conversation_context(user_id, channel, limit=10)
    def detect_human_request(content) -> bool
    def is_question(text) -> bool
```

### 5.4 对话管理模块 (`backend/conversation/`)

**职责：**
- 管理对话线程
- 追踪对话状态
- 生成对话摘要

**核心类：**
```python
class ConversationManager:
    async def get_or_create_thread(user_id, group_id, channel)
    async def update_thread(thread_id, message)
    async def transfer_to_human(thread_id) -> ServiceTicket
    async def resume_auto_reply(thread_id)
    async def generate_context_summary(thread_id) -> str
```

### 5.5 人工服务模块 (`backend/service/`)

**职责：**
- 创建人工服务工单
- 分配/认领工单
- 超时处理

**核心类：**
```python
class TicketManager:
    async def create_ticket(thread_id, user_id, channel) -> ServiceTicket
    async def assign_ticket(ticket_id, staff_id)
    async def check_timeout()  # 定时任务
    async def close_ticket(ticket_id)
```

### 5.6 RAG 引擎（复用现有）

**从现有系统复制，保留核心功能：**
- `generate_response()` - 生成回复
- `get_embedding()` - 向量化

**剔除不需要的功能：**
- ❌ 行为仿真相关
- ❌ 限流控制

---

## 6. API 设计

### 6.1 REST API

```
# 群组管理
GET    /api/groups                    # 群组列表
GET    /api/groups/{id}               # 群组详情
GET    /api/groups/{id}/members       # 成员列表
POST   /api/groups/{id}/sync          # 手动同步群组

# 消息查询
GET    /api/messages/group/{group_id}           # 群组消息
GET    /api/messages/private/{telegram_user_id} # 私聊消息
GET    /api/messages/thread/{thread_id}         # 对话线程消息

# 对话管理
GET    /api/threads                   # 对话线程列表
GET    /api/threads/{id}              # 线程详情
POST   /api/threads/{id}/reply        # 人工回复

# 工单管理
GET    /api/tickets                   # 工单列表
POST   /api/tickets/{id}/assign       # 认领工单
POST   /api/tickets/{id}/close        # 关闭工单

# 客服管理
GET    /api/staff                     # 客服列表
PUT    /api/staff/{id}/status         # 更新在线状态

# 统计数据
GET    /api/stats/overview            # 总览统计
GET    /api/stats/groups              # 群组统计
GET    /api/stats/staff               # 客服工作量统计
```

### 6.2 WebSocket

```
WS     /ws/frontend                   # 前端实时推送

# 推送事件类型：
- new_message        # 新消息
- new_ticket         # 新工单
- ticket_assigned    # 工单被认领
- ticket_timeout     # 工单超时
- thread_updated     # 对话线程更新
```

---

## 7. 前端设计

### 7.1 页面结构

```
- Dashboard          # 总览看板
- Groups             # 群组管理
- GroupDetail        # 群组详情（成员列表）
- Conversations      # 对话管理（多线程视图）⭐ 核心
- Tickets            # 工单中心（待认领/我的工单）⭐ 核心
- Messages           # 消息查看器
- Settings           # 系统设置
```

### 7.2 核心功能说明

**Conversations（对话管理）：**
- 左侧：对话线程列表（可筛选：全部/群组/私聊，活跃/已转人工/已关闭）
- 右侧：消息详情 + 回复输入框
- 显示完整对话历史（群组 + 私聊合并）
- 支持人工接管后回复

**Tickets（工单中心）：**
- 待认领：显示所有 pending 工单，倒计时显示剩余时间
- 我的工单：显示当前客服已认领的工单
- 已超时：显示超时工单记录

**实时更新：**
- WebSocket 推送新消息、新工单
- 新工单告警（声音 + 通知）

---

## 8. 关键技术实现

### 8.1 Reply Chain 上下文追踪

```python
async def get_conversation_context(
    telegram_user_id: int,
    channel: str,
    limit: int = 10
) -> List[Dict]:
    """通过 reply_to_message_id 追踪对话链"""
    query = """
    WITH RECURSIVE reply_chain AS (
        SELECT * FROM group_messages
        WHERE telegram_user_id = $1 AND group_id = $2
        UNION
        SELECT m.* FROM group_messages m
        INNER JOIN reply_chain rc ON m.reply_to_message_id = rc.message_id
        WHERE m.group_id = $2
    )
    SELECT * FROM reply_chain
    ORDER BY sent_at DESC LIMIT $3
    """
    return await db.fetch(query, telegram_user_id, group_id, limit)
```

### 8.2 智能回复判断

```python
async def should_reply(message, thread) -> bool:
    # 1. 已转人工 → False
    if thread.transferred_to_human:
        return False

    # 2. 请求人工 → False（创建工单）
    if detect_human_request(message.content):
        await create_service_ticket(thread.id)
        return False

    # 3. 被 @ → True
    if bot_user_id in message.mentioned_user_ids:
        return True

    # 4. 回复 Bot → True
    if message.reply_to_message_id:
        original = await get_message(message.reply_to_message_id)
        if original.is_bot_message:
            return True

    # 5. 检测提问 → True
    if is_question(message.content):
        return True

    return False
```

### 8.3 合并群组 + 私聊上下文

```python
async def get_full_conversation_history(
    telegram_user_id: int,
    group_id: Optional[int] = None
) -> List[Message]:
    """获取用户的完整对话历史（群组 + 私聊）"""

    # 群组消息
    group_messages = []
    if group_id:
        group_messages = await db.fetch("""
            SELECT *, 'group' as channel FROM group_messages
            WHERE telegram_user_id = $1 AND group_id = $2
            ORDER BY sent_at
        """, telegram_user_id, group_id)

    # 私聊消息
    private_messages = await db.fetch("""
        SELECT *, 'private' as channel FROM private_messages
        WHERE telegram_user_id = $1
        ORDER BY sent_at
    """, telegram_user_id)

    # 合并并按时间排序
    return sorted(
        group_messages + private_messages,
        key=lambda m: m['sent_at']
    )
```

---

## 9. 部署与开发

### 9.1 本地开发环境

```yaml
# docker-compose.dev.yml
services:
  postgres:
    image: postgres:15
    environment:
      POSTGRES_DB: telegram_group_bot
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: dev_password
    ports:
      - "5432:5432"

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"

  chromadb:
    image: chromadb/chroma:latest
    ports:
      - "8001:8000"
```

### 9.2 配置文件

```yaml
# backend/config/bot.yaml
bot:
  token: "YOUR_BOT_TOKEN"
  api_id: 12345
  api_hash: "your_api_hash"
  username: "your_bot_username"

# backend/config/database.yaml
database:
  host: localhost
  port: 5432
  name: telegram_group_bot
  user: postgres
  password: dev_password

# backend/config/llm.yaml
llm:
  provider: "doubao"
  api_key: "YOUR_API_KEY"
  model: "Doubao-Seed-2.0-pro"
```

### 9.3 开发流程

**阶段 1：后端核心**
- Bot 客户端 + 事件监听
- 消息处理 + 上下文追踪
- 群组管理 + 成员同步
- RAG 集成 + 自动回复

**阶段 2：人工服务**
- 工单系统
- 人工回复接口
- 超时处理

**阶段 3：前端开发**
- 基础页面
- 实时更新
- 消息查看器

**阶段 4：增强功能**
- 成员管理
- 统计报表
- 多语言支持

---

## 10. 代码复用策略

### 10.1 从现有项目复制的模块

```bash
# 复制核心模块
cp -r ../telegram-automation/server/backend/rag ./backend/
cp -r ../telegram-automation/server/backend/intent ./backend/
cp -r ../telegram-automation/server/backend/translation ./backend/
cp -r ../telegram-automation/server/backend/utils ./backend/
```

### 10.2 需要剔除的代码

**从 `rag/` 模块：**
- ❌ `behavior/` - 行为仿真
- ❌ `scheduler/` - 批量外联任务调度
- ❌ 限流控制相关代码

**从 `conversation/` 模块：**
- ❌ 账号健康检查
- ❌ 商家状态管理（pending/contacted 等）
- ✅ 保留对话状态机核心逻辑

**从 `database/` 模块：**
- ❌ `accounts` 表
- ❌ `merchants` 表
- ❌ `tasks` 表
- ❌ `account_health_logs` 表
- ✅ 保留 `knowledge_docs` 表

---

## 11. 置顶消息内容

```markdown
📌 **客服服务指南**

🤖 **AI 客服**：24小时在线
👨‍💼 **人工客服**：周一至周五 9:00-18:00

**需要人工服务？**
• 在群内 @bot 输入 "人工客服"
• 或私聊 @bot 输入 "人工客服"

有问题随时提问，我会尽力帮助您！
```

---

## 12. 未来扩展

### 12.1 用户账号模式（可选）

当 Bot 回复质量足够好，且业务需要更"真人"的体验时，可以平滑切换到用户账号模式：

```python
# 配置文件切换即可
config.yaml:
  mode: "bot"  # 或 "user"
  bot_token: "123456:ABC..."
  phone: "+1234567890"

# 代码层面几乎不用改
if config.mode == "bot":
    await client.start(bot_token=config.bot_token)
else:
    await client.start(phone=config.phone)
```

### 12.2 高级功能（暂不实现）

- 对练空间（业务员训练 AI）
- 知识库管理（上传/编辑文档）
- 敏感词过滤/内容审核
- 定时消息/群发通知

---

## 附录：关键决策记录

| 决策点 | 选择 | 理由 |
|--------|------|------|
| 项目结构 | 独立新仓库 | 完全隔离，互不影响 |
| 代码复用 | 直接复制 | 快速启动，后续独立演进 |
| Bot 类型 | 官方 Bot（Telethon） | 零封号风险，合规 |
| 业务模式 | 单一大群 | 管理简单，商家可见其他问答 |
| 前端技术栈 | React + Vite + shadcn/ui | 复用现有组件库 |
| 数据库 | 完全独立 | 干净，没有历史包袱 |
| 人工接管 | 通过 Bot 账号发送 | 用户体验统一，实现简单 |
| 意向评分 | 不实现 | 避免复杂度，商家主动请求更可靠 |
| 部署环境 | 本地开发 | 降低前期成本，灵活调整 |
| 开发节奏 | 质量优先 | 无明确时间要求 |

---

**文档版本**：v1.0
**创建时间**：2026-05-05
**最后更新**：2026-05-05
