// 任务管理页面JavaScript - 修复版本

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
                <div class="w-20 h-20 bg-gray-50 rounded-full flex items-center justify-center mx-auto mb-4">
                    <svg class="w-10 h-10 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2"/>
                    </svg>
                </div>
                <p class="text-gray-500 font-medium">暂无任务记录</p>
                <p class="text-sm text-gray-400 mt-1">添加仓库并启用自动采集后，任务将自动创建</p>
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
        displayEmptyState();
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
                            <span class="font-mono text-sm text-gray-500">${task.task_id.substring(0, 30)}...</span>
                        </div>
                        <div class="text-sm text-gray-600">${task.message || '无消息'}</div>
                    </div>
                    <button onclick="showTaskDetail('${task.task_id}')" class="px-4 py-2 bg-gray-50 text-gray-700 text-sm font-medium rounded-xl hover:bg-gray-100 transition-colors">
                        查看详情
                    </button>
                </div>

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

    console.log('✅ 任务列表显示完成，共显示', tasks.length, '个任务');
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

            ${task.result && task.result.stats ? `
                <div>
                    <h4 class="font-display font-semibold text-lg text-gray-900 mb-3">执行结果</h4>
                    <div class="grid grid-cols-2 gap-4 text-sm">
                        <div>
                            <span class="text-gray-500">采集文章</span>
                            <div class="font-mono text-lg font-bold text-accent-600">${task.result.stats.articles_collected || 0}</div>
                        </div>
                        <div>
                            <span class="text-gray-500">AI改写</span>
                            <div class="font-mono text-lg font-bold text-accent-600">${task.result.stats.articles_rewritten || 0}</div>
                        </div>
                        <div>
                            <span class="text-gray-500">图片上传</span>
                            <div class="font-mono text-lg font-bold text-accent-600">${task.result.stats.images_uploaded || 0}</div>
                        </div>
                        <div>
                            <span class="text-gray-500">GitHub推送</span>
                            <div class="font-mono text-lg font-bold text-accent-600">${task.result.stats.github_pushed || 0}</div>
                        </div>
                    </div>
                </div>
            ` : ''}

            ${task.error ? `
                <div>
                    <h4 class="font-display font-semibold text-lg text-red-900 mb-3">错误信息</h4>
                    <div class="bg-red-50 border border-red-200 rounded-xl p-4 text-sm text-red-800">
                        ${task.error}
                    </div>
                </div>
            ` : ''}
        </div>
    `;

    // 显示模态框
    document.getElementById('taskModal').classList.remove('hidden');
}

// 删除任务
async function deleteTask(taskId) {
    const confirmed = confirm('确定要删除这个任务记录吗？');
    if (!confirmed) return;

    try {
        const response = await fetch(`/api/tasks/${taskId}`, {
            method: 'DELETE'
        });

        if (response.ok) {
            // 从本地列表中移除
            currentTasks = currentTasks.filter(t => t.task_id !== taskId);
            updateTaskStats(currentTasks);
            displayTasks(currentTasks);
        } else {
            alert('删除失败');
        }
    } catch (error) {
        console.error('删除任务失败:', error);
        alert('删除失败: ' + error.message);
    }
}

// 显示错误信息
function showError(message) {
    const container = document.getElementById('taskList');
    if (container) {
        container.innerHTML = `
            <div class="col-span-3 text-center py-16">
                <div class="w-20 h-20 bg-red-50 rounded-full flex items-center justify-center mx-auto mb-4">
                    <svg class="w-10 h-10 text-red-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/>
                    </svg>
                </div>
                <h3 class="text-lg font-semibold text-gray-900 mb-2">加载失败</h3>
                <p class="text-gray-500">${message}</p>
            </div>
        `;
    }
}
