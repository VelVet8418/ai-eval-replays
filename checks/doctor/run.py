"""Exercise two reviewed gbench functions with deterministic, local dependency doubles."""
import builtins
import hashlib
import itertools
import json
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent
PINS = {
    "head":"b00020f84448dfe1d16dbcff3836ddc36f8e4d3f18ecc65c895e9b0b56396b3e",
    "control":"640fbd1188d8633aa13853bde1809a76f496bb4de1195c74b2f90ab7ff96115b",
}
MESSAGES = {
    "missing":"[INFO] PyTorch is not installed",
    "nested_missing":"[WARN] PyTorch could not be loaded",
    "import_error":"[WARN] PyTorch could not be loaded",
    "os_error":"[WARN] PyTorch could not be loaded",
    "runtime_error":"[WARN] PyTorch could not be loaded",
    "probe_error":"[WARN] Accelerator availability",
    "cpu":"[INFO] No supported accelerator",
    "cuda":"[ OK ] CUDA available (2 device(s))",
    "xpu":"[ OK ] XPU available (3 device(s))",
}


def simulate(code, case, core, suite):
    log=[]
    visited=[]
    def mock_import(name,*args,**kwargs):
        assert name=="torch"
        visited.append("torch")
        if case=="missing":
            raise ModuleNotFoundError(name="torch")
        if case=="nested_missing":
            raise ModuleNotFoundError(name="dependency")
        if case=="import_error":
            raise ImportError("synthetic import failure")
        if case=="os_error":
            raise OSError("synthetic shared library failure")
        if case=="runtime_error":
            raise RuntimeError("synthetic initialization failure")
        if case=="interrupt":
            raise KeyboardInterrupt()
        def cuda_available():
            if case=="probe_error":
                raise RuntimeError("synthetic device probe failure")
            return case=="cuda"
        return NS(cuda=NS(is_available=cuda_available,device_count=lambda:2),
                  xpu=NS(is_available=lambda:case=="xpu",device_count=lambda:3))
    scope=dict(__builtins__=dict(vars(builtins),__import__=mock_import),Path=Path,
               platform=NS(system=lambda:"Mock",release=lambda:"1",python_version=lambda:"3.12.4"),
               sys=NS(version_info=(3,12,4)),MIN_PYTHON=(3,11),
               _project_metadata=lambda:{"version":"0.0"},_version=lambda _:"0.0",
               _check_core_dependencies=lambda:core,_check_serving_components=lambda:None,
               _check_docker=lambda:visited.append("docker"),_check_disk=lambda p:visited.append("disk"),
               _resolve_suites=lambda names:visited.append("suites") or suite,print=lambda s="":log.append(s))
    exec(code,scope)
    try:
        value=scope["run_doctor"](evals=["synthetic"])
    except (OSError,RuntimeError) as exc:
        value=type(exc).__name__
    expected=int(not(core and suite))
    exit_ok=value==expected and visited==["torch","docker","disk","suites"]
    label_ok=any(MESSAGES[case] in s for s in log)
    return dict(exit=value,order=visited,expected_exit=expected,completed_correctly=exit_ok,label_matches=label_ok)


def run():
    report={}
    for label,pin in PINS.items():
        source=(ROOT/(label+".txt")).read_bytes()
        if hashlib.sha256(source).hexdigest()!=pin:
            raise ValueError("Reviewed functions changed")
        code=compile(source,"<reviewed doctor functions>","exec")
        rows=[]
        for case,core,suite in itertools.product(MESSAGES,(False,True),(False,True)):
            result=simulate(code,case,core,suite)
            rows.append(dict(case=case,core=core,suite=suite,**result))
        try:
            simulate(code,"interrupt",True,True)
        except KeyboardInterrupt:
            pass
        else:
            raise AssertionError("Keyboard interrupt swallowed")
        complete=sum(r["completed_correctly"] for r in rows)
        both=sum(r["completed_correctly"] and r["label_matches"] for r in rows)
        assert len(rows)==36
        assert (complete,both)==((28,20) if label=="head" else (36,36))
        print(label,"completion and exit",complete,"including classification",both,"of",len(rows))
        report[label]=rows
    return report


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    result=run()
    encoded=json.dumps(result,indent=1).encode()
    saved=ROOT/"expected.json"
    if saved.exists():
        assert saved.read_bytes()==encoded
        print("All 72 recorded outcomes reproduced.")
    else:
        (ROOT/"results.json").write_bytes(encoded)
