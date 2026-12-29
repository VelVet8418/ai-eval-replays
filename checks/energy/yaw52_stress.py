"""Synthetic angular grids with known peaks. No change to the OpenOA fit function."""
import hashlib
import json
import math
from pathlib import Path
import random
import sys
import warnings

import numpy as np
import scipy
from openoa.analysis import yaw_misalignment as ym


def synthetic():
    generator=random.Random(52316)
    for width in (5,9,15,25):
        x=list(range(-width,width+1))
        for offset in (-15.,-3.5,0.,3.5,15.,36.6):
            for power in (0.22,1.,2.,3.5):
                shape=[round(1.6*math.cos(math.pi/180*(t-offset))**power,10)for t in x]
                for scale in (0.,0.0001,0.003,0.02):
                    for k in range(1 if scale==0 else 4):
                        y=[round(q+scale*(sum(generator.random()for _ in range(12))-6.),10)for q in shape]
                        yield [width,offset,power,scale,k],x,y


def run():
    data=[]
    changed=hasattr(ym,"_cos_curve_jacobian")
    kw={"jac":ym._cos_curve_jacobian}if changed else {}
    digest=hashlib.sha256()
    for spec,x,y in synthetic():
        b=json.dumps([spec,x,y],separators=(",",":")).encode()
        digest.update(b)
        x=np.asarray(x,dtype=float)
        y=np.asarray(y,dtype=float)
        with warnings.catch_warnings(record=True)as messages:
            warnings.simplefilter("always")
            try:
                p,v,meta,msg,ier=ym.curve_fit(ym.cos_curve,x,y,[y.max(),0.,2.],full_output=True,**kw)
                r=ym.cos_curve(x,*p)-y
                if not np.isfinite(r).all():raise ArithmeticError()
                result=[p.tolist(),float(r@r),int(meta["nfev"]),int(ier)]
            except (RuntimeError,ValueError,ArithmeticError)as exc:
                result=type(exc).__name__
        data.append([spec,result,sorted({type(a.message).__name__ for a in messages})])
    return dict(inputs=digest.hexdigest(),cases=data,analytic=changed,source=hashlib.sha256(Path(ym.__file__).read_bytes()).hexdigest(),
                py=sys.version.split()[0],numpy=np.__version__,scipy=scipy.__version__,
                total=[len(data),sum(isinstance(r,str)for _,r,_ in data),sum(bool(w)for _,_,w in data)])


if __name__=="__main__":
    Path(sys.argv[1]).write_text(json.dumps(run(),allow_nan=False),"utf8")
