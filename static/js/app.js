// 前端JavaScript - 处理所有交互逻辑

let currentTaskId = null;
let wsConnection = null;
let siteCategories = [];

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    loadTaskHistory();
    setupFormSubmit();
    loadRepositories();  // 加载仓库列表
});

// 设置表单提交
function setupFormSubmit() {
    document.getElementById('configForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        await submitTask();
    });
}

// 验证GitHub配置
async function validateConfig() {
    const statusEl = document.getElementById('validationStatus');
    statusEl.innerHTML = '<span class="loading"></span> 验证中...';

    const config = {
        token: document.getElementById('githubToken').value,
        repo: document.getElementById('githubRepo').value,
        email: document.getElementById('githubEmail').value,
        branch: document.getElementById('githubBranch').value
    };

    try {
        const response = await fetch('/api/validate/github', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(config)
        });

        const data = await response.json();

        console.log('验证响应:', data);

        if (response.ok && data.valid) {
            statusEl.innerHTML = '✅ 验证成功';
            displaySiteInfo(data);

            // 自动调用AI推荐
            await getAIRecommendations();
        } else {
            statusEl.innerHTML = '❌ 验证失败';

            // 显示详细错误信息
            let errorMsg = '配置验证失败';
            if (data.detail) {
                errorMsg = data.detail;
            }

            console.error('验证失败详情:', data);
            alert('验证失败: ' + errorMsg);
        }
    } catch (error) {
        statusEl.innerHTML = '❌ 验证失败';
        console.error('验证失败:', error);
        alert('验证失败: ' + error.message);
    }
}

// AI智能推荐文章源（系统自动处理，无需前端显示）
async function getAIRecommendations() {
    try {
        console.log('AI源分析已自动完成，系统将自动管理文章源');
    } catch (error) {
        console.error('AI推荐失败:', error);
    }
}

// 显示网站信息
function displaySiteInfo(data) {
    const siteInfoEl = document.getElementById('siteInfo');
    const contentEl = document.getElementById('siteInfoContent');

    siteCategories = data.site_config.categories || [];

    // 如果自动检测了分支，显示并填入
    let branchInfo = '';
    if (data.detected_branch) {
        document.getElementById('githubBranch').value = data.detected_branch;
        branchInfo = `<div class="flex items-center gap-2 text-xs">
            <svg class="w-4 h-4 text-accent-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/>
            </svg>
            <span>检测到分支: ${data.detected_branch}</span>
        </div>`;
    }

    contentEl.innerHTML = `
        <div class="space-y-2">
            <div class="flex items-center gap-2">
                <svg class="w-5 h-5 text-accent-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10"/>
                </svg>
                <span class="font-mono font-medium">${data.repo_info.full_name}</span>
            </div>
            <div class="flex items-center gap-2">
                <svg class="w-5 h-5 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/>
                </svg>
                <span>${data.site_config.name}</span>
            </div>
            <div class="flex items-center gap-2">
                <svg class="w-5 h-5 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M7 7h.01M7 3h5c.512 0 1.024.195 1.414.586l7 7a2 2 0 010 2.828l-7 7a2 2 0 01-2.828 0l-7-7A1.994 1.994 0 013 12V7a4 4 0 014-4z"/>
                </svg>
                <span>${data.site_config.categories.length} 个分类</span>
            </div>
            ${branchInfo}
        </div>
    `;

    siteInfoEl.classList.remove('hidden');

    // 显示采集频率选择器
    document.getElementById('frequencySection').classList.remove('hidden');

    // 新UI不需要显示详细的文章源配置
    // displayArticleSources(); // 已移除
}

// 提交任务（新UI简化版 - 自动模式）
async function submitTask() {
    // 新UI中，表单提交实际上是启用自动采集
    // 重定向到自动采集功能
    event.preventDefault();
    await enableAutoCollection();
}

