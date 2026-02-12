"""
对话状态管理模块 (6.6)

记录用户的表现、已考察内容、薄弱区域等
"""

import os
import json
from typing import Optional, List, Dict
from datetime import datetime
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ..models.job_context import SessionState
from ..utils.llm_client import get_llm_client
from ..prompts.templates import SESSION_SUMMARY_PROMPT


console = Console()


class StateManager:
    """会话状态管理器"""
    
    def __init__(self, storage_dir: str = "data/sessions"):
        self.storage_dir = storage_dir
        self.current_session: Optional[SessionState] = None
        self._ensure_storage_dir()
    
    def _ensure_storage_dir(self):
        """确保存储目录存在"""
        os.makedirs(self.storage_dir, exist_ok=True)
    
    def create_session(self, job_context_id: Optional[str] = None) -> SessionState:
        """创建新会话"""
        import uuid
        
        self.current_session = SessionState(
            session_id=str(uuid.uuid4())[:8],
            job_context_id=job_context_id
        )
        
        return self.current_session
    
    def save_session(self, session: Optional[SessionState] = None):
        """保存会话状态"""
        session = session or self.current_session
        if not session:
            return
        
        filename = f"session_{session.session_id}.json"
        filepath = os.path.join(self.storage_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(session.to_dict(), f, ensure_ascii=False, indent=2)
    
    def load_session(self, session_id: str) -> Optional[SessionState]:
        """加载会话"""
        filename = f"session_{session_id}.json"
        filepath = os.path.join(self.storage_dir, filename)
        
        if not os.path.exists(filepath):
            return None
        
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        self.current_session = SessionState(
            session_id=data['session_id'],
            job_context_id=data.get('job_context_id'),
            covered_topics=data.get('covered_topics', []),
            weak_areas=data.get('weak_areas', []),
            error_patterns=data.get('error_patterns', []),
            conversation_history=data.get('conversation_history', []),
            total_questions=data.get('total_questions', 0),
            correct_answers=data.get('correct_answers', 0),
            created_at=data.get('created_at', ''),
            updated_at=data.get('updated_at', '')
        )
        
        return self.current_session
    
    def list_sessions(self) -> List[Dict]:
        """列出所有会话"""
        sessions = []
        
        for filename in os.listdir(self.storage_dir):
            if filename.startswith('session_') and filename.endswith('.json'):
                filepath = os.path.join(self.storage_dir, filename)
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        sessions.append({
                            'id': data.get('session_id', ''),
                            'job_context_id': data.get('job_context_id', ''),
                            'questions': data.get('total_questions', 0),
                            'created_at': data.get('created_at', ''),
                            'weak_areas': data.get('weak_areas', [])
                        })
                except Exception:
                    pass
        
        return sorted(sessions, key=lambda x: x['created_at'], reverse=True)
    
    def record_topic(self, topic: str):
        """记录已考察的知识点"""
        if self.current_session:
            self.current_session.record_topic(topic)
            self.save_session()
    
    def record_weakness(self, area: str):
        """记录薄弱区域"""
        if self.current_session:
            self.current_session.record_weakness(area)
            self.save_session()
    
    def record_error(self, pattern: str):
        """记录错误模式"""
        if self.current_session:
            self.current_session.record_error(pattern)
            self.save_session()
    
    def get_aggregate_weak_areas(self) -> Dict[str, int]:
        """获取所有会话的薄弱区域统计"""
        area_counts = {}
        
        for session_info in self.list_sessions():
            for area in session_info.get('weak_areas', []):
                area_counts[area] = area_counts.get(area, 0) + 1
        
        return dict(sorted(area_counts.items(), key=lambda x: x[1], reverse=True))
    
    def analyze_session(self, session: Optional[SessionState] = None) -> str:
        """
        使用 LLM 分析会话表现
        
        Returns:
            分析结果
        """
        session = session or self.current_session
        if not session or not session.conversation_history:
            return "暂无可分析的会话数据"
        
        # 格式化对话历史
        conversation = "\n".join([
            f"{'面试官' if msg['role'] == 'assistant' else '候选人'}: {msg['content']}"
            for msg in session.conversation_history
        ])
        
        covered = ", ".join(session.covered_topics) if session.covered_topics else "未记录"
        
        prompt = SESSION_SUMMARY_PROMPT.format(
            conversation=conversation[:4000],  # 限制长度
            covered_topics=covered
        )
        
        try:
            client = get_llm_client()
            response = client.chat([{"role": "user", "content": prompt}])
            return response
        except Exception as e:
            return f"分析失败: {e}"
    
    def show_learning_status(self):
        """显示学习状态总览"""
        console.print("\n[bold cyan]═══ 学习状态总览 ═══[/bold cyan]\n")
        
        sessions = self.list_sessions()
        
        if not sessions:
            console.print("[yellow]暂无面试记录[/yellow]")
            return
        
        # 基本统计
        total_sessions = len(sessions)
        total_questions = sum(s.get('questions', 0) for s in sessions)
        
        console.print(f"[bold]累计面试次数:[/bold] {total_sessions}")
        console.print(f"[bold]累计问题数:[/bold] {total_questions}")
        
        # 薄弱区域统计
        weak_areas = self.get_aggregate_weak_areas()
        if weak_areas:
            console.print("\n[bold]高频薄弱区域:[/bold]")
            for i, (area, count) in enumerate(list(weak_areas.items())[:10], 1):
                bar = "█" * min(count, 10)
                console.print(f"  {i}. {area}: {bar} ({count}次)")
        
        # 最近会话
        console.print("\n[bold]最近面试记录:[/bold]")
        table = Table()
        table.add_column("会话ID", style="dim")
        table.add_column("时间")
        table.add_column("问题数", justify="right")
        table.add_column("薄弱点")
        
        for s in sessions[:5]:
            weak = ", ".join(s.get('weak_areas', [])[:3])
            if len(s.get('weak_areas', [])) > 3:
                weak += "..."
            table.add_row(
                s['id'],
                s['created_at'][:10] if s['created_at'] else '-',
                str(s.get('questions', 0)),
                weak or '-'
            )
        
        console.print(table)
