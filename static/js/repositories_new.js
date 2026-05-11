// 仓库管理页面JavaScript - 按照新的任务层级设计

let currentRepositories = [];
let currentEditingRepo = null;

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    loadRepositories();

    // 搜索功能
    document.getElementById('searchInput')?.addEventListener('input', function(e) {
        filterRepositories(e.target.value);
    });
});

// 加载仓库列表
async function loadRepositories() {
    try {
        console.log('🚀 开始加载仓库列表...');
        const response = await fetch('/api/hierarchy/repositories');
        const data = await response.json();

        console.log('✅ API响应成功，仓库数量:', data.repositories.length);
        currentRepositories = data.repositories;

        updateStats(data);
        displayRepositories(currentRepositories);

    } catch (error) {
        console.error('❌ 加载仓库列表失败:', error);
        showError('加载仓库列表失败: ' + error.message);
    }
}

// 更新统计数据
function updateStats(data) {
    // 这里可以根据需要添加统计逻辑
    console.log('📊 仓库列表已加载');
}

// 显示仓库列表
function displayRepositories(repositories) {
    const container = document.getElementById('repositoryList');

    if (repositories.length === 0) {
        container.innerHTML = `
            <div class="col-span-2 text-center py-16">
                <div class="w-20 h-20 bg-gray-50 rounded-full flex items-center justify-center mx-auto mb-4">
                    <svg class="w-10 h-10 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m2 2a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0a2 2 0 012-2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0a2 2 0 012-2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0a2 2 0 012 2v6a2 2 2 0 012-2m0 0a2 2 0 012-2v-6a2 2 0 012-2m0 0a2 2 0 01-2-2v-6a2 2 0 01-2 2v6a2 2 0 012-2 0 0a2 2 0 012-2 0 0a2 2 0 012-2 0 0a2 2 0 012 2 2 2 0 012-2 0 0a2 2 0 012-2v-6a2 2 0 01-2-2V5a2 2 0 00-2-2h2a2 2 0 012 2v6a2 2 0 002 2 2 2v6a2 2 0 002 2 2 0V5a2 2 0 00-2-2h-2M7 7h10"/>
                    </svg>
                </div>
                <h3 class="text-lg font-semibold text-gray-900 mb-2">暂无仓库</h3>
                <p class="text-gray-500">请先添加仓库</p>
            </div>
        `;
        return;
    }

    container.innerHTML = repositories.map(repo => {
        const taskStatus = repo.task_status;
        const isEnabled = taskStatus.status === 'enabled';

        return `
            <div class="bg-white rounded-[2.5rem] border border-gray-200/50 shadow-[0_20px_40px_-15px_rgba(0,0,0,0.05)] p-8 hover:shadow-lg transition-shadow duration-300">
                <!-- 仓库头部 -->
                <div class="flex items-start justify-between mb-6">
                    <div class="flex-1">
                        <div class="flex items-center gap-3 mb-3">
                            <div class="px-3 py-1.5 rounded-full text-xs font-medium flex items-center gap-1.5 ${isEnabled ? 'bg-green-100 text-green-700' : 'bg-yellow-100 text-yellow-700'}">
                                <span>${isEnabled ? '▶️' : '⏸️'}</span>
                                <span>${isEnabled ? '已启动' : '已暂停'}</span>
                            </div>
                            <div class="px-3 py-1.5 bg-blue-100 text-blue-700 rounded-full text-xs font-medium">
                                ${getFrequencyText(taskStatus.frequency)}
                            </div>
                        </div>
                        <h3 class="font-display font-semibold text-2xl text-gray-900 mb-1 font-mono">${repo.repo_id}</h3>
                        <p class="text-sm text-gray-500">
                            ${taskStatus.last_execution_time ?
                                '最后执行: ' + new Date(taskStatus.last_execution_time).toLocaleString('zh-CN') :
                                '尚未执行'}
                        </p>
                    </div>

                    <div class="flex gap-2">
                        ${isEnabled ? `
                            <button onclick="pauseScheduledTask('${repo.repo_id}')" class="px-4 py-2 bg-yellow-50 text-yellow-700 text-sm font-medium rounded-xl hover:bg-yellow-100 transition-colors">
                                ⏸️ 暂停定时任务
                            </button>
                        ` : `
                            <button onclick="enableScheduledTask('${repo.repo_id}')" class="px-4 py-2 bg-green-50 text-green-700 text-sm font-medium rounded-xl hover:bg-green-100 transition-colors">
                                ▶️ 启动定时任务
                            </button>
                        `}
                        ${!isEnabled ? `
                            <button onclick="manualRun('${repo.repo_id}')" class="px-4 py-2 bg-blue-50 text-blue-700 text-sm font-medium rounded-xl hover:bg-blue-100 transition-colors">
                                🚀 手动采集
                            </button>
                        ` : ''}
                        <button onclick="viewExecutionHistory('${repo.repo_id}')" class="px-4 py-2 bg-gray-50 text-gray-700 text-sm font-medium rounded-xl hover:bg-gray-100 transition-colors">
                            📋 执行记录
                        </button>
                    </div>
                </div>

                <!-- 统计数据 -->
                <div class="grid grid-cols-4 gap-4 mb-4">
                    <div class="text-center p-3 bg-gray-50 rounded-lg">
                        <div class="text-xs text-gray-500">总执行次数</div>
                        <div class="font-mono text-2xl font-bold text-gray-900">${taskStatus.total_executions || 0}</div>
                    </div>
                    <div class="text-center p-3 bg-gray-50 rounded-lg">
                        <div class="text-xs text-gray-500">总文章数</div>
                        <div class="font-mono text-2xl font-bold text-gray-900">${taskStatus.total_articles || 0}</div>
                    </div>
                    <div class="text-center p-3 bg-gray-50 rounded-lg">
                        <div class="text-xs text-gray-500">最后状态</div>
                        <div class="font-mono text-sm font-bold ${taskStatus.last_execution_status === 'completed' ? 'text-green-600' : taskStatus.last_execution_status === 'failed' ? 'text-red-600' : 'text-gray-600'}">
                            ${getStatusText(taskStatus.last_execution_status)}
                        </div>
                    </div>
                    <div class="text-center p-3 bg-gray-50 rounded-lg">
                        <div class="text-xs text-gray-500">下次执行</div>
                        <div class="font-mono text-sm font-medium text-gray-600">
                            ${taskStatus.next_execution_time ?
                                new Date(taskStatus.next_execution_time).toLocaleString('zh-CN') :
                                '手动触发'
                            }
                        </div>
                    </div>
                </div>
            </div>
        `;
    }).join('');
}

