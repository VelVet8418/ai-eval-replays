"""Run OpenOA yaw tests with unchanged assertions. The Jacobian experiment is local only."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pytest
import scipy
from openoa.analysis import yaw_misalignment as ym


def derivative(x, a, offset, power):
    rad = np.pi / 180.
    theta = rad * (x - offset)
    c = np.cos(theta)
    z = c ** power
    y = a * z
    return np.column_stack((z, rad*power*y*np.tan(theta), y*np.log(c)))


class Recorder:
    def __init__(self):
        self.events=[]
        self.collection=[]
    def pytest_runtest_logreport(self,report):
        if report.when=="call" or report.failed or report.skipped:
            context=getattr(report,"context",None)
            self.events.append([report.nodeid,report.outcome,getattr(context,"msg",None),
                str(report.longrepr).replace(str(Path.cwd()),"<source>")[-550:] if report.failed else ""])
    def pytest_collectreport(self,report):
        if report.failed:
            self.collection.append(report.nodeid)


def run(mode):
    fits=[]
    original=ym.curve_fit
    def trace(f,x,y,p0,*args,**kw):
        assert f is ym.cos_curve and not args and not kw
        opts=dict(jac=derivative) if mode!="orig" else {}
        if mode=="tight":
            opts.update(xtol=1e-12,ftol=1e-12,gtol=1e-12,maxfev=2000)
        result=original(f,x,y,p0,**opts)
        b=np.ascontiguousarray([x,y],dtype="<f8").tobytes()
        fits.append([hashlib.sha256(b).hexdigest(),result[0].tolist(),len(x)])
        return result
    rec=Recorder()
    ym.curve_fit=trace
    try:
        flags=["-q","-p","no:cacheprovider","-o","addopts=","--disable-warnings","--tb=short",
               "test/regression/yaw_misalignment.py"]
        code=pytest.main(flags,plugins=[rec])
    finally:
        ym.curve_fit=original
    return dict(source=hashlib.sha256(Path(ym.__file__).read_bytes()).hexdigest(),
                exit=int(code),pytest=pytest.__version__,numpy=np.__version__,scipy=scipy.__version__,
                python=sys.version.split()[0],fits=fits,events=rec.events,collection=rec.collection,
                total=[len(fits),len(rec.events),sum(a[1]=="failed"for a in rec.events)])


if __name__=="__main__":
    Path(sys.argv[1]).write_text(json.dumps(run(sys.argv[2]),allow_nan=False),"utf8")
