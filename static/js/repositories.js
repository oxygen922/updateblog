// 仓库管理页面JavaScript

let currentRepositories = [];
let currentEditingRepo = null;

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    console.log('🚀 页面加载完成，初始化仓库管理...');
    loadRepositories();

    // 搜索功能
    document.getElementById('searchInput').addEventListener('input', function(e) {
        filterRepositories(e.target.value);
    });

    console.log('✅ 仓库管理页面初始化完成');
});

// 加载仓库列表
async function loadRepositories() {
    console.log('📡 开始加载仓库列表...');
    try {
        const response = await fetch('/api/repositories');
        const data = await response.json();

        console.log('✅ API响应成功');
        console.log('仓库数量:', data.repositories.length);
        console.log('统计数据:', data.stats);

        currentRepositories = data.repositories;
        updateStats(data.stats);
        displayRepositories(data.repositories);

        console.log('✅ 仓库列表加载完成');
    } catch (error) {
        console.error('❌ 加载仓库列表失败:', error);
        showError('加载仓库列表失败: ' + error.message);
    }
}

// 更新统计数据
function updateStats(stats) {
    console.log('📊 更新统计数据...');
    console.log('接收到的统计数据:', stats);

    try {
        const totalRepos = document.getElementById('totalRepos');
        const runningRepos = document.getElementById('runningRepos');
        const totalArticles = document.getElementById('totalArticles');
        const idleRepos = document.getElementById('idleRepos');

        console.log('DOM元素查找结果:');
        console.log('totalRepos:', totalRepos);
        console.log('runningRepos:', runningRepos);
        console.log('totalArticles:', totalArticles);
        console.log('idleRepos:', idleRepos);

        if (totalRepos) totalRepos.textContent = stats.total_repositories || 0;
        if (runningRepos) runningRepos.textContent = stats.running_repositories || 0;
        if (totalArticles) totalArticles.textContent = stats.total_articles_collected || 0;
        if (idleRepos) idleRepos.textContent = stats.idle_repositories || 0;

        console.log('✅ 统计数据更新完成');
        console.log('总仓库数:', stats.total_repositories || 0);
        console.log('运行中:', stats.running_repositories || 0);
        console.log('已采集文章:', stats.total_articles_collected || 0);
        console.log('空闲中:', stats.idle_repositories || 0);
    } catch (error) {
        console.error('❌ 更新统计数据失败:', error);
    }
}

