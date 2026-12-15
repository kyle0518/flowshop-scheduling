import {limits, parseGrid, presets, scheduleCSV} from './solver.mjs';

const $ = id => document.getElementById(id);
const buttons = [...document.querySelectorAll('button[data-view]')];
const colors = ['#a8d5bf', '#a9c9e9', '#f5c58e', '#cebdeb', '#f1aaa9', '#b5d090',
  '#a1d1d6', '#e0c8a1', '#aac5b1', '#b1bddc', '#d8b4cf', '#9ed0ed', '#f6dfa0',
  '#b9d1cb', '#f3baa1', '#c3badf'];
const methodLabels = { sa: 'Annealed order', neh: 'NEH order', exact: 'Exact solution' };
const modeHelp = {sa: 'Start with the NEH order; try seeded job swaps while cooling.',
  neh: 'Insert jobs by decreasing total processing time. Fast, deterministic and not always optimal.',
  exact: 'Try every permutation and certify the shortest schedule. Up to 8 jobs.'};
const defaultMessage = 'Select an operation or job to inspect its start and finish.';
let worker, serial = 0, output, view = 'result', selectedJob = -1, selectedOp = '';
let changed = false, task, stages = [];

function node(tag, attrs = {}, text) {
  const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
  if (text !== undefined) el.textContent = text;
  return el;
}

function label(tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}

function updateButtons() {
  const busy = Boolean(worker);
  $('solve').disabled = busy;
  $('cancel').hidden = !busy;
  $('csv').disabled = busy || !output || changed;
  $('results').setAttribute('aria-busy', String(busy));
  $('results').dataset.stale = String(changed);
}

function warning(message = '') {
  $('error').hidden = !message;
  $('error').textContent = message;
}

function abort(message) {
  if (worker) {
    worker.terminate();
    worker = null;
    serial++;
  }
  if (message) $('status').textContent = message;
  updateButtons();
}

function edited() {
  changed = true;
  abort('Settings changed. Solve again to export a new schedule.');
  warning();
}

function loadPreset(initial = false) {
  const entry = presets[$('preset').value];
  if (entry) {
    $('grid').value = entry.times.map(row => row.join(' ')).join('\n');
    $('presetNote').textContent = entry.note;
    if (entry.times[0].length > limits.exactJobs && $('method').value === 'exact') {
      $('method').value = 'sa';
    }
  } else {
    $('gridDetails').open = true;
    $('presetNote').textContent = 'The grid is edited and solved locally.';
  }
  refreshMethod();
  if (!initial) edited();
}

function refreshMethod() {
  const sa = $('method').value === 'sa';
  // Disable hidden numeric inputs so min/max validation never blocks NEH/exact.
  $('settings').hidden = $('settings').disabled = !sa;
  $('methodNote').textContent = modeHelp[$('method').value];
}

function current() { return output[view]; }
function jobName(job) { return 'J' + (job + 1); }
function stageName(machine) { return stages[machine] || 'Machine ' + (machine + 1); }

function renderScore() {
  const result = output.result;
  const before = output.natural.makespan;
  const base = output.baseline.makespan;
  $('resultLabel').textContent = methodLabels[output.mode];
  $('makespan').textContent = result.makespan;
  $('originalScore').textContent = before;
  $('nehScore').textContent = base;
  $('certificate').textContent = output.mode === 'exact' ? 'Proved optimal' :
    output.optimal ? 'Matches lower bound' : 'Lower bound: ' + output.lowerBound;
  const delta = before - result.makespan;
  $('savings').textContent = delta ? delta + ' units saved' : 'No change';
  const step = base - result.makespan;
  $('nehDelta').textContent = step ? step + ' units saved vs. NEH' : 'Same makespan';
  $('scores').hidden = $('visual').hidden = false;
  $('waiting').hidden = true;
  renderSchedule();
}

function niceTick(max) {
  const raw = max / 6;
  const factor = 10 ** Math.floor(Math.log10(raw));
  return Math.max(1, ([1, 2, 5, 10].find(n => n >= raw / factor) || 10) * factor);
}

