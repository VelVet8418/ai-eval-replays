"""Restore only pinned public source files needed by the selected local replay.
Supply --fetch to read from GitHub or --from-dir to use a local source cache.
No code is executed from the restored source tree by this script.
"""
import argparse, hashlib,io,json,zipfile,sys,time,urllib.request,urllib.parse
from pathlib import Path
BASE=Path(__file__).resolve().parent
SRC=BASE/'sources'
GROUPS={'gbench':['gbench-all']}
REPOS={'google-deepmind/gbench'}
def blob(b):return hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()
def get(url,limit):
    for i in range(3):
        try:
            with urllib.request.urlopen(url,timeout=75)as src:
                assert urllib.parse.urlsplit(src.geturl()).hostname in {'raw.githubusercontent.com','codeload.github.com'}
                data=src.read(limit+1)
                if len(data)>limit:raise ValueError('File exceeded expected size.')
                return data
        except OSError:
            if i==2:raise
            time.sleep(1+i)
def target(name):
    """Resolve existing parents, before parallel workers start writing files."""
    dst=SRC/name
    if SRC not in dst.parents or '..' in dst.parts or SRC.resolve(strict=True)!=SRC:
        raise ValueError('Invalid source path: '+name)
    # A missing directory can appear while Windows is resolving a nonexistent
    # path. In that case non-strict resolve() may keep an extended path prefix.
    here=SRC
    for part in dst.relative_to(SRC).parts[:-1]:
        here=here/part
        here.mkdir(exist_ok=True)
        if here.is_symlink() or here.resolve(strict=True)!=here:
            raise ValueError('Unexpected source directory: '+name)
    if dst.is_symlink() or (dst.exists() and (not dst.is_file() or dst.resolve(strict=True)!=dst)):
        raise ValueError('Unexpected source file: '+name)
    return dst
def put(name,data):
    dst=target(name)
    if dst.exists():
        if dst.read_bytes()!=data:raise ValueError('Existing file differs: '+name)
        return
    with dst.open('xb') as f:f.write(data)
def materialize(name,cache):
    manifest=json.loads((SRC/(name+'.json')).read_bytes())
    files,repo,rev=manifest['files'],manifest['repo'],manifest['rev']
    assert repo in REPOS and len(rev)==40 and all(x in '0123456789abcdef'for x in rev)
    for p in files:
        assert not any(j in ('','.','..')for j in p.split('/')) and ':' not in p and '\\' not in p
    if name=='gbench-all':
        path=target('gbench.zip')
        if path.is_file():data=path.read_bytes()
        elif cache:data=(cache/'gbench.zip').read_bytes()
        else:data=get(f'https://codeload.github.com/{repo}/zip/{rev}',48_000_000)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            prefix=z.namelist()[0].split('/')[0]+'/'
            assert all(blob(z.read(prefix+p))==h for p,h in files.items())
        if hashlib.sha256(data).hexdigest()!=manifest['archive_sha256']:
            raise ValueError('The archive bytes changed. All file IDs matched. Review the new archive before use.')
        put('gbench.zip',data)
    print(name,rev[:12],len(files),'verified',flush=True)
if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions are required.')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('projects',nargs='+',choices=list(GROUPS))
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--fetch',action='store_true')
    mode.add_argument('--from-dir',type=Path)
    args=parser.parse_args()
    for g in dict.fromkeys(args.projects):
        for name in GROUPS[g]:materialize(name,args.from_dir)
