"""
岗位信息输入模块 (6.1)

处理 JD 文本输入、公司/部门信息管理，生成标准化岗位上下文对象
"""

import os
import json
from typing import Optional
from rich.console import Console
from rich.prompt import Prompt
from rich.panel import Panel

from ..models.job_context import JobContext


console = Console()


class JobInputManager:
    """岗位信息输入管理器"""
    
    def __init__(self, storage_dir: str = "data/sessions"):
        self.storage_dir = storage_dir
        self.current_context: Optional[JobContext] = None
        
    def collect_job_info(self) -> JobContext:
        """
        交互式收集岗位信息
        
        Returns:
            JobContext: 标准化岗位上下文对象
        """
        console.print("\n[bold cyan]═══ 岗位信息输入 ═══[/bold cyan]\n")
        
        # 必填：公司名称
        company = Prompt.ask("[bold]公司名称[/bold] [red](必填)[/red]")
        while not company.strip():
            console.print("[red]公司名称不能为空！[/red]")
            company = Prompt.ask("[bold]公司名称[/bold] [red](必填)[/red]")
        
        # 可选：部门名称
        department = Prompt.ask("[bold]部门名称[/bold] [dim](可选，直接回车跳过)[/dim]", default="")
        
        # 可选：岗位级别
        console.print("\n岗位级别选项: 1.校招  2.社招  3.资深")
        level_choice = Prompt.ask("[bold]岗位级别[/bold] [dim](输入数字或直接回车跳过)[/dim]", default="")
        level_map = {"1": "校招", "2": "社招", "3": "资深"}
        level = level_map.get(level_choice, level_choice if level_choice else None)
        
        # 可选：面试时间
        interview_date = Prompt.ask("[bold]面试时间[/bold] [dim](如 2024-01-15，可选)[/dim]", default="")
        
        # 必填：JD 文本
        console.print("\n[bold]请输入 JD 文本[/bold] [red](必填)[/red]")
        console.print("[dim]输入完成后，在新行输入 'END' 结束：[/dim]\n")
        
        jd_lines = []
        while True:
            line = input()
            if line.strip().upper() == 'END':
                break
            jd_lines.append(line)
        
        jd_text = "\n".join(jd_lines)
        while not jd_text.strip():
            console.print("[red]JD 文本不能为空！[/red]")
            console.print("[dim]请重新输入，输入完成后在新行输入 'END' 结束：[/dim]\n")
            jd_lines = []
            while True:
                line = input()
                if line.strip().upper() == 'END':
                    break
                jd_lines.append(line)
            jd_text = "\n".join(jd_lines)
        
        # 创建上下文对象
        self.current_context = JobContext(
            jd_text=jd_text.strip(),
            company=company.strip(),
            department=department.strip() if department.strip() else None,
            level=level,
            interview_date=interview_date.strip() if interview_date.strip() else None
        )
        
        # 显示确认信息
        self._show_summary()
        
        # 保存到文件
        self._save_context()
        
        return self.current_context
    
    def _show_summary(self):
        """显示岗位信息摘要"""
        if not self.current_context:
            return
            
        ctx = self.current_context
        summary = f"""[bold]公司:[/bold] {ctx.company}
[bold]部门:[/bold] {ctx.department or '未指定'}
[bold]级别:[/bold] {ctx.level or '未指定'}
[bold]面试时间:[/bold] {ctx.interview_date or '未指定'}

[bold]JD 概要:[/bold]
{ctx.jd_text[:500]}{'...' if len(ctx.jd_text) > 500 else ''}"""
        
        console.print(Panel(summary, title="[green]✓ 岗位信息已录入[/green]", border_style="green"))
    
    def _save_context(self):
        """保存岗位上下文到文件"""
        if not self.current_context:
            return
            
        os.makedirs(self.storage_dir, exist_ok=True)
        filename = f"job_context_{self.current_context.company}_{self.current_context.created_at[:10]}.json"
        filepath = os.path.join(self.storage_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(self.current_context.to_json())
        
        console.print(f"[dim]岗位信息已保存至: {filepath}[/dim]\n")
    
    def load_context(self, filepath: str) -> JobContext:
        """
        从文件加载岗位上下文
        
        Args:
            filepath: JSON 文件路径
            
        Returns:
            JobContext: 岗位上下文对象
        """
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        self.current_context = JobContext.from_dict(data)
        return self.current_context
    
    def list_saved_contexts(self) -> list:
        """列出已保存的岗位上下文"""
        if not os.path.exists(self.storage_dir):
            return []
            
        files = [f for f in os.listdir(self.storage_dir) if f.startswith('job_context_') and f.endswith('.json')]
        return sorted(files, reverse=True)
    
    def select_context(self) -> Optional[JobContext]:
        """交互式选择已保存的岗位上下文"""
        files = self.list_saved_contexts()
        
        if not files:
            console.print("[yellow]没有找到已保存的岗位信息。[/yellow]")
            return None
        
        console.print("\n[bold cyan]═══ 选择已保存的岗位 ═══[/bold cyan]\n")
        for i, f in enumerate(files, 1):
            # 提取公司名称和日期
            parts = f.replace('job_context_', '').replace('.json', '').rsplit('_', 1)
            company = parts[0] if parts else f
            date = parts[1] if len(parts) > 1 else ''
            console.print(f"  {i}. {company} ({date})")
        
        console.print(f"  0. 返回\n")
        
        choice = Prompt.ask("请选择", default="0")
        
        try:
            idx = int(choice)
            if idx == 0:
                return None
            if 1 <= idx <= len(files):
                filepath = os.path.join(self.storage_dir, files[idx - 1])
                return self.load_context(filepath)
        except ValueError:
            pass
        
        console.print("[red]无效选择[/red]")
        return None
