const state = {
  tasks: [],
  strategy: 'smart',
  apiBase: 'http://localhost:8000',
  loading: false,
};

const els = {
  strategy: document.getElementById('strategySelect'),
  apiBase: document.getElementById('apiBaseInput'),
  analyze: document.getElementById('analyzeBtn'),
  suggest: document.getElementById('suggestBtn'),
  status: document.getElementById('statusText'),
  taskForm: document.getElementById('taskForm'),
  taskList: document.getElementById('taskList'),
  taskTemplate: document.getElementById('taskTemplate'),
  taskCount: document.getElementById('taskCount'),
  clearTasks: document.getElementById('clearTasks'),
  jsonInput: document.getElementById('jsonInput'),
  loadJson: document.getElementById('loadJsonBtn'),
  results: document.getElementById('results'),
};

function setStatus(message, type = 'info') {
  els.status.textContent = message;
  els.status.dataset.type = type;
}

function setLoading(isLoading) {
  state.loading = isLoading;
  els.analyze.disabled = isLoading;
  els.suggest.disabled = isLoading;
  els.analyze.textContent = isLoading ? 'Processing…' : 'Analyze Tasks';
  els.suggest.textContent = isLoading ? 'Loading…' : 'Get Suggestions';
}

function renderTasks() {
  els.taskList.innerHTML = '';
  state.tasks.forEach((task) => {
    const node = els.taskTemplate.content.firstElementChild.cloneNode(true);
    node.querySelector('.task-title').textContent = `${task.title} (${task.id})`;
    node.querySelector('.task-meta').textContent = [
      task.due_date ? `Due ${task.due_date}` : 'No due date',
      `${task.estimated_hours}h`,
      `Importance ${task.importance}`,
    ].join(' • ');
    node.querySelector('.remove-task').addEventListener('click', () => {
      state.tasks = state.tasks.filter((t) => t.id !== task.id);
      renderTasks();
    });
    els.taskList.appendChild(node);
  });
  els.taskCount.textContent = state.tasks.length;
}

function parseDependencies(raw) {
  if (!raw) return [];
  return raw
    .split(',')
    .map((token) => token.trim())
    .filter(Boolean);
}

function serializeTaskForm(form) {
  const formData = new FormData(form);
  return {
    id: formData.get('id').trim(),
    title: formData.get('title').trim(),
    due_date: formData.get('due_date') || null,
    estimated_hours: Number(formData.get('estimated_hours') || 0),
    importance: Number(formData.get('importance') || 1),
    dependencies: parseDependencies(formData.get('dependencies')),
  };
}

async function analyzeTasks() {
  if (!state.tasks.length) {
    setStatus('Add at least one task before analyzing.', 'error');
    return;
  }
  setLoading(true);
  try {
    const res = await fetch(`${state.apiBase}/api/tasks/analyze/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        strategy: state.strategy,
        tasks: state.tasks,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || 'Failed to analyze tasks.');
    }
    renderResults(data.tasks || []);
    setStatus(`Analyzed ${data.count} tasks via ${data.strategy_label}.`, 'success');
  } catch (error) {
    console.error(error);
    setStatus(error.message, 'error');
  } finally {
    setLoading(false);
  }
}

async function fetchSuggestions() {
  setLoading(true);
  try {
    const res = await fetch(`${state.apiBase}/api/tasks/suggest/?strategy=${state.strategy}`);
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || 'Failed to load suggestions.');
    }
    renderResults(data.suggestions || []);
    setStatus(`Top ${data.count} suggestions via ${data.strategy_label}.`, 'success');
  } catch (error) {
    console.error(error);
    setStatus(error.message, 'error');
  } finally {
    setLoading(false);
  }
}

function renderResults(tasks) {
  els.results.innerHTML = '';
  if (!tasks.length) {
    els.results.innerHTML = '<p>No results yet.</p>';
    return;
  }
  tasks.forEach((task, index) => {
    const wrapper = document.createElement('article');
    wrapper.className = 'result-item';
    const bandClass = `band-${(task.priority_band || 'low').toLowerCase()}`;
    wrapper.innerHTML = `
      <div class="result-header">
        <h3>${index + 1}. ${task.title} <small>(${task.id})</small></h3>
        <span class="score-pill ${bandClass}">
          ${task.priority_band || 'Unknown'} • ${task.score ?? '?'}
        </span>
      </div>
      <div class="result-meta">
        <span>Due: ${task.due_date || 'n/a'}</span>
        <span>Effort: ${task.estimated_hours}h</span>
        <span>Importance: ${task.importance}</span>
        <span>Dependencies: ${task.dependencies?.length || 0}</span>
      </div>
      <p>${task.explanation || 'No explanation provided.'}</p>
    `;
    els.results.appendChild(wrapper);
  });
}

function loadJsonTasks() {
  const value = els.jsonInput.value.trim();
  if (!value) {
    setStatus('Paste a JSON array first.', 'error');
    return;
  }
  try {
    const parsed = JSON.parse(value);
    if (!Array.isArray(parsed)) {
      throw new Error('JSON must be an array of task objects.');
    }
    state.tasks = parsed.map((task) => ({
      id: task.id,
      title: task.title,
      due_date: task.due_date || null,
      estimated_hours: Number(task.estimated_hours || 0),
      importance: Number(task.importance || 1),
      dependencies: task.dependencies || [],
    }));
    renderTasks();
    setStatus(`Loaded ${state.tasks.length} task(s) from JSON.`, 'success');
  } catch (error) {
    console.error(error);
    setStatus(error.message, 'error');
  }
}

function init() {
  els.strategy.addEventListener('change', (event) => {
    state.strategy = event.target.value;
  });

  els.apiBase.addEventListener('change', (event) => {
    state.apiBase = event.target.value.trim().replace(/\/$/, '');
  });

  els.taskForm.addEventListener('submit', (event) => {
    event.preventDefault();
    const task = serializeTaskForm(event.target);
    if (state.tasks.some((t) => t.id === task.id)) {
      setStatus(`Task ID "${task.id}" already exists.`, 'error');
      return;
    }
    state.tasks.push(task);
    event.target.reset();
    renderTasks();
    setStatus(`Added task "${task.title}".`, 'success');
  });

  els.clearTasks.addEventListener('click', () => {
    state.tasks = [];
    renderTasks();
    setStatus('Cleared task list.', 'info');
  });

  els.loadJson.addEventListener('click', loadJsonTasks);
  els.analyze.addEventListener('click', analyzeTasks);
  els.suggest.addEventListener('click', fetchSuggestions);

  renderTasks();
  setStatus('Ready. Add tasks or load a JSON payload to begin.', 'info');
}

init();

