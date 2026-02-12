/**
 * 面试教练 - 前端逻辑
 * 包含 WebSocket 通信、语音识别、UI 交互
 */

// 全局状态
let socket = null;
let isInterviewing = false;
let currentMode = 'comprehensive';
let currentFunction = 'interview';  // interview 或 coach
let recognition = null;
let isRecording = false;

// 初始化
document.addEventListener('DOMContentLoaded', () => {
    initWebSocket();
    initVoiceRecognition();
    loadJobs();

    // 空格键语音快捷键
    document.addEventListener('keydown', (e) => {
        if (e.code === 'Space' && e.target.tagName !== 'INPUT' && e.target.tagName !== 'TEXTAREA') {
            e.preventDefault();
            if (!isRecording) startVoice();
        }
    });

    document.addEventListener('keyup', (e) => {
        if (e.code === 'Space' && isRecording) {
            stopVoice();
        }
    });
});

// WebSocket 初始化
function initWebSocket() {
    socket = io();

    socket.on('connect', () => {
        console.log('WebSocket 已连接');
    });

    socket.on('connected', (data) => {
        console.log('服务端确认连接:', data);
    });

    socket.on('message', (data) => {
        addMessage(data.role, data.content);
    });

    socket.on('interview_ended', (data) => {
        addSystemMessage(data.summary);
        endInterviewUI();
    });

    socket.on('disconnect', () => {
        console.log('WebSocket 断开');
    });
}

// 语音识别初始化
function initVoiceRecognition() {
    // 检查浏览器支持
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
        console.warn('浏览器不支持语音识别');
        document.getElementById('voiceBtn').style.display = 'none';
        return;
    }

    recognition = new SpeechRecognition();
    recognition.lang = 'zh-CN';
    recognition.continuous = false;
    recognition.interimResults = true;

    recognition.onstart = () => {
        isRecording = true;
        document.getElementById('voiceBtn').classList.add('recording');
        document.querySelector('.voice-text').textContent = '正在录音...';
    };

    recognition.onresult = (event) => {
        let transcript = '';
        for (let i = event.resultIndex; i < event.results.length; i++) {
            transcript += event.results[i][0].transcript;
        }
        document.getElementById('messageInput').value = transcript;
    };

    recognition.onerror = (event) => {
        console.error('语音识别错误:', event.error);
        stopVoiceUI();
    };

    recognition.onend = () => {
        stopVoiceUI();
    };
}

// 开始语音录制
function startVoice() {
    if (!recognition) {
        alert('您的浏览器不支持语音识别，请使用 Chrome 或 Edge');
        return;
    }

    try {
        recognition.start();
    } catch (e) {
        console.error('启动语音识别失败:', e);
    }
}

// 停止语音录制
function stopVoice() {
    if (recognition && isRecording) {
        recognition.stop();
    }
}

function stopVoiceUI() {
    isRecording = false;
    document.getElementById('voiceBtn').classList.remove('recording');
    document.querySelector('.voice-text').textContent = '按住说话';
}

// 加载岗位列表
async function loadJobs() {
    try {
        const response = await fetch('/api/jobs');
        const jobs = await response.json();

        const select = document.getElementById('jobSelect');
        select.innerHTML = '<option value="">选择已保存的岗位...</option>';

        jobs.forEach(job => {
            const option = document.createElement('option');
            option.value = job.filename;
            option.textContent = `${job.company} (${job.date})`;
            select.appendChild(option);
        });
    } catch (e) {
        console.error('加载岗位失败:', e);
    }
}

// 加载选中的岗位
async function loadJob() {
    const filename = document.getElementById('jobSelect').value;
    if (!filename) {
        document.getElementById('jobInfo').classList.add('hidden');
        return;
    }

    try {
        const response = await fetch(`/api/jobs/${filename}`);
        const data = await response.json();

        if (data.success) {
            const jobInfo = document.getElementById('jobInfo');
            jobInfo.classList.remove('hidden');
            jobInfo.querySelector('.job-company').textContent = data.job.company;
            jobInfo.querySelector('.job-detail').textContent =
                `${data.job.department || ''} ${data.job.level || ''} ${data.job.interview_date || ''}`.trim();
        }
    } catch (e) {
        console.error('加载岗位失败:', e);
    }
}

// 新建岗位弹窗
function showNewJobModal() {
    document.getElementById('newJobModal').classList.remove('hidden');
}

