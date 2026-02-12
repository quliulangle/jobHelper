"""
教练/答疑模式 (6.5)

当用户主动提问时，切换为解释与指导模式
"""

from typing import List, Dict
from rich.console import Console
from rich.prompt import Prompt
from rich.panel import Panel
from rich.markdown import Markdown

from ..utils.llm_client import get_llm_client
from ..prompts.templates import COACH_SYSTEM


console = Console()


class Coach:
    """教练/答疑模式"""
    
    def __init__(self):
        self.client = get_llm_client()
        self.conversation_history: List[Dict[str, str]] = []
    
    def ask(self, question: str) -> str:
        """
        向教练提问
        
        Args:
            question: 用户问题
            
        Returns:
            教练回答
        """
        # 记录问题
        self.conversation_history.append({
            "role": "user",
            "content": question
        })
        
        try:
            # 流式输出
            response_text = ""
            console.print()
            
            for chunk in self.client.chat_stream(
                messages=self.conversation_history,
                system_prompt=COACH_SYSTEM
            ):
                console.print(chunk, end="")
                response_text += chunk
            
            console.print("\n")
            
            # 记录回答
            self.conversation_history.append({
                "role": "assistant",
                "content": response_text
            })
            
            return response_text
            
        except Exception as e:
            error_msg = f"[错误: {e}]"
            console.print(f"\n[red]{error_msg}[/red]\n")
            return error_msg
    
    def run_session(self):
        """运行交互式答疑会话"""
        console.print(Panel(
            "[bold]教练模式[/bold]\n\n"
            "在这个模式下，你可以：\n"
            "• 询问任何技术问题\n"
            "• 获得面试风格的标准回答\n"
            "• 深入理解概念和原理\n\n"
            "[dim]输入 'quit' 或 'q' 返回主菜单[/dim]\n"
            "[dim]输入 'clear' 清空对话历史[/dim]",
            title="[bold cyan]═══ 教练答疑 ═══[/bold cyan]",
            border_style="cyan"
        ))
        
        while True:
            try:
                user_input = Prompt.ask("\n[bold green]你的问题[/bold green]")
                
                if not user_input.strip():
                    continue
                
                lower_input = user_input.lower().strip()
                if lower_input in ['quit', 'q', '退出']:
                    break
                elif lower_input == 'clear':
                    self.conversation_history = []
                    console.print("[cyan]对话历史已清空[/cyan]")
                    continue
                
                # 回答问题
                self.ask(user_input)
                
            except KeyboardInterrupt:
                console.print("\n[yellow]会话中断[/yellow]")
                break
        
        console.print("[dim]已退出教练模式[/dim]")
    
    def quick_answer(self, question: str) -> str:
        """
        快速回答单个问题（不保留历史）
        
        Args:
            question: 问题
            
        Returns:
            回答
        """
        try:
            response = self.client.chat(
                messages=[{"role": "user", "content": question}],
                system_prompt=COACH_SYSTEM
            )
            return response
        except Exception as e:
            return f"[错误: {e}]"
