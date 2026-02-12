"""
LLM API 客户端封装

支持 OpenAI 及兼容接口
"""

import os
import yaml
from typing import Optional, List, Dict, Generator
from openai import OpenAI


class LLMClient:
    """LLM API 客户端"""
    
    def __init__(self, config_path: str = "config.yaml"):
        """
        初始化 LLM 客户端
        
        Args:
            config_path: 配置文件路径
        """
        self.config = self._load_config(config_path)
        self.client = self._create_client()
    
    def _load_config(self, config_path: str) -> dict:
        """加载配置文件"""
        # 获取项目根目录
        root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        full_path = os.path.join(root_dir, config_path)
        
        with open(full_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    
    def _create_client(self) -> OpenAI:
        """创建 OpenAI 客户端"""
        llm_config = self.config.get('llm', {})
        
        return OpenAI(
            api_key=llm_config.get('api_key', os.getenv('OPENAI_API_KEY', '')),
            base_url=llm_config.get('base_url', 'https://api.openai.com/v1')
        )
    
    def chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> str:
        """
        发送对话请求
        
        Args:
            messages: 对话消息列表
            system_prompt: 系统提示词（可选，会添加到消息列表开头）
            temperature: 温度参数（可选，使用配置默认值）
            max_tokens: 最大 token 数（可选，使用配置默认值）
            
        Returns:
            LLM 响应内容
        """
        llm_config = self.config.get('llm', {})
        
        # 构建消息列表
        full_messages = []
        if system_prompt:
            full_messages.append({"role": "system", "content": system_prompt})
        full_messages.extend(messages)
        
        # 发送请求
        response = self.client.chat.completions.create(
            model=llm_config.get('model', 'gpt-4'),
            messages=full_messages,
            temperature=temperature or llm_config.get('temperature', 0.7),
            max_tokens=max_tokens or llm_config.get('max_tokens', 2000)
        )
        
        return response.choices[0].message.content
    
    def chat_stream(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> Generator[str, None, None]:
        """
        发送流式对话请求
        
        Args:
            messages: 对话消息列表
            system_prompt: 系统提示词
            temperature: 温度参数
            max_tokens: 最大 token 数
            
        Yields:
            LLM 响应内容片段
        """
        llm_config = self.config.get('llm', {})
        
        # 构建消息列表
        full_messages = []
        if system_prompt:
            full_messages.append({"role": "system", "content": system_prompt})
        full_messages.extend(messages)
        
        # 发送流式请求
        stream = self.client.chat.completions.create(
            model=llm_config.get('model', 'gpt-4'),
            messages=full_messages,
            temperature=temperature or llm_config.get('temperature', 0.7),
            max_tokens=max_tokens or llm_config.get('max_tokens', 2000),
            stream=True
        )
        
        for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content


# 全局客户端实例
_client: Optional[LLMClient] = None


def get_llm_client(config_path: str = "config.yaml") -> LLMClient:
    """获取 LLM 客户端单例"""
    global _client
    if _client is None:
        _client = LLMClient(config_path)
    return _client
