"""Check supplied upstream artifacts locally without extracting or executing them."""
import argparse
from collections import defaultdict
from email.parser import BytesParser
from hashlib import sha1, sha256
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import check, load, verify


def git_id(kind, data):
    # Git object identity for the upstream SHA-1 repository.
    return sha1(kind + b" " + str(len(data)).encode() + b"\0" + data).digest()


def git_tree(files):
    # Git sorts directory entries as if their names end in a slash.
    children = defaultdict(dict)
    for path, (mode, oid) in files.items():
        parts = path.encode("utf-8").split(b"/")
        for i, part in enumerate(parts[:-1]):
            children[tuple(parts[:i])][part + b"/"] = None
        children[tuple(parts[:-1])][parts[-1]] = mode, oid

    def build(prefix):
        chunks = []
        for name, item in sorted(children[prefix].items()):
            if item is None:
                name = name[:-1]
                mode, oid = b"40000", build(prefix + (name,))
            else:
                mode, oid = item
            chunks.append(mode + b" " + name + b"\0" + oid)
        return git_id(b"tree", b"".join(chunks))

    return build(()).hex()


def archive(path, data):
    p = data["provenance"]
    prefix = "gbench-" + p["merge"] + "/"
    files = {}
    with ZipFile(path) as z:
        check(z.comment == p["merge"].encode(), "archive revision")
        for entry in z.infolist():
            if entry.is_dir():
                continue
            check(entry.filename.startswith(prefix), "archive prefix")
            name = entry.filename[len(prefix):]
            check(name and name not in files, "duplicate or empty name")
            # This archive contains only regular files. GitHub marks seven as executable.
            mode = entry.external_attr >> 16
            check(mode in (0, 0o100644, 0o100755), "unexpected mode")
            files[name] = (b"100755" if mode == 0o100755 else b"100644", git_id(b"blob", z.read(entry)))
        check(len(files) == p["files"] and git_tree(files) == p["tree"], "Git tree")
        for row in data["paths"]:
            name = row["path"]
            check(files[name][1].hex() == row["landed"]
                  and sha256(z.read(prefix + name)).hexdigest() == row["sha256"], "landed path")
    print(f"Verified {len(files)} files against Git tree {p['tree']}.")
    print("ZIP bytes match the recorded download:", sha256(path.read_bytes()).hexdigest() == p["zip_sha256"])
    return files


def wheel(path, files, data):
    with ZipFile(path) as z:
        check(len(z.namelist()) == len(set(z.namelist())), "duplicate wheel member")
        expected = {name: info[1] for name, info in files.items()
                    if name.startswith("gbench/") and name.endswith(".py")}
        observed = {name: git_id(b"blob", z.read(name)) for name in z.namelist()
                    if name.startswith("gbench/") and name.endswith(".py")}
        check(observed == expected and len(observed) == 318, "package sources")
        raw = z.read("gbench-0.7.1.dist-info/METADATA")
        headers = BytesParser().parsebytes(raw, headersonly=True)
        check(headers.get_all("Requires-Dist") == data["requires_dist"], "Requires-Dist order")
        lf = raw.replace(b"\r\n", b"\n")
        crlf = lf.replace(b"\n", b"\r\n")
        check(raw in (lf, crlf) and lf.count(b"\n") == 297, "line endings")
        for host, payload in (("Windows", crlf), ("Linux", lf)):
            check(sha256(payload).hexdigest() == data["hosts"][host]["metadata_sha256"],
                  host + " metadata")
    print("Matched 318 package sources, 69 requirement lines and both METADATA digests.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_zip", type=Path)
    parser.add_argument("--wheel", type=Path)
    args = parser.parse_args()
    data = load()
    verify(data)
    files = archive(args.source_zip, data)
    if args.wheel:
        wheel(args.wheel, files, data)


if __name__ == "__main__":
    main()
