"""
岗位上下文数据模型

定义面试准备所需的岗位信息结构
"""

from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Any
from datetime import datetime
import json


@dataclass
class JobContext:
    """标准化岗位上下文对象"""
    
    # 必填字段
    jd_text: str  # JD 文本
    company: str  # 公司名称
    
    # 可选字段
    department: Optional[str] = None  # 部门名称
    level: Optional[str] = None  # 岗位级别: 校招 / 社招 / 资深
    interview_date: Optional[str] = None  # 面试时间
    
    # 自动生成
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    # 分析结果（由岗位画像模块填充）
    position_profile: Optional[Dict[str, Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)
    
    def to_json(self) -> str:
        """转换为 JSON 字符串"""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'JobContext':
        """从字典创建实例"""
        return cls(
            jd_text=data['jd_text'],
            company=data['company'],
            department=data.get('department'),
            level=data.get('level'),
            interview_date=data.get('interview_date'),
            created_at=data.get('created_at', datetime.now().isoformat()),
            position_profile=data.get('position_profile')
        )
    
    @classmethod
    def from_json(cls, json_str: str) -> 'JobContext':
        """从 JSON 字符串创建实例"""
        return cls.from_dict(json.loads(json_str))
    
    def get_summary(self) -> str:
        """获取岗位摘要信息"""
        parts = [f"公司: {self.company}"]
        if self.department:
            parts.append(f"部门: {self.department}")
        if self.level:
            parts.append(f"级别: {self.level}")
        if self.interview_date:
            parts.append(f"面试时间: {self.interview_date}")
        return " | ".join(parts)


@dataclass
class InterviewExperience:
    """面经数据模型"""
    
    content: str  # 面经内容
    source: str = "手动输入"  # 来源
    category: Optional[str] = None  # 分类: algorithm / fundamentals / system_design
    company: Optional[str] = None  # 关联公司
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    # 分析结果
    key_points: List[str] = field(default_factory=list)  # 提取的考点
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SessionState:
    """会话状态数据模型"""
    
    session_id: str
    job_context_id: Optional[str] = None
    
    # 考察记录
    covered_topics: List[str] = field(default_factory=list)  # 已考察知识点
    weak_areas: List[str] = field(default_factory=list)  # 薄弱区域
    error_patterns: List[str] = field(default_factory=list)  # 常见错误模式
    
    # 对话历史
    conversation_history: List[Dict[str, str]] = field(default_factory=list)
    
    # 统计
    total_questions: int = 0
    correct_answers: int = 0
    
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    def add_message(self, role: str, content: str):
        """添加对话消息"""
        self.conversation_history.append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat()
        })
        self.updated_at = datetime.now().isoformat()
    
    def record_topic(self, topic: str):
        """记录已考察的知识点"""
        if topic not in self.covered_topics:
            self.covered_topics.append(topic)
    
    def record_weakness(self, area: str):
        """记录薄弱区域"""
        if area not in self.weak_areas:
            self.weak_areas.append(area)
    
    def record_error(self, pattern: str):
        """记录错误模式"""
        if pattern not in self.error_patterns:
            self.error_patterns.append(pattern)
