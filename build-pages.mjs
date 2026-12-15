// Publish just the local browser app. Never deploy the repository root.
import {lstatSync, copyFileSync, mkdirSync} from 'node:fs';
import {join} from 'node:path';

const files = ['index.html', 'style.css', 'app.mjs', 'solver.mjs', 'worker.mjs'];
const destination = process.argv[2] || 'dist';
const sources = files.map(name => [name, new URL('./demo/' + name, import.meta.url)]);
for (const [, source] of sources) {
  if (!lstatSync(source).isFile()) throw Error('Expected a regular file: ' + source.pathname);
}
mkdirSync(destination); // Refuse existing directories and symlinks, including stale output.
for (const [name, source] of sources) copyFileSync(source, join(destination, name));
console.log(destination + ': ' + files.length + ' allowlisted web files; no historical data or native binaries.');
