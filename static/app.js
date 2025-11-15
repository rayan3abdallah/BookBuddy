// BookBuddy - Main JavaScript Application

const API_BASE = '';
let currentSessionId = 'default-' + Date.now();
let documents = [];
let insights = null;
let chatHistory = [];

// Enhanced Chat History Management
let chatSessions = [];
let currentChatSessionId = null;

function loadChatHistory() {
    try {
        const saved = localStorage.getItem('bookbuddy_chat_sessions');
        if (saved) {
            chatSessions = JSON.parse(saved);
            console.log('Loaded chat sessions:', chatSessions.length, 'sessions');
        }
        
        // Also load old format for backward compatibility
        const oldHistory = localStorage.getItem('bookbuddy_chat_history');
        if (oldHistory && chatSessions.length === 0) {
            chatHistory = JSON.parse(oldHistory);
            console.log('Loaded old format history:', chatHistory.length, 'entries');
        }
    } catch (e) {
        console.error('Failed to load chat history:', e);
        chatSessions = [];
        chatHistory = [];
    }
}

function saveChatHistory() {
    try {
        localStorage.setItem('bookbuddy_chat_sessions', JSON.stringify(chatSessions));
        console.log('Saved chat sessions:', chatSessions.length, 'sessions');
    } catch (e) {
        console.error('Failed to save chat history:', e);
    }
}

function saveChatMessage(userMessage, aiResponse) {
    if (!userMessage || !aiResponse) return;
    
    // Get or create current chat session
    if (!currentChatSessionId) {
        currentChatSessionId = 'chat_' + Date.now();
    }
    
    let currentSession = chatSessions.find(s => s.id === currentChatSessionId);
    if (!currentSession) {
        currentSession = {
            id: currentChatSessionId,
            title: generateChatTitle(userMessage),
            timestamp: new Date().toISOString(),
            messages: [],
            document: getSelectedDocument()
        };
        chatSessions.unshift(currentSession);
    }
    
    // Add messages to session
    currentSession.messages.push({
        role: 'user',
        content: userMessage,
        timestamp: new Date().toISOString()
    });
    currentSession.messages.push({
        role: 'assistant',
        content: aiResponse,
        timestamp: new Date().toISOString()
    });
    
    // Update title if it's still the default
    if (currentSession.messages.length === 2) {
        currentSession.title = generateChatTitle(userMessage);
    }
    
    // Keep only last 20 sessions to avoid storage bloat
    if (chatSessions.length > 20) {
        chatSessions = chatSessions.slice(0, 20);
    }
    
    saveChatHistory();
    renderChatHistory();
}

function generateChatTitle(firstMessage) {
    if (!firstMessage) return 'New Chat';
    const title = firstMessage.substring(0, 40);
    return title.length < firstMessage.length ? title + '...' : title;
}

function renderChatHistory() {
    const container = document.getElementById('historyItemsContainer');
    if (!container) return;
    
    // Filter out current session from history list
    const historySessions = chatSessions.filter(s => s.id !== currentChatSessionId);
    
    if (historySessions.length === 0) {
        container.innerHTML = '<p class="empty-state" style="padding: 1rem; text-align: center; color: var(--textSecondary);">No previous chats</p>';
        return;
    }
    
    container.innerHTML = historySessions.map(session => {
        const time = formatTime(session.timestamp);
        const sessionId = session.id;
        return `
            <div class="history-item" data-session-id="${sessionId}">
                <div class="history-content" onclick="loadChatSession('${sessionId}')">
                    <div class="history-title">${escapeHtml(session.title)}</div>
                    <div class="history-time">${time}</div>
                </div>
                <button class="history-delete-btn" onclick="event.stopPropagation(); deleteChatSession('${sessionId}')" title="Delete chat">🗑️</button>
            </div>
        `;
    }).join('');
}

