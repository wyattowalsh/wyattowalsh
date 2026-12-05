import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import test from 'node:test';

const { ignoreCommand } = JSON.parse(readFileSync(new URL('./vercel.json', import.meta.url), 'utf8'));

test('Vercel compares docs changes with the last successful deployment', (t) => {
  const repo = mkdtempSync(join(tmpdir(), 'docs-vercel-'));
  t.after(() => rmSync(repo, { recursive: true, force: true }));
  const gitEnv: NodeJS.ProcessEnv = {
    PATH: process.env.PATH,
    NODE_ENV: 'test',
    GIT_CONFIG_NOSYSTEM: '1',
    GIT_CONFIG_GLOBAL: join(repo, 'empty-global-config'),
  };

  const git = (...args: string[]) => execFileSync(
    'git',
    ['-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', '-c', 'commit.gpgsign=false', ...args],
    { cwd: repo, encoding: 'utf8', env: gitEnv },
  ).trim();
  const commit = (path: string, content: string) => {
    const file = join(repo, path);
    mkdirSync(dirname(file), { recursive: true });
    writeFileSync(file, content);
    git('add', '--', path);
    git('commit', '--quiet', '-m', path);
    return git('rev-parse', 'HEAD');
  };
  const decision = (previousSha?: string) => {
    const result = spawnSync('sh', ['-c', ignoreCommand], {
      cwd: join(repo, 'docs'),
      env: { ...gitEnv, VERCEL_GIT_PREVIOUS_SHA: previousSha },
    });
    assert.ifError(result.error);
    return result.status;
  };

  git('init', '--quiet', '--template=');
  const deployed = commit('docs/content/page.mdx', 'Published');
  assert.equal(decision(), 1, 'build the first deployment');
  assert.equal(decision('0'.repeat(40)), 1, 'build when the base object is unavailable');
  assert.equal(decision(deployed), 0, 'skip an identical tree');
  const unrelated = git('commit-tree', 'HEAD^{tree}', '-m', 'Unrelated root');
  assert.equal(decision(unrelated), 1, 'build when the base is outside the candidate ancestry');

  commit('README.md', 'Profile refresh');
  const generated = commit('docs/public/showcase/example.svg', '<svg/>');
  assert.equal(decision(deployed), 0, 'skip profile and generated showcase changes');

  const changedDocs = commit('docs/content/page.mdx', 'Updated');
  assert.equal(decision(generated), 1, 'build a docs-only change');
  commit('docs/public/showcase/example.svg', '<svg><title>New</title></svg>');
  assert.equal(decision(generated), 1, 'build when a generated change follows a docs change');
  assert.equal(decision(changedDocs), 0, 'skip once the docs change has deployed');
});
