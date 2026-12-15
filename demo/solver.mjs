// Browser implementation of the permutation flow-shop objective and a bounded SA.
export const limits = Object.freeze({jobs: 16, machines: 8, duration: 999, swaps: 40000, exactJobs: 8});

export const presets = Object.freeze({
  bench: Object.freeze({
    name: 'Repair bench', note: 'Five components pass through preparation, repair and inspection.',
    stages: Object.freeze(['Preparation', 'Repair', 'Inspection']),
    times: Object.freeze([[4, 7, 3, 9, 2], [9, 4, 8, 3, 6], [5, 8, 2, 6, 9]].map(Object.freeze))
  }),
  print: Object.freeze({
    name: 'Print studio', note: 'Ten jobs share plate-making, print, drying and finishing.',
    stages: Object.freeze(['Plates', 'Print', 'Dry', 'Finish']),
    times: Object.freeze([[11, 24, 16, 19, 4, 15, 8, 7, 12, 19], [4, 21, 15, 8, 20, 5, 18, 24, 13, 5],
      [7, 3, 8, 10, 19, 7, 12, 21, 9, 17], [14, 4, 23, 16, 12, 15, 5, 11, 9, 20]].map(Object.freeze))
  }),
});

function integer(value, min, max, name) {
  if (!Number.isInteger(value) || value < min || value > max) {
    throw new RangeError(name + ' must be a whole number from ' + min + ' to ' + max + '.');
  }
}

export function problem(grid) {
  if (!Array.isArray(grid)) throw Error('Enter one row of times per machine.');
  integer(grid.length, 1, limits.machines, 'Machines');
  if (!Array.isArray(grid[0])) throw Error('Enter at least one processing time.');
  const jobs = grid[0].length;
  integer(jobs, 1, limits.jobs, 'Jobs');
  const rows = grid.map((row, m) => {
    if (!Array.isArray(row) || row.length !== jobs) throw Error('Machine ' + (m + 1) + ' must have ' + jobs + ' times.');
    return Array.from(row, (n, j) => {
      integer(n, 0, limits.duration, 'Machine ' + (m + 1) + ', job ' + (j + 1));
      return n;
    });
  });
  const byJob = Array.from({length: jobs}, (_, j) => Float64Array.from(rows, row => row[j]));
  return {jobs, machines: rows.length, rows, byJob};
}

export function parseGrid(text) {
  if (typeof text !== 'string' || text.length > 16000) throw Error('Paste no more than 16,000 characters.');
  const lines = text.trim().split(/\r?\n/).filter(line => line.trim());
  try {
    return problem(lines.map(line => line.trim().split(/\s*,\s*|\s+/).map(field => {
      if (!/^\d+$/.test(field)) throw Error('Use only nonnegative whole numbers, separated by commas or spaces.');
      return Number(field);
    })));
  } catch (error) {
    throw Error(lines.length ? error.message : 'Enter one row of times per machine.');
  }
}

function checkOrder(instance, order) {
  if ((!Array.isArray(order) && !ArrayBuffer.isView(order)) || order.length !== instance.jobs ||
      new Set(order).size !== instance.jobs || !Array.from(order).every(j => Number.isInteger(j) && j >= 0 && j < instance.jobs)) {
    throw Error('Job order must contain each job exactly once.');
  }
}

function evaluate(instance, order, finish, rows) {
  finish.fill(0);
  for (let p = 0; p < order.length; p++) {
    const job = order[p];
    let available = 0;
    for (let machine = 0; machine < instance.machines; machine++) {
      const duration = instance.byJob[job][machine];
      const start = Math.max(available, finish[machine]);
      available = start + duration;
      finish[machine] = available;
      if (rows) rows.push({position: p + 1, job, machine, start, duration, finish: available});
    }
  }
  return finish[instance.machines - 1];
}

export function schedule(instance, order) {
  checkOrder(instance, order);
  const operations = [];
  const makespan = evaluate(instance, order, new Float64Array(instance.machines), operations);
  return {order: Array.from(order), makespan, operations};
}

export function workloadBound({rows, byJob}) {
  // Each machine must process all its jobs, and each job passes every machine.
  const sum = times => times.reduce((a, b) => a + b, 0);
  return Math.max(...rows.map(sum), ...byJob.map(sum));
}