function formatTime(timestamp) {
    const date = new Date(timestamp);
    const now = new Date();
    const diffMs = now - date;
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);
    
    if (diffMins < 1) return 'Just now';
    if (diffMins < 60) return `${diffMins}m ago`;
    if (diffHours < 24) return `${diffHours}h ago`;
    if (diffDays < 7) return `${diffDays}d ago`;
    return date.toLocaleDateString();
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function loadChatSession(sessionId) {
    const session = chatSessions.find(s => s.id === sessionId);
    if (!session) return;
    
    currentChatSessionId = sessionId;
    currentSessionId = session.id;
    
    // Clear current chat
    const chatMessages = document.getElementById('chatMessages');
    chatMessages.innerHTML = '';
    
    // Render session messages
    session.messages.forEach(msg => {
        addMessage(msg.role, msg.content);
    });
    
    // Update document filter if session had a specific document
    if (session.document && session.document !== 'all') {
        updateDocumentFilter(session.document);
    } else {
        updateDocumentFilter('all');
    }
    
    // Update active state
    document.querySelectorAll('.history-item').forEach(item => {
        item.classList.remove('active');
        if (item.getAttribute('data-session-id') === sessionId) {
            item.classList.add('active');
        }
    });
    
    renderChatHistory();
    scrollToBottom();
    showSuccess('Chat session loaded');
}

function toggleChatHistory() {
    const historyList = document.getElementById('chatHistoryList');
    const toggleBtn = document.getElementById('chatHistoryToggle');
    
    if (historyList.style.display === 'none') {
        historyList.style.display = 'block';
        toggleBtn.textContent = '▼';
    } else {
        historyList.style.display = 'none';
        toggleBtn.textContent = '▶';
    }
}

function toggleDocuments() {
    const docsList = document.getElementById('documentsList');
    const toggleBtn = document.getElementById('documentsToggle');
    
    if (docsList.style.display === 'none') {
        docsList.style.display = 'block';
        toggleBtn.textContent = '▼';
    } else {
        docsList.style.display = 'none';
        toggleBtn.textContent = '▶';
    }
}

function deleteChatSession(sessionId) {
    if (!confirm('Delete this chat session? This action cannot be undone.')) {
        return;
    }
    
    // Remove session from array
    chatSessions = chatSessions.filter(s => s.id !== sessionId);
    
    // If deleting the currently loaded session, clear the chat
    if (currentChatSessionId === sessionId) {
        currentChatSessionId = null;
        currentSessionId = 'default-' + Date.now();
        
        // Clear chat messages and show welcome
        const chatMessages = document.getElementById('chatMessages');
        chatMessages.innerHTML = `
            <div class="welcome-message">
                <div class="message ai-message">
                    <div class="message-avatar">🤖</div>
                    <div class="message-content">
                        <h3>Welcome to BookBuddy! 📚✨</h3>
                        <p>Hi there! I'm BookBuddy, powered by Ollama AI. Ready to explore your documents?</p>
                        <p><strong>What I can help you with:</strong></p>
                        <ul>
                            <li>Answer questions about your documents</li>
                            <li>Summarize key points and sections</li>
                            <li>Find specific information quickly</li>
                            <li>Explain complex concepts simply</li>
                            <li>Discover connections and insights</li>
                        </ul>
                        <p><strong>Get started:</strong> Upload a document using the sidebar, and let's dive in!</p>
                    </div>
                </div>
            </div>
        `;
        
        // Update active state
        document.querySelectorAll('.history-item').forEach(item => {
            item.classList.remove('active');
        });
        const currentItem = document.getElementById('currentChatItem');
        if (currentItem) {
            currentItem.classList.add('active');
        }
    }
    
    // Save updated history
    saveChatHistory();
    
    // Re-render history list
    renderChatHistory();
    
    showSuccess('Chat session deleted');
}

function getSelectedDocument() {
    const selector = document.getElementById('documentFilter');
    return selector ? selector.value : 'all';
}

function updateDocumentFilter(selectedDoc = null) {
    const selector = document.getElementById('documentFilter');
    if (!selector) return;
    
    if (selectedDoc !== null) {
        selector.value = selectedDoc;
    }
    
    // Show selector only if there are documents
    const selectorContainer = document.getElementById('documentSelector');
    if (documents.length > 0) {
        selectorContainer.style.display = 'block';
    }
}

