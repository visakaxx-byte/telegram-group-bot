"""
Prompt templates for message generation.
"""

# Response prompt for group bot conversations
RESPONSE_PROMPT = """你是一个智能群组助手，正在回复用户的消息。

用户信息：
{user_info}

对话历史：
{conversation_history}

用户最新消息：
{user_message}

相关知识库内容：
{knowledge_context}

⚠️ 重要规则：
1. 如果用户询问联系方式（电话、邮箱、微信等），必须使用知识库中提供的准确信息，不得编造或修改
2. 联系人姓名、电话号码、邮箱地址必须原样使用，一个字都不能改
3. 如果知识库中没有相关信息，明确告知需要确认
4. 保持友好、专业的语气
5. 回复简洁明了，长度控制在 50-200 字

请直接生成回复内容，不要包含任何解释或额外说明。
"""


def format_conversation_history(messages: list) -> str:
    """
    Format conversation history for prompts.

    Args:
        messages: List of message dicts with 'role' and 'content'

    Returns:
        Formatted conversation string
    """
    if not messages:
        return "（暂无对话历史）"

    formatted = []
    for msg in messages[-10:]:  # Last 10 messages
        role_key = msg.get("role", "")
        content = msg.get("content", "")
        if role_key == "system":
            formatted.append(f"[背景]\n{content}")
        elif role_key in ("assistant", "bot"):
            formatted.append(f"助手：{content}")
        else:
            formatted.append(f"用户：{content}")

    return "\n".join(formatted)


def format_knowledge_context(documents: list) -> str:
    """
    Format retrieved documents as knowledge context.

    Args:
        documents: List of document dicts with 'text' and 'metadata'

    Returns:
        Formatted knowledge context string
    """
    if not documents:
        return "（暂无相关知识库内容）"

    formatted = []
    for i, doc in enumerate(documents, 1):
        text = doc.get("text", "")
        metadata = doc.get("metadata", {})
        doc_type = metadata.get("type", "general")
        formatted.append(f"[{i}] ({doc_type}) {text}")

    return "\n".join(formatted)


def format_user_info(user_info: dict) -> str:
    """
    Format user information for prompts.

    Args:
        user_info: Dictionary with user details

    Returns:
        Formatted user info string
    """
    info_parts = []

    if user_info.get("username"):
        info_parts.append(f"用户名：{user_info['username']}")

    if user_info.get("first_name"):
        info_parts.append(f"名字：{user_info['first_name']}")

    if user_info.get("description"):
        info_parts.append(f"描述：{user_info['description']}")

    return "\n".join(info_parts) if info_parts else "（暂无用户信息）"