// 更新任务状态
function updateTaskStatus(status) {
    // 更新进度条
    const progress = status.progress || 0;
    document.getElementById('progressBar').style.width = `${progress}%`;
    document.getElementById('progressText').textContent = `${progress}%`;

    // 添加进度动画
    if (status.status === 'running') {
        document.getElementById('progressBar').classList.add('progress-animated');
    } else {
        document.getElementById('progressBar').classList.remove('progress-animated');
    }

    // 更新消息
    document.getElementById('messageText').textContent = status.message || '暂无消息';

    // 更新状态颜色
    const messageEl = document.getElementById('statusMessage');
    messageEl.className = 'p-3 rounded-md border';

    if (status.status === 'running') {
        messageEl.classList.add('bg-blue-50', 'border-blue-200');
        document.getElementById('messageText').className = 'text-blue-800';
    } else if (status.status === 'completed') {
        messageEl.classList.add('bg-green-50', 'border-green-200');
        document.getElementById('messageText').className = 'text-green-800';
    } else if (status.status === 'failed') {
        messageEl.classList.add('bg-red-50', 'border-red-200');
        document.getElementById('messageText').className = 'text-red-800';
    }

    // 添加日志
    if (status.message) {
        addLog(`[${status.status.toUpperCase()}] ${status.message}`, status.status);
    }
}

// 添加日志
function addLog(message, level = 'info') {
    const logOutput = document.getElementById('logOutput');
    const timestamp = new Date().toLocaleTimeString();

    const entry = document.createElement('div');
    entry.className = `log-entry log-${level}`;
    entry.textContent = `[${timestamp}] ${message}`;

    logOutput.appendChild(entry);
    logOutput.scrollTop = logOutput.scrollHeight;
}

// 加载任务历史
async function loadTaskHistory() {
    const historyEl = document.getElementById('taskHistory');

    try {
        const response = await fetch('/api/tasks');
        const data = await response.json();

        if (data.tasks.length === 0) {
            historyEl.innerHTML = '<p class="text-gray-500">暂无历史任务</p>';
            return;
        }

        historyEl.innerHTML = data.tasks.map(task => `
            <div class="task-card p-4 bg-gray-50 rounded-md border mb-3 fade-in">
                <div class="flex justify-between items-start">
                    <div>
                        <p class="font-semibold text-gray-800">任务: ${task.task_id}</p>
                        <p class="text-sm text-gray-600">仓库: ${task.github_config?.repo || 'N/A'}</p>
                        <p class="text-sm text-gray-500">创建时间: ${new Date(task.created_at).toLocaleString()}</p>
                    </div>
                    <span class="status-badge status-${task.status}">${task.status}</span>
                </div>
                ${task.message ? `<p class="mt-2 text-sm text-gray-700">${task.message}</p>` : ''}
                <div class="mt-2">
                    <button onclick="deleteTask('${task.task_id}')" class="text-sm text-red-500 hover:text-red-700">
                        🗑️ 删除
                    </button>
                </div>
            </div>
        `).join('');

    } catch (error) {
        console.error('加载任务历史失败:', error);
        historyEl.innerHTML = '<p class="text-red-500">加载失败</p>';
    }
}

// 删除任务
async function deleteTask(taskId) {
    if (!confirm('确定要删除这个任务记录吗？')) {
        return;
    }

    try {
        const response = await fetch(`/api/tasks/${taskId}`, {
            method: 'DELETE'
        });

        if (response.ok) {
            alert('任务删除成功');
            loadTaskHistory();
        } else {
            alert('删除失败');
        }
    } catch (error) {
        console.error('删除任务失败:', error);
        alert('删除失败: ' + error.message);
    }
}

// 重置表单
function resetForm() {
    document.getElementById('configForm').reset();
    document.getElementById('siteInfo').classList.add('hidden');
    // articleSourcesSection 已在新UI中移除
    document.getElementById('taskSection').classList.add('hidden');
    document.getElementById('validationStatus').innerHTML = '';

    if (wsConnection) {
        wsConnection.close();
        wsConnection = null;
    }

    currentTaskId = null;
    siteCategories = [];
}