function populateDocumentFilter() {
    const selector = document.getElementById('documentFilter');
    if (!selector) return;
    
    // Clear existing options except "All Documents"
    selector.innerHTML = '<option value="all">All Documents</option>';
    
    // Add document options
    documents.forEach(doc => {
        const option = document.createElement('option');
        option.value = doc.name;
        option.textContent = doc.name;
        selector.appendChild(option);
    });
    
    // Show selector if documents exist
    updateDocumentFilter();
}

// Initialize app
document.addEventListener('DOMContentLoaded', () => {
    initializeApp();
});

async function initializeApp() {
    setupEventListeners();
    
    // Load chat history
    loadChatHistory();
    renderChatHistory();
    
    // Initialize current chat session
    currentChatSessionId = 'chat_' + Date.now();
    
    // Initialize insights panel state
    const insightsPanel = document.getElementById('insightsPanel');
    const toggleBtn = document.getElementById('insightsToggleBtn');
    if (insightsPanel && toggleBtn) {
        insightsPanel.style.display = 'flex';
        toggleBtn.classList.add('active');
    }
    
    await checkOllamaStatus();
    await loadDocuments();
    await loadInsights();
    
    // Check status every 10 seconds
    setInterval(checkOllamaStatus, 10000);
}

function setupEventListeners() {
    // File upload
    const uploadZone = document.getElementById('uploadZone');
    const fileInput = document.getElementById('fileInput');
    
    if (!uploadZone || !fileInput) {
        console.error('Upload elements not found:', { uploadZone: !!uploadZone, fileInput: !!fileInput });
        return;
    }
    
    console.log('Setting up upload event listeners');
    
    // Make upload zone clickable - ensure it opens file browser
    uploadZone.addEventListener('click', function(e) {
        // Don't prevent default - we want the click to work
        e.stopPropagation();
        console.log('Upload zone clicked, opening file browser');
        
        // Directly trigger file input click
        if (fileInput) {
            try {
                fileInput.click();
                console.log('File input clicked successfully');
            } catch (err) {
                console.error('Error clicking file input:', err);
                showError('Failed to open file browser. Please try again.');
            }
        } else {
            console.error('File input element not found');
            showError('File upload not available. Please refresh the page.');
        }
    }, true); // Use capture phase to ensure it fires first
    
    fileInput.addEventListener('change', (e) => {
        console.log('File input change event fired');
        handleFileUpload(e);
        // Reset file input to allow selecting the same file again
        e.target.value = '';
    });
    
    // Drag and drop
    uploadZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadZone.classList.add('drag-over');
    });
    
    uploadZone.addEventListener('dragleave', () => {
        uploadZone.classList.remove('drag-over');
    });
    
    uploadZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        uploadZone.classList.remove('drag-over');
        const files = e.dataTransfer.files;
        console.log('Files dropped:', files.length);
        if (files && files.length > 0) {
            handleFiles(files);
        }
    });
    
    // Chat input
    const chatInput = document.getElementById('chatInput');
    const sendButton = document.getElementById('sendButton');
    
    chatInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });
    
    chatInput.addEventListener('input', () => {
        autoResizeTextarea(chatInput);
    });
    
    sendButton.addEventListener('click', sendMessage);
    
    // Sidebar toggle
    const sidebarToggle = document.getElementById('sidebarToggle');
    sidebarToggle.addEventListener('click', toggleSidebar);
    
    // New Chat button
    const newChatBtn = document.getElementById('newChatBtn');
    if (newChatBtn) {
        newChatBtn.addEventListener('click', createNewChat);
    }
    
    // Documents button
    const documentsBtn = document.getElementById('documentsBtn');
    if (documentsBtn) {
        console.log('Documents button found, attaching event listener');
        documentsBtn.addEventListener('click', (e) => {
            e.preventDefault();
            e.stopPropagation();
            console.log('Documents button clicked');
            showDocumentsModal();
        });
    } else {
        console.error('Documents button not found');
    }
    
    // Insights toggle (both buttons)
    const insightsToggle = document.getElementById('insightsToggle');
    const insightsToggleBtn = document.getElementById('insightsToggleBtn');
    
    if (insightsToggle) {
        insightsToggle.addEventListener('click', toggleInsights);
    }
    
    if (insightsToggleBtn) {
        insightsToggleBtn.addEventListener('click', toggleInsights);
    }
}

