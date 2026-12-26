import { cpSync, existsSync, lstatSync, readFileSync, readdirSync } from 'node:fs';
import { join, relative, sep } from 'node:path';

function ignored(path) {
  const name = path.split(sep).join('/');
  return /(^|\/)(__pycache__|\.DS_Store)$|\.py[co]$/.test(name)
    || /^goal\/(logs|\.gitignore|router\.local\.json)$/.test(name)
    || /^msca-[^/]+\/references\/([^/]*-context|voice-profile)\.md$/.test(name);
}

function inspect(path) {
  const entry = lstatSync(path, { throwIfNoEntry: false });
  if (entry && !entry.isDirectory() && !entry.isFile()) {
    throw new Error(`Unsafe skill path: ${path}`);
  }
  return entry;
}

// Check each path component before copying. Compare nested files in both
// directions after installation, without claiming unrelated top-level skills.
function checkTree(src, dest, name, verify) {
  const source = inspect(src);
  const installed = inspect(dest);
  if (!source && !installed?.isDirectory()) {
    throw new Error(`Unexpected skill entry (kept): ${dest}`);
  }
  if (source && installed && source.isDirectory() !== installed.isDirectory()) {
    throw new Error(`Skill path type differs: ${dest}`);
  }
  if (source?.isFile()) {
    if (!installed && verify) throw new Error(`Missing: ${dest}`);
    if (verify && !readFileSync(src).equals(readFileSync(dest))) {
      throw new Error(`Content differs: ${dest}`);
    }
    if (verify && process.platform !== 'win32' && ((source.mode ^ installed.mode) & 0o111)) {
      throw new Error(`Executable flag differs: ${dest}`);
    }
    return;
  }
  // A local references directory may contain only excluded MSCA inputs.
  // Inspect its children so an unrelated file still fails the check.
  const files = new Set(source ? readdirSync(src) : []);
  if (installed) {
    for (const file of readdirSync(dest)) files.add(file);
  }
  for (const file of files) {
    const path = join(name, file);
    if (!ignored(path)) checkTree(join(src, file), join(dest, file), path, verify);
  }
}

export function prepareSkills(root, client, dest, { checkSkills }) {
  const shared = join(root, '.claude', 'skills');
  const overrides = join(root, '.' + client, 'skill-overrides');
  const packages = new Map();
  for (const name of readdirSync(shared)) {
    const path = join(shared, name);
    if (name.startsWith('.') || name.endsWith('-workspace')) continue;
    if (inspect(path)?.isDirectory() && inspect(join(path, 'SKILL.md'))?.isFile()) {
      if (/^-|[\r\n]/.test(name)) throw new Error(`Invalid skill directory: ${path}`);
      packages.set(name, path);
    }
  }
  if (!packages.size) throw new Error(`No skills in ${shared}`);
  if (existsSync(overrides)) {
    for (const name of readdirSync(overrides)) {
      if (name.startsWith('.')) continue;
      const path = join(overrides, name);
      if (!packages.has(name) || !inspect(join(path, 'SKILL.md'))?.isFile()) {
        throw new Error(`Invalid skill override: ${path}`);
      }
      packages.set(name, path);
    }
  }
  if (inspect(dest)?.isFile()) throw new Error(`Expected directory: ${dest}`);
  for (const [name, src] of packages) checkTree(src, join(dest, name), name, checkSkills);
  return { client, dest, packages };
}

export function installSkills({ client, dest, packages }, { dryRun, checkSkills }, backup) {
  if (!checkSkills) {
    if (dryRun) {
      console.log(`Would install ${packages.size} ${client} skills into ${dest}`);
      return [];
    }
    backup(dest);
    for (const [name, src] of packages) {
      const target = join(dest, name);
      cpSync(src, target, {
        recursive: true,
        filter: (file) => !ignored(join(name, relative(src, file))),
      });
      checkTree(src, target, name, true);
    }
  }
  console.log(`Verified ${client} skills: ${packages.size} packages`);
  return [...packages.keys()].map(name => join(dest, name));
}
