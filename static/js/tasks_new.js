// 任务管理页面JavaScript - 使用新的任务层级API

let currentRecords = [];
let autoRefreshInterval = null;

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    loadExecutionRecords();

    // 每5秒自动刷新
    autoRefreshInterval = setInterval(() => {
        loadExecutionRecords();
    }, 5000);
});

// 加载执行记录
async function loadExecutionRecords() {
    try {
        console.log('🚀 开始加载执行记录...');
        const response = await fetch('/api/hierarchy/execution-records?limit=10');
        const data = await response.json();

        console.log('✅ API响应成功，执行记录数量:', data.records.length);
        currentRecords = data.records;

        updateStats(data);
        displayExecutionRecords(currentRecords);

        // 如果有运行中的任务，显示实时日志
        const runningTasks = data.records.filter(r => r.status === 'running');
        if (runningTasks.length > 0) {
            console.log('🔄 发现运行中的任务，加载实时日志...');
            loadRealTimeLogs(runningTasks);
        }

    } catch (error) {
        console.error('❌ 加载执行记录失败:', error);
        showError('加载执行记录失败: ' + error.message);
    }
}

// 加载实时日志
async function loadRealTimeLogs(runningTasks) {
    for (const task of runningTasks) {
        try {
            const response = await fetch(`/api/logs/${task.task_id}`);
            const logData = await response.json();

            if (logData.logs && logData.logs.length > 0) {
                console.log(`📋 任务 ${task.task_id} 的日志:`, logData.logs);
                updateTaskWithLogs(task.id, logData.logs);
            }
        } catch (error) {
            console.error('获取日志失败:', error);
        }
    }
}

// 更新任务卡片显示日志
function updateTaskWithLogs(recordId, logs) {
    const taskCard = document.querySelector(`[data-record-id="${recordId}"]`);
    if (!taskCard) return;

    const logsContainer = taskCard.querySelector('.logs-container');
    if (!logsContainer) return;

    // 显示最新的5条日志
    const recentLogs = logs.slice(-5).reverse();

    logsContainer.innerHTML = recentLogs.map(log => {
        const levelClass = {
            'INFO': 'text-blue-600',
            'SUCCESS': 'text-green-600',
            'WARNING': 'text-yellow-600',
            'ERROR': 'text-red-600'
        }[log.level] || 'text-gray-600';

        const levelIcon = {
            'INFO': 'ℹ️',
            'SUCCESS': '✅',
            'WARNING': '⚠️',
            'ERROR': '❌'
        }[log.level] || '📝';

        return `
            <div class="flex items-start gap-2 text-sm py-1 border-b border-gray-100 last:border-0">
                <span class="${levelClass}">${levelIcon}</span>
                <span class="text-gray-700 flex-1">${log.message}</span>
            </div>
        `;
    }).join('');
}

// 更新统计数据
function updateStats(data) {
    const records = data.records || [];

    // 统计数据
    const totalTasks = records.length;
    const completedTasks = records.filter(r => r.status === 'completed').length;
    const failedTasks = records.filter(r => r.status === 'failed').length;
    const runningTasks = records.filter(r => r.status === 'running').length;

    // 更新页面显示
    document.getElementById('totalTasks').textContent = totalTasks;
    document.getElementById('completedTasks').textContent = completedTasks;
    document.getElementById('failedTasks').textContent = failedTasks;
    document.getElementById('runningTasks').textContent = runningTasks;
}

