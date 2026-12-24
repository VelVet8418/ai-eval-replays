"""Offline integration replay for two converter-only diffs. Python stdlib + Git."""
import argparse
import errno
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
FILE = 'eval_datasets/convert_eval_datasets_to_jsonl.py'
BLOBS = {'base': '5f63ce7c6b674ba406e4118a6d352121973b1053',
         '100': '4131d6ded67ca9a8c8826371e0d300210d26a628',
         '101': 'aaddcb69b95cb2b653f3efc959ea3c145c626a5a'}
DIGEST = {'100': '795bfe46ea807e787c92193b59d5d79939e3d1943239c3b8539481271ffadf67',
          '101': '7a91803981c21784b7bd987d4370a52e9f7d62beb575b9f520239626b8d60947'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build(tmp, inputs):
    work = tmp / 'work'
    work.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1', LC_ALL='C',
               GIT_CEILING_DIRECTORIES=str(tmp), GIT_TERMINAL_PROMPT='0')
    def git(*args, raw=None, check=True):
        return subprocess.run(['git', '-c', 'core.autocrlf=false', '-c', 'user.name=Replay',
                               '-c', 'user.email=replay@example.invalid', *args],
                              env=env, cwd=work, capture_output=True, input=raw, check=check)
    git('init', '-q', '-b', 'base', '--template=')
    path = work / FILE
    path.parent.mkdir()
    path.write_bytes((inputs / 'converter.base').read_bytes().replace(b'\r\n', b'\n'))
    diffs, sources = {}, {}
    for version, blob in BLOBS.items():
        if version != 'base':
            git('checkout', '-q', '-b', 'p' + version, 'base')
            diffs[version] = (inputs / (version + '.diff')).read_bytes().replace(b'\r\n', b'\n')
            assert sha(diffs[version]) == DIGEST[version]
            git('apply', '--index', '-', raw=diffs[version])
        git('add', '--', FILE)
        git('commit', '-q', '-m', version)
        assert git('rev-parse', 'HEAD:' + FILE).stdout.decode().strip() == blob
        sources[version] = path.read_bytes()
        (tmp / version).write_bytes(sources[version])
    checks = {}
    for a, b in [('100', '101'), ('101', '100')]:
        key = a + '_then_' + b
        git('checkout', '-q', '-b', 'pair_' + key, 'p' + a)
        attempt = git('apply', '--check', '-', raw=diffs[b], check=False)
        assert attempt.returncode == 1 and b'patch does not apply' in attempt.stderr, attempt.stderr
        assert path.read_bytes() == sources[a]
        git('merge', '--no-ff', '--no-edit', '-q', 'p' + b)
        merged = git('show', 'HEAD:' + FILE).stdout
        assert len(git('rev-list', '--parents', '-n', '1', 'HEAD').stdout.split()) == 3
        assert merged == path.read_bytes() == git('merge-file', '-p', '../'+a, '../base', '../'+b).stdout
        assert not git('status', '--porcelain').stdout
        sources[key] = merged
        checks[key] = dict(second_diff_apply_check='context_mismatch', git_merge='clean',
                           merge_file_equal=True, bytes=len(merged), sha256=sha(merged))
    assert sources['100_then_101'] == sources['101_then_100']
    return sources, checks


