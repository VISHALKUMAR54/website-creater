const API_URL = window.location.origin;
const token = localStorage.getItem('token');
const user = JSON.parse(localStorage.getItem('user') || '{}');

if (!token || !user.user_id) {
    window.location.href = '/';
}

const socket = io(API_URL, {
    auth: {
        token: token
    }
});

let currentChatId = null;
let isProjectMode = false;
let projectPlanData = null;

const centerContainer = document.getElementById('centeredMessageContainer');
const chatMessages = document.getElementById('chatMessages');
const projectPlanView = document.getElementById('projectPlanView');
const splitView = document.getElementById('splitView');
const bottomContainer = document.getElementById('bottomMessageContainer');

const centerInput = document.getElementById('centerMessageInput');
const bottomInput = document.getElementById('bottomMessageInput');
const centerSendBtn = document.getElementById('centerSendBtn');
const bottomSendBtn = document.getElementById('bottomSendBtn');

const newChatBtn = document.getElementById('newChatBtn');
const userNameEl = document.getElementById('userName');
const userAvatarEl = document.getElementById('userAvatar');

userNameEl.textContent = user.username || 'User';
userAvatarEl.textContent = (user.username || 'U')[0].toUpperCase();

async function createNewChat() {
    try {
        const response = await fetch(`${API_URL}/api/chat`, {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${token}`,
                'Content-Type': 'application/json'
            }
        });
        const data = await response.json();
        if (response.ok) {
            currentChatId = data.chat_id;
            socket.emit('join_chat', { chat_id: currentChatId });
            resetUI();
            loadChatHistory();
        }
    } catch (error) {
        console.error('Error creating chat:', error);
    }
}

function resetUI() {
    isProjectMode = false;
    projectPlanData = null;
    centerContainer.classList.remove('hidden');
    chatMessages.classList.add('hidden');
    projectPlanView.classList.add('hidden');
    splitView.classList.add('hidden');
    bottomContainer.classList.add('hidden');
    chatMessages.innerHTML = '';
    centerInput.value = '';
    bottomInput.value = '';
}

function moveToChatMode() {
    centerContainer.classList.add('hidden');
    chatMessages.classList.remove('hidden');
    bottomContainer.classList.remove('hidden');
}

function moveToProjectPlanMode(plan) {
    projectPlanData = plan;
    centerContainer.classList.add('hidden');
    chatMessages.classList.add('hidden');
    projectPlanView.classList.remove('hidden');
    
    document.getElementById('projectTitle').value = plan.project_title || 'My Project';
    document.getElementById('techFrontend').value = plan.tech_stack?.frontend || 'HTML, CSS, JS';
    document.getElementById('techBackend').value = plan.tech_stack?.backend || 'Flask';
    document.getElementById('techDatabase').value = plan.tech_stack?.database || 'MongoDB';
    
    const flowContainer = document.getElementById('projectFlow');
    flowContainer.innerHTML = '';
    (plan.project_flow || []).forEach((step, index) => {
        const stepEl = document.createElement('div');
        stepEl.className = 'flex items-center gap-3 text-white py-2';
        stepEl.innerHTML = `
            <div class="w-8 h-8 bg-purple-600 rounded-full flex items-center justify-center font-bold text-sm">${index + 1}</div>
            <span>${step}</span>
        `;
        flowContainer.appendChild(stepEl);
    });
}

function moveToSplitView() {
    projectPlanView.classList.add('hidden');
    splitView.classList.remove('hidden');
    bottomContainer.classList.remove('hidden');
}

function addMessage(message, isUser = false) {
    const messageEl = document.createElement('div');
    messageEl.className = `flex gap-4 mb-6 ${isUser ? 'justify-end' : ''}`;
    
    if (isUser) {
        messageEl.innerHTML = `
            <div class="bg-gradient-to-r from-purple-600 to-blue-600 text-white px-6 py-3 rounded-2xl max-w-2xl">
                <p class="text-sm leading-relaxed">${escapeHtml(message)}</p>
            </div>
            <div class="w-10 h-10 bg-gradient-to-br from-purple-500 to-blue-500 rounded-full flex items-center justify-center font-bold flex-shrink-0">
                ${userAvatarEl.textContent}
            </div>
        `;
    } else {
        messageEl.innerHTML = `
            <div class="w-10 h-10 bg-gradient-to-br from-green-500 to-teal-500 rounded-full flex items-center justify-center font-bold flex-shrink-0">
                AI
            </div>
            <div class="bg-gray-800 text-white px-6 py-3 rounded-2xl max-w-2xl">
                <p class="text-sm leading-relaxed">${formatMessage(message)}</p>
            </div>
        `;
    }
    
    chatMessages.appendChild(messageEl);
    chatMessages.parentElement.scrollTop = chatMessages.parentElement.scrollHeight;
}

function addCodeMessage(code, language = 'javascript') {
    const messageEl = document.createElement('div');
    messageEl.className = 'flex gap-4 mb-6';
    messageEl.innerHTML = `
        <div class="w-10 h-10 bg-gradient-to-br from-green-500 to-teal-500 rounded-full flex items-center justify-center font-bold flex-shrink-0">
            AI
        </div>
        <div class="bg-gray-800 text-white rounded-2xl max-w-3xl overflow-hidden flex-1">
            <div class="flex items-center justify-between bg-gray-900 px-4 py-2">
                <span class="text-xs text-gray-400">${language}</span>
                <button class="copy-code-btn text-purple-400 hover:text-purple-300 text-xs">
                    Copy
                </button>
            </div>
            <pre class="p-4 overflow-x-auto"><code class="language-${language}">${escapeHtml(code)}</code></pre>
        </div>
    `;
    
    const copyBtn = messageEl.querySelector('.copy-code-btn');
    const codeEl = messageEl.querySelector('code');
    
    hljs.highlightElement(codeEl);
    
    copyBtn.addEventListener('click', () => {
        navigator.clipboard.writeText(code);
        copyBtn.textContent = 'Copied!';
        setTimeout(() => copyBtn.textContent = 'Copy', 2000);
    });
    
    chatMessages.appendChild(messageEl);
    chatMessages.parentElement.scrollTop = chatMessages.parentElement.scrollHeight;
}

function addProjectUpdate(agent, message) {
    const updateEl = document.createElement('div');
    updateEl.className = 'bg-gray-800 rounded-lg p-4 mb-3';
    updateEl.innerHTML = `
        <div class="flex items-center gap-2 mb-2">
            <div class="w-2 h-2 bg-green-500 rounded-full animate-pulse"></div>
            <span class="text-sm font-medium text-purple-400">${agent}</span>
        </div>
        <p class="text-sm text-gray-300">${escapeHtml(message)}</p>
    `;
    document.getElementById('projectMessages').appendChild(updateEl);
    document.getElementById('projectMessages').scrollTop = document.getElementById('projectMessages').scrollHeight;
}

function addCodeFile(filename, code, language = 'javascript') {
    const fileEl = document.createElement('div');
    fileEl.className = 'bg-gray-800 rounded-xl overflow-hidden';
    fileEl.innerHTML = `
        <div class="flex items-center justify-between bg-gray-900 px-4 py-3">
            <span class="font-medium">${filename}</span>
            <button class="copy-code-btn text-purple-400 hover:text-purple-300 text-sm">
                Copy
            </button>
        </div>
        <pre class="p-4 overflow-x-auto max-h-96"><code class="language-${language}">${escapeHtml(code)}</code></pre>
    `;
    
    const copyBtn = fileEl.querySelector('.copy-code-btn');
    const codeEl = fileEl.querySelector('code');
    
    hljs.highlightElement(codeEl);
    
    copyBtn.addEventListener('click', () => {
        navigator.clipboard.writeText(code);
        copyBtn.textContent = 'Copied!';
        setTimeout(() => copyBtn.textContent = 'Copy', 2000);
    });
    
    document.getElementById('codeFiles').appendChild(fileEl);
}

async function sendMessage(message) {
    if (!message.trim() || !currentChatId) return;
    
    socket.emit('send_message', {
        chat_id: currentChatId,
        message: message.trim()
    });
    
    centerInput.value = '';
    bottomInput.value = '';
}

socket.on('message_received', (data) => {
    if (!chatMessages.classList.contains('hidden')) {
        addMessage(data.content, true);
    } else if (splitView.classList.contains('hidden')) {
        moveToChatMode();
        addMessage(data.content, true);
    }
});

socket.on('agent_response', (data) => {
    if (data.project_plan) {
        moveToProjectPlanMode(data.project_plan);
    } else if (data.code_data && !splitView.classList.contains('hidden')) {
        addProjectUpdate(data.agent, data.content);
        if (data.code_data.frontend) {
            addCodeFile('frontend.html', data.code_data.frontend, 'html');
        }
        if (data.code_data.backend) {
            addCodeFile('backend.py', data.code_data.backend, 'python');
        }
    } else {
        if (chatMessages.classList.contains('hidden') && projectPlanView.classList.contains('hidden') && splitView.classList.contains('hidden')) {
            moveToChatMode();
        }
        
        if (!splitView.classList.contains('hidden')) {
            addProjectUpdate(data.agent, data.content);
        } else {
            const codeBlockMatch = data.content.match(/```(\w+)?\n([\s\S]+?)```/);
            if (codeBlockMatch) {
                const lang = codeBlockMatch[1] || 'javascript';
                const code = codeBlockMatch[2];
                addCodeMessage(code, lang);
            } else {
                addMessage(data.content, false);
            }
        }
    }
});

socket.on('error', (data) => {
    console.error('Socket error:', data);
    addMessage('Error: ' + data.message, false);
});

centerSendBtn.addEventListener('click', () => sendMessage(centerInput.value));
bottomSendBtn.addEventListener('click', () => sendMessage(bottomInput.value));

centerInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage(centerInput.value);
    }
});

bottomInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage(bottomInput.value);
    }
});

newChatBtn.addEventListener('click', createNewChat);

document.getElementById('proceedBtn').addEventListener('click', () => {
    moveToSplitView();
    addProjectUpdate('system', 'Starting project development...');
});

document.getElementById('codeTabBtn').addEventListener('click', () => {
    document.getElementById('codeTabBtn').classList.add('bg-gray-800', 'text-white', 'active-code-tab');
    document.getElementById('codeTabBtn').classList.remove('text-gray-400');
    document.getElementById('previewTabBtn').classList.remove('bg-gray-800', 'text-white', 'active-code-tab');
    document.getElementById('previewTabBtn').classList.add('text-gray-400');
    document.getElementById('codeView').classList.remove('hidden');
    document.getElementById('previewView').classList.add('hidden');
});

document.getElementById('previewTabBtn').addEventListener('click', () => {
    document.getElementById('previewTabBtn').classList.add('bg-gray-800', 'text-white', 'active-code-tab');
    document.getElementById('previewTabBtn').classList.remove('text-gray-400');
    document.getElementById('codeTabBtn').classList.remove('bg-gray-800', 'text-white', 'active-code-tab');
    document.getElementById('codeTabBtn').classList.add('text-gray-400');
    document.getElementById('previewView').classList.remove('hidden');
    document.getElementById('codeView').classList.add('hidden');
});

async function loadChatHistory() {
    try {
        const response = await fetch(`${API_URL}/api/chats`, {
            headers: { 'Authorization': `Bearer ${token}` }
        });
        const data = await response.json();
        
        const historyContainer = document.getElementById('chatHistory');
        historyContainer.innerHTML = '';
        
        data.chats.forEach(chat => {
            const chatEl = document.createElement('div');
            chatEl.className = 'p-3 hover:bg-gray-800 rounded-lg cursor-pointer transition-all mb-2';
            chatEl.innerHTML = `
                <p class="font-medium text-sm truncate">${chat.title || 'New Chat'}</p>
                <p class="text-xs text-gray-400">${new Date(chat.created_at).toLocaleDateString()}</p>
            `;
            chatEl.addEventListener('click', () => loadChat(chat.chat_id));
            historyContainer.appendChild(chatEl);
        });
    } catch (error) {
        console.error('Error loading chat history:', error);
    }
}

async function loadChat(chatId) {
    try {
        const response = await fetch(`${API_URL}/api/chat/${chatId}`, {
            headers: { 'Authorization': `Bearer ${token}` }
        });
        const data = await response.json();
        
        currentChatId = chatId;
        socket.emit('join_chat', { chat_id: currentChatId });
        resetUI();
        
        if (data.chat.messages && data.chat.messages.length > 0) {
            moveToChatMode();
            data.chat.messages.forEach(msg => {
                if (msg.type === 'user') {
                    addMessage(msg.content, true);
                } else {
                    addMessage(msg.content, false);
                }
            });
        }
    } catch (error) {
        console.error('Error loading chat:', error);
    }
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function formatMessage(text) {
    text = escapeHtml(text);
    text = text.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    text = text.replace(/\*(.*?)\*/g, '<em>$1</em>');
    text = text.replace(/\n/g, '<br>');
    return text;
}

createNewChat();
loadChatHistory();