export function neh(instance) {
  const totals = instance.byJob.map(times => times.reduce((a, b) => a + b, 0));
  const priority = Array.from({length: instance.jobs}, (_, i) => i).sort((a, b) => totals[b] - totals[a] || a - b);
  let order = [];
  const scratch = new Float64Array(instance.machines);
  let evaluations = 0;
  for (const job of priority) {
    let best, score = Infinity;
    for (let i = 0; i <= order.length; i++) {
      const candidate = order.slice();
      candidate.splice(i, 0, job);
      const value = evaluate(instance, candidate, scratch);
      evaluations++;
      // Deterministic ties: select the first best insertion.
      if (value < score) { best = candidate; score = value; }
    }
    order = best;
  }
  return {...schedule(instance, order), evaluations};
}

function generator(seed) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function anneal(instance, initial, {seed, swaps, temperature}) {
  integer(seed, 0, 4294967295, 'Seed');
  integer(swaps, 1, limits.swaps, 'Swap budget');
  if (!Number.isFinite(temperature) || temperature < .1 || temperature > 5000) {
    throw Error('Starting temperature must be from 0.1 to 5,000.');
  }
  checkOrder(instance, initial);
  let current = Array.from(initial), best = current.slice();
  const scratch = new Float64Array(instance.machines);
  let score = evaluate(instance, current, scratch), bestValue = score;
  let accepted = 0, evaluations = 1;
  const rand = generator(seed);
  // Logarithmic interpolation gives geometric cooling. Finish at 1% of T0
  // so the absolute evaluation budget, not a threshold, limits the search.
  const cooling = Math.exp(Math.log(.01) / Math.max(1, swaps - 1));
  let t = temperature;
  for (let i = 0; instance.jobs > 1 && i < swaps; i++, t *= cooling) {
    const a = Math.floor(rand() * instance.jobs);
    let b = Math.floor(rand() * (instance.jobs - 1));
    if (b >= a) b++;
    [current[a], current[b]] = [current[b], current[a]];
    const value = evaluate(instance, current, scratch);
    evaluations++;
    if (value <= score || rand() < Math.exp((score - value) / t)) {
      accepted++;
      score = value;
      if (score < bestValue) { bestValue = score; best = current.slice(); }
    } else {
      [current[a], current[b]] = [current[b], current[a]];
    }
  }
  return {...schedule(instance, best), accepted, evaluations};
}

export function exact(instance) {
  if (instance.jobs > limits.exactJobs) {
    throw Error('Exact enumeration is available for at most ' + limits.exactJobs + ' jobs.');
  }
  const scratch = new Float64Array(instance.machines);
  const order = Array.from({length: instance.jobs}, (_, i) => i);
  let best, bestValue = Infinity, evaluations = 0;
  function enumerate(i) {
    if (i === order.length) {
      const value = evaluate(instance, order, scratch);
      evaluations++;
      if (value < bestValue) { bestValue = value; best = order.slice(); }
      return;
    }
    for (let j = i; j < order.length; j++) {
      [order[i], order[j]] = [order[j], order[i]];
      enumerate(i + 1);
      [order[i], order[j]] = [order[j], order[i]];
    }
  }
  enumerate(0);
  return {...schedule(instance, best), evaluations};
}

export function solve(instance, options) {
  const natural = schedule(instance, Array.from({length: instance.jobs}, (_, i) => i));
  const baseline = neh(instance);
  const mode = options.mode;
  let result;
  if (mode === 'sa') result = anneal(instance, baseline.order, options);
  else if (mode === 'exact') result = exact(instance);
  else if (mode === 'neh') result = baseline;
  else throw Error('Choose a solver.');
  const lowerBound = workloadBound(instance);
  return {mode, natural, baseline, result, lowerBound, optimal: mode === 'exact' || result.makespan === lowerBound};
}

export function scheduleCSV(result) {
  const columns = ['position', 'job', 'machine', 'start', 'duration', 'finish'];
  return [columns.join(','), ...result.operations.map(row => columns.map(c => row[c]).join(','))].join('\r\n') + '\r\n';
}