async function checkOllamaStatus() {
    try {
        const response = await fetch(`${API_BASE}/api/ollama/status`);
        const status = await response.json();
        
        const statusIndicator = document.getElementById('statusIndicator');
        const statusIcon = statusIndicator.querySelector('.status-icon');
        const statusText = statusIndicator.querySelector('.status-text');
        
        if (status.connected && status.model_available) {
            statusIndicator.className = 'status-indicator connected';
            statusIcon.textContent = '✅';
            statusText.textContent = `Ollama Connected - ${status.model} active`;
        } else {
            statusIndicator.className = 'status-indicator disconnected';
            statusIcon.textContent = '❌';
            statusText.textContent = 'Ollama Disconnected';
            if (status.error) {
                statusText.textContent += `: ${status.error}`;
            }
        }
    } catch (error) {
        console.error('Error checking Ollama status:', error);
        const statusIndicator = document.getElementById('statusIndicator');
        statusIndicator.className = 'status-indicator disconnected';
        statusIndicator.querySelector('.status-icon').textContent = '❌';
        statusIndicator.querySelector('.status-text').textContent = 'Ollama Disconnected';
    }
}

async function loadDocuments() {
    try {
        const response = await fetch(`${API_BASE}/api/documents`);
        const data = await response.json();
        documents = data.documents || [];
        renderDocuments();
        populateDocumentFilter(); // Update document selector
    } catch (error) {
        console.error('Error loading documents:', error);
    }
}

function renderDocuments() {
    const documentsList = document.getElementById('documentsList');
    
    if (documents.length === 0) {
        documentsList.innerHTML = '<p class="empty-state">No documents uploaded yet</p>';
        return;
    }
    
    documentsList.innerHTML = documents.map(doc => `
        <div class="document-item">
            <span>📄 ${doc.name}</span>
            <button class="delete-btn" onclick="deleteDocument('${doc.name}')" title="Delete">🗑️</button>
        </div>
    `).join('');
}

async function handleFileUpload(e) {
    console.log('handleFileUpload called, files:', e.target.files);
    const files = e.target.files;
    if (!files || files.length === 0) {
        console.warn('No files selected');
        return;
    }
    handleFiles(files);
}

async function handleFiles(files) {
    console.log('handleFiles called with', files.length, 'file(s)');
    if (files.length === 0) {
        console.warn('No files in handleFiles');
        return;
    }
    for (const file of files) {
        await uploadFile(file);
    }
}

async function uploadFile(file) {
    console.log('uploadFile called with file:', file?.name, 'size:', file?.size);
    
    // Validate file
    if (!file || !file.name) {
        console.error('Invalid file:', file);
        showError('Invalid file. Please try again.');
        return;
    }
    
    const maxSize = 50 * 1024 * 1024; // 50MB
    if (file.size > maxSize) {
        console.error('File too large:', file.size);
        showError('File too large. Maximum size is 50MB.');
        return;
    }
    
    if (file.size === 0) {
        console.error('File is empty');
        showError('File is empty. Please select a valid file.');
        return;
    }
    
    const allowedTypes = ['.pdf', '.txt', '.docx'];
    const fileExt = '.' + file.name.split('.').pop().toLowerCase();
    if (!allowedTypes.includes(fileExt)) {
        console.error('Invalid file type:', fileExt);
        showError('File format not supported. Please use PDF, TXT, or DOCX.');
        return;
    }
    
    // Show progress
    const uploadZone = document.getElementById('uploadZone');
    const uploadProgress = document.getElementById('uploadProgress');
    const progressFill = document.getElementById('progressFill');
    const progressText = document.getElementById('progressText');
    
    if (!uploadProgress || !progressFill || !progressText) {
        console.error('Upload progress elements not found');
        showError('Upload UI not found. Please refresh the page.');
        return;
    }
    
    uploadProgress.style.display = 'block';
    progressText.textContent = `Uploading ${file.name}...`;
    
    try {
        const formData = new FormData();
        formData.append('file', file);
        
        console.log('Sending upload request to /api/upload');
        const response = await fetch(`${API_BASE}/api/upload`, {
            method: 'POST',
            body: formData
        });
        
        console.log('Upload response status:', response.status);
        
        let data;
        try {
            const responseText = await response.text();
            console.log('Upload response text:', responseText);
            data = JSON.parse(responseText);
        } catch (e) {
            console.error('Failed to parse response:', e);
            throw new Error('Failed to parse server response');
        }
        
        if (response.ok && data.success) {
            console.log('Upload successful:', data);
            progressFill.style.width = '100%';
            progressText.textContent = 'Upload complete!';
            
            // Confetti animation
            setTimeout(async () => {
                uploadProgress.style.display = 'none';
                progressFill.style.width = '0%';
                await loadDocuments();
                await loadInsights();
                showSuccess('Document uploaded successfully!');
            }, 1000);
        } else {
            console.error('Upload failed:', data);
            throw new Error(data.error || 'Upload failed');
        }
    } catch (error) {
        console.error('Upload error:', error);
        uploadProgress.style.display = 'none';
        progressFill.style.width = '0%';
        showError(error.message || 'Failed to upload document.');
    }
}

