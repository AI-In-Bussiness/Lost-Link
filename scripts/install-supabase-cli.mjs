import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync } from 'node:fs';
import { mkdir, mkdtemp, rename, rm, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { supabaseDirectory, supabaseExecutable, supabaseVersion } from './supabase-binary.mjs';

// Supabase CLI v2.75.0 upstream release checksums for native archives.
const releaseHashes = {
 darwin_amd64: 'dce985af1fec522babf216f86cdf53701b45387393dea1ddd6401119c44eba32',
 darwin_arm64: '6618736487287a9f0835c44a7101694deb4ca1192852a070a93014437641cea3',
 linux_amd64: 'e5597462f865d5ac72af0453358e37ecb0d85962ad6914a114a53de847303bde',
 linux_arm64: 'b551c2f8e03715be428d2592765200a9e371168fc36ec2646a84ecc530d3120e',
 windows_amd64: 'c6e3a97a70fbb76b7b1b87c02b4c4d9ddaf69d264e1ae94c054222b25ab22173',
 windows_arm64: 'c247308d76a7dd4f3c9224891c25b9a34fbd023eb2a90bf005d9f2f70247a01d',
};
const platform = process.platform === 'win32' ? 'windows' : process.platform;
const arch = process.arch === 'x64' ? 'amd64' : process.arch;
const target = `${platform}_${arch}`;
const expected = releaseHashes[target];
if (!expected) throw new Error(`No pinned Supabase CLI archive for ${target}.`);

const archiveName = `supabase_${target}.tar.gz`;
const response = await fetch(`https://github.com/supabase/cli/releases/download/v${supabaseVersion}/${archiveName}`, {
 signal: AbortSignal.timeout(120_000),
});
if (!response.ok) throw new Error(`Supabase CLI download failed (HTTP ${response.status}).`);
const bytes = Buffer.from(await response.arrayBuffer());
if (createHash('sha256').update(bytes).digest('hex') !== expected)
 throw new Error('Supabase CLI archive did not match the pinned SHA-256.');

await mkdir(supabaseDirectory, { recursive: true });
const temporary = await mkdtemp(join(supabaseDirectory, 'install-'));
try {
 const archive = join(temporary, archiveName);
 const staged = join(temporary, supabaseExecutable);
 await writeFile(archive, bytes);
 const tar = process.platform === 'win32'
  ? join(process.env.SystemRoot ?? 'C:\\Windows', 'System32', 'tar.exe')
  : '/usr/bin/tar';
 if (!existsSync(tar)) throw new Error(`System tar not found at ${tar}.`);
 const entries = execFileSync(tar, ['-tzf', archive], { encoding: 'utf8' }).trim().split(/\r?\n/);
 const entry = entries.find(name => name === supabaseExecutable || name === `./${supabaseExecutable}`);
 if (!entry) throw new Error('The verified archive did not contain the expected executable.');
 const data = execFileSync(tar, ['-xOzf', archive, entry], { maxBuffer: 128 * 1024 * 1024 });
 await writeFile(staged, data, { mode: 0o755, flag: 'wx' });
 const actual = execFileSync(staged, ['--version'], { encoding: 'utf8' }).trim();
 if (actual !== supabaseVersion) throw new Error(`Expected CLI ${supabaseVersion}; got ${actual}.`);
 await rename(staged, join(supabaseDirectory, supabaseExecutable));
 console.log(`Installed verified Supabase CLI ${actual}.`);
} finally {
 await rm(temporary, { recursive: true, force: true });
}
