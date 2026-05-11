// 设置页面JavaScript

let currentApiSettings = {};
let currentSchedulerSettings = {};
let currentSystemSettings = {};

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    loadSettings();
    initializeTabs();
});

// 初始化标签切换
function initializeTabs() {
    const tabs = document.querySelectorAll('.setting-tab');
    tabs.forEach(tab => {
        tab.addEventListener('click', function() {
            // 移除所有激活状态
            tabs.forEach(t => t.classList.remove('bg-accent-50'));
            document.querySelectorAll('.setting-section').forEach(s => s.classList.add('hidden'));

            // 激活当前标签
            this.classList.add('bg-accent-50');
            const section = this.getAttribute('data-section');
            document.getElementById(`section-${section}`).classList.remove('hidden');
        });
    });

    // 默认激活第一个标签
    tabs[0].click();
}

// 加载设置
async function loadSettings() {
    try {
        // 这里应该从API加载现有设置
        // 目前使用默认值
        currentApiSettings = {
            deepseek_key: '',
            r2_account_id: '',
            r2_bucket_name: ''
        };

        currentSchedulerSettings = {
            enabled: true,
            daily_time: '02:00',
            articles_per_category: 15
        };

        currentSystemSettings = {
            log_level: 'INFO'
        };

        // 填充表单
        populateSettings();

    } catch (error) {
        console.error('加载设置失败:', error);
    }
}

// 填充设置到表单
function populateSettings() {
    // API设置
    document.getElementById('deepseekKey').value = currentApiSettings.deepseek_key || '';
    document.getElementById('r2AccountId').value = currentApiSettings.r2_account_id || '';
    document.getElementById('r2BucketName').value = currentApiSettings.r2_bucket_name || '';

    // 调度器设置
    document.getElementById('schedulerEnabled').checked = currentSchedulerSettings.enabled;
    document.getElementById('dailyTime').value = currentSchedulerSettings.daily_time || '02:00';
    document.getElementById('articlesPerCategory').value = currentSchedulerSettings.articles_per_category || 15;

    // 系统设置
    document.getElementById('logLevel').value = currentSystemSettings.log_level || 'INFO';
}

// 切换设置部分
function showSettingSection(section) {
    // 隐藏所有部分
    document.querySelectorAll('.setting-section').forEach(s => s.classList.add('hidden'));

    // 显示选中的部分
    document.getElementById(`section-${section}`).classList.remove('hidden');
}

// 保存API设置
async function saveApiSettings() {
    const settings = {
        deepseek_key: document.getElementById('deepseekKey').value,
        r2_account_id: document.getElementById('r2AccountId').value,
        r2_bucket_name: document.getElementById('r2BucketName').value
    };

    try {
        // TODO: 实际保存到后端API
        alert('✅ API设置已保存（演示）');
        currentApiSettings = settings;

    } catch (error) {
        alert('保存失败: ' + error.message);
    }
}

// 测试API连接
async function testApiConnection() {
    const deepseekKey = document.getElementById('deepseekKey').value;

    if (!deepseekKey) {
        alert('请先填写DeepSeek API Key');
        return;
    }

    try {
        // 测试DeepSeek API
        const response = await fetch('/api/test/deepseek', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ api_key: deepseekKey })
        });

        if (response.ok) {
            alert('✅ API连接测试成功！');
        } else {
            const result = await response.json();
            alert('❌ API连接失败: ' + (result.detail || '未知错误'));
        }

    } catch (error) {
        alert('测试失败: ' + error.message);
    }
}

// 保存调度器设置
async function saveSchedulerSettings() {
    const settings = {
        enabled: document.getElementById('schedulerEnabled').checked,
        daily_time: document.getElementById('dailyTime').value,
        articles_per_category: parseInt(document.getElementById('articlesPerCategory').value)
    };

    try {
        // TODO: 实际保存到后端API
        alert('✅ 调度器设置已保存（演示）');
        currentSchedulerSettings = settings;

    } catch (error) {
        alert('保存失败: ' + error.message);
    }
}

// 保存系统设置
async function saveSystemSettings() {
    const settings = {
        log_level: document.getElementById('logLevel').value
    };

    try {
        // TODO: 实际保存到后端API
        alert('✅ 系统设置已保存（演示）');
        currentSystemSettings = settings;

    } catch (error) {
        alert('保存失败: ' + error.message);
    }
}

// 清空缓存
async function clearCache() {
    if (!confirm('确定要清空缓存吗？这将删除所有临时文件。')) return;

    try {
        const response = await fetch('/api/system/clear-cache', {
            method: 'POST'
        });

        if (response.ok) {
            alert('✅ 缓存已清空');
        } else {
            alert('清空缓存失败');
        }

    } catch (error) {
        alert('清空缓存失败: ' + error.message);
    }
}

// 导出配置
function exportConfig() {
    const config = {
        api: currentApiSettings,
        scheduler: currentSchedulerSettings,
        system: currentSystemSettings,
        exported_at: new Date().toISOString()
    };

    const dataStr = JSON.stringify(config, null, 2);
    const dataBlob = new Blob([dataStr], { type: 'application/json' });
    const url = URL.createObjectURL(dataBlob);

    const link = document.createElement('a');
    link.href = url;
    link.download = `autoblog-config-${new Date().toISOString().split('T')[0]}.json`;
    link.click();

    URL.revokeObjectURL(url);
    alert('✅ 配置已导出');
}