async function deleteDocument(filename) {
    if (!confirm(`Delete ${filename}?`)) return;
    
    try {
        const response = await fetch(`${API_BASE}/api/documents/${filename}`, {
            method: 'DELETE'
        });
        
        if (response.ok) {
            await loadDocuments();
            await loadInsights();
            
            // Update document selector
            populateDocumentFilter();
            
            // If deleted document was selected, reset to "all"
            const selector = document.getElementById('documentFilter');
            if (selector && selector.value === filename) {
                updateDocumentFilter('all');
            }
            
            showSuccess('Document deleted');
        } else {
            throw new Error('Failed to delete document');
        }
    } catch (error) {
        showError(error.message);
    }
}

async function sendMessage() {
    const chatInput = document.getElementById('chatInput');
    const message = chatInput.value.trim();
    
    if (!message) return;
    
    // Clear input
    chatInput.value = '';
    autoResizeTextarea(chatInput);
    
    // Add user message to chat
    addMessage('user', message);
    
    // Show thinking indicator
    const thinkingId = addThinkingIndicator();
    
    try {
        // Get selected document filter
        const selectedDocument = getSelectedDocument();
        
        // Use streaming endpoint
        const response = await fetch(`${API_BASE}/api/chat/stream`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                message: message,
                session_id: currentSessionId,
                document: selectedDocument !== 'all' ? selectedDocument : null
            })
        });
        
        if (!response.ok) {
            throw new Error('Failed to get response');
        }
        
        // Stream response
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let fullResponse = '';
        let messageId = addMessage('ai', '');
        let hasReceivedData = false;
        let buffer = '';
        
        console.log('Starting to read response stream');
        
        try {
            while (true) {
                const { done, value } = await reader.read();
                if (done) {
                    console.log('Stream reading done, final buffer:', buffer);
                    break;
                }
                
                if (value) {
                    hasReceivedData = true;
                    // Decode chunk and append to buffer
                    buffer += decoder.decode(value, { stream: true });
                    
                    // Process complete lines from buffer
                    const lines = buffer.split('\n');
                    buffer = lines.pop() || ''; // Keep incomplete line in buffer
                    
                    for (const line of lines) {
                        if (line.trim() === '') continue;
                        
                        if (line.startsWith('data: ')) {
                            try {
                                const jsonStr = line.slice(6).trim();
                                if (!jsonStr || jsonStr === '') continue;
                                
                                const data = JSON.parse(jsonStr);
                                
                                if (data.error) {
                                    console.error('Server error:', data.error);
                                    // Format error message for display (preserve newlines)
                                    const errorMsg = data.error.replace(/\n/g, '<br>');
                                    throw new Error(errorMsg);
                                }
                                
                                // Handle status messages
                                if (data.status) {
                                    console.log('Status:', data.message || data.status);
                                    // Optionally show status to user
                                    if (data.message && !fullResponse) {
                                        updateMessage(messageId, data.message);
                                    }
                                }
                                
                                if (data.chunk !== undefined && data.chunk !== null) {
                                    fullResponse += data.chunk;
                                    updateMessage(messageId, fullResponse);
                                    console.log('Received chunk, total length:', fullResponse.length);
                                }
                                
                                if (data.done) {
                                    console.log('Stream complete signal received');
                                    break;
                                }
                            } catch (e) {
                                if (e instanceof SyntaxError) {
                                    console.warn('JSON parse error:', e.message, 'Line:', line);
                                } else {
                                    throw e; // Re-throw non-JSON errors
                                }
                            }
                        }
                    }
                }
            }
            
            // Process any remaining buffer
            if (buffer.trim()) {
                console.log('Processing remaining buffer:', buffer);
            }
            
            // Remove thinking indicator once done
            removeThinkingIndicator(thinkingId);
            
            // Final update
            if (fullResponse) {
                updateMessage(messageId, fullResponse);
                console.log('Final response length:', fullResponse.length);
                
                // Save to chat history
                saveChatMessage(message, fullResponse);
            } else if (hasReceivedData) {
                updateMessage(messageId, 'Response received but empty. Please try again.');
                console.warn('Response stream completed but no content received');
            } else {
                throw new Error('No data received from server. Is Ollama running?');
            }
        } catch (error) {
            console.error('Error streaming response:', error);
            removeThinkingIndicator(thinkingId);
            updateMessage(messageId, 'Error: ' + (error.message || 'Failed to get response from Ollama'));
            showError(error.message || 'Failed to get response from Ollama. Please check if Ollama is running.');
        }
        
    } catch (error) {
        console.error('Error in sendMessage:', error);
        removeThinkingIndicator(thinkingId);
        showError(error.message || 'Failed to get response from Ollama');
    }
}