// 显示仓库列表
function displayRepositories(repositories) {
    const container = document.getElementById('repositoryList');

    if (repositories.length === 0) {
        container.innerHTML = `
            <div class="col-span-2 text-center py-16">
                <div class="w-20 h-20 bg-gray-50 rounded-full flex items-center justify-center mx-auto mb-4">
                    <svg class="w-10 h-10 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10"/>
                    </svg>
                </div>
                <p class="text-gray-500 font-medium">暂无仓库</p>
                <p class="text-sm text-gray-400 mt-1">
                    <a href="/" class="text-accent-600 hover:text-accent-700">添加第一个仓库</a>
                </p>
            </div>
        `;
        return;
    }

    container.innerHTML = repositories.map(repo => {
        const statusConfig = {
            'idle': { color: 'gray', icon: '💤', text: '空闲' },
            'running': { color: 'accent', icon: '▶️', text: '运行中' },
            'paused': { color: 'yellow', icon: '⏸️', text: '暂停' },
            'error': { color: 'red', icon: '❌', text: '错误' }
        };

        const frequencyConfig = {
            'high': { color: 'red', icon: '🔥', text: '高频', desc: '每6小时' },
            'medium': { color: 'accent', icon: '⚡', text: '中频', desc: '每12小时' },
            'low': { color: 'green', icon: '🌱', text: '低频', desc: '每天' },
            'manual': { color: 'purple', icon: '🎯', text: '手动', desc: '按需' }
        };

        const status = statusConfig[repo.status] || statusConfig['idle'];
        const frequency = frequencyConfig[repo.frequency] || frequencyConfig['medium'];

        return `
            <div class="bg-white rounded-[2.5rem] border border-gray-200/50 shadow-[0_20px_40px_-15px_rgba(0,0,0,0.05)] p-8 hover:shadow-lg transition-shadow duration-300">
                <!-- 仓库头部 -->
                <div class="flex items-start justify-between mb-6">
                    <div class="flex-1">
                        <div class="flex items-center gap-3 mb-3">
                            <div class="px-3 py-1.5 bg-${status.color}-100 text-${status.color}-700 rounded-full text-xs font-medium flex items-center gap-1.5">
                                <span>${status.icon}</span>
                                <span>${status.text}</span>
                            </div>
                            <div class="px-3 py-1.5 bg-${frequency.color}-100 text-${frequency.color}-700 rounded-full text-xs font-medium flex items-center gap-1.5">
                                <span>${frequency.icon}</span>
                                <span>${frequency.text}</span>
                            </div>
                        </div>
                        <h3 class="font-display font-semibold text-2xl text-gray-900 mb-1 font-mono">${repo.repo_id}</h3>
                        <p class="text-sm text-gray-500">最后更新: ${repo.updated_at ? new Date(repo.updated_at).toLocaleString('zh-CN') : '未知'}</p>
                    </div>

                    <div class="flex gap-2">
                        <button onclick="runWorkflowNow('${repo.repo_id}', event)" class="p-2 bg-accent-50 rounded-xl hover:bg-accent-100 transition-colors" title="立即运行">
                            <svg class="w-5 h-5 text-accent-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z"/>
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/>
                            </svg>
                        </button>
                        <button onclick="editRepository('${repo.repo_id}')" class="p-2 bg-gray-50 rounded-xl hover:bg-gray-100 transition-colors" title="编辑">
                            <svg class="w-5 h-5 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2h2.828l8.586-8.586z"/>
                            </svg>
                        </button>
                        <button onclick="deleteRepository('${repo.repo_id}')" class="p-2 bg-red-50 rounded-xl hover:bg-red-100 transition-colors" title="删除">
                            <svg class="w-5 h-5 text-red-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 011-1h2a1 1 0 011 1v3M4 7h16"/>
                            </svg>
                        </button>
                    </div>
                </div>

                <!-- 统计数据 -->
                <div class="grid grid-cols-2 gap-4 mb-6">
                    <div class="bg-gray-50 rounded-xl p-4">
                        <div class="text-xs text-gray-500 mb-1">已采集文章</div>
                        <div class="font-mono text-2xl font-bold text-${frequency.color}-600">${repo.stats.total_collected || 0}</div>
                    </div>
                    <div class="bg-gray-50 rounded-xl p-4">
                        <div class="text-xs text-gray-500 mb-1">总任务数</div>
                        <div class="font-mono text-2xl font-bold text-gray-700">${repo.stats.total_tasks || 0}</div>
                    </div>
                    <div class="bg-gray-50 rounded-xl p-4">
                        <div class="text-xs text-gray-500 mb-1">成功</div>
                        <div class="font-mono text-2xl font-bold text-green-600">${repo.stats.completed_tasks || 0}</div>
                    </div>
                    <div class="bg-gray-50 rounded-xl p-4">
                        <div class="text-xs text-gray-500 mb-1">失败</div>
                        <div class="font-mono text-2xl font-bold text-red-600">${repo.stats.failed_tasks || 0}</div>
                    </div>
                </div>

                <!-- 配置信息 -->
                <div class="space-y-3">
                    <div class="flex items-center justify-between text-sm">
                        <span class="text-gray-500">采集频率</span>
                        <span class="font-medium text-gray-900">${frequency.desc} (${frequency.text})</span>
                    </div>
                    ${repo.stats.last_collection ? `
                        <div class="flex items-center justify-between text-sm">
                            <span class="text-gray-500">最后采集</span>
                            <span class="font-medium text-gray-900">${new Date(repo.stats.last_collection).toLocaleString('zh-CN')}</span>
                        </div>
                    ` : ''}
                    ${repo.frequency_downgraded ? `
                        <div class="flex items-center gap-2 text-sm text-orange-600 bg-orange-50 px-3 py-2 rounded-xl">
                            <svg class="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
                                <path fill-rule="evenodd" d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z" clip-rule="evenodd"/>
                            </svg>
                            <span>已自动降频（达到2000篇）</span>
                        </div>
                    ` : ''}
                </div>
            </div>
        `;
    }).join('');
}