// 启用自动采集
async function enableAutoCollection() {
    const btn = document.getElementById('autoCollectionBtn');

    // 获取配置
    const config = {
        token: document.getElementById('githubToken').value,
        repo: document.getElementById('githubRepo').value,
        email: document.getElementById('githubEmail').value,
        branch: document.getElementById('githubBranch').value
    };

    // 获取选择的采集频率
    const frequencyEl = document.querySelector('input[name="frequency"]:checked');
    const frequency = frequencyEl ? frequencyEl.value : 'medium';

    // 频率显示名称
    const frequencyNames = {
        'high': '🔥 高频模式（每6小时，每日60篇）',
        'medium': '⚡ 中频模式（每12小时，每日30篇）',
        'low': '🌱 低频模式（每天15篇）',
        'manual': '🎯 手动模式（仅手动触发）'
    };

    // 验证必填字段
    if (!config.token || !config.repo || !config.email) {
        alert('请先填写GitHub Token、仓库地址和邮箱');
        return;
    }

    // 确认对话框
    const confirmed = confirm(
        `🕒 即将启用自动采集！\n\n` +
        `仓库: ${config.repo}\n` +
        `采集频率: ${frequencyNames[frequency]}\n\n` +
        `✅ 采集策略：\n` +
        `• AI自动发现文章源\n` +
        `• 智能轮换避免重复\n` +
        `• 定时批量推送到GitHub\n` +
        `• 达到2000篇后自动降频\n\n` +
        `确认启用吗？`
    );

    if (!confirmed) return;

    // 禁用按钮，显示加载状态
    btn.disabled = true;
    btn.innerHTML = '<span class="loading"></span> 注册中...';

    try {
        const response = await fetch('/api/scheduler/register', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                ...config,
                frequency: frequency
            })
        });

        const result = await response.json();

        if (response.ok && result.success) {
            alert(`✅ ${result.message}\n\n采集频率: ${frequencyNames[frequency]}`);

            // 重置表单
            document.getElementById('configForm').reset();
            document.getElementById('siteInfo').classList.add('hidden');
            // articleSourcesSection 已在新UI中移除
            document.getElementById('frequencySection').classList.add('hidden');
            document.getElementById('validationStatus').innerHTML = '';

            // 更新按钮状态
            btn.disabled = false;
            btn.innerHTML = '🕒 启用自动采集（每天自动运行）';

            // 重新加载仓库列表
            await loadRepositories();
        } else {
            alert('启用自动采集失败: ' + (result.detail || result.message));
            btn.disabled = false;
            btn.innerHTML = '🕒 启用自动采集（每天自动运行）';
        }
    } catch (error) {
        console.error('启用自动采集失败:', error);
        alert('启用自动采集失败: ' + error.message);
        btn.disabled = false;
        btn.innerHTML = '🕒 启用自动采集（每天自动运行）';
    }
}

// ==================== 多仓库管理 ====================

// 加载仓库列表
async function loadRepositories() {
    try {
        const response = await fetch('/api/repositories');
        const data = await response.json();

        console.log('仓库列表:', data);

        // 更新统计数据
        updateStats(data.stats);

        // 显示仓库列表
        displayRepositories(data.repositories);

    } catch (error) {
        console.error('加载仓库列表失败:', error);
    }
}

// 更新统计数据
function updateStats(stats) {
    document.getElementById('totalRepos').textContent = stats.total_repositories || 0;
    document.getElementById('runningRepos').textContent = stats.running_repositories || 0;
    document.getElementById('totalArticles').textContent = stats.total_articles_collected || 0;
    document.getElementById('idleRepos').textContent = stats.idle_repositories || 0;
}

