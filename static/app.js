let chartInstance = null;

function getHeaders() {
    const key = document.getElementById('api-key-input').value.trim();
    const headers = { 'Content-Type': 'application/json' };
    if (key) headers['x-api-key'] = key;
    return headers;
}

function updateQuickPrompts(filename) {
    const container = document.getElementById('quick-prompts');
    const isSpotify = filename.toLowerCase().includes('spotify');

    const examples = isSpotify
        ? [
            'Топ-10 виконавців за середньою популярністю (мін. 5 треків)',
            'Порівняй середню популярність та енергійність по жанрах',
            'Динаміка кількості релізів по роках за останні 10 років'
        ]
        : [
            'Покажи топ-10 записів за найбільшим числовим показником',
            'Порахуй кількість рядків та середні значення по основній категорії',
            'Виведи зведену статистику по числових колонках'
        ];

    container.innerHTML = '<span class="text-slate-400 py-1">Приклади:</span>' +
        examples.map(q => `<button onclick="setQuestion('${q}')" class="bg-slate-800 hover:bg-slate-700 px-2.5 py-1 rounded text-slate-300">${q}</button>`).join('');
}

async function loadDatasetInfo() {
    try {
        const res = await fetch('/api/info');
        const data = await res.json();
        document.getElementById('dataset-badge').innerText =
            `Файл: ${data.filename} | Рядків: ${data.rows.toLocaleString()} | Колонок: ${data.columns.length}`;
        updateQuickPrompts(data.filename);
    } catch (e) {
        document.getElementById('dataset-badge').innerText = 'Помилка завантаження метаданих';
    }
}

document.getElementById('csv-upload').addEventListener('change', async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const formData = new FormData();
    formData.append('file', file);
    const res = await fetch('/api/upload', { method: 'POST', body: formData });
    const data = await res.json();
    if (res.ok) {
        loadDatasetInfo();
        document.getElementById('ask-result').classList.add('hidden');
        document.getElementById('eda-content').classList.add('hidden');
        document.getElementById('hyp-content').classList.add('hidden');
        document.getElementById('sum-content').classList.add('hidden');
    } else {
        alert(data.detail || 'Помилка завантаження файлу');
    }
});

function switchTab(tab) {
    ['ask', 'eda', 'hypotheses', 'summary'].forEach(t => {
        document.getElementById(`section-${t}`).classList.add('hidden');
        const btn = document.getElementById(`tab-${t}`);
        btn.className = 'tab-btn bg-slate-900 hover:bg-slate-800 text-slate-300 font-medium py-2.5 px-4 rounded-lg text-sm text-left border border-slate-800';
    });
    document.getElementById(`section-${tab}`).classList.remove('hidden');
    document.getElementById(`tab-${tab}`).className = 'tab-btn bg-emerald-600 text-white font-medium py-2.5 px-4 rounded-lg text-sm text-left';
}

function setQuestion(q) {
    document.getElementById('nl-question').value = q;
    runAsk();
}