function renderChart(result) {
  const svg = $('chart'), width = 760, left = 112, right = 21, pitch = 45, top = 33;
  const machineCount = stages.length;
  const floor = top + pitch * machineCount;
  const height = floor + 36;
  const domain = Math.max(1, output.natural.makespan, output.baseline.makespan, output.result.makespan);
  const x = n => left + (width - left - right) * n / domain;
  svg.setAttribute('viewBox', '0 0 ' + width + ' ' + height);
  svg.setAttribute('aria-label', 'Machine Gantt, ' + machineCount + ' lanes, makespan ' + result.makespan);
  svg.replaceChildren(node('title', {}, 'Machine Gantt. Job buttons and operation table provide a text alternative.'));
  for (let m = 0; m < machineCount; m++) {
    const y = top + m * pitch;
    svg.append(node('rect', {x: left, y, width: width - left - right, height: pitch - 3, rx: 5, class: 'lane'}));
    svg.append(node('text', {x: left - 10, y: y + 25, 'text-anchor': 'end', class: 'lane-label'}, stageName(m)));
  }
  for (let t = 0; t <= domain; t += niceTick(domain)) {
    svg.append(node('line', {x1:x(t), x2:x(t), y1:top - 3, y2:floor + 2, class:'gridline'}));
    svg.append(node('text', {x:x(t), y:floor + 22, 'text-anchor':'middle', class:'axis'}, t));
  }
  for (const op of result.operations) {
    const {job, machine, start, finish, duration} = op;
    const y = top + machine * pitch + 7, w = x(finish) - x(start);
    const mark = node('g', {
      class:'operation', 'data-job':job, 'data-machine':machine,
      'aria-label':jobName(job) + ' · ' + stageName(machine) + ' · start ' + start + ', duration ' + duration + ', finish ' + finish
    });
    mark.append(node('title', {}, mark.getAttribute('aria-label')));
    // True footprint for positive operations; a diamond denotes zero duration.
    if (w > 0) {
      mark.append(node('rect', {x:x(start), y, width:w, height:27, rx:3, fill:colors[job], class:'mark'}));
    } else {
      mark.append(node('path', {d:'M'+x(start)+','+(y+7)+'l6,6l-6,6l-6,-6Z', fill:colors[job], class:'mark'}));
    }
    if (w >= 24) {
      mark.append(node('text', {x:x(start)+w/2, y:y+18, 'text-anchor':'middle'}, jobName(job)));
    }
    mark.addEventListener('click', () => {
      selectedJob = selectedJob === job && selectedOp === job + '/' + machine ? -1 : job;
      selectedOp = selectedJob >= 0 ? job + '/' + machine : '';
      renderSelection();
    });
    svg.append(mark);
  }
  svg.append(node('line', {x1:x(result.makespan), x2:x(result.makespan), y1:26, y2:floor+2, class:'end', 'pointer-events':'none'}));
  const markerX = x(result.makespan);
  const nearStart = markerX < left + 80;
  svg.append(node('text', {x:nearStart ? markerX+5 : markerX-5, y:19,
    'text-anchor':nearStart ? 'start' : 'end', class:'end-label'}, 'Finish ' + result.makespan));
}

function renderSchedule() {
  const result = current();
  const method = view === 'result' ? methodLabels[output.mode] : view === 'baseline' ? 'NEH' : 'Original order';
  const count = result.evaluations;
  const evalInfo = count === undefined ? '' : ' · ' + count.toLocaleString('en-US') +
    (view === 'result' && output.mode === 'sa' ? ' SA evaluations' : ' evaluations');
  $('comparison').textContent = method + ' · ' + result.makespan + ' time units' + evalInfo;
  for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.view === view));
  renderChart(result);
  const order = $('order');
  order.replaceChildren(label('span', 'Job order'));
  for (const job of result.order) {
    const button = label('button', jobName(job));
    button.type = 'button';
    button.dataset.job = job;
    button.style.backgroundColor = colors[job];
    button.addEventListener('click', () => {
      selectedJob = selectedJob === job ? -1 : job;
      selectedOp = '';
      renderSelection();
    });
    order.append(button);
  }
  renderTable(result.operations);
  renderSelection();
}

