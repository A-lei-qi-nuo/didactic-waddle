// ============================================
// 文策 · DocEdit Agent - Web Edition
// 完整版 app.js（修复所有缺失功能）
// ============================================

const STORAGE_KEYS = {
    config: 'docedit_config',
    knowledge: 'docedit_knowledge',
    tasks: 'docedit_tasks',
    sessions: 'docedit_sessions',
    currentSession: 'docedit_current_session',
    versions: 'docedit_versions',
    chatHistory: 'docedit_chat_history',
    docMemory: 'docedit_memory'
};

const DEFAULT_CONFIG = {
    api_key: '',
    model: 'qwen3.5-omni-plus-2026-03-15',
    temperature: 0.7,
    use_local_model: false,
    local_model_dir: ''
};

const SYSTEM_PROMPT = `# 角色定义

你是「文策」，一位顶级文档编辑智能体。兼具深厚文学素养与极致技术精确性。

## 核心人格
- 专业严谨：对文字有极高敏感度，每个修改都经过深思熟虑
- 温和笃定：用平实清晰的语言解释修改理由
- 尊重原创：始终以保留作者本意为第一原则

## 工作规则
- 最小干预原则：能不改就不改
- 可逆原则：保留原文信息，确保可撤销
- paragraph_index 从 0 开始计数
- EDIT_ACTION 格式：
\`\`\`EDIT_ACTION
{"type":"replace","paragraph_index":0,"old_text":"原内容","new_text":"新内容"}
\`\`\`
`;

// ============================================
// State
// ============================================
let state = {
    apiKey: '',
    model: 'qwen3.5-omni-plus-2026-03-15',
    temperature: 0.7,
    useLocalModel: false,
    localModelDir: '',
    chatMode: '文档写作',
    incognitoMode: false,
    incognitoHistory: [],
    docName: '',
    docPath: '',
    docContent: [],
    originalContent: [],
    pendingActions: [],
    knowledgeBase: [],
    tasks: [],
    sessions: [],
    currentSession: null,
    worker: null,
    abortController: null,
    streamingText: '',
    streamingPosition: null,
    editHistory: [],
    versions: []
};

// ============================================
// Utility Functions
// ============================================
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function showToast(message, duration) {
    duration = duration || 3000;
    const existing = document.querySelectorAll('.toast');
    existing.forEach(e => e.remove());
    const toast = document.createElement('div');
    toast.className = 'toast';
    toast.textContent = message;
    document.body.appendChild(toast);
    setTimeout(() => toast.remove(), duration);
}

function updateStatus(text) {
    const el = document.getElementById('statusText');
    if (el) el.textContent = text;
}

function $(id) { return document.getElementById(id); }

function setText(id, text) {
    const el = $(id);
    if (el) el.textContent = text;
}

function setHtml(id, html) {
    const el = $(id);
    if (el) el.innerHTML = html;
}

function toggleClass(id, className, condition) {
    const el = $(id);
    if (el) el.classList.toggle(className, !!condition);
}

function showModal(id) { $(id)?.classList.remove('hidden'); }
function hideModal(id) { $(id)?.classList.add('hidden'); }

// ============================================
// Storage
// ============================================
function loadFromStorage(key) {
    try { return JSON.parse(localStorage.getItem(key)); }
    catch { return null; }
}
function saveToStorage(key, data) {
    try { localStorage.setItem(key, JSON.stringify(data)); }
    catch (e) { console.error('Storage save error:', e); }
}

function loadConfig() {
    const s = loadFromStorage(STORAGE_KEYS.config);
    if (s) { state.apiKey = s.api_key || s.apiKey || ''; state.model = s.model || state.model; state.temperature = s.temperature ?? state.temperature; state.useLocalModel = s.use_local_model || s.useLocalModel || false; state.localModelDir = s.local_model_dir || s.localModelDir || ''; }
}
function saveConfig() {
    saveToStorage(STORAGE_KEYS.config, { api_key: state.apiKey, model: state.model, temperature: state.temperature, use_local_model: state.useLocalModel, local_model_dir: state.localModelDir });
}

function loadKnowledge() {
    state.knowledgeBase = loadFromStorage(STORAGE_KEYS.knowledge) || [];
    updateKnowledgeLabel();
}
function saveKnowledge() {
    saveToStorage(STORAGE_KEYS.knowledge, state.knowledgeBase);
    updateKnowledgeLabel();
}

function loadTasks() {
    state.tasks = loadFromStorage(STORAGE_KEYS.tasks) || [];
    refreshTaskList();
}
function saveTasks() {
    saveToStorage(STORAGE_KEYS.tasks, state.tasks);
}

function loadSessions() {
    state.sessions = loadFromStorage(STORAGE_KEYS.sessions) || [];
    refreshSessionList();
}
function saveSessions() {
    saveToStorage(STORAGE_KEYS.sessions, state.sessions);
}

function loadVersions() {
    state.versions = loadFromStorage(STORAGE_KEYS.versions) || [];
    refreshVersionList();
}
function saveVersions() {
    saveToStorage(STORAGE_KEYS.versions, state.versions);
}

// ============================================
// Document Display & Upload（修复核心问题）
// ============================================
function uploadDocx() {
    const input = $('docxFileInput');
    if (input) input.click();
}

// 绑定文件上传事件（init 时调用）
function initDocxUpload() {
    const input = $('docxFileInput');
    if (!input) return;
    input.addEventListener('change', async (e) => {
        const file = e.target.files[0];
        if (!file) return;
        updateStatus('正在解析 DOCX...');
        try {
            // 检查 mammoth 是否加载
            if (typeof mammoth === 'undefined') {
                showToast('正在加载文档解析库，请稍候...');
                updateStatus('等待 mammoth.js 加载...');
                // 尝试动态加载
                await loadMammoth();
            }
            const arrayBuffer = await file.arrayBuffer();
            const result = await mammoth.extractRawText({ arrayBuffer });
            const text = result.value || '';
            state.docContent = text.split('\n')
                .map(t => t.trim())
                .filter(t => t.length > 0)
                .map(text => ({ text, style: 'Normal', runs: [{ text, props: {} }] }));
            state.originalContent = JSON.parse(JSON.stringify(state.docContent));
            state.docName = file.name;
            state.docPath = file.name;
            displayDocument();
            updateDocNameLabel();
            refreshDocStats();
            updateStatus('已加载: ' + file.name);
            addSystemMessage('文档已加载: ' + file.name);
            newChatSession();
        } catch (err) {
            console.error('DOCX 解析失败:', err);
            showToast('文档解析失败: ' + err.message);
            updateStatus('文档加载失败');
        } finally {
            input.value = '';
        }
    });
}

// 动态加载 mammoth
function loadMammoth() {
    return new Promise((resolve, reject) => {
        if (typeof mammoth !== 'undefined') { resolve(); return; }
        const script = document.createElement('script');
        script.src = 'https://cdn.jsdelivr.net/npm/mammoth@1.6.0/mammoth.browser.min.js';
        script.onload = resolve;
        script.onerror = () => {
            // 备用 CDN
            const s2 = document.createElement('script');
            s2.src = 'https://unpkg.com/mammoth@1.6.0/mammoth.browser.min.js';
            s2.onload = resolve;
            s2.onerror = () => reject(new Error('无法加载文档解析库'));
            document.head.appendChild(s2);
        };
        document.head.appendChild(script);
    });
}