// 搜索过滤
function filterRepositories(searchTerm) {
    const filtered = currentRepositories.filter(repo =>
        repo.repo_id.toLowerCase().includes(searchTerm.toLowerCase())
    );
    displayRepositories(filtered);
}

// 编辑仓库
function editRepository(repoId) {
    currentEditingRepo = currentRepositories.find(r => r.repo_id === repoId);
    if (!currentEditingRepo) return;

    // 填充表单
    document.getElementById('editRepoName').value = repoId;
    document.getElementById('editRepoDisplay').value = repoId;

    // 设置当前频率
    const frequencyInput = document.querySelector(`input[name="editFrequency"][value="${currentEditingRepo.frequency}"]`);
    if (frequencyInput) {
        frequencyInput.checked = true;
    }

    // 显示模态框
    document.getElementById('editModal').classList.remove('hidden');
}

// 关闭编辑模态框
function closeEditModal() {
    document.getElementById('editModal').classList.add('hidden');
    currentEditingRepo = null;
}

// 保存编辑
async function saveEdit() {
    if (!currentEditingRepo) return;

    const newFrequency = document.querySelector('input[name="editFrequency"]:checked').value;
    const repoId = document.getElementById('editRepoName').value;

    try {
        const { owner, name } = splitRepoId(repoId);
        const response = await fetch(`/api/repositories/${owner}/${name}/frequency`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ frequency: newFrequency })
        });

        const result = await response.json();

        if (response.ok && result.success) {
            alert(`✅ ${result.message}`);
            closeEditModal();
            loadRepositories(); // 重新加载
        } else {
            alert('更新失败: ' + (result.detail || result.message));
        }
    } catch (error) {
        console.error('更新失败:', error);
        alert('更新失败: ' + error.message);
    }
}

// 删除仓库
async function deleteRepository(repoId) {
    const confirmed = confirm(`⚠️ 确定要删除仓库 "${repoId}" 吗？\n\n这将：\n• 删除仓库配置\n• 停止所有定时任务\n• 清理采集历史\n\n此操作不可恢复！`);

    if (!confirmed) return;

    try {
        const { owner, name } = splitRepoId(repoId);
        const response = await fetch(`/api/repositories/${owner}/${name}`, {
            method: 'DELETE'
        });

        const result = await response.json();

        if (response.ok && result.success) {
            alert(`✅ ${result.message}`);
            loadRepositories(); // 重新加载
        } else {
            alert('删除失败: ' + (result.detail || result.message));
        }
    } catch (error) {
        console.error('删除失败:', error);
        alert('删除失败: ' + error.message);
    }
}

// 显示错误信息
function showError(message) {
    const container = document.getElementById('repositoryList');
    container.innerHTML = `
        <div class="col-span-2 bg-red-50 border border-red-200 rounded-xl p-6">
            <div class="flex items-center gap-3 text-red-700">
                <svg class="w-6 h-6" fill="currentColor" viewBox="0 0 20 20">
                    <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clip-rule="evenodd"/>
                </svg>
                <span>${message}</span>
            </div>
        </div>
    `;
}