function renderTable(operations) {
  const rows = operations.map(({position,job,machine,start,duration,finish}) => {
    const tr = document.createElement('tr');
    tr.append(...[position, jobName(job), stageName(machine), start, duration, finish].map(x => label('td', x)));
    return tr;
  });
  $('operationRows').replaceChildren(...rows);
}

function renderSelection() {
  for (const mark of $('chart').querySelectorAll('.operation')) {
    const active = +mark.dataset.job === selectedJob;
    mark.classList.toggle('dim', selectedJob >= 0 && !active);
    mark.classList.toggle('selected', active);
  }
  for (const button of $('order').querySelectorAll('button')) {
    button.setAttribute('aria-pressed', String(+button.dataset.job === selectedJob));
  }
  const detail = current().operations.filter(op => op.job === selectedJob);
  const active = detail.find(op => selectedOp === op.job + '/' + op.machine);
  $('inspect').textContent = active ? jobName(active.job) + ' on ' + stageName(active.machine) +
      ': starts at ' + active.start + ', runs for ' + active.duration + ', finishes at ' + active.finish + '.'
    : detail.length ? jobName(selectedJob) + ' · ' + detail.map(op => stageName(op.machine) + ' ' +
      op.start + '–' + op.finish).join(' · ') : defaultMessage;
}

function dispatch(event) {
  event?.preventDefault();
  abort();
  warning();
  try {
    const instance = parseGrid($('grid').value);
    const mode = $('method').value;
    if (mode === 'exact' && instance.jobs > limits.exactJobs) {
      throw Error('Exact enumeration supports at most 8 jobs. Use NEH or simulated annealing for this grid.');
    }
    const options = {mode, seed:$('seed').valueAsNumber, swaps:$('budget').valueAsNumber,
      temperature:$('temperature').valueAsNumber};
    const preset = presets[$('preset').value];
    task = {name: preset?.name || 'Custom grid',
      stages: preset?.stages || Array.from({length:instance.machines},(_, i) => 'Machine ' + (i+1))};
    const id = ++serial;
    worker = new Worker('worker.mjs', {type:'module'});
    worker.addEventListener('message', ({data}) => {
      if (id !== serial) return;
      abort();
      if (data.error) {
        warning(data.error);
        $('status').textContent = 'Solve failed. Adjust the inputs and try again.';
        return;
      }
      output = data.result;
      stages = task.stages;
      $('instanceLabel').textContent = task.name + ' · ' + instance.jobs + ' jobs × ' + instance.machines + ' machines';
      changed = false;
      view = 'result';
      selectedJob = -1;
      selectedOp = '';
      renderScore();
      $('status').textContent = output.result.makespan + ' time units · ' + methodLabels[mode] + '.';
      updateButtons();
    });
    worker.addEventListener('error', e => {
      if (id !== serial) return;
      e.preventDefault();
      abort('Unable to start the local solver.');
      warning('Open the demo over HTTP with a current browser that supports module Workers.');
    });
    worker.postMessage({times:instance.rows, options});
    $('status').textContent = 'Solving on this device…';
    updateButtons();
  } catch (e) {
    warning(e.message);
    $('status').textContent = 'Check the settings and try again.';
  }
}

$('preset').addEventListener('change', () => loadPreset());
$('grid').addEventListener('input', () => {
  $('preset').value = 'custom';
  $('presetNote').textContent = 'The grid is edited and solved locally.';
  edited();
});
$('method').addEventListener('change', () => { refreshMethod(); edited(); });
for (const id of ['seed','budget','temperature']) $(id).addEventListener('input', edited);
$('setup').addEventListener('submit', dispatch);
$('cancel').addEventListener('click', () => abort('Run canceled. No new result was applied.'));
for (const button of buttons) button.addEventListener('click', () => {
  view = button.dataset.view;
  selectedOp = '';
  renderSchedule();
});
$('csv').addEventListener('click', () => {
  if (!output || changed) return;
  const file = new Blob([scheduleCSV(current())], {type:'text/csv;charset=utf-8'});
  const url = URL.createObjectURL(file), link = document.createElement('a');
  link.href = url;
  link.download = 'flow-shop-' + view + '.csv';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
});

loadPreset(true);
dispatch();