function addMessage(role, content) {
    const chatMessages = document.getElementById('chatMessages');
    const welcomeMessage = chatMessages.querySelector('.welcome-message');
    if (welcomeMessage) {
        welcomeMessage.remove();
    }
    
    const messageId = 'msg-' + Date.now();
    const messageDiv = document.createElement('div');
    messageDiv.id = messageId;
    messageDiv.className = `message ${role}-message`;
    
    const avatar = role === 'user' ? '👤' : '🤖';
    const messageClass = role === 'user' ? 'user-message' : 'ai-message';
    
    messageDiv.innerHTML = `
        <div class="message-avatar">${avatar}</div>
        <div class="message-content ${messageClass}">${formatMessage(content)}</div>
    `;
    
    chatMessages.appendChild(messageDiv);
    scrollToBottom();
    
    return messageId;
}

function updateMessage(messageId, content) {
    const messageDiv = document.getElementById(messageId);
    if (messageDiv) {
        const contentDiv = messageDiv.querySelector('.message-content');
        contentDiv.innerHTML = formatMessage(content);
        scrollToBottom();
    }
}

function addThinkingIndicator() {
    const chatMessages = document.getElementById('chatMessages');
    const thinkingId = 'thinking-' + Date.now();
    const thinkingDiv = document.createElement('div');
    thinkingDiv.id = thinkingId;
    thinkingDiv.className = 'message ai-message';
    thinkingDiv.innerHTML = `
        <div class="message-avatar">🤖</div>
        <div class="message-content ai-message">
            <div class="typing-indicator">
                <span></span><span></span><span></span>
            </div>
            Your Buddy is thinking...
        </div>
    `;
    
    chatMessages.appendChild(thinkingDiv);
    scrollToBottom();
    
    return thinkingId;
}

function removeThinkingIndicator(thinkingId) {
    const thinkingDiv = document.getElementById(thinkingId);
    if (thinkingDiv) {
        thinkingDiv.remove();
    }
}

function formatMessage(content) {
    // Simple markdown-like formatting
    return content
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/\*(.*?)\*/g, '<em>$1</em>')
        .replace(/\n/g, '<br>');
}

