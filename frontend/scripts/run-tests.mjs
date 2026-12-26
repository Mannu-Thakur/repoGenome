import { build } from 'esbuild';
import { mkdtempSync, readdirSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { spawnSync } from 'node:child_process';

const testsDir = resolve('src/__tests__');
const testFiles = readdirSync(testsDir)
  .filter((file) => file.endsWith('.test.ts'))
  .sort()
  .map((file) => join(testsDir, file));

if (testFiles.length === 0) {
  console.error('No frontend test files found in src/__tests__');
  process.exit(1);
}

const outDir = mkdtempSync(join(tmpdir(), 'repogenome-fe-tests-'));

try {
  const builtFiles = [];
  for (const entry of testFiles) {
    const outFile = join(outDir, entry.split(/[\\/]/).pop().replace(/\.ts$/, '.mjs'));
    await build({
      entryPoints: [entry],
      outfile: outFile,
      bundle: true,
      format: 'esm',
      platform: 'node',
      target: 'node20',
      sourcemap: 'inline',
      define: {
        'import.meta.env': '{}',
      },
      external: ['node:*'],
    });
    builtFiles.push(outFile);
  }

  const result = spawnSync(process.execPath, ['--test', ...builtFiles], {
    stdio: 'inherit',
  });
  process.exitCode = result.status ?? 1;
} finally {
  rmSync(outDir, { recursive: true, force: true });
}
