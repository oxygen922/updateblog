// 任务管理页面JavaScript

let currentTasks = [];
let selectedTaskId = null;

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    loadTasks();

    // 状态过滤
    document.getElementById('statusFilter').addEventListener('change', function(e) {
        filterTasks(e.target.value);
    });
});

// 加载任务列表
async function loadTasks() {
    try {
        console.log('🚀 开始加载任务列表...');
        const response = await fetch('/api/tasks');
        console.log('📡 API响应状态:', response.status);

        const data = await response.json();
        console.log('📦 收到数据，任务数量:', data.tasks ? data.tasks.length : 0);

        currentTasks = data.tasks || [];
        console.log('✅ 当前任务列表:', currentTasks);

        updateTaskStats(currentTasks);

        // 如果任务列表为空，显示引导信息
        if (currentTasks.length === 0) {
            console.log('📭 任务列表为空，显示引导信息');
            displayEmptyState();
        } else {
            console.log('📋 显示任务列表...');
            displayTasks(currentTasks);
        }

    } catch (error) {
        console.error('❌ 加载任务列表失败:', error);
        showError('加载任务列表失败: ' + error.message);
    }
}

// 显示空状态引导
function displayEmptyState() {
    const container = document.getElementById('taskList');

    if (container) {
        container.innerHTML = `
            <div class="col-span-3 text-center py-16">
                <div class="w-20 h-20 bg-blue-50 rounded-full flex items-center justify-center mx-auto mb-4">
                    <svg class="w-10 h-10 text-blue-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M13 10V3L4 14h7v7l9-11h-7z"/>
                    </svg>
                </div>
                <h3 class="text-lg font-semibold text-gray-900 mb-2">任务历史功能维护中</h3>
                <p class="text-gray-500 mb-4">请使用进度监控页面查看正在运行的任务</p>
                <div class="bg-blue-50 border border-blue-200 rounded-xl p-4 max-w-md mx-auto mb-6">
                    <p class="text-sm text-blue-800 text-left">
                        <strong>💡 使用指南：</strong><br>
                        1. 前往 <a href="/repositories" class="underline hover:text-blue-600">仓库页面</a><br>
                        2. 点击绿色播放按钮启动工作流<br>
                        3. 自动跳转到进度监控页面<br>
                        4. 实时查看执行过程和日志
                    </p>
                </div>
                <div class="flex justify-center gap-3">
                    <a href="/repositories" class="inline-flex items-center gap-2 px-6 py-3 bg-accent-500 text-white font-medium rounded-xl hover:bg-accent-600 transition-colors">
                        <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z"/>
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/>
                        </svg>
                        前往仓库页面
                    </a>
                    <a href="/progress?task_id=demo" class="inline-flex items-center gap-2 px-6 py-3 bg-blue-500 text-white font-medium rounded-xl hover:bg-blue-600 transition-colors">
                        <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"/>
                        </svg>
                        查看进度页面示例
                    </a>
                </div>
            </div>
        `;
    }
}

// 更新任务统计
function updateTaskStats(tasks) {
    console.log('📊 开始更新统计数据，任务数量:', tasks.length);

    const total = tasks.length;
    const completed = tasks.filter(t => t.status === 'completed').length;
    const running = tasks.filter(t => t.status === 'running').length;
    const failed = tasks.filter(t => t.status === 'failed').length;

    console.log('统计结果:', { total, completed, running, failed });

    const totalEl = document.getElementById('totalTasks');
    const completedEl = document.getElementById('completedTasks');
    const runningEl = document.getElementById('runningTasks');
    const failedEl = document.getElementById('failedTasks');

    console.log('DOM元素:', { totalEl, completedEl, runningEl, failedEl });

    if (totalEl) totalEl.textContent = total;
    if (completedEl) completedEl.textContent = completed;
    if (runningEl) runningEl.textContent = running;
    if (failedEl) failedEl.textContent = failed;

    console.log('✅ 统计数据更新完成');
}

