import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

export const supabaseVersion = '2.75.0';
export const supabaseExecutable = process.platform === 'win32' ? 'supabase.exe' : 'supabase';
export const supabaseDirectory = fileURLToPath(new URL(`../.supabase-cli/${supabaseVersion}/`, import.meta.url));
const binary = fileURLToPath(new URL(`../.supabase-cli/${supabaseVersion}/${supabaseExecutable}`, import.meta.url));

// Invoke the pinned native binary directly, never a PATH shim or shell.
export function supabaseBinary() {
 if (!existsSync(binary)) throw new Error('Local Supabase CLI is not installed. Run npm run db:install.');
 return binary;
}
