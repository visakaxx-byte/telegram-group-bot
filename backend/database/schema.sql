-- Telegram 群组智能客服系统 - 数据库 Schema
-- Database: telegram_group_bot
-- PostgreSQL 15+

-- ============================================================================
-- 1. 群组表 (groups)
-- ============================================================================
CREATE TABLE IF NOT EXISTS groups (
    id BIGSERIAL PRIMARY KEY,
    telegram_group_id BIGINT UNIQUE NOT NULL,  -- Telegram 群组 ID
    title VARCHAR(255) NOT NULL,               -- 群组名称
    description TEXT,                          -- 群组描述
    invite_link TEXT,                          -- 邀请链接
    member_count INTEGER DEFAULT 0,            -- 成员数量
    status VARCHAR(20) DEFAULT 'active',       -- active/archived/deleted
    bot_is_admin BOOLEAN DEFAULT FALSE,        -- Bot 是否为管理员
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_groups_telegram_id ON groups(telegram_group_id);
CREATE INDEX idx_groups_status ON groups(status);

-- ============================================================================
-- 2. 商家表 (merchants)
-- ============================================================================
CREATE TABLE IF NOT EXISTS merchants (
    id BIGSERIAL PRIMARY KEY,
    telegram_user_id BIGINT UNIQUE NOT NULL,   -- Telegram 用户 ID
    username VARCHAR(255),                     -- @username
    first_name VARCHAR(255),
    last_name VARCHAR(255),
    phone VARCHAR(50),
    language_code VARCHAR(10) DEFAULT 'ru',    -- 语言代码
    status VARCHAR(20) DEFAULT 'active',       -- active/blocked/deleted
    notes TEXT,                                -- 备注
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_merchants_telegram_id ON merchants(telegram_user_id);
CREATE INDEX idx_merchants_username ON merchants(username);
CREATE INDEX idx_merchants_status ON merchants(status);

-- ============================================================================
-- 3. 群组成员关系表 (group_members)
-- ============================================================================
CREATE TABLE IF NOT EXISTS group_members (
    id BIGSERIAL PRIMARY KEY,
    group_id BIGINT NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
    merchant_id BIGINT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    role VARCHAR(20) DEFAULT 'member',         -- member/admin/owner
    joined_at TIMESTAMP DEFAULT NOW(),
    left_at TIMESTAMP,
    is_active BOOLEAN DEFAULT TRUE,
    UNIQUE(group_id, merchant_id)
);

CREATE INDEX idx_group_members_group ON group_members(group_id);
CREATE INDEX idx_group_members_merchant ON group_members(merchant_id);
CREATE INDEX idx_group_members_active ON group_members(is_active);

-- ============================================================================
-- 4. 消息表 (messages)
-- ============================================================================
CREATE TABLE IF NOT EXISTS messages (
    id BIGSERIAL PRIMARY KEY,
    telegram_message_id BIGINT NOT NULL,       -- Telegram 消息 ID
    group_id BIGINT NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
    merchant_id BIGINT REFERENCES merchants(id) ON DELETE SET NULL,
    conversation_id BIGINT,                    -- 对话线程 ID（外键稍后添加）
    content TEXT NOT NULL,                     -- 消息内容
    message_type VARCHAR(20) DEFAULT 'text',   -- text/photo/document/sticker
    is_bot_message BOOLEAN DEFAULT FALSE,      -- 是否为 Bot 发送
    is_reply BOOLEAN DEFAULT FALSE,            -- 是否为回复消息
    reply_to_message_id BIGINT,                -- 回复的消息 ID
    metadata JSONB,                            -- 额外元数据（文件信息等）
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_messages_group ON messages(group_id);
CREATE INDEX idx_messages_merchant ON messages(merchant_id);
CREATE INDEX idx_messages_conversation ON messages(conversation_id);
CREATE INDEX idx_messages_telegram_id ON messages(telegram_message_id, group_id);
CREATE INDEX idx_messages_created_at ON messages(created_at DESC);

-- ============================================================================
-- 5. 对话线程表 (conversations)
-- ============================================================================
CREATE TABLE IF NOT EXISTS conversations (
    id BIGSERIAL PRIMARY KEY,
    group_id BIGINT NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
    merchant_id BIGINT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    status VARCHAR(20) DEFAULT 'active',       -- active/resolved/escalated
    mode VARCHAR(20) DEFAULT 'auto',           -- auto/manual/hybrid
    last_message_at TIMESTAMP DEFAULT NOW(),
    message_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(group_id, merchant_id)              -- 每个商家在每个群组只有一个对话线程
);

CREATE INDEX idx_conversations_group ON conversations(group_id);
CREATE INDEX idx_conversations_merchant ON conversations(merchant_id);
CREATE INDEX idx_conversations_status ON conversations(status);
CREATE INDEX idx_conversations_mode ON conversations(mode);
CREATE INDEX idx_conversations_last_message ON conversations(last_message_at DESC);

-- 添加外键约束
ALTER TABLE messages
ADD CONSTRAINT fk_messages_conversation
FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE SET NULL;

-- ============================================================================
-- 6. 工单表 (tickets)
-- ============================================================================
CREATE TABLE IF NOT EXISTS tickets (
    id BIGSERIAL PRIMARY KEY,
    conversation_id BIGINT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    group_id BIGINT NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
    merchant_id BIGINT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    status VARCHAR(20) DEFAULT 'pending',      -- pending/claimed/resolved/timeout
    priority VARCHAR(20) DEFAULT 'normal',     -- low/normal/high/urgent
    category VARCHAR(50),                      -- 工单分类
    description TEXT,                          -- 问题描述
    claimed_by VARCHAR(100),                   -- 认领客服（用户名或 ID）
    claimed_at TIMESTAMP,
    resolved_at TIMESTAMP,
    timeout_at TIMESTAMP,                      -- 超时时间
    notes TEXT,                                -- 客服备注
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_tickets_conversation ON tickets(conversation_id);
CREATE INDEX idx_tickets_group ON tickets(group_id);
CREATE INDEX idx_tickets_merchant ON tickets(merchant_id);
CREATE INDEX idx_tickets_status ON tickets(status);
CREATE INDEX idx_tickets_priority ON tickets(priority);
CREATE INDEX idx_tickets_claimed_by ON tickets(claimed_by);
CREATE INDEX idx_tickets_timeout ON tickets(timeout_at);

-- ============================================================================
-- 7. 知识库文档表 (knowledge_docs)
-- ============================================================================
CREATE TABLE IF NOT EXISTS knowledge_docs (
    id BIGSERIAL PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    content TEXT NOT NULL,
    category VARCHAR(100),                     -- 文档分类
    language VARCHAR(10) DEFAULT 'zh',         -- 语言
    tags TEXT[],                               -- 标签数组
    vector_id VARCHAR(255),                    -- ChromaDB 向量 ID
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_knowledge_docs_category ON knowledge_docs(category);
CREATE INDEX idx_knowledge_docs_language ON knowledge_docs(language);
CREATE INDEX idx_knowledge_docs_active ON knowledge_docs(is_active);
CREATE INDEX idx_knowledge_docs_tags ON knowledge_docs USING GIN(tags);

-- ============================================================================
-- 8. 系统配置表 (system_config)
-- ============================================================================
CREATE TABLE IF NOT EXISTS system_config (
    id SERIAL PRIMARY KEY,
    key VARCHAR(100) UNIQUE NOT NULL,
    value TEXT NOT NULL,
    description TEXT,
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_system_config_key ON system_config(key);

-- ============================================================================
-- 9. 操作日志表 (operation_logs)
-- ============================================================================
CREATE TABLE IF NOT EXISTS operation_logs (
    id BIGSERIAL PRIMARY KEY,
    operator VARCHAR(100),                     -- 操作者
    action VARCHAR(50) NOT NULL,               -- 操作类型
    target_type VARCHAR(50),                   -- 目标类型（group/merchant/ticket）
    target_id BIGINT,                          -- 目标 ID
    details JSONB,                             -- 详细信息
    ip_address VARCHAR(50),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_operation_logs_operator ON operation_logs(operator);
CREATE INDEX idx_operation_logs_action ON operation_logs(action);
CREATE INDEX idx_operation_logs_target ON operation_logs(target_type, target_id);
CREATE INDEX idx_operation_logs_created_at ON operation_logs(created_at DESC);

-- ============================================================================
-- 10. 统计数据表 (statistics)
-- ============================================================================
CREATE TABLE IF NOT EXISTS statistics (
    id BIGSERIAL PRIMARY KEY,
    date DATE NOT NULL,
    metric_type VARCHAR(50) NOT NULL,          -- 指标类型
    metric_value NUMERIC NOT NULL,             -- 指标值
    dimensions JSONB,                          -- 维度信息
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(date, metric_type, dimensions)
);

CREATE INDEX idx_statistics_date ON statistics(date DESC);
CREATE INDEX idx_statistics_metric ON statistics(metric_type);

-- ============================================================================
-- 初始化系统配置
-- ============================================================================
INSERT INTO system_config (key, value, description) VALUES
('bot_token', '', 'Telegram Bot Token'),
('bot_username', '', 'Bot 用户名'),
('auto_reply_enabled', 'true', '是否启用自动回复'),
('manual_request_keyword', '人工服务', '请求人工服务的关键词'),
('ticket_timeout_minutes', '30', '工单超时时间（分钟）'),
('max_context_messages', '10', 'RAG 上下文最大消息数'),
('llm_provider', 'doubao', 'LLM 提供商'),
('llm_model', 'doubao-pro-32k', 'LLM 模型'),
('default_language', 'ru', '默认语言')
ON CONFLICT (key) DO NOTHING;

-- ============================================================================
-- 触发器：自动更新 updated_at
-- ============================================================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_groups_updated_at BEFORE UPDATE ON groups
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_merchants_updated_at BEFORE UPDATE ON merchants
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_conversations_updated_at BEFORE UPDATE ON conversations
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_tickets_updated_at BEFORE UPDATE ON tickets
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_knowledge_docs_updated_at BEFORE UPDATE ON knowledge_docs
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_system_config_updated_at BEFORE UPDATE ON system_config
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ============================================================================
-- 视图：活跃对话统计
-- ============================================================================
CREATE OR REPLACE VIEW active_conversations_stats AS
SELECT
    g.id AS group_id,
    g.title AS group_title,
    COUNT(DISTINCT c.id) AS active_conversations,
    COUNT(DISTINCT CASE WHEN c.mode = 'auto' THEN c.id END) AS auto_mode_count,
    COUNT(DISTINCT CASE WHEN c.mode = 'manual' THEN c.id END) AS manual_mode_count,
    COUNT(DISTINCT CASE WHEN t.status = 'pending' THEN t.id END) AS pending_tickets,
    MAX(c.last_message_at) AS last_activity
FROM groups g
LEFT JOIN conversations c ON g.id = c.group_id AND c.status = 'active'
LEFT JOIN tickets t ON c.id = t.conversation_id AND t.status = 'pending'
GROUP BY g.id, g.title;

-- ============================================================================
-- 视图：工单统计
-- ============================================================================
CREATE OR REPLACE VIEW ticket_stats AS
SELECT
    DATE(created_at) AS date,
    status,
    priority,
    COUNT(*) AS count,
    AVG(EXTRACT(EPOCH FROM (COALESCE(resolved_at, NOW()) - created_at))/60) AS avg_resolution_minutes
FROM tickets
GROUP BY DATE(created_at), status, priority;

-- ============================================================================
-- 完成
-- ============================================================================
COMMENT ON DATABASE telegram_group_bot IS 'Telegram 群组智能客服系统数据库';
