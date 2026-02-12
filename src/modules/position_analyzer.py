"""
岗位画像分析模块 (6.3)

结合 JD、公司信息与面经数据，推断岗位的真实考察重点
"""

from typing import Optional, Dict, Any
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown

from ..models.job_context import JobContext
from ..utils.llm_client import get_llm_client
from ..prompts.templates import POSITION_ANALYZER_SYSTEM, POSITION_ANALYZER_PROMPT


console = Console()


class PositionAnalyzer:
    """岗位画像分析器"""
    
    def __init__(self):
        self.client = get_llm_client()
    
    def analyze(
        self, 
        job_context: JobContext, 
        experiences: str = ""
    ) -> str:
        """
        分析岗位画像
        
        Args:
            job_context: 岗位上下文
            experiences: 面经内容（合并后的文本）
            
        Returns:
            分析结果（Markdown 格式）
        """
        console.print("\n[bold cyan]═══ 正在生成岗位画像 ═══[/bold cyan]\n")
        console.print("[dim]这可能需要 30 秒左右...[/dim]\n")
        
        # 构建提示词
        prompt = POSITION_ANALYZER_PROMPT.format(
            company=job_context.company,
            department=job_context.department or "未指定",
            level=job_context.level or "未指定",
            jd_text=job_context.jd_text,
            experiences=experiences if experiences else "暂无面经数据"
        )
        
        try:
            # 流式输出
            response_text = ""
            for chunk in self.client.chat_stream(
                messages=[{"role": "user", "content": prompt}],
                system_prompt=POSITION_ANALYZER_SYSTEM
            ):
                console.print(chunk, end="")
                response_text += chunk
            
            console.print("\n")
            
            # 保存分析结果到 job_context
            job_context.position_profile = {
                "analysis": response_text,
                "version": "v1"
            }
            
            return response_text
            
        except Exception as e:
            console.print(f"\n[red]分析失败: {e}[/red]")
            return ""
    
    def show_profile(self, job_context: JobContext):
        """显示已保存的岗位画像"""
        if not job_context.position_profile:
            console.print("[yellow]尚未生成岗位画像，请先运行分析[/yellow]")
            return
        
        analysis = job_context.position_profile.get("analysis", "")
        if analysis:
            console.print(Panel(
                Markdown(analysis),
                title=f"[bold cyan]{job_context.company} 岗位画像[/bold cyan]",
                border_style="cyan"
            ))
    
    def get_focus_areas(self, job_context: JobContext) -> Dict[str, Any]:
        """
        从岗位画像中提取重点考察领域
        用于模拟面试官模块
        
        Returns:
            {
                "algorithm_focus": ["DP", "图", ...],
                "fundamentals_focus": ["并发", "网络", ...],
                "style": "追问型",
                "difficulty": "高"
            }
        """
        # 简化实现：返回基于分析的默认值
        # 可以进一步用 LLM 提取结构化信息
        return {
            "algorithm_focus": ["动态规划", "双指针", "BFS/DFS"],
            "fundamentals_focus": ["操作系统", "网络", "数据库"],
            "style": "追问型",
            "difficulty": "中"
        }
