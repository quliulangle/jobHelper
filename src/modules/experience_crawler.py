"""
面经自动采集模块

从搜索引擎、GitHub 等来源自动获取公司/岗位相关的面经
"""

import os
import json
import re
import random
import time
from typing import List, Dict, Optional
from datetime import datetime
from rich.console import Console

try:
    from duckduckgo_search import DDGS
    HAS_DDGS = True
except ImportError:
    HAS_DDGS = False

try:
    import httpx
    from bs4 import BeautifulSoup
    HAS_SCRAPER = True
except ImportError:
    HAS_SCRAPER = False

from ..utils.llm_client import get_llm_client


console = Console()



class ExperienceCrawler:
    """面经自动采集器"""
    
    def __init__(self, storage_dir: str = "data/experiences"):
        self.storage_dir = storage_dir
        self._ensure_storage_dir()
    
    def _ensure_storage_dir(self):
        """确保存储目录存在"""
        os.makedirs(self.storage_dir, exist_ok=True)
    
    async def search_experiences(
        self, 
        company: str, 
        position: str = "",
        max_results: int = 10
    ) -> List[Dict]:
        """
        搜索公司/岗位相关的面经
        
        优先从网络搜索真实面经，失败时回退到 LLM 生成
        
        Args:
            company: 公司名称
            position: 岗位关键词
            max_results: 最大结果数
            
        Returns:
            面经列表
        """
        # 1. 尝试从网络搜索
        if HAS_DDGS and HAS_SCRAPER:
            console.print(f"[dim]正在联网搜索 {company} 的面经...[/dim]")
            web_results = await self._search_from_web(company, position, max_results)
            if web_results:
                console.print(f"[green]找到 {len(web_results)} 条网络面经[/green]")
                # 用 LLM 整合网络面经
                return await self._process_web_experiences(company, position, web_results)
        
        # 2. 回退到 LLM 生成
        console.print(f"[dim]使用 AI 生成 {company} 面经分析...[/dim]")
        return await self._generate_experiences_with_llm(company, position, max_results)
    
    async def _search_from_web(
        self, 
        company: str, 
        position: str,
        max_results: int = 10
    ) -> List[Dict]:
        """
        从网络搜索真实面经
        
        搜索来源: GitHub, 牛客, CSDN, 知乎等
        """
        if not HAS_DDGS:
            return []
        
        results = []
        search_queries = [
            f"{company} {position} 面经 site:github.com",
            f"{company} {position} 面试题",
            f"{company} 面试 算法 八股",
        ]
        
        try:
            ddgs = DDGS()
            for query in search_queries:
                try:
                    search_results = list(ddgs.text(query, max_results=max_results // 3))
                    for item in search_results:
                        results.append({
                            "title": item.get("title", ""),
                            "url": item.get("href", ""),
                            "snippet": item.get("body", ""),
                            "source": "web_search"
                        })
                except Exception as e:
                    console.print(f"[yellow]搜索 '{query}' 出错: {e}[/yellow]")
                    continue
                    
        except Exception as e:
            console.print(f"[yellow]网络搜索失败: {e}[/yellow]")
        
        return results[:max_results]
    
    async def _extract_page_content(self, url: str) -> str:
        """提取网页正文内容"""
        if not HAS_SCRAPER:
            return ""
        
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(url, follow_redirects=True)
                if response.status_code == 200:
                    soup = BeautifulSoup(response.text, 'html.parser')
                    
                    # 移除脚本和样式
                    for tag in soup(['script', 'style', 'nav', 'footer', 'header']):
                        tag.decompose()
                    
                    # 获取正文
                    text = soup.get_text(separator='\n', strip=True)
                    # 限制长度
                    return text[:3000] if len(text) > 3000 else text
        except Exception as e:
            console.print(f"[dim]无法获取 {url}: {e}[/dim]")
        
        return ""
    
    async def _process_web_experiences(
        self, 
        company: str, 
        position: str,
        web_results: List[Dict]
    ) -> List[Dict]:
        """
        使用 LLM 处理和整合网络搜索结果
        """
        # 构建搜索结果摘要
        snippets = []
        for i, result in enumerate(web_results[:8], 1):
            snippet = f"{i}. {result['title']}\n   {result['snippet']}"
            snippets.append(snippet)
        
        search_summary = "\n".join(snippets)
        
        prompt = f"""你是一位熟悉互联网公司面试的专家。以下是从网络搜索到的 {company} 公司 {position if position else '技术岗位'} 相关的面经信息：

## 搜索结果
{search_summary}

请根据以上信息，结合你对该公司的了解，生成结构化的面经分析。

请输出 JSON 格式，包含以下字段：
```json
{{
    "company": "{company}",
    "position": "{position or '技术岗位'}",
    "data_source": "web_search + llm_analysis",
    "interview_focus": {{
        "algorithm": ["该公司常考的算法类型1", "算法类型2", ...],
        "fundamentals": ["常考的基础知识点1", "知识点2", ...],
        "system_design": ["系统设计相关考点", ...],
        "project_questions": ["项目相关常见问题", ...]
    }},
    "common_questions": [
        "具体的高频面试题1",
        "具体的高频面试题2",
        ... (至少10个)
    ],
    "interview_style": "该公司的面试风格特点",
    "tips": ["面试建议1", "面试建议2", ...]
}}
```

请确保：
1. 内容具有针对性，反映 {company} 的真实面试特点
2. 问题来自搜索结果中提到的实际考点
3. 对搜索结果中的信息进行去重和整合
"""
        
        try:
            client = get_llm_client()
            response = client.chat([{"role": "user", "content": prompt}])
            
            # 提取 JSON
            json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group(1))
                self._save_experience_data(company, data)
                return [data]
            
            # 尝试直接解析
            try:
                data = json.loads(response)
                self._save_experience_data(company, data)
                return [data]
            except:
                pass
                
        except Exception as e:
            console.print(f"[yellow]处理面经数据时出错: {e}[/yellow]")
        
        return []

    
    async def _generate_experiences_with_llm(
        self, 
        company: str, 
        position: str,
        count: int = 10
    ) -> List[Dict]:
        """
        使用 LLM 基于其知识生成该公司的面经要点
        
        这种方式的优势：
        1. 不受反爬限制
        2. LLM 训练数据中包含大量面经信息
        3. 输出结构化，易于使用
        """
        prompt = f"""你是一位熟悉互联网公司面试的专家。请根据你对 {company} 公司的了解，
生成该公司 {position if position else '技术岗位'} 的典型面试考察内容。

请输出 JSON 格式，包含以下字段：
```json
{{
    "company": "{company}",
    "position": "{position or '技术岗位'}",
    "interview_focus": {{
        "algorithm": ["该公司常考的算法类型1", "算法类型2", ...],
        "fundamentals": ["常考的基础知识点1", "知识点2", ...],
        "system_design": ["系统设计相关考点", ...],
        "project_questions": ["项目相关常见问题", ...]
    }},
    "common_questions": [
        "具体的高频面试题1",
        "具体的高频面试题2",
        ... (至少10个)
    ],
    "interview_style": "该公司的面试风格特点",
    "tips": ["面试建议1", "面试建议2", ...]
}}
```

请确保内容基于 {company} 的真实面试特点，而非通用内容。如果你不确定某些信息，请标注"根据一般经验推测"。
"""
        
        try:
            client = get_llm_client()
            response = client.chat([{"role": "user", "content": prompt}])
            
            # 提取 JSON
            json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group(1))
                
                # 保存到本地
                self._save_experience_data(company, data)
                
                return [data]
            
            # 如果没有 JSON 块，尝试直接解析
            try:
                data = json.loads(response)
                self._save_experience_data(company, data)
                return [data]
            except:
                pass
                
        except Exception as e:
            console.print(f"[yellow]获取面经数据时出错: {e}[/yellow]")
        
        return []
    
    def _save_experience_data(self, company: str, data: Dict):
        """保存面经数据到本地"""
        filename = f"auto_{company}_{datetime.now().strftime('%Y%m%d')}.json"
        filepath = os.path.join(self.storage_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def load_cached_experiences(self, company: str) -> Optional[Dict]:
        """
        加载已缓存的面经数据
        
        优先使用最近的缓存，避免重复调用 LLM
        """
        files = []
        for f in os.listdir(self.storage_dir):
            if f.startswith(f"auto_{company}") and f.endswith('.json'):
                files.append(f)
        
        if not files:
            return None
        
        # 取最新的
        files.sort(reverse=True)
        filepath = os.path.join(self.storage_dir, files[0])
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return None
    
    def get_random_questions(
        self, 
        experience_data: Dict, 
        count: int = 5,
        category: str = "all",
        random_seed: Optional[int] = None
    ) -> List[str]:
        """
        从面经数据中随机抽取题目
        
        Args:
            experience_data: 面经数据
            count: 抽取数量
            category: 类别 (all/algorithm/fundamentals/system_design)
            random_seed: 随机种子，用于控制随机性
            
        Returns:
            随机题目列表
        """
        # 如果提供了随机种子，使用它来控制随机性
        if random_seed is not None:
            random.seed(random_seed)
        else:
            # 使用当前时间作为种子，确保每次调用的随机性
            random.seed(int(time.time() * 1000) % 2**31)
        
        questions = []
        
        # 通用题目
        if "common_questions" in experience_data:
            questions.extend(experience_data["common_questions"])
        
        # 分类题目
        if "interview_focus" in experience_data:
            focus = experience_data["interview_focus"]
            
            if category == "all" or category == "algorithm":
                questions.extend(focus.get("algorithm", []))
            if category == "all" or category == "fundamentals":
                questions.extend(focus.get("fundamentals", []))
            if category == "all" or category == "system_design":
                questions.extend(focus.get("system_design", []))
            if category == "all":
                questions.extend(focus.get("project_questions", []))
        
        # 去重并随机
        questions = list(set(questions))
        random.shuffle(questions)
        
        return questions[:count]
    
    def get_focus_topics_for_mode(
        self, 
        experience_data: Dict, 
        mode: str,
        random_seed: Optional[int] = None
    ) -> Dict[str, List[str]]:
        """
        根据面试模式获取重点考察的题目
        
        Args:
            experience_data: 面经数据
            mode: 面试模式 (algorithm/fundamentals/comprehensive)
            random_seed: 随机种子
            
        Returns:
            {
                "topics": [...],  # 考察主题列表
                "questions": [...],  # 具体问题列表
                "tips": [...]  # 建议
            }
        """
        if random_seed is not None:
            random.seed(random_seed)
        else:
            random.seed(int(time.time() * 1000) % 2**31)
        
        result = {
            "topics": [],
            "questions": [],
            "tips": experience_data.get("tips", [])
        }
        
        focus = experience_data.get("interview_focus", {})
        common = experience_data.get("common_questions", [])
        
        if mode == "algorithm":
            result["topics"] = focus.get("algorithm", [])
            # 从通用问题中筛选算法相关的
            algo_keywords = ["算法", "复杂度", "排序", "查找", "树", "图", "动态规划", "DP", "链表", "数组"]
            result["questions"] = [q for q in common if any(kw in q for kw in algo_keywords)]
        elif mode == "fundamentals":
            result["topics"] = focus.get("fundamentals", [])
            # 从通用问题中筛选八股相关的
            fund_keywords = ["操作系统", "网络", "HTTP", "TCP", "进程", "线程", "数据库", "Redis", "MySQL", "锁"]
            result["questions"] = [q for q in common if any(kw in q for kw in fund_keywords)]
        else:  # comprehensive
            result["topics"] = (
                focus.get("algorithm", []) + 
                focus.get("fundamentals", []) +
                focus.get("system_design", [])
            )
            result["questions"] = common
        
        # 随机打乱顺序
        random.shuffle(result["topics"])
        random.shuffle(result["questions"])
        
        return result
    
    def format_experience_for_prompt(self, experience_data: Dict) -> str:
        """
        将面经数据格式化为可以放入 prompt 的文本
        
        Args:
            experience_data: 面经数据
            
        Returns:
            格式化后的文本
        """
        if not experience_data:
            return "暂无该公司的面经数据"
        
        lines = []
        
        company = experience_data.get("company", "未知公司")
        position = experience_data.get("position", "技术岗位")
        lines.append(f"### {company} - {position} 面经分析\n")
        
        # 面试风格
        style = experience_data.get("interview_style", "")
        if style:
            lines.append(f"**面试风格**: {style}\n")
        
        # 考察重点
        focus = experience_data.get("interview_focus", {})
        if focus:
            lines.append("**考察重点**:")
            if focus.get("algorithm"):
                lines.append(f"- 算法: {', '.join(focus['algorithm'][:5])}")
            if focus.get("fundamentals"):
                lines.append(f"- 基础知识: {', '.join(focus['fundamentals'][:5])}")
            if focus.get("system_design"):
                lines.append(f"- 系统设计: {', '.join(focus['system_design'][:3])}")
            lines.append("")
        
        # 高频问题
        questions = experience_data.get("common_questions", [])
        if questions:
            lines.append("**高频问题**:")
            for i, q in enumerate(questions[:8], 1):
                lines.append(f"{i}. {q}")
            lines.append("")
        
        # 建议
        tips = experience_data.get("tips", [])
        if tips:
            lines.append("**面试建议**:")
            for tip in tips[:3]:
                lines.append(f"- {tip}")
        
        return "\n".join(lines)


# 同步接口封装
def search_experiences_sync(company: str, position: str = "") -> List[Dict]:
    """同步版本的面经搜索"""
    import asyncio
    
    crawler = ExperienceCrawler()
    
    # 先检查缓存
    cached = crawler.load_cached_experiences(company)
    if cached:
        console.print(f"[dim]使用缓存的 {company} 面经数据[/dim]")
        return [cached]
    
    # 否则调用 LLM 生成
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        result = loop.run_until_complete(
            crawler.search_experiences(company, position)
        )
        return result
    finally:
        loop.close()


def get_random_interview_topics(
    company: str, 
    position: str = "", 
    count: int = 5,
    random_seed: Optional[int] = None
) -> List[str]:
    """
    获取随机面试题目
    
    这是给模拟面试官使用的便捷接口
    """
    crawler = ExperienceCrawler()
    
    # 尝试加载缓存
    data = crawler.load_cached_experiences(company)
    
    if not data:
        # 没有缓存则生成
        results = search_experiences_sync(company, position)
        if results:
            data = results[0]
    
    if data:
        return crawler.get_random_questions(data, count, random_seed=random_seed)
    
    return []


def get_experience_data_for_interview(company: str, position: str = "") -> Optional[Dict]:
    """
    获取用于面试的面经数据
    
    Returns:
        面经数据字典，包含 interview_focus, common_questions 等
    """
    crawler = ExperienceCrawler()
    
    # 尝试加载缓存
    data = crawler.load_cached_experiences(company)
    
    if not data:
        # 没有缓存则生成
        results = search_experiences_sync(company, position)
        if results:
            data = results[0]
    
    return data
