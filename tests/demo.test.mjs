import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {lstatSync, mkdtempSync, readFileSync, readdirSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import test from 'node:test';
import {anneal, exact, limits, neh, parseGrid, presets, problem, schedule, scheduleCSV, solve} from '../demo/solver.mjs';

test('hand-calculated order, earliest starts, and Python-compatible CSV', () => {
  const p = problem([[2, 3], [4, 1]]);
  const forward = schedule(p, [0,1]);
  assert.equal(forward.makespan, 7);
  assert.equal(schedule(p, [1,0]).makespan, 9);
  assert.equal(scheduleCSV(forward), 'position,job,machine,start,duration,finish\r\n' +
    '1,0,0,0,2,2\r\n1,0,1,2,4,6\r\n2,1,0,2,3,5\r\n2,1,1,6,1,7\r\n');
  assert.throws(() => schedule(p, [0,0]), /exactly once/);
  assert.throws(() => schedule(p, [1,2]), /exactly once/);
});

test('strict custom-grid and bounded options validation', () => {
  assert.deepEqual(parseGrid('2,3\r\n\r\n4 1\n').rows, [[2,3],[4,1]]);
  for (const input of ['', '2,,3', '2 3\n4', '2.1 3', '2 +4', '2 -1', '1000', '2\t3\n1']) {
    assert.throws(() => parseGrid(input));
  }
  assert.throws(() => parseGrid('0'.repeat(16001)), /characters/);
  assert.throws(() => problem([new Array(17).fill(1)]), /Jobs/);
  assert.throws(() => problem(Array.from({length:9}, () => [1])), /Machines/);
  const p = problem([[1,2],[3,4]]);
  const options = {seed:0,swaps:4,temperature:10};
  for (const params of [{seed:-1},{swaps:limits.swaps+1},{temperature:0},{temperature:NaN}]) {
    assert.throws(() => anneal(p, [0,1], {...options, ...params}));
  }
});

test('browser NEH/SA reproducible; improvement under equal bounds is real', () => {
  const p = problem(presets.print.times);
  const options = {mode:'sa', seed:7, swaps:4000, temperature:24};
  const result = solve(p, options);
  assert.deepEqual(result, solve(p, options));
  assert.equal(result.natural.makespan,213);
  assert.equal(result.baseline.makespan,172);
  assert.equal(result.baseline.evaluations,55);
  assert.equal(result.result.makespan,168);
  assert.equal(result.result.evaluations,4001);
  assert.ok(result.result.accepted > 0 && result.result.accepted <= 4000);
  assert.equal(result.lowerBound,135);
  assert.equal(result.optimal,false);
  assert.throws(() => exact(p), /at most 8/);
  for (const seed of [0, 1, 7, 14, 4294967295]) {
    const r = solve(p, {...options, seed, swaps:48});
    assert.ok(r.result.makespan <= r.baseline.makespan);
    assert.equal(r.result.evaluations,49);
  }
});

test('exact solver certifies tiny optimum; one-job and zero-time instances are valid', () => {
  const bench = solve(problem(presets.bench.times), {mode:'exact'});
  assert.equal(bench.result.makespan,38);
  assert.equal(bench.result.evaluations,120);
  assert.equal(bench.optimal,true);
  const zero = solve(problem([[0],[0],[0]]), {mode:'sa',seed:0,swaps:1,temperature:.1});
  assert.equal(zero.result.makespan,0);
  assert.equal(zero.result.evaluations,1);
  assert.equal(zero.optimal,true);
  assert.deepEqual(zero.result.operations.map(op => op.finish), [0,0,0]);
  const eight = problem([Array(8).fill(1)]);
  assert.equal(exact(eight).evaluations,40320);
  assert.equal(neh(eight).makespan,8);
});

test('Pages builder publishes only five regular files, refuses a stale output directory', t => {
  const dir = mkdtempSync(join(tmpdir(),'flow-shop-pages-'));
  t.after(() => rmSync(dir,{recursive:true,force:true}));
  const dest = join(dir,'dist');
  const root = new URL('../', import.meta.url);
  const launch = () => execFileSync(process.execPath, ['build-pages.mjs', dest], {cwd:root, stdio:'pipe'});
  launch();
  const names = ['app.mjs','index.html','solver.mjs','style.css','worker.mjs'];
  assert.deepEqual(readdirSync(dest).sort(),names);
  for (const name of names) {
    assert.ok(lstatSync(join(dest,name)).isFile());
    assert.deepEqual(readFileSync(join(dest,name)),readFileSync(new URL('demo/'+name,root)));
  }
  assert.match(readFileSync(join(dest,'index.html'),'utf8'), /connect-src 'none'/);
  assert.throws(launch);
});
