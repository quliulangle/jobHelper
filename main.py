#!/usr/bin/env python3
"""
面试教练工具 - 主入口

JD 驱动的对话式面试教练系统
"""

import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from rich.console import Console
from rich.prompt import Prompt
from rich.panel import Panel
from rich.text import Text

from src.modules.job_input import JobInputManager
from src.modules.experience_manager import ExperienceManager
from src.modules.position_analyzer import PositionAnalyzer
from src.modules.mock_interviewer import MockInterviewer, select_mode
from src.modules.coach import Coach
from src.modules.state_manager import StateManager


console = Console()


class InterviewCoach:
    """面试教练主应用"""
    
    def __init__(self):
        self.job_manager = JobInputManager()
        self.exp_manager = ExperienceManager()
        self.state_manager = StateManager()
        self.current_job_context = None
    
    def show_banner(self):
        """显示欢迎横幅"""
        banner = Text()
        banner.append("\n╔═══════════════════════════════════════════════════════╗\n", style="cyan")
        banner.append("║                                                       ║\n", style="cyan")
        banner.append("║          ", style="cyan")
        banner.append("面试教练 Interview Coach", style="bold white")
        banner.append("               ║\n", style="cyan")
        banner.append("║                                                       ║\n", style="cyan")
        banner.append("║      ", style="cyan")
        banner.append("JD 驱动的对话式面试准备辅助系统", style="dim")
        banner.append("          ║\n", style="cyan")
        banner.append("║                                                       ║\n", style="cyan")
        banner.append("╚═══════════════════════════════════════════════════════╝\n", style="cyan")
        console.print(banner)
    
    def show_main_menu(self):
        """显示主菜单"""
        if self.current_job_context:
            job_info = f"[green]当前岗位: {self.current_job_context.company}[/green]"
        else:
            job_info = "[yellow]未设置目标岗位[/yellow]"
        
        console.print(f"\n{job_info}\n")
        console.print("[bold]请选择操作:[/bold]\n")
        console.print("  [cyan]1.[/cyan] 输入/更新岗位信息")
        console.print("  [cyan]2.[/cyan] 管理面经资料")
        console.print("  [cyan]3.[/cyan] 生成岗位画像")
        console.print("  [cyan]4.[/cyan] 开始模拟面试")
        console.print("  [cyan]5.[/cyan] 教练问答模式")
        console.print("  [cyan]6.[/cyan] 查看学习状态")
        console.print("  [cyan]0.[/cyan] 退出\n")
    
    def handle_job_input(self):
        """处理岗位信息输入"""
        console.print("\n[bold]岗位信息管理[/bold]\n")
        console.print("  1. 输入新岗位")
        console.print("  2. 选择已保存的岗位")
        console.print("  0. 返回\n")
        
        choice = Prompt.ask("请选择", default="0")
        
        if choice == "1":
            self.current_job_context = self.job_manager.collect_job_info()
        elif choice == "2":
            ctx = self.job_manager.select_context()
            if ctx:
                self.current_job_context = ctx
                console.print(f"[green]已加载岗位: {ctx.get_summary()}[/green]")
    
    def handle_position_analysis(self):
        """处理岗位画像生成"""
        if not self.current_job_context:
            console.print("[red]请先设置目标岗位（选项 1）[/red]")
            return
        
        # 获取面经内容
        experiences_text = ""
        company_exps = self.exp_manager.get_experiences_by_company(
            self.current_job_context.company
        )
        if company_exps:
            experiences_text = "\n---\n".join([exp.content for exp in company_exps[:5]])
        
        # 执行分析
        analyzer = PositionAnalyzer()
        analyzer.analyze(self.current_job_context, experiences_text)
    
    def handle_mock_interview(self):
        """处理模拟面试"""
        if not self.current_job_context:
            console.print("[red]请先设置目标岗位（选项 1）[/red]")
            return
        
        # 选择模式
        mode = select_mode()
        
        # 创建面试官并开始
        interviewer = MockInterviewer(self.current_job_context)
        interviewer.mode = mode
        interviewer.run_interview()
    
    def handle_coach_mode(self):
        """处理教练模式"""
        coach = Coach()
        coach.run_session()
    
    def handle_learning_status(self):
        """处理学习状态查看"""
        self.state_manager.show_learning_status()
    
    def run(self):
        """运行主程序"""
        self.show_banner()
        
        while True:
            try:
                self.show_main_menu()
                choice = Prompt.ask("请输入选项", default="0")
                
                if choice == "1":
                    self.handle_job_input()
                elif choice == "2":
                    self.exp_manager.menu()
                elif choice == "3":
                    self.handle_position_analysis()
                elif choice == "4":
                    self.handle_mock_interview()
                elif choice == "5":
                    self.handle_coach_mode()
                elif choice == "6":
                    self.handle_learning_status()
                elif choice == "0":
                    console.print("\n[cyan]祝面试顺利！再见。[/cyan]\n")
                    break
                else:
                    console.print("[red]无效选项，请重新选择[/red]")
                    
            except KeyboardInterrupt:
                console.print("\n\n[yellow]程序被中断[/yellow]")
                break
            except Exception as e:
                console.print(f"\n[red]发生错误: {e}[/red]")
                console.print("[dim]按 Enter 继续...[/dim]")
                input()


def main():
    """程序入口"""
    # 检查依赖
    try:
        import rich
        import yaml
        import openai
    except ImportError as e:
        print(f"缺少依赖: {e}")
        print("请运行: pip install -r requirements.txt")
        sys.exit(1)
    
    # 运行应用
    app = InterviewCoach()
    app.run()


if __name__ == "__main__":
    main()