// 辅助函数：将 owner/repo 拆分为数组
function splitRepoId(repoId) {
    const parts = repoId.split('/');
    if (parts.length !== 2) {
        throw new Error(`Invalid repo ID format: ${repoId}`);
    }
    return { owner: parts[0], name: parts[1] };
}

// 更新仓库运行状态
function updateRepoRunningStatus(repoId, isRunning) {
    console.log('='.repeat(50));
    console.log('🔄 开始更新仓库运行状态');
    console.log('仓库ID:', repoId);
    console.log('是否运行中:', isRunning);

    try {
        // 更新统计数据中的"运行中"计数
        console.log('📊 查找统计元素...');
        const runningElement = document.getElementById('runningRepos');
        const idleElement = document.getElementById('idleRepos');

        console.log('runningElement:', runningElement);
        console.log('idleElement:', idleElement);

        if (runningElement && idleElement) {
            const currentRunning = parseInt(runningElement.textContent) || 0;
            const currentIdle = parseInt(idleElement.textContent) || 0;

            console.log('当前运行中数量:', currentRunning);
            console.log('当前空闲中数量:', currentIdle);

            if (isRunning) {
                const newRunning = currentRunning + 1;
                const newIdle = currentIdle > 0 ? currentIdle - 1 : 0;

                console.log('✅ 更新统计显示...');
                console.log('新的运行中数量:', newRunning);
                console.log('新的空闲中数量:', newIdle);

                runningElement.textContent = newRunning;
                idleElement.textContent = newIdle;

                console.log('✅ 统计更新完成！');
            }
        } else {
            console.error('❌ 找不到统计元素！');
            console.log('runningElement存在:', !!runningElement);
            console.log('idleElement存在:', !!idleElement);
        }

        // 更新仓库卡片的状态显示
        console.log('🎴 查找仓库卡片...');
        const repoCards = document.querySelectorAll('#repositoryList > div');
        console.log('找到仓库卡片数量:', repoCards.length);

        repoCards.forEach((card, index) => {
            console.log(`检查卡片 ${index + 1}...`);
            const repoTitleElement = card.querySelector('h3.font-mono');

            if (repoTitleElement) {
                console.log(`卡片 ${index + 1} 标题:`, repoTitleElement.textContent);
            } else {
                console.log(`卡片 ${index + 1} 没有找到标题元素`);
            }

            if (repoTitleElement && repoTitleElement.textContent === repoId) {
                console.log('✅ 找到匹配的仓库卡片！');

                // 使用更可靠的选择器：查找所有可能的状态徽章元素
                const statusBadges = card.querySelectorAll('[class*="px-3"]');
                console.log('找到的状态徽章数量:', statusBadges.length);

                let statusBadge = null;
                for (const badge of statusBadges) {
                    // 查找包含状态相关的徽章（包含 💤 或 ▶️ 图标的）
                    if (badge.textContent.includes('💤') || badge.textContent.includes('▶️') ||
                        badge.textContent.includes('空闲') || badge.textContent.includes('运行中')) {
                        statusBadge = badge;
                        break;
                    }
                }

                console.log('状态徽章元素:', statusBadge);

                if (statusBadge && isRunning) {
                    console.log('✅ 更新状态徽章为运行中...');

                    // 更新状态徽章为运行中
                    statusBadge.className = 'px-3 py-1.5 bg-accent-100 text-accent-700 rounded-full text-xs font-medium flex items-center gap-1.5';
                    statusBadge.innerHTML = '<span>▶️</span><span>运行中</span>';

                    console.log('✅ 状态徽章更新完成！');
                } else {
                    console.log('⚠️ 状态徽章不存在或不需要更新');
                }
            }
        });

        console.log('✅ 仓库状态更新完成！');
        console.log(`仓库 ${repoId} 状态已更新: ${isRunning ? '运行中' : '空闲'}`);
        console.log('='.repeat(50));
    } catch (error) {
        console.error('❌ 更新仓库状态失败:', error);
        console.error('错误堆栈:', error.stack);
    }
}

