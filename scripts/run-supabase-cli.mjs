import { spawnSync } from 'node:child_process';
import { supabaseBinary } from './supabase-binary.mjs';

const args = process.argv.slice(2);
const allowed = [['stop'], ['db', 'reset'], ['migration', 'up', '--local'], ['--version']];
if (!allowed.some(command => command.length === args.length && command.every((arg, i) => arg === args[i])))
 throw new Error('Unsupported local database command.');
const result = spawnSync(supabaseBinary(), args, { stdio: 'inherit' });
if (result.error) console.error('Could not launch local Supabase:', result.error.message);
process.exitCode = result.status ?? 1;
