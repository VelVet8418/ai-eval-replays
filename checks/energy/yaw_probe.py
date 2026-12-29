"""Trace only public project example, selected random draws and derived fits for a known regression."""
import hashlib
import inspect
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import scipy
from openoa.analysis import yaw_misalignment as ym
from test.conftest import reset_prng
from examples import project_ENGIE,example_data_path_str


def digest(a,t="<f8"):
    a=np.asarray(a,dtype=t)
    return hashlib.sha256(a.tobytes(order="C")).hexdigest()


def study(mode):
    reset_prng()
    plant=project_ENGIE.prepare(example_data_path_str,use_cleansed=False)
    plant.analysis_type.append("StaticYawMisalignment")
    reset_prng()
    obj=ym.StaticYawMisalignment(plant=plant,turbine_ids=["R80721","R80790"],UQ=True)
    events=[]
    curves=[]
    orig=pd.DataFrame.sample
    old_fit=ym.curve_fit
    def sample(table,*args,**kw):
        target=orig(table,*args,**kw)
        keys=["WMET_HorWdSpd","WMET_HorWdDirRel","WTUR_W"]
        if set(keys)<=set(table.columns):
            pre=table[keys].to_numpy(dtype=float)
            post=target[keys].to_numpy(dtype=float)
            events.append([len(table),digest(pre),digest(post),digest(table.index.get_level_values(0).asi8,"<i8") if hasattr(table.index.get_level_values(0),"asi8")else None])
        return target
    def fit(f,x,y,p0,*args,**kw):
        u=np.array(x,dtype=float)
        v=np.array(y,dtype=float)
        vv=np.round(v,12)if mode=="round"else v
        z=old_fit(f,u,vv,[vv.max(),0.,2.],*args,**kw)if mode=="round"else old_fit(f,x,y,p0,*args,**kw)
        curves.append(dict(x=u.tolist(),y=v.tolist(),fit=z[0].tolist()))
        return z
    try:
        pd.DataFrame.sample=sample
        ym.curve_fit=fit
        obj.run(num_sim=20,ws_bins=[4.,5.,6.,7.,8.,9.,10.],min_vane_bin_count=50,use_power_coeff=True)
    finally:
        pd.DataFrame.sample=orig
        ym.curve_fit=old_fit
    fields=["yaw_misalignment_avg","yaw_misalignment_std","yaw_misalignment_95ci","yaw_misalignment_avg_ws",
            "yaw_misalignment_std_ws","yaw_misalignment_95ci_ws","yaw_misalignment_ws","mean_vane_angle_ws"]
    outputs={k:np.asarray(getattr(obj,k)).tolist() for k in fields}
    return dict(numpy=np.__version__,pandas=pd.__version__,scipy=scipy.__version__,python=sys.version.split()[0],
                source=hashlib.sha256(Path(ym.__file__).read_bytes()).hexdigest(),inputs=obj.inputs.to_dict(orient="list"),
                fit=curves,samples=events,output=outputs,total=[len(events),len(curves),outputs["yaw_misalignment_avg"]])


if __name__=="__main__":
    Path(sys.argv[1]).write_text(json.dumps(study(sys.argv[2]),allow_nan=False),"utf8")
