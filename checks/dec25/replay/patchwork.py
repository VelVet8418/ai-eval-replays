"""Rebuild local test copies and validate small Git patches on pinned source."""
from pathlib import Path
import difflib, hashlib, os, json, subprocess, zipfile
ROOT = Path(__file__).resolve().parent
SRC = ROOT / "sources"


def git(where, *args):
    return subprocess.run(["git","-c","core.autocrlf=false",*args],cwd=where,capture_output=True,check=True).stdout


def manifest(name):
    return json.loads((SRC / (name+".json")).read_bytes())


def pinned(name):
    info = manifest(name)
    if name == "gbench-all":
        archive = SRC / "gbench.zip"
        assert hashlib.sha256(archive.read_bytes()).hexdigest()==info["archive_sha256"]
        assert not set(info["mode"].values())-{"100755"}
        with zipfile.ZipFile(archive) as z:
            base = z.namelist()[0].split("/")[0]+"/"
            data = {s:z.read(base+s) for s in info["files"]}
    else:
        data = {s:(SRC/name/s).read_bytes() for s in info["files"]}
    for s,b in data.items():
        assert not any(part in ("",".","..") for part in s.split("/")) and "\\" not in s and ":" not in s
        assert hashlib.sha1(b"blob %d\0"%len(b)+b).hexdigest()==info["files"][s],s
    return data


def prepare(dst,name,extras=()):
    dst=Path(dst)
    dst.mkdir(exist_ok=False,parents=True)
    data=pinned(name)
    for x in extras:
        assert manifest(name)["rev"]==manifest(x)["rev"]
        for key,b in pinned(x).items():
            assert key not in data or data[key]==b
            data[key]=b
    for s,b in data.items():
        p=dst/s
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(b)
        if os.name!='nt' and manifest_mode(name,s)=='100755':p.chmod(0o755)
    return data


from functools import lru_cache
@lru_cache
def modes(name):return manifest(name).get("mode",{})


def manifest_mode(name,s):return modes(name).get(s)


def diff(data,edits,file):
    lines=[]
    for path,after in edits.items():
        orig = data.get(path,b"").decode("utf-8")
        assert (not orig or orig.endswith("\n")) and after.endswith("\n"),path
        assert orig!=after
        lines.append(f"diff --git a/{path} b/{path}\n")
        if path not in data:
            lines.append("new file mode 100644\n")
        lines.extend(difflib.unified_diff(orig.splitlines(True),after.splitlines(True),"a/"+path if path in data else "/dev/null","b/"+path))
    file.parent.mkdir(parents=True,exist_ok=True)
    file.write_bytes("".join(lines).encode())
    return file


def apply(dst,file,edits=None):
    git(dst,"apply","--check","--whitespace=error",str(file.resolve()))
    git(dst,"apply","--whitespace=error",str(file.resolve()))
    if edits:
        for path,after in edits.items(): assert (dst/path).read_bytes()==after.encode(),path
    git(dst,"apply","--reverse","--check",str(file.resolve()))


def once(body,anchor,change):
    assert body.count(anchor)==1,(anchor[:80],body.count(anchor))
    return body.replace(anchor,change)