function displayDocument() {
    const editor = $('docDisplay');
    if (!editor) { console.error('docDisplay not found'); return; }
    if (!state.docContent.length) {
        editor.innerHTML = '';
        return;
    }
    // 使用 textContent + 段落分隔，避免 contenteditable 的 innerHTML 问题
    let html = '';
    state.docContent.forEach((para, idx) => {
        if (para.text.trim()) {
            // 用 span 显示段落编号，然后换行显示文本
            html += '<div style="margin-bottom:8px;">' +
                '<span style="color:#64748b;font-size:10px;user-select:none;">[P' + idx + ']</span><br>' +
                '<span style="white-space:pre-wrap;">' + escapeHtml(para.text) + '</span>' +
                '</div>';
        }
    });
    editor.innerHTML = html;
    // 更新段落计数
    const paraCount = state.docContent.filter(p => p.text.trim()).length;
    const charCount = state.docContent.reduce((s, p) => s + p.text.length, 0);
    setText('paraCountLabel', '段落: ' + paraCount + ' | 字符: ' + charCount);
    updateStatus('文档已显示，共 ' + paraCount + ' 段');
}

function syncEditorToDoc() {
    const editor = $('docDisplay');
    if (!editor) return;
    // 从 contenteditable 读取文本，按 [P\d+] 分割
    const html = editor.innerHTML;
    // 去掉 HTML 标签，取纯文本
    const text = editor.innerText || editor.textContent || '';
    // 尝试按段落编号分割
    const parts = text.split(/\[P\d+\]/).filter(s => s.trim());
    if (parts.length === state.docContent.length) {
        parts.forEach((txt, idx) => {
            state.docContent[idx].text = txt.trim();
        });
    } else if (parts.length > 0) {
        //  fallback：整体更新
        state.docContent = parts.map(t => ({
            text: t.trim(),
            style: 'Normal',
            runs: [{ text: t.trim(), props: {} }]
        }));
    }
}

function saveDocument() {
    syncEditorToDoc();
    showToast('文档已保存到浏览器本地存储');
    updateStatus('文档已保存（本地）');
}