// 显示执行记录列表
function displayExecutionRecords(records) {
    const container = document.getElementById('taskList');

    if (records.length === 0) {
        container.innerHTML = `
            <div class="text-center py-16">
                <div class="w-20 h-20 bg-gray-50 rounded-full flex items-center justify-center mx-auto mb-4">
                    <svg class="w-10 h-10 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2"/>
                    </svg>
                </div>
                <h3 class="text-lg font-semibold text-gray-900 mb-2">暂无执行记录</h3>
                <p class="text-gray-500">还没有执行过任何任务</p>
            </div>
        `;
        return;
    }

    container.innerHTML = records.map(record => {
        const statusConfig = {
            'completed': { color: 'green', icon: '✅', text: '成功' },
            'failed': { color: 'red', icon: '❌', text: '失败' },
            'running': { color: 'blue', icon: '🔄', text: '运行中' },
            'pending': { color: 'yellow', icon: '⏳', text: '等待中' }
        };

        const status = statusConfig[record.status] || statusConfig['pending'];

        return `
            <div class="bg-white rounded-xl p-6 shadow-sm hover:shadow-md transition-shadow" data-record-id="${record.id}">
                <!-- 任务头部 -->
                <div class="flex items-start justify-between mb-4">
                    <div class="flex-1">
                        <div class="flex items-center gap-3 mb-2">
                            <span class="px-3 py-1.5 bg-${status.color}-100 text-${status.color}-700 rounded-full text-sm font-medium flex items-center gap-1.5">
                                <span>${status.icon}</span>
                                <span>${status.text}</span>
                            </span>
                            <span class="font-mono text-sm text-gray-500">${record.repository}</span>
                        </div>
                        <div class="text-sm text-gray-600 font-mono">${record.message || '无消息'}</div>
                    </div>
                    <div class="text-sm text-gray-500">
                        ${new Date(record.created_at).toLocaleString('zh-CN')}
                    </div>
                </div>

                <!-- 进度条 -->
                ${record.status === 'running' ? `
                    <div class="mb-4">
                        <div class="flex items-center justify-between mb-1">
                            <span class="text-sm text-gray-600">执行进度</span>
                            <span class="text-sm font-medium text-gray-900">${record.progress || 0}%</span>
                        </div>
                        <div class="w-full bg-gray-200 rounded-full h-2">
                            <div class="bg-blue-600 h-2 rounded-full transition-all duration-300" style="width: ${record.progress || 0}%"></div>
                        </div>
                    </div>
                ` : ''}

                <!-- 统计数据 -->
                <div class="grid grid-cols-4 gap-4 mb-4">
                    <div class="text-center p-3 bg-gray-50 rounded-lg">
                        <div class="text-xs text-gray-500">采集</div>
                        <div class="font-mono text-lg font-bold text-gray-900">${record.articles_collected || 0}</div>
                    </div>
                    <div class="text-center p-3 bg-gray-50 rounded-lg">
                        <div class="text-xs text-gray-500">处理</div>
                        <div class="font-mono text-lg font-bold text-gray-900">${record.articles_processed || 0}</div>
                    </div>
                    <div class="text-center p-3 bg-gray-50 rounded-lg">
                        <div class="text-xs text-gray-500">推送</div>
                        <div class="font-mono text-lg font-bold text-gray-900">${record.articles_pushed || 0}</div>
                    </div>
                    <div class="text-center p-3 bg-gray-50 rounded-lg">
                        <div class="text-xs text-gray-500">耗时</div>
                        <div class="font-mono text-sm font-medium text-gray-600">
                            ${calculateDuration(record.created_at, record.completed_at)}
                        </div>
                    </div>
                </div>

                <!-- 实时日志（仅运行中的任务显示） -->
                ${record.status === 'running' ? `
                    <div class="mb-4 p-4 bg-gray-50 rounded-lg">
                        <div class="text-xs font-medium text-gray-500 mb-2">📋 实时执行日志</div>
                        <div class="logs-container max-h-40 overflow-y-auto">
                            <div class="text-sm text-gray-500">加载中...</div>
                        </div>
                    </div>
                ` : ''}

                <!-- 错误信息 -->
                ${record.error ? `
                    <div class="bg-red-50 border-l-4 border-red-500 p-3 mb-2">
                        <div class="text-sm text-red-800 font-mono">${record.error}</div>
                    </div>
                ` : ''}

                <!-- 操作按钮 -->
                <div class="flex gap-2">
                    <button onclick="viewRecordDetail('${record.id}')" class="px-4 py-2 bg-gray-50 text-gray-700 text-sm font-medium rounded-xl hover:bg-gray-100 transition-colors">
                        📋 查看详情
                    </button>
                    ${record.status === 'running' ? `
                        <button onclick="refreshRecord('${record.id}')" class="px-4 py-2 bg-blue-50 text-blue-700 text-sm font-medium rounded-xl hover:bg-blue-100 transition-colors">
                            🔄 刷新状态
                        </button>
                    ` : ''}
                </div>
            </div>
        `;
    }).join('');
}

// 计算耗时
function calculateDuration(startTime, endTime) {
    if (!startTime) return '未知';

    const start = new Date(startTime);
    const end = endTime ? new Date(endTime) : new Date();
    const duration = Math.floor((end - start) / 1000); // 秒

    if (duration < 60) return `${duration}秒`;
    if (duration < 3600) return `${Math.floor(duration / 60)}分钟`;
    return `${Math.floor(duration / 3600)}小时`;
}

// 查看记录详情
function viewRecordDetail(recordId) {
    // 这里可以跳转到详情页面或显示模态框
    console.log('查看记录详情:', recordId);
    alert('记录ID: ' + recordId);
}

// 刷新单个记录状态
async function refreshRecord(recordId) {
    try {
        const response = await fetch(`/api/hierarchy/execution-records/${recordId}`);
        const record = await response.json();

        console.log('刷新记录:', record);

        // 重新加载整个列表
        loadExecutionRecords();

    } catch (error) {
        console.error('刷新记录失败:', error);
        alert('刷新失败: ' + error.message);
    }
}

// 显示错误
function showError(message) {
    const container = document.getElementById('taskList');
    container.innerHTML = `
        <div class="text-center py-16">
            <div class="w-20 h-20 bg-red-50 rounded-full flex items-center justify-center mx-auto mb-4">
                <svg class="w-10 h-10 text-red-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M10 14H5.236a2 2 0 01-1.789-2.894l6.5-13a2 2 0 012.03 0l6.5 13a2 2 0 01-2.034 2.61H14m-4 0v4m0 0h4m-4 0h4"/>
                </svg>
            </div>
            <h3 class="text-lg font-semibold text-gray-900 mb-2">加载失败</h3>
            <p class="text-gray-500">${message}</p>
        </div>
    `;
}

// 刷新任务（供HTML中的按钮调用）
function refreshTasks() {
    loadExecutionRecords();
}

// 清理执行记录（供HTML中的按钮调用）
async function clearExecutionRecords() {
    if (!confirm('确定要清理所有执行记录吗？此操作不可撤销！')) {
        return;
    }

    try {
        const response = await fetch('/api/hierarchy/execution-records?action=clear', {
            method: 'DELETE'
        });

        const result = await response.json();

        if (response.ok && result.success) {
            alert(result.message);
            loadExecutionRecords(); // 重新加载
        } else {
            alert('清理失败: ' + (result.detail || result.message));
        }
    } catch (error) {
        console.error('清理执行记录失败:', error);
        alert('清理失败: ' + error.message);
    }
}

// 关闭任务详情（供HTML中的按钮调用）
function closeTaskDetail() {
    const modal = document.getElementById('taskDetailModal');
    if (modal) {
        modal.classList.add('hidden');
    }
}
