"""
模拟面试官模块 (6.4)

核心对话模块：以目标岗位面试官身份进行算法与基础知识的模拟考察
"""

import time
import random
from typing import Optional, List, Dict
from rich.console import Console
from rich.prompt import Prompt
from rich.panel import Panel
from rich.markdown import Markdown

from ..models.job_context import JobContext, SessionState
from ..utils.llm_client import get_llm_client
from ..prompts.templates import (
    MOCK_INTERVIEWER_SYSTEM,
    MOCK_INTERVIEWER_ALGORITHM,
    MOCK_INTERVIEWER_FUNDAMENTALS
)
from .experience_crawler import get_experience_data_for_interview, ExperienceCrawler


console = Console()


class MockInterviewer:
    """模拟面试官"""
    
    MODES = {
        "algorithm": "算法题面试",
        "fundamentals": "八股文问答",
        "comprehensive": "综合追问模式"
    }
    
    def __init__(self, job_context: JobContext):
        self.job_context = job_context
        self.client = get_llm_client()
        self.session: Optional[SessionState] = None
        self.mode = "comprehensive"
        self.follow_up_count = 0
        self.max_follow_ups = 3
        
        # 面经数据和随机化
        self.experience_data: Optional[Dict] = None
        self.random_seed = int(time.time() * 1000) % 2**31
        self.crawler = ExperienceCrawler()
        self._load_experience_data()
    
    def start_session(self, mode: str = "comprehensive") -> SessionState:
        """
        开始面试会话
        
        Args:
            mode: 面试模式 (algorithm / fundamentals / comprehensive)
        """
        import uuid
        
        self.mode = mode
        self.session = SessionState(
            session_id=str(uuid.uuid4())[:8],
            job_context_id=self.job_context.created_at
        )
        self.follow_up_count = 0
        
        # 每次新会话生成新的随机种子
        self.random_seed = int(time.time() * 1000) % 2**31
        
        return self.session
    
    def _load_experience_data(self):
        """加载该公司的面经数据"""
        try:
            self.experience_data = get_experience_data_for_interview(
                self.job_context.company,
                self.job_context.department or ""
            )
            if self.experience_data:
                console.print(f"[dim]已加载 {self.job_context.company} 的面经数据[/dim]")
        except Exception as e:
            console.print(f"[yellow]加载面经数据失败: {e}[/yellow]")
            self.experience_data = None
    
    def _get_focus_topics(self) -> Dict:
        """根据面经数据获取重点考察主题"""
        if not self.experience_data:
            return {
                "algorithm": ["动态规划", "双指针", "BFS/DFS", "二叉树"],
                "fundamentals": ["操作系统", "网络协议", "数据库", "并发编程"],
                "questions": [],
                "tips": []
            }
        
        random.seed(self.random_seed)
        
        focus = self.experience_data.get("interview_focus", {})
        questions = self.experience_data.get("common_questions", [])
        tips = self.experience_data.get("tips", [])
        
        # 获取并随机打乱各类主题
        algo = focus.get("algorithm", [])
        fund = focus.get("fundamentals", [])
        
        random.shuffle(algo)
        random.shuffle(fund)
        random.shuffle(questions)
        
        return {
            "algorithm": algo[:5] if algo else ["动态规划", "数组", "字符串"],
            "fundamentals": fund[:5] if fund else ["操作系统", "网络", "数据库"],
            "questions": questions[:8],
            "tips": tips[:3]
        }
    
    def _build_system_prompt(self) -> str:
        """构建系统提示词"""
        # 岗位背景信息
        job_info = f"""
公司: {self.job_context.company}
部门: {self.job_context.department or '未指定'}
级别: {self.job_context.level or '未指定'}

JD 要点:
{self.job_context.jd_text[:1000]}
"""
        
        # 获取面经数据格式化文本
        experience_text = "暂无面经数据"
        focus_topics = "待定"
        
        if self.experience_data:
            experience_text = self.crawler.format_experience_for_prompt(self.experience_data)
            focus_data = self._get_focus_topics()
            
            if self.mode == "algorithm":
                focus_topics = "、".join(focus_data["algorithm"])
            elif self.mode == "fundamentals":
                focus_topics = "、".join(focus_data["fundamentals"])
            else:
                all_topics = focus_data["algorithm"][:3] + focus_data["fundamentals"][:3]
                random.shuffle(all_topics)
                focus_topics = "、".join(all_topics)
        
        base_prompt = MOCK_INTERVIEWER_SYSTEM.format(
            job_context=job_info,
            mode=self.mode,
            experience_data=experience_text,
            focus_topics=focus_topics,
            random_seed=self.random_seed
        )
        
        # 添加模式特定指引
        focus_data = self._get_focus_topics()
        
        if self.mode == "algorithm":
            focus_areas = "、".join(focus_data["algorithm"])
            algorithm_types = focus_areas
            strengths = ", ".join(self.session.covered_topics[-3:]) if self.session and self.session.covered_topics else "待评估"
            weaknesses = ", ".join(self.session.weak_areas[-3:]) if self.session and self.session.weak_areas else "待评估"
            
            base_prompt += "\n\n" + MOCK_INTERVIEWER_ALGORITHM.format(
                algorithm_types=algorithm_types,
                focus_areas=focus_areas,
                strengths=strengths,
                weaknesses=weaknesses
            )
        elif self.mode == "fundamentals":
            focus_areas = "、".join(focus_data["fundamentals"])
            fundamentals_topics = "\n".join([f"- {t}" for t in focus_data["fundamentals"]])
            covered = ", ".join(self.session.covered_topics[-5:]) if self.session and self.session.covered_topics else "无"
            
            base_prompt += "\n\n" + MOCK_INTERVIEWER_FUNDAMENTALS.format(
                fundamentals_topics=fundamentals_topics,
                focus_areas=focus_areas,
                covered_topics=covered
            )
        
        return base_prompt
    
    def _get_conversation_messages(self) -> List[Dict[str, str]]:
        """获取对话历史（OpenAI 格式）"""
        if not self.session:
            return []
        
        return [
            {"role": msg["role"], "content": msg["content"]}
            for msg in self.session.conversation_history
        ]
    
    def ask(self, user_input: str) -> str:
        """
        处理用户回答，返回面试官响应
        
        Args:
            user_input: 用户输入
            
        Returns:
            面试官响应
        """
        if not self.session:
            self.start_session(self.mode)
        
        # 记录用户消息
        self.session.add_message("user", user_input)
        
        # 构建请求
        messages = self._get_conversation_messages()
        system_prompt = self._build_system_prompt()
        
        try:
            # 流式输出
            response_text = ""
            console.print()
            
            for chunk in self.client.chat_stream(
                messages=messages,
                system_prompt=system_prompt
            ):
                console.print(chunk, end="")
                response_text += chunk
            
            console.print("\n")
            
            # 记录面试官消息
            self.session.add_message("assistant", response_text)
            self.session.total_questions += 1
            
            return response_text
            
        except Exception as e:
            error_msg = f"[系统错误: {e}]"
            console.print(f"\n[red]{error_msg}[/red]\n")
            return error_msg
    
    def run_interview(self):
        """运行交互式面试会话"""
        console.print(Panel(
            f"[bold]模式:[/bold] {self.MODES.get(self.mode, self.mode)}\n"
            f"[bold]岗位:[/bold] {self.job_context.company} - {self.job_context.department or '未指定'}\n\n"
            "[dim]输入 'quit' 或 'q' 结束面试[/dim]\n"
            "[dim]输入 'help' 查看命令帮助[/dim]",
            title="[bold cyan]═══ 模拟面试开始 ═══[/bold cyan]",
            border_style="cyan"
        ))
        
        # 开始会话
        self.start_session(self.mode)
        
        # 发送初始消息，让面试官开始提问
        initial_prompt = "请开始面试。作为候选人，我已准备好。"
        self.ask(initial_prompt)
        
        # 进入对话循环
        while True:
            try:
                user_input = Prompt.ask("\n[bold green]你[/bold green]")
                
                if not user_input.strip():
                    continue
                
                # 检查命令
                lower_input = user_input.lower().strip()
                if lower_input in ['quit', 'q', '退出']:
                    break
                elif lower_input == 'help':
                    self._show_help()
                    continue
                elif lower_input == 'switch algorithm':
                    self.mode = "algorithm"
                    console.print("[cyan]已切换到算法题模式[/cyan]")
                    continue
                elif lower_input == 'switch fundamentals':
                    self.mode = "fundamentals"
                    console.print("[cyan]已切换到八股文模式[/cyan]")
                    continue
                elif lower_input == 'status':
                    self._show_status()
                    continue
                
                # 正常对话
                self.ask(user_input)
                
            except KeyboardInterrupt:
                console.print("\n[yellow]面试中断[/yellow]")
                break
        
        # 显示面试总结
        self._show_summary()
    
    def _show_help(self):
        """显示帮助信息"""
        help_text = """
[bold]可用命令:[/bold]
  quit / q    - 结束面试
  help        - 显示此帮助
  status      - 查看当前状态
  switch algorithm   - 切换到算法题模式
  switch fundamentals - 切换到八股文模式
"""
        console.print(Panel(help_text, title="帮助", border_style="blue"))
    
    def _show_status(self):
        """显示当前面试状态"""
        if not self.session:
            console.print("[yellow]当前没有进行中的面试[/yellow]")
            return
        
        status = f"""
[bold]会话 ID:[/bold] {self.session.session_id}
[bold]当前模式:[/bold] {self.MODES.get(self.mode, self.mode)}
[bold]对话轮数:[/bold] {len(self.session.conversation_history) // 2}
[bold]已考察知识点:[/bold] {', '.join(self.session.covered_topics) if self.session.covered_topics else '待记录'}
[bold]薄弱领域:[/bold] {', '.join(self.session.weak_areas) if self.session.weak_areas else '待评估'}
"""
        console.print(Panel(status, title="面试状态", border_style="blue"))
    
    def _show_summary(self):
        """显示面试总结"""
        if not self.session or not self.session.conversation_history:
            return
        
        console.print(Panel(
            f"[bold]本次面试共进行了 {len(self.session.conversation_history) // 2} 轮对话[/bold]\n\n"
            "感谢参与模拟面试。建议记录下本次暴露的问题，针对性复习。",
            title="[bold cyan]═══ 面试结束 ═══[/bold cyan]",
            border_style="cyan"
        ))


def select_mode() -> str:
    """交互式选择面试模式"""
    console.print("\n[bold cyan]═══ 选择面试模式 ═══[/bold cyan]\n")
    console.print("  1. 算法题面试 - 专注编码和算法设计")
    console.print("  2. 八股文问答 - 深入考察基础知识")
    console.print("  3. 综合追问模式 - 灵活切换话题\n")
    
    choice = Prompt.ask("请选择", choices=["1", "2", "3"], default="3")
    
    mode_map = {"1": "algorithm", "2": "fundamentals", "3": "comprehensive"}
    return mode_map.get(choice, "comprehensive")