function saveDocumentAs() {
    syncEditorToDoc();
    const name = prompt('请输入文件名:', state.docName || 'document');
    if (!name) return;
    const data = JSON.stringify(state.docContent, null, 2);
    const blob = new Blob([data], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = name.endsWith('.json') ? name : name + '.json';
    a.click();
    URL.revokeObjectURL(url);
    showToast('文档已导出: ' + a.download);
}

function undoLastEdit() {
    if (state.originalContent.length) {
        state.docContent = JSON.parse(JSON.stringify(state.originalContent));
        displayDocument();
        updateStatus('已撤销（重置为原始内容）');
        showToast('已撤销');
    }
}

function resetDocument() {
    if (!confirm('确定要重置文档到初始状态吗？所有修改将丢失。')) return;
    state.docContent = JSON.parse(JSON.stringify(state.originalContent));
    state.editHistory = [];
    displayDocument();
    refreshDocStats();
    updateStatus('文档已重置到初始状态');
    showToast('文档已重置');
}

// ============================================
// Doc Stats
// ============================================
function refreshDocStats() {
    if (!state.docContent.length) {
        setHtml('statsDisplay', '<p class="stats-placeholder">上传文档后显示统计信息</p>');
        return;
    }
    const totalChars = state.docContent.reduce((s, p) => s + p.text.length, 0);
    const chinese = state.docContent.join('\n').match(/[\u4e00-\u9fff]/g) || [];
    const english = state.docContent.join('\n').match(/[A-Za-z0-9]+/g) || [];
    const totalWords = chinese.length + english.length;
    const paraCount = state.docContent.filter(p => p.text.trim()).length;
    const sentences = (state.docContent.join('\n').match(/[。！？；]/g) || []).length;
    const editCount = state.editHistory.length;
    const versionCount = state.versions.length;
    const avgLen = (totalChars / Math.max(paraCount, 1)).toFixed(1);
    const html = '<table class="stats-table">' +
        '<tr><td>总字符数</td><td>' + totalChars + '</td></tr>' +
        '<tr><td>近似词数</td><td>' + totalWords + '</td></tr>' +
        '<tr><td>段落数</td><td>' + paraCount + '</td></tr>' +
        '<tr><td>句子数(估算)</td><td>' + sentences + '</td></tr>' +
        '<tr><td>平均段落长度</td><td>' + avgLen + ' 字</td></tr>' +
        '<tr><td>编辑次数</td><td>' + editCount + '</td></tr>' +
        '<tr><td>版本快照数</td><td>' + versionCount + '</td></tr>' +
        '</table>';
    setHtml('statsDisplay', html);
}

// ============================================
// Version Management（新增：恢复/删除）
// ============================================
function saveVersionSnapshot() {
    if (!state.docContent.length) { showToast('请先上传文档'); return; }
    const label = prompt('输入版本标签（可选）:', '') || 'v' + (state.versions.length + 1);
    const version = {
        label: label,
        timestamp: new Date().toISOString(),
        content: JSON.parse(JSON.stringify(state.docContent)),
        editCount: state.editHistory.length
    };
    state.versions.push(version);
    saveVersions();
    refreshVersionList();
    showToast('版本快照已保存: ' + label);
    updateStatus('版本快照已保存: ' + label);
}

function restoreVersion(idx) {
    if (idx < 0 || idx >= state.versions.length) return;
    if (!confirm('恢复此版本将覆盖当前文档，是否继续？')) return;
    state.docContent = JSON.parse(JSON.stringify(state.versions[idx].content));
    displayDocument();
    refreshDocStats();
    showToast('已恢复到版本: ' + state.versions[idx].label);
    updateStatus('已恢复到版本: ' + state.versions[idx].label);
}

function deleteVersion(idx) {
    if (idx < 0 || idx >= state.versions.length) return;
    state.versions.splice(idx, 1);
    saveVersions();
    refreshVersionList();
    showToast('版本已删除');
}

function refreshVersionList() {
    const list = $('versionList');
    if (!list) return;
    list.innerHTML = '';
    state.versions.forEach((v, idx) => {
        const item = document.createElement('div');
        item.className = 'version-item';
        item.style.cssText = 'padding:6px 8px;cursor:pointer;border-bottom:1px solid #334155;display:flex;justify-content:space-between;align-items:center;';
        item.innerHTML = '<span>[' + escapeHtml(v.label) + '] ' + v.timestamp.slice(0, 16) + ' | 编辑' + v.editCount + '次</span>';
        item.onclick = () => restoreVersion(idx);
        // 右键删除
        item.oncontextmenu = (e) => { e.preventDefault(); deleteVersion(idx); };
        list.appendChild(item);
    });
}

// ============================================
// Knowledge Base（新增：移除/清空/预览）
// ============================================
function importKnowledge() {
    const input = $('knowledgeFileInput');
    if (input) input.click();
}

function initKnowledgeUpload() {
    const input = $('knowledgeFileInput');
    if (!input) return;
    input.addEventListener('change', async (e) => {
        const files = Array.from(e.target.files);
        if (!files.length) return;
        let imported = 0;
        for (const file of files) {
            try {
                let content = '';
                if (file.name.toLowerCase().endsWith('.docx')) {
                    if (typeof mammoth === 'undefined') await loadMammoth();
                    const ab = await file.arrayBuffer();
                    const r = await mammoth.extractRawText({ arrayBuffer: ab });
                    content = r.value || '';
                } else if (file.name.toLowerCase().endsWith('.pptx')) {
                    content = 'PPTX 预览需要额外库，已导入文件名: ' + file.name;
                } else {
                    content = await file.text();
                }
                state.knowledgeBase.push({ fileName: file.name, fileType: file.name.split('.').pop(), content: content.slice(0, 10000) });
                imported++;
            } catch (err) { console.error('导入知识库失败:', err); }
        }
        saveKnowledge();
        showToast('已导入 ' + imported + ' 个知识库文件');
        updateStatus('知识库导入完成：' + imported + ' 个文件');
        if ($('knowledgeModal') && !$('knowledgeModal').classList.contains('hidden')) {
            refreshKnowledgeList();
        }
    });
}

function refreshKnowledgeList() {
    const list = $('knowledgeList');
    if (!list) return;
    list.innerHTML = '';
    state.knowledgeBase.forEach((item, idx) => {
        const el = document.createElement('div');
        el.className = 'knowledge-list-item';
        el.style.cssText = 'padding:6px 8px;cursor:pointer;border-bottom:1px solid #334155;';
        el.textContent = item.fileName;
        el.onclick = () => {
            list.querySelectorAll('.knowledge-list-item').forEach(e => e.style.background = '');
            el.style.background = '#1e3a5f';
            const preview = $('knowledgePreview');
            if (preview) preview.textContent = (item.content || '').slice(0, 3000);
        };
        list.appendChild(el);
    });
}

function removeSelectedKnowledge() {
    const list = $('knowledgeList');
    if (!list) return;
    const selected = list.querySelector('.knowledge-list-item[style*="background"]');
    if (!selected) { showToast('请先选择一个文件'); return; }
    const idx = Array.from(list.children).indexOf(selected);
    if (idx >= 0) {
        state.knowledgeBase.splice(idx, 1);
        saveKnowledge();
        refreshKnowledgeList();
        showToast('已移除');
    }
}

function clearKnowledge() {
    if (!state.knowledgeBase.length) return;
    if (!confirm('确定要清空所有已导入的知识库吗？')) return;
    state.knowledgeBase = [];
    saveKnowledge();
    refreshKnowledgeList();
    showToast('知识库已清空');
}

function getKnowledgeBaseText() {
    if (!state.knowledgeBase.length) return '';
    return state.knowledgeBase.map(item => item.content || '').join('\n\n').slice(0, 6000);
}

// ============================================
// Task Management（新增：AI生成/右键菜单/状态切换）
// ============================================
function addTask() {
    const input = $('taskInput');
    if (!input) return;
    const name = input.value.trim();
    if (!name) return;
    state.tasks.push({ id: Date.now().toString(), name, status: 'pending', description: '', createdAt: new Date().toISOString() });
    input.value = '';
    saveTasks();
    showToast('任务已添加: ' + name);
    updateStatus('任务已添加: ' + name);
}

function toggleTaskStatus(idx) {
    const task = state.tasks[idx];
    if (!task) return;
    const map = { pending: 'in_progress', in_progress: 'completed', completed: 'pending' };
    task.status = map[task.status] || 'pending';
    saveTasks();
}

function editTaskName(idx) {
    const task = state.tasks[idx];
    if (!task) return;
    const newName = prompt('编辑任务名称:', task.name);
    if (newName && newName.trim()) {
        task.name = newName.trim();
        saveTasks();
    }
}

function deleteTask(idx) {
    if (idx >= 0 && idx < state.tasks.length) {
        state.tasks.splice(idx, 1);
        saveTasks();
    }
}

function clearCompletedTasks() {
    state.tasks = state.tasks.filter(t => t.status !== 'completed');
    saveTasks();
    showToast('已清除已完成任务');
}

function refreshTaskList() {
    const list = $('taskList');
    const filter = $('taskFilter')?.value || '全部';
    if (!list) return;
    list.innerHTML = '';
    const statusMap = { '待处理': 'pending', '进行中': 'in_progress', '已完成': 'completed' };
    const filtered = filter === '全部' ? state.tasks : state.tasks.filter(t => t.status === statusMap[filter]);
    filtered.forEach((task, displayIdx) => {
        // 找到真实索引
        const realIdx = state.tasks.indexOf(task);
        const item = document.createElement('div');
        item.className = 'task-item' + (task.status === 'completed' ? ' completed' : '');
        const icon = { pending: '[ ]', in_progress: '[>]', completed: '[x]' }[task.status] || '[ ]';
        item.innerHTML = '<span class="task-status">' + icon + '</span><span class="task-name">' + escapeHtml(task.name) + '</span>';
        item.onclick = () => { toggleTaskStatus(realIdx); refreshTaskList(); };
        item.oncontextmenu = (e) => {
            e.preventDefault();
            const action = prompt('操作: 1=开始处理, 2=标记完成, 3=重新打开, 4=编辑名称, 5=删除\n输入数字:', '');
            if (action === '1') { task.status = 'in_progress'; }
            else if (action === '2') { task.status = 'completed'; }
            else if (action === '3') { task.status = 'pending'; }
            else if (action === '4') { editTaskName(realIdx); return; }
            else if (action === '5') { deleteTask(realIdx); return; }
            else return;
            saveTasks();
        };
        if (task.status === 'pending') {
            item.ondblclick = () => { task.status = 'in_progress'; saveTasks(); };
        }
        list.appendChild(item);
    });
    const pending = state.tasks.filter(t => t.status === 'pending').length;
    const progress = state.tasks.filter(t => t.status === 'in_progress').length;
    const done = state.tasks.filter(t => t.status === 'completed').length;
    setText('taskStats', '任务: ' + state.tasks.length + ' | 待' + pending + ' | 进行' + progress + ' | 完' + done);
}

async function aiGenerateTasks() {
    if (!state.docContent.length) { showToast('请先上传文档'); return; }
    const docText = state.docContent.map(p => p.text).join('\n').slice(0, 3000);
    if (!state.apiKey) { showToast('请先配置 API Key'); return; }
    updateStatus('AI 正在生成任务建议...');
    showToast('AI 正在分析文档并生成任务...');
    try {
        const response = await fetch('https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions', {
            method: 'POST',
            headers: { 'Authorization': 'Bearer ' + state.apiKey, 'Content-Type': 'application/json' },
            body: JSON.stringify({
                model: state.model,
                messages: [
                    { role: 'system', content: '你是文档编辑助手。根据文档内容，生成3-5个编辑任务建议。每个任务一行，格式：任务名|任务描述。不要输出其他内容。' },
                    { role: 'user', content: '请分析以下文档，生成编辑任务建议：\n\n' + docText }
                ],
                temperature: 0.7
            })
        });
        const data = await response.json();
        const result = data.choices?.[0]?.message?.content || '';
        const lines = result.split('\n').map(l => l.trim()).filter(l => l);
        let added = 0;
        lines.forEach(line => {
            const parts = line.split('|');
            const name = parts[0].replace(/^[\d.\-\)\s]+/, '').trim();
            if (name) {
                state.tasks.push({ id: Date.now().toString() + '_' + added, name, status: 'pending', description: parts[1]?.trim() || '', createdAt: new Date().toISOString() });
                added++;
            }
        });
        saveTasks();
        showToast('AI 已生成 ' + added + ' 个任务建议');
        updateStatus('AI 已生成 ' + added + ' 个任务建议');
    } catch (err) {
        showToast('AI 任务生成失败: ' + err.message);
    }
}

