# 面试教练工具

JD 驱动的对话式面试准备辅助系统。

## 快速开始

### 1. 安装依赖

```bash
cd /Users/cheney/Desktop/trySomething/vb/jobHelper
pip3 install -r requirements.txt
```

### 2. 配置 API 密钥

编辑 `config.yaml`，填入你的 LLM API 密钥：

```yaml
llm:
  api_key: "your-api-key-here"
  base_url: "https://api.deepseek.com"  # 或 OpenAI
  model: "deepseek-chat"
```

### 3. 运行程序

**CLI 版本（终端）：**
```bash
python3 main.py
```

**Web 版本（推荐，支持语音输入）：**
```bash
python3 web_app.py
# 浏览器访问 http://localhost:5000
```

## Web 版功能

- 🎨 **现代深色主题** - 护眼设计
- 🎤 **语音输入** - 按住麦克风或空格键说话
- ⚡ **实时响应** - WebSocket 通信
- 🔄 **三种模式** - 算法/八股/综合
- 📚 **教练答疑** - 随时切换

## 功能介绍

### 主菜单

```
1. 输入/更新岗位信息  - 输入 JD 和公司信息
2. 管理面经资料      - 添加、查看、分析面经
3. 生成岗位画像      - AI 分析岗位考察重点
4. 开始模拟面试      - 与 AI 面试官对话
5. 教练问答模式      - 技术问题答疑
6. 查看学习状态      - 查看薄弱点统计
0. 退出
```

### 模拟面试模式

- **算法题面试**: 专注编码和算法设计
- **八股文问答**: 深入考察基础知识
- **综合追问模式**: 灵活切换话题

面试过程中的命令：
- `quit` / `q` - 结束面试
- `help` - 查看帮助
- `status` - 查看当前状态
- `switch algorithm` - 切换到算法模式
- `switch fundamentals` - 切换到八股模式

## 项目结构

```
jobHelper/
├── main.py                 # 入口
├── config.yaml             # 配置
├── requirements.txt        # 依赖
├── src/
│   ├── models/             # 数据模型
│   ├── modules/            # 功能模块
│   ├── prompts/            # Prompt 模板
│   └── utils/              # 工具函数
└── data/
    ├── experiences/        # 面经存储
    └── sessions/           # 会话状态
```

## 注意事项

1. **API 费用**: 使用 GPT-4 会产生 API 费用，建议使用 GPT-4o-mini 降低成本
2. **本地模型**: 可配置 Ollama 等本地模型以避免网络请求
3. **数据隐私**: 所有数据存储在本地 `data/` 目录