// 辅助函数
function getFrequencyText(frequency) {
    const config = {
        'high': { text: '🔥 高频 (6h)', desc: '每6小时执行一次' },
        'medium': { text: '⚡ 中频 (12h)', desc: '每12小时执行一次' },
        'low': { text: '🌱 低频 (24h)', desc: '每天执行一次' },
        'manual': { text: '🎯 手动', desc: '仅手动触发' }
    };
    return config[frequency]?.text || '未知';
}

function getStatusText(status) {
    const config = {
        'completed': '✅ 成功',
        'failed': '❌ 失败',
        'running': '🔄 运行中',
        'never': '⏳ 未执行'
    };
    return config[status] || status;
}

// 启动定时任务
async function enableScheduledTask(repoId) {
    try {
        const { owner, name } = splitRepoId(repoId);
        const response = await fetch(`/api/hierarchy/repositories/${owner}/${name}/enable`, {
            method: 'POST'
        });

        const result = await response.json();

        if (response.ok && result.success) {
            showSuccessMessage('✅ ' + result.message);
            loadRepositories(); // 重新加载
        } else {
            alert('操作失败: ' + (result.detail || result.message));
        }
    } catch (error) {
        console.error('启动定时任务失败:', error);
        alert('操作失败: ' + error.message);
    }
}

// 暂停定时任务
async function pauseScheduledTask(repoId) {
    try {
        const { owner, name } = splitRepoId(repoId);
        const response = await fetch(`/api/hierarchy/repositories/${owner}/${name}/pause`, {
            method: 'POST'
        });

        const result = await response.json();

        if (response.ok && result.success) {
            showSuccessMessage('⏸️ ' + result.message);
            loadRepositories(); // 重新加载
        } else {
            alert('操作失败: ' + (result.detail || result.message));
        }
    } catch (error) {
        console.error('暂停定时任务失败:', error);
        alert('操作失败: ' + error.message);
    }
}

// 手动采集
async function manualRun(repoId) {
    try {
        const articlesPerCategory = prompt('请输入每个分类要采集的文章数量 (1-20):', '5');
        if (!articlesPerCategory) return;

        const count = parseInt(articlesPerCategory);
        if (isNaN(count) || count < 1 || count > 20) {
            alert('请输入1-20之间的数字');
            return;
        }

        const { owner, name } = splitRepoId(repoId);
        const response = await fetch(`/api/hierarchy/repositories/${owner}/${name}/manual-run?articles_per_category=${count}`, {
            method: 'POST'
        });

        const result = await response.json();

        if (response.ok && result.success) {
            showSuccessMessage('🚀 ' + result.message + '\n\n任务ID: ' + result.task_id);
            // 可以选择跳转到执行记录页面
            setTimeout(() => {
                window.location.href = '/execution_history';
            }, 2000);
        } else {
            alert('操作失败: ' + (result.detail || result.message));
        }
    } catch (error) {
        console.error('手动采集失败:', error);
        alert('操作失败: ' + error.message);
    }
}

// 查看执行历史
function viewExecutionHistory(repoId) {
    window.location.href = `/execution_history?repo=${repoId}`;
}

// 辅助函数：拆分仓库ID
function splitRepoId(repoId) {
    const parts = repoId.split('/');
    if (parts.length !== 2) {
        throw new Error(`Invalid repo ID format: ${repoId}`);
    }
    return { owner: parts[0], name: parts[1] };
}

// 显示成功消息
function showSuccessMessage(message) {
    const messageDiv = document.createElement('div');
    messageDiv.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        background: white;
        border: 2px solid #22c55e;
        border-radius: 1rem;
        padding: 1.5rem;
        box-shadow: 0 10px 25px rgba(0,0,0,0.1);
        z-index: 9999;
        max-width: 400px;
    `;
    messageDiv.innerHTML = `
        <div style="font-medium text-gray-900">${message}</div>
    `;

    document.body.appendChild(messageDiv);

    setTimeout(() => {
        if (messageDiv.parentElement) {
            messageDiv.remove();
        }
    }, 3000);
}

// 搜索过滤
function filterRepositories(searchTerm) {
    const filtered = currentRepositories.filter(repo =>
        repo.repo_id.toLowerCase().includes(searchTerm.toLowerCase())
    );
    displayRepositories(filtered);
}

// 显示错误
function showError(message) {
    const container = document.getElementById('repositoryList');
    container.innerHTML = `
        <div class="col-span-2 text-center py-16">
            <div class="w-20 h-20 bg-red-50 rounded-full flex items-center justify-center mx-auto mb-4">
                <svg class="w-10 h-10 text-red-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 0 016 0z" clip-rule="evenodd"/>
                </svg>
            </div>
            <h3 class="text-lg font-semibold text-gray-900 mb-2">加载失败</h3>
            <p class="text-gray-500">${message}</p>
        </div>
    `;
}