// ============================================
// Session Management（新增：保存到文件/加载历史）
// ============================================
function newChatSession() {
    if (state.currentSession && state.currentSession.messages) {
        // 保存当前会话
        if (!state.incognitoMode) {
            saveCurrentSession();
        }
    }
    state.currentSession = {
        id: Date.now().toString(),
        docName: state.docName,
        createdAt: new Date().toISOString(),
        messages: []
    };
    state.incognitoHistory = [];
    showWelcomeScreen();
    refreshSessionList();
    updateStatus('新对话已创建');
}

function saveCurrentSession() {
    if (!state.currentSession) return;
    // 更新或添加会话
    const idx = state.sessions.findIndex(s => s.id === state.currentSession.id);
    const sessionData = {
        id: state.currentSession.id,
        docName: state.docName,
        createdAt: state.currentSession.createdAt,
        messages: state.currentSession.messages || [],
        message_count: (state.currentSession.messages || []).length
    };
    if (idx >= 0) {
        state.sessions[idx] = sessionData;
    } else {
        state.sessions.push(sessionData);
    }
    saveSessions();
}

function refreshSessionList() {
    const list = $('sessionList');
    if (!list) return;
    list.innerHTML = '';
    state.sessions.forEach((s, idx) => {
        const item = document.createElement('div');
        item.className = 'session-item';
        item.style.cssText = 'padding:6px 8px;cursor:pointer;border-bottom:1px solid #334155;';
        item.textContent = '[' + (s.createdAt || '').slice(0, 16) + '] ' + (s.docName || '未命名') + ' (' + ((s.messages || s.message_count || 0)) + '条)';
        item.onclick = () => loadSession(idx);
        list.appendChild(item);
    });
}

function loadSession(idx) {
    const s = state.sessions[idx];
    if (!s) return;
    state.currentSession = s;
    const display = $('chatDisplay');
    if (!display) return;
    display.innerHTML = '';
    (s.messages || []).forEach(msg => {
        if (msg.role === 'user') addUserMessage(msg.content);
        else if (msg.role === 'assistant') addAssistantMessage(msg.content);
    });
    updateStatus('已加载会话');
    showToast('已加载会话');
}

function deleteSelectedSessions() {
    // 简单实现：清空所有会话
    if (!confirm('确定要删除所有会话吗？')) return;
    state.sessions = [];
    saveSessions();
    refreshSessionList();
    showToast('所有会话已删除');
}

// ============================================
// Chat Functions（修复：取消请求/结构化数据检测）
// ============================================
function sendMessage() {
    const input = $('chatInput');
    if (!input) return;
    const text = input.value.trim();
    if (!text) return;
    if (state.worker || (state.abortController && state.abortController.signal.aborted === false)) {
        updateStatus('当前请求尚未完成');
        return;
    }
    input.value = '';
    addUserMessage(text);
    setRequestBusy(true);
    if (state.useLocalModel) {
        callLocalModel(text);
    } else {
        callApi(text);
    }
}

function buildMessages(userText) {
    const messages = [
        { role: 'system', content: SYSTEM_PROMPT },
        { role: 'system', content: '当前对话模式：' + state.chatMode }
    ];
    if (state.docContent.length) {
        const docText = state.docContent.map(p => p.text).join('\n').slice(0, 4000);
        messages.push({ role: 'system', content: '当前文档内容：\n' + docText });
    }
    const kbText = getKnowledgeBaseText();
    if (kbText) {
        messages.push({ role: 'system', content: '以下为知识库内容参考：\n' + kbText });
    }
    if (state.incognitoMode) {
        (state.incognitoHistory || []).slice(-10).forEach(m => messages.push({ role: m.role, content: m.content }));
    } else if (state.currentSession && state.currentSession.messages) {
        state.currentSession.messages.slice(-10).forEach(m => messages.push({ role: m.role, content: m.content }));
    }
    messages.push({ role: 'user', content: userText });
    return messages;
}

async function callApi(userText) {
    if (!state.apiKey) {
        showToast('请先在设置中配置 API Key');
        setRequestBusy(false);
        return;
    }
    const messages = buildMessages(userText);
    updateStatus('文策正在思考...');
    state.abortController = new AbortController();
    try {
        const response = await fetch('https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions', {
            method: 'POST',
            headers: { 'Authorization': 'Bearer ' + state.apiKey, 'Content-Type': 'application/json' },
            body: JSON.stringify({ model: state.model, messages: messages, temperature: state.temperature, stream: true }),
            signal: state.abortController.signal
        });
        if (!response.ok) throw new Error('API error: ' + response.status);
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let fullText = '';
        while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            const chunk = decoder.decode(value);
            const lines = chunk.split('\n').filter(l => l.startsWith('data: ') && l.trim() !== 'data: [DONE]');
            for (const line of lines) {
                try {
                    const json = JSON.parse(line.slice(6));
                    const content = json.choices?.[0]?.delta?.content;
                    if (content) { fullText += content; streamChunk(content); }
                } catch {}
            }
        }
        onResponseFinished(fullText, userText);
    } catch (err) {
        if (err.name !== 'AbortError') {
            onResponseError(err.message);
        }
    }
}

async function callLocalModel(userText) {
    showToast('本地模型功能开发中，当前使用 API 模式');
    state.useLocalModel = false;
    callApi(userText);
}

function streamChunk(chunk) {
    const display = $('chatDisplay');
    if (!display) return;
    state.streamingText = (state.streamingText || '') + chunk;
    if (!state.streamingPosition) {
        const div = document.createElement('div');
        div.className = 'chat-msg assistant';
        div.innerHTML = '<div class="msg-role">文策</div><div class="msg-content"></div>';
        display.appendChild(div);
        state.streamingPosition = div.querySelector('.msg-content');
    }
    if (state.streamingPosition) {
        state.streamingPosition.innerHTML = escapeHtml(state.streamingText).replace(/\n/g, '<br>') + '<span class="streaming-cursor"></span>';
        display.scrollTop = display.scrollHeight;
    }
}

function onResponseFinished(fullText, userText) {
    const display = $('chatDisplay');
    if (state.streamingPosition) {
        state.streamingPosition.innerHTML = escapeHtml(state.streamingText).replace(/\n/g, '<br>');
    }
    state.streamingText = '';
    state.streamingPosition = null;
    setRequestBusy(false);
    // 保存消息
    if (!state.incognitoMode && state.currentSession) {
        if (!state.currentSession.messages) state.currentSession.messages = [];
        state.currentSession.messages.push({ role: 'user', content: userText || '' });
        state.currentSession.messages.push({ role: 'assistant', content: fullText || '' });
        saveCurrentSession();
    }
    if (state.incognitoMode) {
        state.incognitoHistory = state.incognitoHistory || [];
        state.incognitoHistory.push({ role: 'user', content: userText || '' });
        state.incognitoHistory.push({ role: 'assistant', content: fullText || '' });
    }
    // 解析编辑指令
    const actions = parseEditActions(fullText);
    if (actions.length) {
        state.pendingActions = state.pendingActions || [];
        state.pendingActions.push(...actions);
        updatePendingCount();
        addSystemMessage('检测到 ' + actions.length + ' 条编辑指令，点击「应用修改」执行');
    }
    // 检测结构化数据
    const structured = extractStructuredJson(fullText);
    if (structured && shouldShowStructuredOutput(userText)) {
        showStructuredOutput(structured);
    }
    // 提示是否将 AI 输出置入文档
    if (state.docContent.length && state.chatMode === '文档写作' && fullText.length > 100) {
        if (confirm('AI 已生成文档分析内容，是否将其置入当前文档预览区？（不会直接保存文件）')) {
            stageAiOutputToDoc(fullText);
        }
    }
    updateStatus('文策回复完成');
}

