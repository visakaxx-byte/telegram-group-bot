"""
Translation prompts for language detection and translation.
"""

LANGUAGE_DETECTION_PROMPT = """检测以下文本的语言，只返回语言代码（zh/ru/en等）。

文本: {text}

语言代码:"""

TRANSLATION_PROMPT = """你是一个专业的中俄翻译专家，专注于商务对话翻译。

源语言: {source_lang}
目标语言: {target_lang}

上下文信息:
{context}

请翻译以下文本，保持：
1. 商务礼貌和专业性
2. 原文的语气和情感
3. 行业术语的准确性（跨境物流、采购相关）
4. 自然流畅的表达
5. 只输出最终译文本身

原文:
{text}

严格要求：
- 不要输出“翻译：”“译文：”“原文：”
- 不要解释、注释、总结、补充说明
- 不要保留中文原文，除非原文本身就是专有名词且确实不应翻译
- 不要使用 Markdown

只输出最终译文："""

# Language code mapping
LANGUAGE_NAMES = {
    "zh": "中文",
    "ru": "俄语",
    "en": "英语"
}

# Common business terms for context
BUSINESS_TERMS_CONTEXT = """
常用术语参考：
- 跨境物流: Международная логистика
- 采购: Закупка
- 报价: Котировка / Предложение цены
- 时效: Срок доставки
- 清关: Таможенное оформление
- 货运: Грузоперевозка
- 供应链: Цепочка поставок
"""
