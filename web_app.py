#!/usr/bin/env python3
"""
面试教练 Web 应用

基于 Flask + WebSocket 的 Web 界面
"""

import os
import sys
import json

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit

from src.models.job_context import JobContext
from src.modules.job_input import JobInputManager
from src.modules.experience_manager import ExperienceManager
from src.modules.position_analyzer import PositionAnalyzer
from src.modules.mock_interviewer import MockInterviewer
from src.modules.coach import Coach
from src.modules.state_manager import StateManager
from src.utils.llm_client import get_llm_client
from src.prompts.templates import (
    MOCK_INTERVIEWER_SYSTEM,
    MOCK_INTERVIEWER_ALGORITHM,
    MOCK_INTERVIEWER_FUNDAMENTALS,
    COACH_SYSTEM
)


app = Flask(__name__)
app.config['SECRET_KEY'] = 'interview-coach-secret'
socketio = SocketIO(app, cors_allowed_origins="*")

# 全局状态
job_manager = JobInputManager()
exp_manager = ExperienceManager()
state_manager = StateManager()
current_job_context = None
current_mode = "comprehensive"
conversation_history = []


@app.route('/')
def index():
    """主页"""
    return render_template('index.html')


@app.route('/api/jobs', methods=['GET'])
def get_jobs():
    """获取已保存的岗位列表"""
    files = job_manager.list_saved_contexts()
    jobs = []
    for f in files:
        parts = f.replace('job_context_', '').replace('.json', '').rsplit('_', 1)
        company = parts[0] if parts else f
        date = parts[1] if len(parts) > 1 else ''
        jobs.append({'filename': f, 'company': company, 'date': date})
    return jsonify(jobs)


@app.route('/api/jobs/<filename>', methods=['GET'])
def load_job(filename):
    """加载指定岗位"""
    global current_job_context
    filepath = os.path.join(job_manager.storage_dir, filename)
    current_job_context = job_manager.load_context(filepath)
    return jsonify({
        'success': True,
        'job': {
            'company': current_job_context.company,
            'department': current_job_context.department,
            'level': current_job_context.level,
            'interview_date': current_job_context.interview_date,
            'jd_preview': current_job_context.jd_text[:200] + '...' if len(current_job_context.jd_text) > 200 else current_job_context.jd_text
        }
    })


@app.route('/api/jobs', methods=['POST'])
def create_job():
    """创建新岗位"""
    global current_job_context
    data = request.json
    
    current_job_context = JobContext(
        jd_text=data.get('jd_text', ''),
        company=data.get('company', ''),
        department=data.get('department'),
        level=data.get('level'),
        interview_date=data.get('interview_date')
    )
    
    # 保存
    job_manager.current_context = current_job_context
    job_manager._save_context()
    
    return jsonify({'success': True})


@app.route('/api/mode', methods=['POST'])
def set_mode():
    """设置面试模式"""
    global current_mode
    data = request.json
    current_mode = data.get('mode', 'comprehensive')
    return jsonify({'success': True, 'mode': current_mode})


@app.route('/api/analyze', methods=['POST'])
def analyze_position():
    """分析岗位画像"""
    global current_job_context
    
    if not current_job_context:
        return jsonify({'success': False, 'error': '请先选择岗位'})
    
    try:
        # 获取面经
        experiences_text = ""
        company_exps = exp_manager.get_experiences_by_company(current_job_context.company)
        if company_exps:
            experiences_text = "\n---\n".join([exp.content for exp in company_exps[:5]])
        
        analyzer = PositionAnalyzer()
        result = analyzer.analyze(current_job_context, experiences_text)
        
        return jsonify({'success': True, 'analysis': result})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


# WebSocket 事件处理
@socketio.on('connect')
def handle_connect():
    """客户端连接"""
    emit('connected', {'status': 'ok'})


@socketio.on('start_interview')
def handle_start_interview(data):
    """开始面试会话"""
    global conversation_history, current_mode
    
    mode = data.get('mode', 'comprehensive')
    current_mode = mode
    conversation_history = []
    
    # 发送初始问题
    initial_prompt = "请开始面试。作为候选人，我已准备好。"
    response = get_interviewer_response(initial_prompt)
    
    emit('message', {'role': 'assistant', 'content': response})