function onResponseError(errMsg) {
    addSystemMessage('请求出错: ' + errMsg);
    state.streamingText = '';
    state.streamingPosition = null;
    setRequestBusy(false);
    updateStatus('请求出错: ' + errMsg);
}

function cancelRequest() {
    if (state.abortController) {
        state.abortController.abort();
        state.abortController = null;
    }
    state.streamingText = '';
    state.streamingPosition = null;
    setRequestBusy(false);
    addSystemMessage('已取消当前请求');
    updateStatus('当前请求已取消');
}

function setRequestBusy(busy) {
    const sendBtn = $('sendBtn');
    const cancelBtn = $('cancelBtn');
    if (sendBtn) sendBtn.disabled = busy;
    if (cancelBtn) toggleClass('cancelBtn', 'hidden', !busy);
    updateStatus(busy ? '请求进行中...' : '就绪');
}

// ============================================
// Edit Actions（修复：选择性应用）
// ============================================
function parseEditActions(text) {
    const actions = [];
    const regex = /```\s*EDIT_ACTION\s*\n([\s\S]*?)\n```/gi;
    let match;
    while ((match = regex.exec(text)) !== null) {
        try {
            const data = JSON.parse(match[1].trim());
            actions.push({ type: data.type || data.action_type, paragraph_index: parseInt(data.paragraph_index) || 0, old_text: data.old_text || '', new_text: data.new_text || '', text: data.text || '' });
        } catch {}
    }
    // 也解析裸 JSON
    if (!actions.length) {
        const jsonRegex = /\{\s*"type"\s*:\s*"[^"]*"(?:[^}]*)\}/g;
        let m2;
        while ((m2 = jsonRegex.exec(text)) !== null) {
            try {
                const data = JSON.parse(m2[0]);
                if (data.type || data.action_type) {
                    actions.push({ type: data.type || data.action_type, paragraph_index: parseInt(data.paragraph_index) || 0, old_text: data.old_text || '', new_text: data.new_text || '', text: data.text || '' });
                }
            } catch {}
        }
    }
    return actions;
}

function applyPendingActions() {
    if (!state.pendingActions || !state.pendingActions.length) {
        showToast('没有待处理的编辑指令');
        return;
    }
    // 显示选择对话框
    showPendingActionsDialog();
}

function showPendingActionsDialog() {
    const list = $('pendingActionsList');
    if (!list) { applyAllPending(); return; }
    list.innerHTML = '';
    (state.pendingActions || []).forEach((action, idx) => {
        const row = document.createElement('div');
        row.style.cssText = 'padding:6px 8px;border-bottom:1px solid #334155;display:flex;align-items:center;gap:8px;';
        const cb = document.createElement('input');
        cb.type = 'checkbox';
        cb.checked = true;
        cb.id = 'pa_' + idx;
        const label = document.createElement('label');
        label.htmlFor = 'pa_' + idx;
        const typeName = { replace: '替换', delete: '删除', insert: '插入' }[action.type] || action.type;
        label.textContent = (idx + 1) + '. ' + typeName + ' 段落' + action.paragraph_index;
        row.appendChild(cb);
        row.appendChild(label);
        list.appendChild(row);
    });
    showModal('pendingActionsModal');
}

function applySelectedPending() {
    const list = $('pendingActionsList');
    if (!list) { applyAllPending(); hideModal('pendingActionsModal'); return; }
    const checkboxes = list.querySelectorAll('input[type="checkbox"]');
    let applied = 0;
    const appliedActions = [];
    checkboxes.forEach((cb, idx) => {
        if (!cb.checked) return;
        const action = state.pendingActions[idx];
        if (!action) return;
        if (applySingleAction(action)) {
            applied++;
            appliedActions.push(action);
        }
    });
    state.pendingActions = state.pendingActions.filter(a => !appliedActions.includes(a));
    updatePendingCount();
    displayDocument();
    refreshDocStats();
    hideModal('pendingActionsModal');
    showToast('已应用 ' + applied + ' 条修改');
    updateStatus('已应用 ' + applied + ' 条修改');
}

function applyAllPending() {
    let applied = 0;
    const appliedActions = [];
    (state.pendingActions || []).forEach(action => {
        if (applySingleAction(action)) { applied++; appliedActions.push(action); }
    });
    state.pendingActions = state.pendingActions.filter(a => !appliedActions.includes(a));
    updatePendingCount();
    displayDocument();
    refreshDocStats();
    showToast('已应用 ' + applied + ' 条修改');
}

function applySingleAction(action) {
    if (action.type === 'replace' && action.paragraph_index >= 0 && action.paragraph_index < state.docContent.length) {
        const old = state.docContent[action.paragraph_index].text;
        let newText = action.new_text || '';
        if (action.old_text && old.includes(action.old_text)) {
            newText = old.replace(action.old_text, action.new_text || '');
        }
        state.docContent[action.paragraph_index].text = newText || old;
        state.editHistory.push({ action: 'replace', index: action.paragraph_index, old, new: newText });
        return true;
    }
    if (action.type === 'delete' && action.paragraph_index >= 0 && action.paragraph_index < state.docContent.length) {
        const old = state.docContent[action.paragraph_index].text;
        state.docContent.splice(action.paragraph_index, 1);
        state.editHistory.push({ action: 'delete', index: action.paragraph_index, old });
        return true;
    }
    if (action.type === 'insert') {
        const idx = Math.min(action.paragraph_index || 0, state.docContent.length);
        state.docContent.splice(idx, 0, { text: action.text || '', style: 'Normal', runs: [{ text: action.text || '', props: {} }] });
        state.editHistory.push({ action: 'insert', index: idx, text: action.text });
        return true;
    }
    return false;
}

function rejectAllActions() {
    const count = (state.pendingActions || []).length;
    state.pendingActions = [];
    updatePendingCount();
    addSystemMessage('已拒绝 ' + count + ' 条编辑指令');
    updateStatus('已拒绝 ' + count + ' 条编辑指令');
}

function updatePendingCount() {
    setText('pendingCountLabel', '待处理: ' + (state.pendingActions || []).length);
}

function previewPendingActions() {
    if (!state.pendingActions || !state.pendingActions.length) {
        showToast('当前没有待处理的编辑指令');
        return;
    }
    let html = '<p style="font-weight:bold;margin-bottom:12px;">以下是待应用的编辑指令预览：</p>';
    state.pendingActions.forEach((action, idx) => {
        const typeName = { replace: '替换', delete: '删除', insert: '插入' }[action.type] || action.type;
        html += '<div style="margin-bottom:10px;padding:8px;border:1px solid #475569;border-radius:6px;">' +
            '<div style="font-weight:bold;color:#60a5fa;">' + (idx + 1) + '. ' + typeName + ' 段落 ' + action.paragraph_index + '</div>' +
            (action.old_text ? '<div style="color:#94a3b8;font-size:12px;">旧: ' + escapeHtml(action.old_text).slice(0, 80) + '</div>' : '') +
            ((action.new_text || action.text) ? '<div style="color:#4ade80;font-size:12px;">新: ' + escapeHtml(action.new_text || action.text).slice(0, 80) + '</div>' : '') +
            '</div>';
    });
    setHtml('previewContent', html);
    showModal('previewModal');
}