function scrollToBottom() {
    const chatMessages = document.getElementById('chatMessages');
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function autoResizeTextarea(textarea) {
    textarea.style.height = 'auto';
    textarea.style.height = Math.min(textarea.scrollHeight, 150) + 'px';
}

function toggleSidebar() {
    const sidebar = document.getElementById('sidebar');
    sidebar.classList.toggle('collapsed');
}

function toggleInsights() {
    const insightsPanel = document.getElementById('insightsPanel');
    const toggleBtn = document.getElementById('insightsToggleBtn');
    
    if (insightsPanel.style.display === 'none' || !insightsPanel.style.display) {
        insightsPanel.style.display = 'flex';
        if (toggleBtn) toggleBtn.classList.add('active');
    } else {
        insightsPanel.style.display = 'none';
        if (toggleBtn) toggleBtn.classList.remove('active');
    }
}

async function loadInsights() {
    try {
        const response = await fetch(`${API_BASE}/api/insights`);
        if (!response.ok) {
            if (response.status === 400) {
                // No documents
                return;
            }
            throw new Error('Failed to load insights');
        }
        
        insights = await response.json();
        renderInsights();
    } catch (error) {
        console.error('Error loading insights:', error);
    }
}

function renderInsights() {
    if (!insights) return;
    
    // Update metrics - ensure we have valid numbers
    const chunks = insights.stats?.total_chunks ?? 0;
    const pages = insights.stats?.total_pages ?? 0;
    
    document.getElementById('chunkCount').textContent = chunks;
    document.getElementById('pageCount').textContent = pages;
    
    // Render topics
    const topicsList = document.getElementById('topicsList');
    if (insights.topics && insights.topics.length > 0) {
        topicsList.innerHTML = insights.topics.map(topic => `
            <div class="topic-item">
                ${topic.name} (${topic.count} mentions)
            </div>
        `).join('');
    } else {
        topicsList.innerHTML = '<p class="empty-state">No topics found</p>';
    }
    
    // Render suggestions
    const suggestionsList = document.getElementById('suggestionsList');
    if (insights.suggested_questions && insights.suggested_questions.length > 0) {
        suggestionsList.innerHTML = insights.suggested_questions.map((question, idx) => `
            <div class="suggestion-item" onclick="askSuggestion('${question.replace(/'/g, "\\'")}')">
                ${idx + 1}. ${question}
            </div>
        `).join('');
    } else {
        suggestionsList.innerHTML = '<p class="empty-state">No suggestions available</p>';
    }
}

function askSuggestion(question) {
    document.getElementById('chatInput').value = question;
    sendMessage();
}

async function summarizeDocuments() {
    const chatInput = document.getElementById('chatInput');
    const message = "Please summarize the uploaded documents. Provide key points, main topics, and important insights.";
    
    // Set the message and send
    chatInput.value = message;
    await sendMessage();
}

function showError(message) {
    // Simple error notification
    const notification = document.createElement('div');
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        background: var(--error);
        color: white;
        padding: 16px 24px;
        border-radius: 8px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.15);
        z-index: 10000;
        animation: fadeInUp 0.3s ease;
    `;
    notification.textContent = message;
    document.body.appendChild(notification);
    
    setTimeout(() => {
        notification.remove();
    }, 5000);
}

function showSuccess(message) {
    const notification = document.createElement('div');
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        background: var(--success);
        color: white;
        padding: 16px 24px;
        border-radius: 8px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.15);
        z-index: 10000;
        animation: fadeInUp 0.3s ease;
    `;
    notification.textContent = message;
    document.body.appendChild(notification);
    
    setTimeout(() => {
        notification.remove();
    }, 3000);
}