@socketio.on('chat')
def handle_chat(data):
    """处理用户消息"""
    user_message = data.get('message', '')
    mode = data.get('mode', 'interview')  # interview 或 coach
    
    if not user_message.strip():
        return
    
    # 记录用户消息
    conversation_history.append({'role': 'user', 'content': user_message})
    
    # 获取响应
    if mode == 'coach':
        response = get_coach_response(user_message)
    else:
        response = get_interviewer_response(user_message)
    
    # 记录助手消息
    conversation_history.append({'role': 'assistant', 'content': response})
    
    emit('message', {'role': 'assistant', 'content': response})


def get_interviewer_response(user_message):
    """获取面试官响应"""
    global current_job_context, current_mode, conversation_history
    
    import time
    import random
    from src.modules.experience_crawler import (
        get_experience_data_for_interview,
        ExperienceCrawler
    )
    
    # 生成随机种子确保问题多样性
    random_seed = int(time.time() * 1000) % 2**31
    random.seed(random_seed)
    
    # 构建系统提示词
    job_info = ""
    experience_text = "暂无面经数据"
    focus_topics = "动态规划、操作系统、网络协议"
    
    if current_job_context:
        job_info = f"""
公司: {current_job_context.company}
部门: {current_job_context.department or '未指定'}
级别: {current_job_context.level or '未指定'}

JD 要点:
{current_job_context.jd_text[:1000]}
"""
        # 加载面经数据
        experience_data = get_experience_data_for_interview(
            current_job_context.company,
            current_job_context.department or ""
        )
        
        if experience_data:
            crawler = ExperienceCrawler()
            experience_text = crawler.format_experience_for_prompt(experience_data)
            
            # 从面经中提取考察重点
            focus = experience_data.get("interview_focus", {})
            algo = focus.get("algorithm", [])
            fund = focus.get("fundamentals", [])
            
            random.shuffle(algo)
            random.shuffle(fund)
            
            if current_mode == "algorithm":
                focus_topics = "、".join(algo[:5]) if algo else "动态规划、数组、二叉树"
                algorithm_types = focus_topics
            elif current_mode == "fundamentals":
                focus_topics = "、".join(fund[:5]) if fund else "操作系统、网络、数据库"
            else:
                all_topics = algo[:3] + fund[:3]
                random.shuffle(all_topics)
                focus_topics = "、".join(all_topics[:5])
    
    system_prompt = MOCK_INTERVIEWER_SYSTEM.format(
        job_context=job_info or "未设置岗位",
        mode=current_mode,
        experience_data=experience_text,
        focus_topics=focus_topics,
        random_seed=random_seed
    )
    
    # 添加模式特定提示
    if current_mode == "algorithm":
        algorithm_types = focus_topics
        system_prompt += "\n\n" + MOCK_INTERVIEWER_ALGORITHM.format(
            algorithm_types=algorithm_types,
            focus_areas=focus_topics,
            strengths="待评估",
            weaknesses="待评估"
        )
    elif current_mode == "fundamentals":
        fundamentals_topics = "\n".join([f"- {t}" for t in focus_topics.split("、")])
        system_prompt += "\n\n" + MOCK_INTERVIEWER_FUNDAMENTALS.format(
            fundamentals_topics=fundamentals_topics,
            focus_areas=focus_topics,
            covered_topics="无"
        )
    
    try:
        client = get_llm_client()
        messages = [{'role': m['role'], 'content': m['content']} for m in conversation_history]
        response = client.chat(messages, system_prompt=system_prompt)
        return response
    except Exception as e:
        return f"[系统错误: {e}]"


def get_coach_response(user_message):
    """获取教练响应"""
    global conversation_history
    
    try:
        client = get_llm_client()
        messages = [{'role': m['role'], 'content': m['content']} for m in conversation_history]
        response = client.chat(messages, system_prompt=COACH_SYSTEM)
        return response
    except Exception as e:
        return f"[系统错误: {e}]"


@socketio.on('end_interview')
def handle_end_interview():
    """结束面试"""
    global conversation_history
    
    summary = f"本次面试共进行了 {len(conversation_history) // 2} 轮对话。"
    conversation_history = []
    
    emit('interview_ended', {'summary': summary})


if __name__ == '__main__':
    print("\n" + "="*50)
    print("  面试教练 Web 版")
    print("  访问: http://localhost:8888")
    print("="*50 + "\n")
    
    socketio.run(app, host='0.0.0.0', port=8888, debug=True)