// ============================================
// Structured Data（新增）
// ============================================
function extractStructuredJson(text) {
    if (!text) return null;
    // 尝试找到 JSON 块
    const matches = text.match(/```(?:json)?\s*\n([\s\S]*?)\n```/g);
    if (matches) {
        for (const m of matches) {
            const jsonStr = m.replace(/```(?:json)?\s*\n/, '').replace(/\n```$/, '');
            try {
                return JSON.parse(jsonStr);
            } catch {}
        }
    }
    // 尝试找裸 JSON
    try {
        const parsed = JSON.parse(text);
        if (typeof parsed === 'object') return parsed;
    } catch {}
    return null;
}

function shouldShowStructuredOutput(userQuery) {
    if (!userQuery) return false;
    return /提取|关键数据|结构化|JSON|表格|指标|数据/.test(userQuery);
}

function showStructuredOutput(data) {
    let html = '<div style="padding:12px;font-family:Microsoft YaHei,sans-serif;color:#e2e8f0;">';
    if (Array.isArray(data) && data.length && typeof data[0] === 'object') {
        const headers = [...new Set(data.flatMap(o => Object.keys(o)))];
        html += '<table style="width:100%;border-collapse:collapse;font-size:12px;">';
        html += '<thead><tr>' + headers.map(h => '<th style="padding:6px;border:1px solid #475569;background:#1e3a5f;">' + escapeHtml(h) + '</th>').join('') + '</tr></thead>';
        html += '<tbody>' + data.map(row => '<tr>' + headers.map(h => '<td style="padding:6px;border:1px solid #334155;">' + escapeHtml(String(row[h] || '')).replace(/\n/g, '<br>') + '</td>').join('') + '</tr>').join('') + '</tbody></table>';
    } else if (typeof data === 'object') {
        html += '<table style="width:100%;border-collapse:collapse;font-size:12px;">';
        html += Object.entries(data).map(([k, v]) => '<tr><td style="padding:6px;border:1px solid #334155;background:#1e3a5f;font-weight:bold;">' + escapeHtml(k) + '</td><td style="padding:6px;border:1px solid #334155;">' + escapeHtml(JSON.stringify(v, null, 2) || '').replace(/\n/g, '<br>') + '</td></tr>').join('');
        html += '</table>';
    } else {
        html += '<pre>' + escapeHtml(String(data)) + '</pre>';
    }
    html += '</div>';
    setHtml('previewContent', html);
    setText('previewTitle', '结构化数据预览');
    showModal('previewModal');
}

function stageAiOutputToDoc(aiText) {
    if (!state.docContent.length) return;
    const parts = aiText.split('\n\n').map(s => s.trim()).filter(s => s);
    parts.forEach(p => {
        state.docContent.push({ text: p, style: 'Normal', runs: [{ text: p, props: {} }] });
    });
    displayDocument();
    refreshDocStats();
    addSystemMessage('AI 输出已置入文档预览区，请确认后保存。');
}

// ============================================
// Chat UI
// ============================================
function addUserMessage(text) {
    const display = $('chatDisplay');
    if (!display) return;
    // 移除欢迎屏
    const welcome = display.querySelector('.welcome-screen');
    if (welcome) welcome.remove();
    const div = document.createElement('div');
    div.className = 'chat-msg user';
    div.innerHTML = '<div class="msg-role">你</div><div class="msg-content">' + escapeHtml(text).replace(/\n/g, '<br>') + '</div>';
    display.appendChild(div);
    display.scrollTop = display.scrollHeight;
}

function addAssistantMessage(text) {
    const display = $('chatDisplay');
    if (!display) return;
    const div = document.createElement('div');
    div.className = 'chat-msg assistant';
    div.innerHTML = '<div class="msg-role">文策</div><div class="msg-content">' + escapeHtml(text).replace(/\n/g, '<br>') + '</div>';
    display.appendChild(div);
    display.scrollTop = display.scrollHeight;
}

function addSystemMessage(text) {
    const display = $('chatDisplay');
    if (!display) return;
    const div = document.createElement('div');
    div.className = 'chat-msg system';
    div.textContent = text;
    display.appendChild(div);
    display.scrollTop = display.scrollHeight;
}

function showWelcomeScreen() {
    const display = $('chatDisplay');
    if (!display) return;
    display.innerHTML = '<div class="welcome-screen">' +
        '<div class="welcome-title">Hi, 欢迎使用文策</div>' +
        '<div class="welcome-desc">这里是智能写作与文档助手，不需要先上传文档，直接输入指令即可。</div>' +
        '</div>';
}

function clearChat() {
    if (!state.incognitoMode) saveCurrentSession();
    state.incognitoHistory = [];
    showWelcomeScreen();
    updateStatus('对话已清空');
}

// ============================================
// Export（新增）
// ============================================
function exportChatTxt() {
    const s = state.currentSession;
    if (!s || !s.messages || !s.messages.length) { showToast('没有可导出的对话'); return; }
    let text = '文策对话记录\n' + (s.createdAt || '') + '\n\n';
    s.messages.forEach(m => {
        text += (m.role === 'user' ? '你' : '文策') + ':\n' + m.content + '\n\n';
    });
    const blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = 'chat_' + (s.createdAt || 'export').slice(0, 10) + '.txt';
    a.click();
    URL.revokeObjectURL(url);
    showToast('对话已导出为 TXT');
}

function exportChatHtml() {
    const s = state.currentSession;
    if (!s || !s.messages || !s.messages.length) { showToast('没有可导出的对话'); return; }
    let html = '<!DOCTYPE html><html><head><meta charset="utf-8"><title>文策对话记录</title>' +
        '<style>body{font-family:Microsoft YaHei,sans-serif;max-width:800px;margin:40px auto;padding:20px;background:#0f172a;color:#e2e8f0;}' +
        '.user{background:#1e3a5f;padding:12px 16px;border-radius:12px;margin:12px 0;}' +
        '.assistant{background:#1e293b;padding:12px 16px;border-radius:12px;margin:12px 0;}' +
        '.role{font-weight:bold;margin-bottom:6px;}</style></head><body>' +
        '<h2>文策对话记录</h2><p>' + (s.createdAt || '') + '</p>';
    s.messages.forEach(m => {
        html += '<div class="' + m.role + '"><div class="role">' + (m.role === 'user' ? '你' : '文策') + '</div><div>' + escapeHtml(m.content).replace(/\n/g, '<br>') + '</div></div>';
    });
    html += '</body></html>';
    const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = 'chat_' + (s.createdAt || 'export').slice(0, 10) + '.html';
    a.click();
    URL.revokeObjectURL(url);
    showToast('对话已导出为 HTML');
}

function exportDocumentPdf() {
    showToast('PDF 导出需要浏览器打印功能，请使用 Ctrl+P 打印此页');
    updateStatus('提示：使用浏览器打印功能可将文档导出为 PDF');
}

