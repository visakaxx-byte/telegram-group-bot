# Group Management Module - 群组管理模块

## 概述

群组管理模块负责 Telegram 群组的信息同步、成员管理和服务通知发送。

## 模块结构

```
backend/group/
├── __init__.py           # 模块导出
├── manager.py            # 群组管理器
├── member_sync.py        # 成员同步器
└── service_notice.py     # 服务通知管理
```

## 核心功能

### 1. GroupManager (群组管理器)

**文件**: `manager.py`

**主要功能**:
- 同步群组信息（当 Bot 加入群组时）
- 获取群组详情
- 更新群组状态
- 管理服务说明消息 ID
- 列出所有群组

**关键方法**:
```python
async def sync_group_info(telegram_group_id: int) -> Optional[Group]
async def get_group_by_telegram_id(telegram_group_id: int) -> Optional[Group]
async def update_group_status(group_id: int, status: str) -> bool
async def update_service_notice_message_id(group_id: int, message_id: int) -> bool
async def list_groups(status: Optional[str], limit: int, offset: int) -> List[Group]
```

### 2. MemberSynchronizer (成员同步器)

**文件**: `member_sync.py`

**主要功能**:
- 同步群组所有成员
- 更新成员活跃度
- 获取成员信息
- 检查成员是否为管理员
- 统计活跃成员

**关键方法**:
```python
async def sync_all_members(group: Group) -> int
async def update_member_activity(group_id: int, telegram_user_id: int) -> bool
async def get_member(group_id: int, telegram_user_id: int) -> Optional[GroupMember]
async def check_member_is_admin(group: Group, telegram_user_id: int) -> bool
async def get_active_members(group_id: int, days: int) -> List[GroupMember]
```

### 3. ServiceNoticeManager (服务通知管理)

**文件**: `service_notice.py`

**主要功能**:
- 发送服务说明消息
- 置顶服务说明消息
- 更新服务说明消息
- 取消置顶消息

**关键方法**:
```python
async def send_service_notice(group: Group, custom_message: Optional[str]) -> Optional[int]
async def pin_service_notice(group: Group, message_id: Optional[int], notify: bool) -> bool
async def send_and_pin_service_notice(group: Group, custom_message: Optional[str], notify: bool) -> bool
async def unpin_service_notice(group: Group) -> bool
async def update_service_notice(group: Group, new_message: str, pin: bool, notify: bool) -> bool
```

## 服务说明消息模板

```markdown
📌 **客服服务指南**

🤖 **AI 客服**：24小时在线
👨‍💼 **人工客服**：周一至周五 9:00-18:00

**需要人工服务？**
• 在群内 @bot 输入 "人工客服"
• 或私聊 @bot 输入 "人工客服"

有问题随时提问，我会尽力帮助您！
```

## 使用示例

### 初始化管理器

```python
from sqlalchemy.ext.asyncio import AsyncSession
from telethon import TelegramClient
from group import GroupManager, MemberSynchronizer, ServiceNoticeManager

# 创建管理器实例
group_manager = GroupManager(db_session, telegram_client)
member_sync = MemberSynchronizer(db_session, telegram_client)
service_notice = ServiceNoticeManager(db_session, telegram_client)
```

### 当 Bot 加入群组时

```python
# 1. 同步群组信息
group = await group_manager.sync_group_info(telegram_group_id)

if group:
    # 2. 同步成员列表
    member_count = await member_sync.sync_all_members(group)
    print(f"Synced {member_count} members")

    # 3. 发送并置顶服务说明
    success = await service_notice.send_and_pin_service_notice(
        group,
        notify=False  # 静默置顶
    )
```

### 当成员发送消息时

```python
# 更新成员活跃度
await member_sync.update_member_activity(group_id, telegram_user_id)
```

### 获取群组列表

```python
# 获取所有活跃群组
active_groups = await group_manager.list_groups(status="active", limit=50)

for group in active_groups:
    print(f"{group.title}: {group.member_count} members")
```

## 数据库模型

### Group (群组表)

| 字段 | 类型 | 说明 |
|------|------|------|
| id | Integer | 主键 |
| telegram_group_id | BigInteger | Telegram 群组 ID (唯一) |
| title | String(200) | 群组标题 |
| username | String(100) | 群组用户名 |
| member_count | Integer | 成员数量 |
| bot_is_admin | Boolean | Bot 是否为管理员 |
| status | String(20) | 状态 (active/inactive/archived) |
| service_notice_message_id | BigInteger | 服务说明消息 ID |
| last_synced_at | TIMESTAMP | 最后同步时间 |

### GroupMember (成员表)

| 字段 | 类型 | 说明 |
|------|------|------|
| id | Integer | 主键 |
| group_id | Integer | 群组 ID (外键) |
| telegram_user_id | BigInteger | Telegram 用户 ID |
| username | String(100) | 用户名 |
| first_name | String(100) | 名字 |
| last_name | String(100) | 姓氏 |
| is_bot | Boolean | 是否为 Bot |
| is_admin | Boolean | 是否为管理员 |
| joined_at | TIMESTAMP | 加入时间 |
| last_active_at | TIMESTAMP | 最后活跃时间 |
| message_count | Integer | 消息数量 |

## 依赖项

- `sqlalchemy` - 数据库 ORM
- `telethon` - Telegram 客户端
- `asyncio` - 异步支持

## 注意事项

1. **权限要求**: Bot 需要是群组管理员才能置顶消息
2. **成员同步**: 大群组成员同步可能需要较长时间
3. **错误处理**: 所有方法都包含完整的异常处理和日志记录
4. **数据库事务**: 失败时自动回滚，确保数据一致性
5. **静默置顶**: 默认使用 `notify=False` 避免打扰群成员

## 文件统计

- `manager.py`: 277 行
- `member_sync.py`: 394 行
- `service_notice.py`: 321 行
- **总计**: 1004 行代码

## 创建时间

2026-05-05