function hideNewJobModal() {
    document.getElementById('newJobModal').classList.add('hidden');
    document.getElementById('newJobForm').reset();
}

// 创建新岗位
async function createJob(event) {
    event.preventDefault();

    const form = event.target;
    const formData = new FormData(form);
    const data = Object.fromEntries(formData.entries());

    try {
        const response = await fetch('/api/jobs', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });

        const result = await response.json();

        if (result.success) {
            hideNewJobModal();
            loadJobs();
        }
    } catch (e) {
        console.error('创建岗位失败:', e);
    }
}

// 设置面试模式
async function setMode(mode) {
    currentMode = mode;

    // 更新 UI
    document.querySelectorAll('.mode-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.mode === mode);
    });

    // 通知后端
    try {
        await fetch('/api/mode', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ mode })
        });
    } catch (e) {
        console.error('设置模式失败:', e);
    }
}

// 设置功能（面试/教练）
function setFunction(func) {
    currentFunction = func;

    document.querySelectorAll('.func-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.func === func);
    });
}

// 开始面试
function startInterview() {
    const jobSelect = document.getElementById('jobSelect');
    if (!jobSelect.value && currentFunction === 'interview') {
        alert('请先选择目标岗位');
        return;
    }

    isInterviewing = true;

    // 更新 UI
    document.getElementById('startBtn').classList.add('hidden');
    document.getElementById('endBtn').classList.remove('hidden');

    // 清空聊天区域
    const chatContainer = document.getElementById('chatContainer');
    chatContainer.innerHTML = '';

    if (currentFunction === 'interview') {
        addSystemMessage(`面试开始 - ${currentMode === 'algorithm' ? '算法题模式' : currentMode === 'fundamentals' ? '八股文模式' : '综合追问模式'}`);
        socket.emit('start_interview', { mode: currentMode });
    } else {
        addSystemMessage('教练模式已开启，有任何问题请直接提问');
    }
}

// 结束面试
function endInterview() {
    socket.emit('end_interview');
}

function endInterviewUI() {
    isInterviewing = false;
    document.getElementById('startBtn').classList.remove('hidden');
    document.getElementById('endBtn').classList.add('hidden');
}

// 发送消息
function sendMessage() {
    const input = document.getElementById('messageInput');
    const message = input.value.trim();

    if (!message) return;

    // 显示用户消息
    addMessage('user', message);

    // 发送到服务器
    socket.emit('chat', {
        message,
        mode: currentFunction
    });

    // 清空输入框
    input.value = '';
}

// 键盘事件
function handleKeyPress(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        sendMessage();
    }
}

// 添加消息到聊天区域
function addMessage(role, content) {
    const chatContainer = document.getElementById('chatContainer');

    // 移除欢迎消息
    const welcome = chatContainer.querySelector('.welcome-message');
    if (welcome) welcome.remove();

    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${role}`;

    // 简单的 Markdown 渲染
    messageDiv.innerHTML = renderMarkdown(content);

    chatContainer.appendChild(messageDiv);
    chatContainer.scrollTop = chatContainer.scrollHeight;
}

// 添加系统消息
function addSystemMessage(text) {
    const chatContainer = document.getElementById('chatContainer');

    const msgDiv = document.createElement('div');
    msgDiv.style.cssText = 'text-align: center; color: #666; font-size: 12px; padding: 8px;';
    msgDiv.textContent = text;

    chatContainer.appendChild(msgDiv);
}

// 简单的 Markdown 渲染
function renderMarkdown(text) {
    // 代码块
    text = text.replace(/```(\w*)\n([\s\S]*?)```/g, '<pre><code>$2</code></pre>');

    // 行内代码
    text = text.replace(/`([^`]+)`/g, '<code>$1</code>');

    // 粗体
    text = text.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');

    // 标题
    text = text.replace(/^### (.+)$/gm, '<h4>$1</h4>');
    text = text.replace(/^## (.+)$/gm, '<h3>$1</h3>');
    text = text.replace(/^# (.+)$/gm, '<h2>$1</h2>');

    // 列表
    text = text.replace(/^\- (.+)$/gm, '• $1<br>');
    text = text.replace(/^\d+\. (.+)$/gm, '$1<br>');

    // 换行
    text = text.replace(/\n/g, '<br>');

    return text;
}