class Writer:
    """Raise after a real prefix, or after closing a real file."""
    def __init__(self, handle, fault, index):
        self.handle, self.fault, self.index = handle, fault, index
        self.calls = 0

    def __enter__(self):
        return self

    def fileno(self):
        return self.handle.fileno()

    def write(self, text):
        self.calls += 1
        if self.calls == self.index:
            if self.fault == 'partial':
                self.handle.write(text[:len(text)//2])
                self.handle.flush()
            raise OSError(errno.ENOSPC, 'simulated write failure')
        return self.handle.write(text)

    def __exit__(self, exc, value, tb):
        self.handle.close()
        if self.fault == 'close' and exc is None:
            raise OSError(errno.EIO, 'simulated error after close')


def assess(tmp, name, source):
    module = ModuleType('local_converter')
    module.__file__ = str(tmp / FILE)
    with patch.dict(sys.modules, {module.__name__: module}):
        exec(compile(source, FILE, 'exec'), module.__dict__)
    spec = module.require_dataset_spec('livecodebench/code_generation_lite')
    root = tmp / ('replay_' + name)
    root.mkdir()
    shard = root / 'shard'
    rows = ['sample-' + str(i) for i in range(5)]
    shard.write_text(''.join(json.dumps({'messages': [{'role': 'user', 'content': r}]})+'\n'
                             for r in rows), encoding='utf8')
    expected = [json.dumps({'turns': [r]})+'\n' for r in rows]
    sentinel = root / 'untouched'
    sentinel.write_bytes(b'keep')
    def invoke(out, fault=None, index=None):
        original = Path.open
        def opened(p, *args, **kw):
            handle = original(p, *args, **kw)
            return Writer(handle, fault, index) if p == out and fault else handle
        calls = []
        def get(repo, filename, repo_type):
            assert repo == spec.hf_name and repo_type == 'dataset'
            calls.append(filename)
            if len(calls) > 1:
                raise FileNotFoundError('next shard')
            return str(shard)
        args = SimpleNamespace(output_path=out, max_rows=5, split=None, config_name=None)
        with patch.dict(sys.modules, {'huggingface_hub': SimpleNamespace(hf_hub_download=get)}), \
             patch.object(Path, 'open', opened):
            try:
                assert module.convert_dataset(spec, args) == (out, 5)
                status = 'ok'
            except OSError as e:
                status = type(e).__name__ if e.errno is None else errno.errorcode[e.errno]
        assert calls == list(spec.jsonl_files[:len(calls)])
        return status, len(calls)
    stops = name != 'base' and name != '101'
    cleans = name != 'base' and name != '100'
    for i, existing in enumerate((b'', b'existing\n')):
        out = root / ('existing'+str(i))
        out.write_bytes(existing)
        assert invoke(out) == ('FileExistsError', 0) and out.read_bytes() == existing
    limit = root / 'prefix'
    assert invoke(limit) == (('ok', 1) if stops else ('FileNotFoundError', 2))
    assert limit.exists() == (stops or not cleans)
    if limit.exists():
        assert limit.read_text(encoding='utf8') == ''.join(expected)
    plans = [(kind, n) for kind in ('before', 'partial') for n in (1, 3, 5)]
    # A sixth row lets unpatched baselines exit normally before the injected close error.
    with shard.open('a', encoding='utf8') as s:
        s.write(json.dumps({'messages': [{'role': 'user', 'content': 'extra'}]})+'\n')
    plans.append(('close', None))
    removed = retries = 0
    for j, (kind, n) in enumerate(plans):
        out = root / ('out'+str(j))
        assert invoke(out, kind, n) == ('EIO' if kind == 'close' else 'ENOSPC', 1)
        assert out.exists() != cleans
        if cleans:
            removed += 1
        else:
            prefix = ''.join(expected[:n-1] if n else expected)
            if kind == 'partial':
                prefix += expected[n-1][:len(expected[n-1])//2]
            assert out.read_text(encoding='utf8') == prefix
        assert invoke(out) == (('ok', 1) if cleans else ('FileExistsError', 0))
        correct = ''.join(expected) if cleans else prefix
        assert out.read_text(encoding='utf8') == correct
        retries += int(cleans)
        assert sentinel.read_bytes() == b'keep'
    return dict(stopped_before_missing_shard=stops, existing_preserved=2, faults_propagated=len(plans),
                incomplete_removed=removed, same_path_retries_ok=retries, sibling_preserved=True)


def main():
    if not __debug__:
        raise SystemExit('Run without -O')
    parser = argparse.ArgumentParser()
    parser.add_argument('inputs', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        sources, checks = build(tmp, args.inputs.resolve())
        result = dict(merges=checks, replay={k: assess(tmp, k, v) for k, v in sources.items()})
    assert not tmp.exists()
    result['workspace_removed'] = True
    print(json.dumps(result, indent=2, sort_keys=True))
    ref = HERE / 'expected.json'
    assert result == json.loads(ref.read_text(encoding='utf8'))


if __name__ == '__main__':
    main()