// 显示仓库列表
function displayRepositories(repositories) {
    const container = document.getElementById('repositoryList');

    if (repositories.length === 0) {
        container.innerHTML = `
            <div class="text-center py-16">
                <div class="w-20 h-20 bg-gray-50 rounded-full flex items-center justify-center mx-auto mb-4">
                    <svg class="w-10 h-10 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10"/>
                    </svg>
                </div>
                <p class="text-gray-500 font-medium">暂无仓库</p>
                <p class="text-sm text-gray-400 mt-1">在右侧添加第一个仓库开始使用</p>
            </div>
        `;
        return;
    }

    container.innerHTML = repositories.map((repo, index) => {
        const statusConfig = {
            'idle': { color: 'gray', icon: '💤', text: '空闲' },
            'running': { color: 'accent', icon: '▶️', text: '运行中' },
            'paused': { color: 'yellow', icon: '⏸️', text: '暂停' },
            'error': { color: 'red', icon: '❌', text: '错误' }
        };

        const frequencyConfig = {
            'high': { color: 'red', icon: '🔥', text: '高频' },
            'medium': { color: 'accent', icon: '⚡', text: '中频' },
            'low': { color: 'green', icon: '🌱', text: '低频' },
            'manual': { color: 'purple', icon: '🎯', text: '手动' }
        };

        const status = statusConfig[repo.status] || statusConfig['idle'];
        const frequency = frequencyConfig[repo.frequency] || frequencyConfig['medium'];

        return `
            <div class="group p-6 bg-gray-50 rounded-2xl border border-gray-200/50 hover:border-${frequency.color}-300 hover:shadow-lg hover:shadow-${frequency.color}-500/10 transition-all duration-300">
                <div class="flex items-start justify-between">
                    <div class="flex-1">
                        <div class="flex items-center gap-3 mb-4">
                            <div class="px-3 py-1.5 bg-${status.color}-100 text-${status.color}-700 rounded-full text-xs font-medium flex items-center gap-1.5">
                                <span>${status.icon}</span>
                                <span>${status.text}</span>
                            </div>
                            <div class="px-3 py-1.5 bg-${frequency.color}-100 text-${frequency.color}-700 rounded-full text-xs font-medium flex items-center gap-1.5">
                                <span>${frequency.icon}</span>
                                <span>${frequency.text}</span>
                            </div>
                        </div>

                        <h3 class="font-display font-semibold text-lg text-gray-900 mb-4 font-mono">${repo.repo_id}</h3>

                        <div class="grid grid-cols-2 sm:grid-cols-4 gap-4">
                            <div class="bg-white rounded-xl p-3 border border-gray-100">
                                <div class="text-xs text-gray-500 mb-1">已采集</div>
                                <div class="font-mono text-lg font-bold text-${frequency.color}-600">${repo.stats.total_collected || 0}</div>
                            </div>
                            <div class="bg-white rounded-xl p-3 border border-gray-100">
                                <div class="text-xs text-gray-500 mb-1">任务数</div>
                                <div class="font-mono text-lg font-bold text-gray-700">${repo.stats.total_tasks || 0}</div>
                            </div>
                            <div class="bg-white rounded-xl p-3 border border-gray-100">
                                <div class="text-xs text-gray-500 mb-1">成功</div>
                                <div class="font-mono text-lg font-bold text-green-600">${repo.stats.completed_tasks || 0}</div>
                            </div>
                            <div class="bg-white rounded-xl p-3 border border-gray-100">
                                <div class="text-xs text-gray-500 mb-1">失败</div>
                                <div class="font-mono text-lg font-bold text-red-600">${repo.stats.failed_tasks || 0}</div>
                            </div>
                        </div>

                        ${repo.stats.last_collection ? `
                            <div class="mt-4 flex items-center gap-2 text-xs text-gray-500">
                                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"/>
                                </svg>
                                最后采集: ${new Date(repo.stats.last_collection).toLocaleString('zh-CN')}
                            </div>
                        ` : ''}

                        ${repo.frequency_downgraded ? `
                            <div class="mt-4 inline-flex items-center gap-2 px-3 py-1.5 bg-orange-50 text-orange-700 rounded-lg text-xs font-medium">
                                <svg class="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
                                    <path fill-rule="evenodd" d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z" clip-rule="evenodd"/>
                                </svg>
                                已自动降频（达到2000篇）
                            </div>
                        ` : ''}
                    </div>

                    <div class="flex flex-col gap-2 ml-4">
                        <button onclick="editRepository('${repo.repo_id}')"
                            class="px-4 py-2 bg-white border border-gray-200 text-gray-700 text-sm font-medium rounded-xl hover:border-accent-300 hover:text-accent-700 transition-all active:scale-[0.98]">
                            编辑
                        </button>
                        <button onclick="deleteRepository('${repo.repo_id}')"
                            class="px-4 py-2 bg-white border border-gray-200 text-red-600 text-sm font-medium rounded-xl hover:border-red-300 hover:bg-red-50 transition-all active:scale-[0.98]">
                            删除
                        </button>
                    </div>
                </div>
            </div>
        `;
    }).join('');
}

// 编辑仓库
function editRepository(repo) {
    alert(`编辑仓库: ${repo}\n\n此功能开发中...`);
    // TODO: 实现编辑功能
}

// 删除仓库
async function deleteRepository(repo) {
    const confirmed = confirm(`⚠️ 确定要删除仓库 "${repo}" 吗？\n\n这将：\n• 删除仓库配置\n• 停止所有定时任务\n• 清理采集历史\n\n此操作不可恢复！`);

    if (!confirmed) return;

    try {
        const response = await fetch(`/api/repositories/${encodeURIComponent(repo)}`, {
            method: 'DELETE'
        });

        const result = await response.json();

        if (response.ok && result.success) {
            alert(`✅ ${result.message}`);
            loadRepositories();  // 重新加载列表
        } else {
            alert('删除失败: ' + (result.detail || result.message));
        }
    } catch (error) {
        console.error('删除仓库失败:', error);
        alert('删除失败: ' + error.message);
    }
}
