"""
提问检测模块
检测消息是否为提问
"""

import re
from typing import List


class QuestionDetector:
    """提问检测器"""

    def __init__(self):
        """初始化提问检测器"""

        # 中文疑问词
        self.chinese_question_words = [
            '吗', '呢', '啊', '吧',
            '什么', '怎么', '如何', '哪里', '哪个', '谁', '为什么',
            '多少', '几', '是否', '能否', '可以', '可不可以',
            '有没有', '行不行', '好不好'
        ]

        # 俄语疑问词
        self.russian_question_words = [
            'что', 'как', 'где', 'когда', 'почему', 'кто',
            'какой', 'какая', 'какое', 'какие',
            'сколько', 'можно', 'ли', 'разве', 'неужели'
        ]

        # 英文疑问词
        self.english_question_words = [
            'what', 'how', 'where', 'when', 'why', 'who',
            'which', 'whose', 'whom',
            'can', 'could', 'would', 'should', 'is', 'are',
            'do', 'does', 'did', 'have', 'has', 'had'
        ]

        # 疑问句标点
        self.question_marks = ['?', '？', '么', '吗']

    def is_question(self, text: str) -> bool:
        """
        判断文本是否为提问

        Args:
            text: 消息文本

        Returns:
            bool: 是否为提问
        """
        if not text or len(text.strip()) == 0:
            return False

        text = text.strip()

        # 检查1: 是否包含疑问标点
        if self._has_question_mark(text):
            return True

        # 检查2: 是否包含疑问词
        if self._has_question_word(text):
            return True

        # 检查3: 英文疑问句式（疑问词开头）
        if self._is_english_question_pattern(text):
            return True

        return False

    def _has_question_mark(self, text: str) -> bool:
        """检查是否包含疑问标点"""
        for mark in self.question_marks:
            if mark in text:
                return True
        return False

    def _has_question_word(self, text: str) -> bool:
        """检查是否包含疑问词"""
        text_lower = text.lower()

        # 检查中文疑问词
        for word in self.chinese_question_words:
            if word in text_lower:
                return True

        # 检查俄语疑问词
        for word in self.russian_question_words:
            if word in text_lower:
                return True

        # 检查英文疑问词（需要单词边界）
        words = text_lower.split()
        for word in self.english_question_words:
            if word in words:
                return True

        return False

    def _is_english_question_pattern(self, text: str) -> bool:
        """
        检查是否符合英文疑问句式
        例如: "Can you...", "Do you...", "Is it..."
        """
        text_lower = text.lower().strip()

        # 疑问词开头的句式
        question_starters = [
            'can ', 'could ', 'would ', 'should ', 'will ', 'shall ',
            'do ', 'does ', 'did ', 'is ', 'are ', 'was ', 'were ',
            'have ', 'has ', 'had ',
            'what ', 'how ', 'where ', 'when ', 'why ', 'who ', 'which '
        ]

        for starter in question_starters:
            if text_lower.startswith(starter):
                return True

        return False

    def get_question_type(self, text: str) -> str:
        """
        获取提问类型（可选功能）

        Args:
            text: 消息文本

        Returns:
            str: 提问类型 (what/how/where/when/why/who/yes_no/unknown)
        """
        if not self.is_question(text):
            return "not_question"

        text_lower = text.lower()

        # 判断提问类型
        if any(word in text_lower for word in ['what', '什么', 'что']):
            return "what"
        elif any(word in text_lower for word in ['how', '怎么', '如何', 'как']):
            return "how"
        elif any(word in text_lower for word in ['where', '哪里', 'где']):
            return "where"
        elif any(word in text_lower for word in ['when', '什么时候', 'когда']):
            return "when"
        elif any(word in text_lower for word in ['why', '为什么', 'почему']):
            return "why"
        elif any(word in text_lower for word in ['who', '谁', 'кто']):
            return "who"
        elif any(word in text_lower for word in ['吗', '呢', '吧', 'ли', 'can', 'do', 'is', 'are']):
            return "yes_no"
        else:
            return "unknown"