// 立即运行自动化工作流
async function runWorkflowNow(repoId, event) {
    console.log('='.repeat(60));
    console.log('🎯 用户点击了立即运行按钮！');
    console.log('仓库ID:', repoId);
    console.log('当前时间:', new Date().toLocaleString());
    console.log('='.repeat(60));

    // 直接使用默认文章数量（5篇），避免弹窗阻塞
    const count = 5;

    try {
        // 显示加载状态（如果提供了event对象）
        let button = null;
        let originalText = '';
        if (event && event.target) {
            button = event.target;
            originalText = button.innerHTML;
            button.disabled = true;
            button.innerHTML = '<span class="animate-spin">⏳</span> 启动中...';
        }

        console.log('🚀 调用后端API启动工作流...');

        // 调用后端API
        const { owner, name } = splitRepoId(repoId);
        const response = await fetch(`/api/repositories/${owner}/${name}/run?articles_per_category=${count}`, {
            method: 'POST'
        });

        const result = await response.json();

        if (response.ok && result.success) {
            console.log('🚀 工作流启动成功！');
            console.log('仓库ID:', repoId);
            console.log('任务ID:', result.task_id);

            // 更新UI显示运行中状态
            updateRepoRunningStatus(repoId, true);

            // 显示成功消息和手动跳转按钮
            const progressUrl = `/progress?task_id=${result.task_id}`;
            showSuccessMessage(result.task_id, result.repo, progressUrl);

            // 恢复按钮状态
            if (button) {
                button.disabled = false;
                button.innerHTML = originalText;
            }

        } else {
            console.error('❌ 工作流启动失败:', result);
            alert('启动失败: ' + (result.detail || result.message));

            // 恢复按钮状态
            if (button) {
                button.disabled = false;
                button.innerHTML = originalText;
            }
        }
    } catch (error) {
        console.error('运行工作流失败:', error);
        alert('运行失败: ' + error.message);

        // 恢复按钮状态
        if (event && event.target) {
            const button = event.target;
            button.disabled = false;
            button.innerHTML = '🚀 立即运行';
        }
    }
}

// 显示成功消息
function showSuccessMessage(taskId, repo, progressUrl) {
    // 创建一个临时的成功消息框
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
        <div style="display: flex; align-items: center; gap: 0.75rem; margin-bottom: 1rem;">
            <div style="width: 3rem; height: 3rem; background: #dcfce7; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 1.5rem;">
                ✅
            </div>
            <div>
                <h3 style="font-size: 1.125rem; font-weight: 600; color: #1f2937; margin: 0;">工作流已启动！</h3>
                <p style="font-size: 0.875rem; color: #6b7280; margin: 0.25rem 0 0 0;">任务ID: ${taskId}</p>
            </div>
        </div>
        <div style="display: flex; gap: 0.5rem;">
            <a href="${progressUrl}" style="flex: 1; text-align: center; background: #22c55e; color: white; padding: 0.75rem; border-radius: 0.5rem; text-decoration: none; font-weight: 500; font-size: 0.875rem;">
                📊 查看实时进度
            </a>
            <a href="/tasks" style="flex: 1; text-align: center; background: #f3f4f6; color: #374151; padding: 0.75rem; border-radius: 0.5rem; text-decoration: none; font-weight: 500; font-size: 0.875rem;">
                📋 查看任务列表
            </a>
        </div>
        <button onclick="this.parentElement.remove()" style="position: absolute; top: 0.5rem; right: 0.5rem; background: none; border: none; font-size: 1.25rem; cursor: pointer; color: #9ca3af;">✕</button>
    `;

    document.body.appendChild(messageDiv);

    // 5秒后自动关闭
    setTimeout(() => {
        if (messageDiv.parentElement) {
            messageDiv.remove();
        }
    }, 5000);
}