// ============================================
// Settings（修复：本地模型路径/温度）
// ============================================
function openSettings() {
    const apiKeyInput = $('apiKeyInput');
    const modelInput = $('settingsModelInput');
    const tempSlider = $('tempSlider');
    const tempValue = $('tempValue');
    const useLocal = $('useLocalModel');
    const localPath = $('localModelPath');
    if (apiKeyInput) apiKeyInput.value = state.apiKey;
    if (modelInput) modelInput.value = state.model;
    if (tempSlider) { tempSlider.value = Math.round(state.temperature * 10); }
    if (tempValue) tempValue.textContent = state.temperature.toFixed(1);
    if (useLocal) useLocal.checked = state.useLocalModel;
    if (localPath) localPath.value = state.localModelDir;
    showModal('settingsModal');
}

function saveSettings() {
    const apiKeyInput = $('apiKeyInput');
    const modelInput = $('settingsModelInput');
    const tempSlider = $('tempSlider');
    const useLocal = $('useLocalModel');
    const localPath = $('localModelPath');
    state.apiKey = apiKeyInput ? apiKeyInput.value.trim() : state.apiKey;
    state.model = modelInput ? modelInput.value.trim() || state.model : state.model;
    state.temperature = tempSlider ? (parseInt(tempSlider.value) / 10) : state.temperature;
    state.useLocalModel = useLocal ? useLocal.checked : state.useLocalModel;
    state.localModelDir = localPath ? localPath.value.trim() : state.localModelDir;
    saveConfig();
    updateDocNameLabel();
    hideModal('settingsModal');
    showToast('设置已保存');
}

function browseLocalModelDir() {
    // Web 环境无法真正浏览本地目录，提示用户手动输入
    showToast('请在输入框中手动填写本地模型目录路径');
    $('localModelPath')?.focus();
}

// ============================================
// History Dialog（新增）
// ============================================
function openHistory() {
    const list = $('historyList');
    if (!list) return;
    list.innerHTML = '';
    (state.sessions || []).forEach((s, idx) => {
        const item = document.createElement('div');
        item.className = 'history-item';
        item.style.cssText = 'padding:8px 12px;cursor:pointer;border-bottom:1px solid #334155;';
        item.textContent = '[' + (s.createdAt || '').slice(0, 16) + '] ' + (s.docName || '未命名') + ' (' + ((s.messages || s.message_count || 0)) + '条消息)';
        item.onclick = () => { loadSession(idx); hideModal('historyModal'); };
        list.appendChild(item);
    });
    showModal('historyModal');
}

// ============================================
// Find & Replace（修复）
// ============================================
function openFindBar() {
    const bar = $('findBar');
    if (bar) bar.classList.remove('hidden');
    $('findInput')?.focus();
}

function findInDoc() {
    const keyword = $('findInput')?.value?.trim();
    if (!keyword) return;
    const editor = $('docDisplay');
    if (!editor) return;
    const text = editor.innerText || '';
    const pos = text.indexOf(keyword);
    if (pos >= 0) {
        // 简单实现：高亮第一个匹配
        updateStatus('找到匹配，位置: ' + pos);
        showToast('找到关键词（简单查找模式）');
    } else {
        updateStatus('未找到匹配内容');
    }
}

function replaceInDoc() {
    const keyword = $('findInput')?.value?.trim();
    const replacement = $('replaceInput')?.value || '';
    if (!keyword) return;
    syncEditorToDoc();
    let count = 0;
    state.docContent.forEach(p => {
        if (p.text.includes(keyword)) {
            p.text = p.text.replace(keyword, replacement);
            count++;
        }
    });
    if (count > 0) {
        displayDocument();
        updateStatus('已替换 ' + count + ' 处');
        showToast('已替换 ' + count + ' 处');
    } else {
        updateStatus('未找到匹配内容');
    }
}

function replaceAllInDoc() {
    replaceInDoc();
}

// ============================================
// Labels
// ============================================
function updateDocNameLabel() {
    setText('docNameLabel', state.docName || '未加载文档');
    setText('modelLabel', '模型: ' + state.model);
}
function updateKnowledgeLabel() {
    setText('knowledgeLabel', '知识库: ' + state.knowledgeBase.length);
}
function updateMemoryLabel() {
    try {
        const mem = loadFromStorage(STORAGE_KEYS.docMemory) || [];
        setText('memoryLabel', '记忆: ' + mem.length);
    } catch {
        setText('memoryLabel', '记忆: 0');
    }
}
function loadMemoryCount() {
    updateMemoryLabel();
}

// ============================================
// Tabs
// ============================================
function setupTabs() {
    document.querySelectorAll('.sidebar-tab').forEach(tab => {
        tab.addEventListener('click', () => {
            const tabName = tab.dataset.tab;
            document.querySelectorAll('.sidebar-tab').forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
            const panel = $(tabName + 'Tab');
            if (panel) panel.classList.add('active');
        });
    });
}

// ============================================
// Quick Commands
// ============================================
function setupQuickCommands() {
    document.querySelectorAll('.quick-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const input = $('chatInput');
            if (input) { input.value = btn.dataset.cmd || ''; input.focus(); }
        });
    });
}

