"""
面经采集与整理模块 (6.2)

手动输入面经文本、去重、主题聚类、高频考点统计
"""

import os
import json
from typing import List, Optional, Dict
from datetime import datetime
from rich.console import Console
from rich.prompt import Prompt
from rich.table import Table
from rich.panel import Panel

from ..models.job_context import InterviewExperience
from ..utils.llm_client import get_llm_client
from ..prompts.templates import EXPERIENCE_ANALYZER_PROMPT


console = Console()


class ExperienceManager:
    """面经采集与管理"""
    
    def __init__(self, storage_dir: str = "data/experiences"):
        self.storage_dir = storage_dir
        self.experiences: List[InterviewExperience] = []
        self._ensure_storage_dir()
        self._load_experiences()
    
    def _ensure_storage_dir(self):
        """确保存储目录存在"""
        os.makedirs(self.storage_dir, exist_ok=True)
    
    def _load_experiences(self):
        """加载已保存的面经"""
        index_file = os.path.join(self.storage_dir, "index.json")
        if os.path.exists(index_file):
            with open(index_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.experiences = [
                    InterviewExperience(**exp) for exp in data.get('experiences', [])
                ]
    
    def _save_experiences(self):
        """保存面经索引"""
        index_file = os.path.join(self.storage_dir, "index.json")
        data = {
            "experiences": [exp.to_dict() for exp in self.experiences],
            "updated_at": datetime.now().isoformat()
        }
        with open(index_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def add_experience(self, content: str, company: Optional[str] = None, source: str = "手动输入") -> InterviewExperience:
        """
        添加面经
        
        Args:
            content: 面经内容
            company: 关联公司
            source: 来源
            
        Returns:
            InterviewExperience: 创建的面经对象
        """
        # 去重检查（简单相似度检测）
        if self._is_duplicate(content):
            console.print("[yellow]⚠ 检测到相似面经，跳过添加[/yellow]")
            return None
        
        exp = InterviewExperience(
            content=content.strip(),
            company=company,
            source=source
        )
        
        self.experiences.append(exp)
        self._save_experiences()
        
        return exp
    
    def _is_duplicate(self, content: str, threshold: float = 0.8) -> bool:
        """
        检查是否重复
        使用简单的 Jaccard 相似度
        """
        new_words = set(content.split())
        
        for exp in self.experiences:
            existing_words = set(exp.content.split())
            if not new_words or not existing_words:
                continue
            
            intersection = len(new_words & existing_words)
            union = len(new_words | existing_words)
            similarity = intersection / union if union > 0 else 0
            
            if similarity > threshold:
                return True
        
        return False
    
    def collect_experience_interactive(self) -> Optional[InterviewExperience]:
        """交互式收集面经"""
        console.print("\n[bold cyan]═══ 添加面经 ═══[/bold cyan]\n")
        
        # 公司名称（可选）
        company = Prompt.ask("[bold]关联公司[/bold] [dim](可选)[/dim]", default="")
        
        # 来源
        source = Prompt.ask("[bold]来源[/bold] [dim](如: 牛客网、GitHub)[/dim]", default="手动输入")
        
        # 面经内容
        console.print("\n[bold]请输入面经内容[/bold]")
        console.print("[dim]输入完成后，在新行输入 'END' 结束：[/dim]\n")
        
        lines = []
        while True:
            line = input()
            if line.strip().upper() == 'END':
                break
            lines.append(line)
        
        content = "\n".join(lines)
        
        if not content.strip():
            console.print("[yellow]内容为空，取消添加[/yellow]")
            return None
        
        exp = self.add_experience(
            content=content,
            company=company.strip() if company.strip() else None,
            source=source
        )
        
        if exp:
            console.print(Panel(
                f"已添加 {len(content)} 字面经",
                title="[green]✓ 添加成功[/green]",
                border_style="green"
            ))
        
        return exp
    
    def analyze_experience(self, exp: InterviewExperience) -> Dict:
        """
        使用 LLM 分析面经内容
        
        Args:
            exp: 面经对象
            
        Returns:
            分析结果字典
        """
        try:
            client = get_llm_client()
            prompt = EXPERIENCE_ANALYZER_PROMPT.format(content=exp.content)
            
            response = client.chat([{"role": "user", "content": prompt}])
            
            # 尝试解析 JSON
            # 找到 JSON 块
            import re
            json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group(1))
                exp.key_points = result.get('key_points', [])
                exp.category = result.get('category', 'fundamentals')
                self._save_experiences()
                return result
                
        except Exception as e:
            console.print(f"[red]分析失败: {e}[/red]")
        
        return {}
    
    def get_experiences_by_company(self, company: str) -> List[InterviewExperience]:
        """获取指定公司的面经"""
        return [exp for exp in self.experiences if exp.company and company.lower() in exp.company.lower()]
    
    def get_experiences_by_category(self, category: str) -> List[InterviewExperience]:
        """获取指定分类的面经"""
        return [exp for exp in self.experiences if exp.category == category]
    
    def get_key_points_summary(self, company: Optional[str] = None) -> Dict[str, int]:
        """
        获取高频考点统计
        
        Args:
            company: 可选，筛选特定公司
            
        Returns:
            考点频次统计
        """
        experiences = self.get_experiences_by_company(company) if company else self.experiences
        
        point_counts = {}
        for exp in experiences:
            for point in exp.key_points:
                point_counts[point] = point_counts.get(point, 0) + 1
        
        # 按频次排序
        return dict(sorted(point_counts.items(), key=lambda x: x[1], reverse=True))
    
    def show_summary(self, company: Optional[str] = None):
        """显示面经摘要"""
        experiences = self.get_experiences_by_company(company) if company else self.experiences
        
        if not experiences:
            console.print("[yellow]暂无面经数据[/yellow]")
            return
        
        console.print(f"\n[bold cyan]═══ 面经摘要 {'(' + company + ')' if company else ''} ═══[/bold cyan]\n")
        
        # 分类统计
        categories = {"algorithm": 0, "fundamentals": 0, "system_design": 0, "other": 0}
        for exp in experiences:
            cat = exp.category or "other"
            categories[cat] = categories.get(cat, 0) + 1
        
        table = Table(title="分类统计")
        table.add_column("类型", style="cyan")
        table.add_column("数量", justify="right")
        
        cat_names = {
            "algorithm": "算法题",
            "fundamentals": "八股文",
            "system_design": "系统设计",
            "other": "其他"
        }
        for cat, count in categories.items():
            if count > 0:
                table.add_row(cat_names.get(cat, cat), str(count))
        
        console.print(table)
        
        # 高频考点
        key_points = self.get_key_points_summary(company)
        if key_points:
            console.print("\n[bold]高频考点 Top 10:[/bold]")
            for i, (point, count) in enumerate(list(key_points.items())[:10], 1):
                console.print(f"  {i}. {point} ({count}次)")
    
    def list_experiences(self):
        """列出所有面经"""
        if not self.experiences:
            console.print("[yellow]暂无面经数据[/yellow]")
            return
        
        table = Table(title=f"面经列表 (共 {len(self.experiences)} 条)")
        table.add_column("#", style="dim", width=4)
        table.add_column("公司", style="cyan", width=12)
        table.add_column("类型", width=10)
        table.add_column("来源", width=10)
        table.add_column("内容预览", width=40)
        table.add_column("时间", style="dim", width=12)
        
        cat_names = {
            "algorithm": "算法",
            "fundamentals": "八股",
            "system_design": "系统设计",
        }
        
        for i, exp in enumerate(self.experiences, 1):
            preview = exp.content[:50].replace('\n', ' ') + ('...' if len(exp.content) > 50 else '')
            table.add_row(
                str(i),
                exp.company or "-",
                cat_names.get(exp.category, exp.category or "-"),
                exp.source,
                preview,
                exp.created_at[:10]
            )
        
        console.print(table)
    
    def menu(self):
        """面经管理菜单"""
        while True:
            console.print("\n[bold cyan]═══ 面经管理 ═══[/bold cyan]\n")
            console.print("  1. 添加面经")
            console.print("  2. 查看面经列表")
            console.print("  3. 查看摘要统计")
            console.print("  4. 分析所有面经（需要 API）")
            console.print("  0. 返回主菜单\n")
            
            choice = Prompt.ask("请选择", default="0")
            
            if choice == "1":
                self.collect_experience_interactive()
            elif choice == "2":
                self.list_experiences()
            elif choice == "3":
                self.show_summary()
            elif choice == "4":
                self._analyze_all()
            elif choice == "0":
                break
            else:
                console.print("[red]无效选择[/red]")
    
    def _analyze_all(self):
        """分析所有未分析的面经"""
        to_analyze = [exp for exp in self.experiences if not exp.key_points]
        
        if not to_analyze:
            console.print("[green]所有面经已分析完成[/green]")
            return
        
        console.print(f"\n[bold]开始分析 {len(to_analyze)} 条面经...[/bold]\n")
        
        for i, exp in enumerate(to_analyze, 1):
            console.print(f"分析中 ({i}/{len(to_analyze)})...")
            self.analyze_experience(exp)
        
        console.print("[green]✓ 分析完成[/green]")
        self.show_summary()