function createNewChat() {
    // Save current session if it has messages
    const chatMessages = document.getElementById('chatMessages');
    const messages = chatMessages.querySelectorAll('.message');
    if (messages.length > 0 && currentChatSessionId) {
        // Current session is already saved, just create new one
        console.log('Creating new chat session');
    }
    
    // Create new session ID
    currentSessionId = 'default-' + Date.now();
    currentChatSessionId = 'chat_' + Date.now();
    
    // Update active history item
    document.querySelectorAll('.history-item').forEach(item => {
        item.classList.remove('active');
    });
    const currentItem = document.getElementById('currentChatItem');
    if (currentItem) {
        currentItem.classList.add('active');
    }
    
    // Reset document filter
    updateDocumentFilter('all');
    
    // Clear chat messages
    chatMessages.innerHTML = `
        <div class="welcome-message">
            <div class="message ai-message">
                <div class="message-avatar">🤖</div>
                <div class="message-content">
                    <h3>Welcome to BookBuddy! 📚✨</h3>
                    <p>Hi there! I'm BookBuddy, powered by Ollama AI. Ready to explore your documents?</p>
                    <p><strong>What I can help you with:</strong></p>
                    <ul>
                        <li>Answer questions about your documents</li>
                        <li>Summarize key points and sections</li>
                        <li>Find specific information quickly</li>
                        <li>Explain complex concepts simply</li>
                        <li>Discover connections and insights</li>
                    </ul>
                    <p><strong>Get started:</strong> Upload a document using the sidebar, and let's dive in!</p>
                </div>
            </div>
        </div>
    `;
    
    showSuccess('New chat started! All uploaded documents are still available.');
}

function showDocumentsModal() {
    console.log('showDocumentsModal called - opening file browser');
    
    // First, ensure sidebar is open
    const sidebar = document.getElementById('sidebar');
    if (sidebar && sidebar.classList.contains('collapsed')) {
        sidebar.classList.remove('collapsed');
    }
    
    // Directly trigger the file input to open file browser
    const fileInput = document.getElementById('fileInput');
    if (fileInput) {
        console.log('Opening file browser directly');
        try {
            fileInput.click();
            console.log('File browser opened successfully');
        } catch (err) {
            console.error('Error opening file browser:', err);
            showError('Failed to open file browser. Please try clicking the upload zone instead.');
        }
        return;
    }
    
    // Fallback: Show documents in sidebar (shouldn't reach here if file input exists)
    if (!sidebar) {
        console.error('Sidebar element not found');
        showError('File upload not available. Please refresh the page.');
        return;
    }
    
    // Open sidebar if it's collapsed
    if (sidebar.classList.contains('collapsed')) {
        console.log('Opening collapsed sidebar');
        sidebar.classList.remove('collapsed');
    }
    
    // Wait for sidebar to be visible before scrolling
    setTimeout(() => {
        // Find the documents section more specifically
        // Look for the section containing "Recent Documents" or the documentsList
        const documentsList = document.getElementById('documentsList');
        let documentsSection = null;
        
        if (documentsList) {
            documentsSection = documentsList.closest('.sidebar-section');
        } else {
            // Fallback: find section with "Recent Documents" heading
            const sections = document.querySelectorAll('.sidebar-section');
            sections.forEach(section => {
                const heading = section.querySelector('h3');
                if (heading && heading.textContent.includes('Documents')) {
                    documentsSection = section;
                }
            });
        }
        
        if (documentsSection) {
            console.log('Scrolling to documents section');
            
            // Calculate the position to scroll to within the sidebar
            const sidebarRect = sidebar.getBoundingClientRect();
            const sectionRect = documentsSection.getBoundingClientRect();
            const scrollTop = sidebar.scrollTop;
            const sectionTop = sectionRect.top - sidebarRect.top + scrollTop;
            
            // Smooth scroll to the documents section
            sidebar.scrollTo({
                top: sectionTop - 20, // Offset by 20px for spacing
                behavior: 'smooth'
            });
            
            // Highlight the documents section briefly
            documentsSection.style.transition = 'background-color 0.3s ease';
            documentsSection.style.backgroundColor = 'var(--hover, rgba(255,255,255,0.05))';
            setTimeout(() => {
                documentsSection.style.backgroundColor = '';
            }, 2000);
        } else {
            console.warn('Documents section not found');
            // Fallback: just scroll sidebar to top
            sidebar.scrollTo({ top: 0, behavior: 'smooth' });
        }
    }, 100); // Small delay to ensure sidebar animation starts
}