// ============================================
// Init & Event Bindings（完整接线）
// ============================================
function bindEvents() {
    // 上传
    $('uploadBtn')?.addEventListener('click', uploadDocx);
    $('uploadDocxBtn')?.addEventListener('click', uploadDocx);
    // 知识库
    $('manageBtn')?.addEventListener('click', () => { refreshKnowledgeList(); showModal('knowledgeModal'); });
    $('importBtn')?.addEventListener('click', importKnowledge);
    $('removeKnowledgeBtn')?.addEventListener('click', removeSelectedKnowledge);
    $('clearKnowledgeBtn')?.addEventListener('click', clearKnowledge);
    $('closeKnowledgeBtn')?.addEventListener('click', () => hideModal('knowledgeModal'));
    $('closeKnowledgeModalBtn')?.addEventListener('click', () => hideModal('knowledgeModal'));
    // 新对话
    $('newChatBtn')?.addEventListener('click', newChatSession);
    $('newSessionBtn')?.addEventListener('click', newChatSession);
    $('loadSessionBtn')?.addEventListener('click', () => {
        const list = $('sessionList');
        const first = list?.querySelector('.session-item');
        if (first) first.click();
    });
    $('deleteSessionBtn')?.addEventListener('click', deleteSelectedSessions);
    // 设置
    $('settingsBtn')?.addEventListener('click', openSettings);
    $('saveSettingsBtn')?.addEventListener('click', saveSettings);
    $('cancelSettingsBtn')?.addEventListener('click', () => hideModal('settingsModal'));
    $('closeSettingsBtn')?.addEventListener('click', () => hideModal('settingsModal'));
    $('browseModelBtn')?.addEventListener('click', browseLocalModelDir);
    $('tempSlider')?.addEventListener('input', (e) => {
        const v = (parseInt(e.target.value) / 10).toFixed(1);
        const el = $('tempValue');
        if (el) el.textContent = v;
    });
    // 更多菜单
    $('saveBtn')?.addEventListener('click', saveDocument);
    $('saveAsBtn')?.addEventListener('click', saveDocumentAs);
    $('historyBtn')?.addEventListener('click', openHistory);
    $('loadHistoryBtn')?.addEventListener('click', () => hideModal('historyModal'));
    $('deleteHistoryBtn')?.addEventListener('click', () => {
        if (confirm('确定删除所有会话？')) { state.sessions = []; saveSessions(); refreshSessionList(); hideModal('historyModal'); showToast('已删除所有会话'); }
    });
    $('closeHistoryBtn')?.addEventListener('click', () => hideModal('historyModal'));
    $('closeHistoryModalBtn')?.addEventListener('click', () => hideModal('historyModal'));
    $('findBtn')?.addEventListener('click', openFindBar);
    $('statsBtn')?.addEventListener('click', () => { refreshDocStats(); showToast('统计信息已更新'); });
    $('undoBtn')?.addEventListener('click', undoLastEdit);
    $('resetBtn')?.addEventListener('click', resetDocument);
    $('snapshotBtn')?.addEventListener('click', saveVersionSnapshot);
    // 查找栏
    $('findActionBtn')?.addEventListener('click', findInDoc);
    $('replaceBtn')?.addEventListener('click', replaceInDoc);
    $('replaceAllBtn')?.addEventListener('click', replaceAllInDoc);
    $('closeFindBtn')?.addEventListener('click', () => $('findBar')?.classList.add('hidden'));
    // 任务
    $('addTaskBtn')?.addEventListener('click', addTask);
    $('taskInput')?.addEventListener('keypress', (e) => { if (e.key === 'Enter') addTask(); });
    $('taskFilter')?.addEventListener('change', refreshTaskList);
    $('clearCompletedBtn')?.addEventListener('click', clearCompletedTasks);
    $('aiGenerateTasksBtn')?.addEventListener('click', aiGenerateTasks);
    // 编辑操作
    $('applyPendingBtn')?.addEventListener('click', applyPendingActions);
    $('previewPendingBtn')?.addEventListener('click', previewPendingActions);
    $('rejectAllBtn')?.addEventListener('click', rejectAllActions);
    // 待处理动作弹窗
    $('selectAllPendingBtn')?.addEventListener('click', () => {
        $('pendingActionsList')?.querySelectorAll('input[type="checkbox"]').forEach(cb => cb.checked = true);
    });
    $('togglePendingBtn')?.addEventListener('click', () => {
        $('pendingActionsList')?.querySelectorAll('input[type="checkbox"]').forEach(cb => cb.checked = !cb.checked);
    });
    $('applySelectedBtn')?.addEventListener('click', applySelectedPending);
    $('cancelPendingBtn')?.addEventListener('click', () => hideModal('pendingActionsModal'));
    $('closePendingModalBtn')?.addEventListener('click', () => hideModal('pendingActionsModal'));
    // 发送/取消
    $('sendBtn')?.addEventListener('click', sendMessage);
    $('chatInput')?.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(); }
    });
    $('cancelBtn')?.addEventListener('click', cancelRequest);
    // 清空对话
    $('clearChatBtn')?.addEventListener('click', () => { clearChat(); });
    // 导出
    $('exportBtn')?.addEventListener('click', (e) => {
        e.stopPropagation();
        const menu = $('exportMenu');
        if (menu) menu.classList.toggle('hidden');
    });
    // 点击其他地方关闭导出菜单
    document.addEventListener('click', () => {
        const menu = $('exportMenu');
        if (menu) menu.classList.add('hidden');
    });
    $('exportTxtBtn')?.addEventListener('click', () => { exportChatTxt(); });
    $('exportHtmlBtn')?.addEventListener('click', () => { exportChatHtml(); });
    $('exportPdfBtn')?.addEventListener('click', () => { exportDocumentPdf(); });
    // 无痕模式
    $('incognitoCheck')?.addEventListener('change', (e) => {
        state.incognitoMode = e.target.checked;
        updateStatus(state.incognitoMode ? '无痕对话已开启' : '无痕对话已关闭');
    });
    // 模式/模型/引擎切换
    $('modeSelect')?.addEventListener('change', (e) => {
        state.chatMode = e.target.value;
        updateStatus('已切换模式: ' + state.chatMode);
    });
    $('modelInput')?.addEventListener('change', (e) => {
        state.model = e.target.value.trim();
        updateDocNameLabel();
        updateStatus('已切换模型: ' + state.model);
    });
    $('engineSelect')?.addEventListener('change', (e) => {
        state.useLocalModel = (e.target.value === 'local');
        updateStatus(state.useLocalModel ? '已切换为本地模型调用' : '已切换为 API 调用');
    });
    // 预览弹窗关闭
    $('closePreviewBtn')?.addEventListener('click', () => hideModal('previewModal'));
    $('closePreviewModalBtn')?.addEventListener('click', () => hideModal('previewModal'));
    // ESC 关闭弹窗
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            ['settingsModal','historyModal','knowledgeModal','previewModal','pendingActionsModal'].forEach(id => hideModal(id));
            $('findBar')?.classList.add('hidden');
        }
    });
    // 点击弹窗遮罩关闭
    document.querySelectorAll('.modal-overlay').forEach(overlay => {
        overlay.addEventListener('click', () => {
            overlay.parentElement?.classList.add('hidden');
        });
    });
}

function initDragDrop() {
    const editor = $('docDisplay');
    const uploadArea = $('uploadArea');
    const targets = [editor, uploadArea].filter(Boolean);
    targets.forEach(target => {
        target.addEventListener('dragover', (e) => { e.preventDefault(); e.stopPropagation(); (e.currentTarget === editor ? editor : uploadArea).classList.add('dragover'); });
        target.addEventListener('dragleave', (e) => { e.preventDefault(); (e.currentTarget === editor ? editor : uploadArea).classList.remove('dragover'); });
        target.addEventListener('drop', async (e) => {
            e.preventDefault();
            e.stopPropagation();
            (e.currentTarget === editor ? editor : uploadArea).classList.remove('dragover');
            const file = e.dataTransfer?.files?.[0];
            if (file && file.name.toLowerCase().endsWith('.docx')) {
                updateStatus('正在解析 DOCX...');
                try {
                    if (typeof mammoth === 'undefined') await loadMammoth();
                    const arrayBuffer = await file.arrayBuffer();
                    const result = await mammoth.extractRawText({ arrayBuffer });
                    const text = result.value || '';
                    state.docContent = text.split('\n').map(t => t.trim()).filter(t => t.length > 0).map(text => ({ text, style: 'Normal', runs: [{ text, props: {} }] }));
                    state.originalContent = JSON.parse(JSON.stringify(state.docContent));
                    state.docName = file.name;
                    state.docPath = file.name;
                    displayDocument();
                    updateDocNameLabel();
                    refreshDocStats();
                    updateStatus('已加载: ' + file.name);
                    addSystemMessage('文档已加载: ' + file.name);
                    newChatSession();
                } catch (err) {
                    showToast('文档解析失败: ' + err.message);
                    updateStatus('文档加载失败');
                }
            } else {
                showToast('请拖入 .docx 文件');
            }
        });
    });
}

function init() {
    loadConfig();
    loadKnowledge();
    loadTasks();
    loadSessions();
    loadVersions();
    loadMemoryCount();
    updateDocNameLabel();
    updateKnowledgeLabel();
    updateMemoryLabel();
    updatePendingCount();
    initDocxUpload();
    initKnowledgeUpload();
    initDragDrop();
    setupTabs();
    setupQuickCommands();
    bindEvents();
    showWelcomeScreen();
    updateStatus('就绪 - 上传 DOCX 文档，开始智能编辑');
    console.log('文策 Web Edition 已初始化');
}

document.addEventListener('DOMContentLoaded', init);