// 显示任务列表
function displayTasks(tasks) {
    const container = document.getElementById('taskList');

    if (tasks.length === 0) {
        container.innerHTML = `
            <div class="col-span-3 text-center py-16">
                <div class="w-20 h-20 bg-yellow-50 rounded-full flex items-center justify-center mx-auto mb-4">
                    <svg class="w-10 h-10 text-yellow-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/>
                    </svg>
                </div>
                <h3 class="text-lg font-semibold text-gray-900 mb-2">任务历史功能暂时不可用</h3>
                <p class="text-gray-500 mb-4">任务历史记录显示功能正在维护中</p>
                <div class="bg-blue-50 border border-blue-200 rounded-xl p-4 max-w-md mx-auto">
                    <p class="text-sm text-blue-800">
                        <strong>提示：</strong>请使用进度监控页面查看正在运行的任务状态。
                        点击仓库页面的"立即运行"按钮后，会自动跳转到进度页面。
                    </p>
                </div>
                <div class="mt-6">
                    <a href="/repositories" class="inline-flex items-center gap-2 px-6 py-3 bg-accent-500 text-white font-medium rounded-xl hover:bg-accent-600 transition-colors">
                        <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z"/>
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/>
                        </svg>
                        前往仓库页面启动任务
                    </a>
                </div>
            </div>
        `;
            <div class="text-center py-16">
                <div class="w-20 h-20 bg-gray-50 rounded-full flex items-center justify-center mx-auto mb-4">
                    <svg class="w-10 h-10 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2"/>
                    </svg>
                </div>
                <p class="text-gray-500 font-medium">暂无任务记录</p>
                <p class="text-sm text-gray-400 mt-1">添加仓库并启用自动采集后，任务将自动创建</p>
            </div>
        `;
        return;
    }

    container.innerHTML = tasks.map(task => {
        const statusConfig = {
            'pending': { color: 'yellow', icon: '⏳', text: '等待中' },
            'running': { color: 'blue', icon: '🔄', text: '运行中' },
            'completed': { color: 'green', icon: '✅', text: '已完成' },
            'failed': { color: 'red', icon: '❌', text: '失败' }
        };

        const status = statusConfig[task.status] || statusConfig['pending'];

        return `
            <div class="bg-white rounded-[2.5rem] border border-gray-200/50 shadow-[0_20px_40px_-15px_rgba(0,0,0,0.05)] p-6 hover:shadow-lg transition-shadow duration-300">
                <div class="flex items-start justify-between mb-4">
                    <div class="flex-1">
                        <div class="flex items-center gap-3 mb-2">
                            <div class="px-3 py-1.5 bg-${status.color}-100 text-${status.color}-700 rounded-full text-xs font-medium flex items-center gap-1.5">
                                <span>${status.icon}</span>
                                <span>${status.text}</span>
                            </div>
                            <span class="font-mono text-sm text-gray-500">${task.task_id}</span>
                        </div>
                        <div class="text-sm text-gray-600">${task.message || '无消息'}</div>
                    </div>
                    <button onclick="showTaskDetail('${task.task_id}')" class="px-4 py-2 bg-gray-50 text-gray-700 text-sm font-medium rounded-xl hover:bg-gray-100 transition-colors">
                        查看详情
                    </button>
                </div>

                ${task.github_config ? `
                    <div class="mb-3 p-3 bg-gray-50 rounded-xl text-xs">
                        <div class="font-medium text-gray-700 mb-1">仓库配置</div>
                        <div class="text-gray-600">仓库: ${task.github_config.repo}</div>
                        <div class="text-gray-600">分支: ${task.github_config.branch}</div>
                    </div>
                ` : ''}

                ${task.result && task.result.stats ? `
                    <div class="grid grid-cols-3 gap-3">
                        <div class="text-center p-2 bg-gray-50 rounded-lg">
                            <div class="text-xs text-gray-500">采集</div>
                            <div class="font-mono text-lg font-bold text-gray-900">${task.result.stats.articles_collected || 0}</div>
                        </div>
                        <div class="text-center p-2 bg-gray-50 rounded-lg">
                            <div class="text-xs text-gray-500">处理</div>
                            <div class="font-mono text-lg font-bold text-gray-900">${task.result.stats.articles_rewritten || 0}</div>
                        </div>
                        <div class="text-center p-2 bg-gray-50 rounded-lg">
                            <div class="text-xs text-gray-500">推送</div>
                            <div class="font-mono text-lg font-bold text-gray-900">${task.result.stats.github_pushed || 0}</div>
                        </div>
                    </div>
                ` : ''}

                <div class="flex items-center justify-between text-xs text-gray-500">
                    <span>创建时间: ${new Date(task.created_at).toLocaleString('zh-CN')}</span>
                    <button onclick="deleteTask('${task.task_id}')" class="text-red-600 hover:text-red-700">删除任务</button>
                </div>
            </div>
        `;
    }).join('');
}

// 过滤任务
function filterTasks(status) {
    if (!status) {
        displayTasks(currentTasks);
    } else {
        const filtered = currentTasks.filter(t => t.status === status);
        displayTasks(filtered);
    }
}

// 显示任务详情
function showTaskDetail(taskId) {
    selectedTaskId = taskId;
    const task = currentTasks.find(t => t.task_id === taskId);
    if (!task) return;

    const content = document.getElementById('taskDetailContent');

    content.innerHTML = `
        <div class="space-y-6">
            <!-- 基本信息 -->
            <div>
                <h4 class="font-display font-semibold text-lg text-gray-900 mb-3">基本信息</h4>
                <div class="grid grid-cols-2 gap-4 text-sm">
                    <div>
                        <span class="text-gray-500">任务ID</span>
                        <div class="font-mono text-gray-900">${task.task_id}</div>
                    </div>
                    <div>
                        <span class="text-gray-500">状态</span>
                        <div class="font-medium text-gray-900">${task.status}</div>
                    </div>
                    <div>
                        <span class="text-gray-500">创建时间</span>
                        <div class="text-gray-900">${new Date(task.created_at).toLocaleString('zh-CN')}</div>
                    </div>
                </div>
            </div>

            <!-- GitHub配置 -->
            ${task.github_config ? `
                <div>
                    <h4 class="font-display font-semibold text-lg text-gray-900 mb-3">GitHub配置</h4>
                    <div class="bg-gray-50 rounded-xl p-4 text-sm space-y-2">
                        <div class="flex justify-between">
                            <span class="text-gray-500">仓库</span>
                            <span class="font-mono text-gray-900">${task.github_config.repo}</span>
                        </div>
                        <div class="flex justify-between">
                            <span class="text-gray-500">分支</span>
                            <span class="font-mono text-gray-900">${task.github_config.branch}</span>
                        </div>
                        <div class="flex justify-between">
                            <span class="text-gray-500">邮箱</span>
                            <span class="text-gray-900">${task.github_config.email}</span>
                        </div>
                    </div>
                </div>
            ` : ''}

            <!-- 文章源配置 -->
            ${task.article_sources && task.article_sources.length > 0 ? `
                <div>
                    <h4 class="font-display font-semibold text-lg text-gray-900 mb-3">文章源配置</h4>
                    <div class="space-y-2">
                        ${task.article_sources.map(source => `
                            <div class="bg-gray-50 rounded-xl p-4">
                                <div class="font-medium text-gray-900 mb-1">${source.category_id}</div>
                                <div class="text-sm text-gray-600">${source.urls.length} 个URL</div>
                            </div>
                        `).join('')}
                    </div>
                </div>
            ` : ''}

            <!-- 结果统计 -->
            ${task.result ? `
                <div>
                    <h4 class="font-display font-semibold text-lg text-gray-900 mb-3">执行结果</h4>
                    <div class="grid grid-cols-3 gap-4">
                        <div class="bg-gray-50 rounded-xl p-4 text-center">
                            <div class="text-xs text-gray-500 mb-1">采集文章</div>
                            <div class="font-mono text-2xl font-bold text-gray-900">${task.result.collected || 0}</div>
                        </div>
                        <div class="bg-gray-50 rounded-xl p-4 text-center">
                            <div class="text-xs text-gray-500 mb-1">处理文章</div>
                            <div class="font-mono text-2xl font-bold text-gray-900">${task.result.processed || 0}</div>
                        </div>
                        <div class="bg-gray-50 rounded-xl p-4 text-center">
                            <div class="text-xs text-gray-500 mb-1">保存文章</div>
                            <div class="font-mono text-2xl font-bold text-gray-900">${task.result.saved || 0}</div>
                        </div>
                    </div>
                </div>
            ` : ''}

            <!-- 消息 -->
            <div>
                <h4 class="font-display font-semibold text-lg text-gray-900 mb-3">消息</h4>
                <p class="text-sm text-gray-600">${task.message || '无消息'}</p>
            </div>

            <!-- 操作按钮 -->
            <div class="flex gap-3 pt-4">
                ${task.status === 'failed' ? `
                    <button onclick="retryTask('${task.task_id}')" class="px-4 py-2 bg-accent-500 text-white text-sm font-medium rounded-xl hover:bg-accent-600 transition-colors">
                        重试任务
                    </button>
                ` : ''}
                <button onclick="deleteTask('${task.task_id}')" class="px-4 py-2 bg-red-100 text-red-700 text-sm font-medium rounded-xl hover:bg-red-200 transition-colors">
                    删除任务
                </button>
            </div>
        </div>
    `;

    document.getElementById('taskDetailModal').classList.remove('hidden');
}

// 关闭任务详情
function closeTaskDetail() {
    document.getElementById('taskDetailModal').classList.add('hidden');
    selectedTaskId = null;
}

// 删除任务
async function deleteTask(taskId) {
    if (!confirm('确定要删除这个任务记录吗？')) return;

    try {
        const response = await fetch(`/api/tasks/${taskId}`, {
            method: 'DELETE'
        });

        if (response.ok) {
            alert('任务删除成功');
            loadTasks();
        } else {
            alert('删除失败');
        }
    } catch (error) {
        console.error('删除任务失败:', error);
        alert('删除失败: ' + error.message);
    }
}

// 重试任务（功能待实现）
function retryTask(taskId) {
    alert('重试功能开发中...');
}

// 刷新任务
function refreshTasks() {
    loadTasks();
}

// 显示错误信息
function showError(message) {
    const container = document.getElementById('taskList');
    container.innerHTML = `
        <div class="bg-red-50 border border-red-200 rounded-xl p-6">
            <div class="flex items-center gap-3 text-red-700">
                <svg class="w-6 h-6" fill="currentColor" viewBox="0 0 20 20">
                    <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clip-rule="evenodd"/>
                </svg>
                <span>${message}</span>
            </div>
        </div>
    `;
}