async function runAsk() {
    const question = document.getElementById('nl-question').value.trim();
    if (!question) return;

    document.getElementById('ask-loader').classList.remove('hidden');
    document.getElementById('ask-result').classList.add('hidden');

    try {
        const res = await fetch('/api/ask', {
            method: 'POST',
            headers: getHeaders(),
            body: JSON.stringify({ question })
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || 'Помилка запиту');
        if (data.error) throw new Error(`${data.error}\nКод:\n${data.generated_code}`);

        document.getElementById('ask-explanation').innerText = data.explanation;
        document.getElementById('ask-code').innerText = data.generated_code;

        const table = document.getElementById('ask-table');
        const scalar = document.getElementById('ask-scalar');
        table.innerHTML = '';
        scalar.classList.add('hidden');

        if (data.scalar_result !== null) {
            scalar.innerText = data.scalar_result;
            scalar.classList.remove('hidden');
        } else if (data.records && data.records.length > 0) {
            const cols = Object.keys(data.records[0]);
            const thead = '<thead class="bg-slate-950 text-slate-400"><tr>' +
                cols.map(c => `<th class="p-2 border-b border-slate-800">${c}</th>`).join('') +
                '</tr></thead>';
            const tbody = '<tbody>' +
                data.records.map(row => '<tr class="border-b border-slate-800/50">' +
                    cols.map(c => `<td class="p-2">${row[c]}</td>`).join('') + '</tr>').join('') +
                '</tbody>';
            table.innerHTML = thead + tbody;
        }

        renderChart(data.records, data.chart);
        document.getElementById('ask-result').classList.remove('hidden');
    } catch (err) {
        alert(err.message);
    } finally {
        document.getElementById('ask-loader').classList.add('hidden');
    }
}

function renderChart(records, chartMeta) {
    const container = document.getElementById('chart-container');
    if (chartInstance) chartInstance.destroy();

    if (!records || records.length === 0 || !chartMeta || chartMeta.type === 'none' || !chartMeta.x_col || !chartMeta.y_col) {
        container.classList.add('hidden');
        return;
    }

    container.classList.remove('hidden');
    const ctx = document.getElementById('result-chart').getContext('2d');
    const labels = records.map(r => r[chartMeta.x_col]);
    const values = records.map(r => Number(r[chartMeta.y_col]));

    chartInstance = new Chart(ctx, {
        type: chartMeta.type === 'line' ? 'line' : 'bar',
        data: {
            labels: labels,
            datasets: [{
                label: chartMeta.y_col,
                data: values,
                backgroundColor: 'rgba(16, 185, 129, 0.6)',
                borderColor: 'rgb(16, 185, 129)',
                borderWidth: 2,
                tension: 0.25
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { labels: { color: '#cbd5e1' } } },
            scales: {
                x: { ticks: { color: '#94a3b8' }, grid: { color: '#1e293b' } },
                y: { ticks: { color: '#94a3b8' }, grid: { color: '#1e293b' } }
            }
        }
    });
}

async function runEDA() {
    document.getElementById('eda-loader').classList.remove('hidden');
    document.getElementById('eda-content').classList.add('hidden');
    try {
        const res = await fetch('/api/auto-eda', { method: 'POST', headers: getHeaders() });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail);
        const r = data.ai_report;
        document.getElementById('eda-content').innerHTML = `
            <div class="bg-slate-900 border border-slate-800 rounded-lg p-4">
                <h3 class="text-emerald-400 font-bold text-sm mb-1">Огляд структури</h3>
                <p class="text-sm text-slate-300">${r.dataset_overview}</p>
            </div>
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div class="bg-slate-900 border border-slate-800 rounded-lg p-4">
                    <h3 class="text-amber-400 font-bold text-sm mb-2">Проблеми якості даних</h3>
                    <ul class="list-disc pl-5 text-sm text-slate-300 space-y-1">${r.data_quality_issues.map(i => `<li>${i}</li>`).join('')}</ul>
                </div>
                <div class="bg-slate-900 border border-slate-800 rounded-lg p-4">
                    <h3 class="text-sky-400 font-bold text-sm mb-2">Рекомендації з очищення</h3>
                    <ul class="list-disc pl-5 text-sm text-slate-300 space-y-1">${r.cleaning_recommendations.map(i => `<li>${i}</li>`).join('')}</ul>
                </div>
            </div>
            <div class="bg-slate-900 border border-slate-800 rounded-lg p-4">
                <h3 class="text-emerald-400 font-bold text-sm mb-2">Ключові патерни</h3>
                <ul class="list-disc pl-5 text-sm text-slate-300 space-y-1">${r.key_patterns.map(i => `<li>${i}</li>`).join('')}</ul>
            </div>
        `;
        document.getElementById('eda-content').classList.remove('hidden');
    } catch (e) {
        alert(e.message);
    } finally {
        document.getElementById('eda-loader').classList.add('hidden');
    }
}

async function runHypotheses() {
    document.getElementById('hyp-loader').classList.remove('hidden');
    document.getElementById('hyp-content').classList.add('hidden');
    try {
        const res = await fetch('/api/hypotheses', { method: 'POST', headers: getHeaders() });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail);
        document.getElementById('hyp-content').innerHTML = data.hypotheses.map((h, idx) => `
            <div class="bg-slate-900 border border-slate-800 rounded-lg p-4 space-y-2">
                <div class="text-xs font-bold text-emerald-400">ГІПОТЕЗА #${idx + 1}</div>
                <h3 class="font-bold text-sm text-slate-100">${h.title}</h3>
                <p class="text-sm text-slate-300">${h.description}</p>
                <div class="bg-slate-950 p-2.5 rounded text-xs text-amber-300 border border-slate-800">
                    <strong>Цифри:</strong> ${h.evidence_from_data}
                </div>
                <div class="text-xs text-slate-400"><strong>Перевірка:</strong> ${h.how_to_test}</div>
            </div>
        `).join('');
        document.getElementById('hyp-content').classList.remove('hidden');
    } catch (e) {
        alert(e.message);
    } finally {
        document.getElementById('hyp-loader').classList.add('hidden');
    }
}

async function runSummary() {
    document.getElementById('sum-loader').classList.remove('hidden');
    document.getElementById('sum-content').classList.add('hidden');
    try {
        const res = await fetch('/api/summary', { method: 'POST', headers: getHeaders() });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail);
        document.getElementById('sum-content').innerHTML = `
            <div class="border-l-4 border-emerald-500 pl-3">
                <div class="text-xs uppercase text-emerald-400 font-bold">Головний висновок</div>
                <h3 class="text-base font-bold text-white mt-0.5">${data.headline}</h3>
            </div>
            <div>
                <h4 class="text-xs font-bold uppercase text-slate-400 mb-1.5">Ключові факти</h4>
                <ul class="list-disc pl-5 text-sm text-slate-300 space-y-1">${data.what_happened.map(i => `<li>${i}</li>`).join('')}</ul>
            </div>
            <div class="bg-slate-950 p-3.5 rounded border border-slate-800">
                <h4 class="text-xs font-bold uppercase text-amber-400 mb-1">Значення для продукту</h4>
                <p class="text-sm text-slate-300">${data.why_it_matters}</p>
            </div>
            <div>
                <h4 class="text-xs font-bold uppercase text-emerald-400 mb-1.5">Рекомендовані дії</h4>
                <ul class="list-decimal pl-5 text-sm text-slate-300 space-y-1">${data.action_items.map(i => `<li>${i}</li>`).join('')}</ul>
            </div>
        `;
        document.getElementById('sum-content').classList.remove('hidden');
    } catch (e) {
        alert(e.message);
    } finally {
        document.getElementById('sum-loader').classList.add('hidden');
    }
}

loadDatasetInfo();