"""Run from the combined placement directory, invoked by combine.py."""
from collections import Counter
from pathlib import Path
from unittest.mock import patch
import json
import platform
import sys
import highspy
import pytest
import pyomo
import pyomo.environ as po
from loguru import logger
sys.path.insert(0, str(Path.cwd()))
from src.model.data_placement import DataPlacementModel as Model
from src.model.placement.strategies import tabu

logger.remove()
checks=Counter()
def check(m,x):
    traffic=m.get_peer_traffic(x)
    with patch.object(po,"value",wraps=po.value) as reads:
        assert m.get_peer_traffic(x)==traffic
        assert reads.call_count==m.v*m.b
    inc=m.get_incidence_matrix(x)
    rows=[{g for d,g in inc if d==i} for i in range(1,m.v+1)]
    assert traffic=={(i,j):len(a&b) for i,a in enumerate(rows,1) for j,b in enumerate(rows,1) if i!=j}
    for c in x.component_data_objects(po.Constraint,active=True):
        y=po.value(c.body)
        assert (c.lb is None or c.lb<=y) and (c.ub is None or y<=c.ub)
        checks["active_rows"]+=1
    checks["checks"]+=1
    checks["reads"]+=reads.call_count
    return m.check_solution(x)

for linear in (False,True):
    m=Model("EC",5,3,num_targets_per_disk=3,relax_lb=0,qlinearize=linear)
    x=m.solve("auto",threads=1,timelimit=1)
    assert check(m,x)==(30,1,2) and x.peer_recovery_traffic_lower_bound_eqn[1,3].lb==1
    for lb,ub in ((2,2),(0,0),(1,1)):
        m.relax_lb,m.relax_ub=lb,ub
        assert m.solve("auto",threads=1,timelimit=1) is x
        assert check(m,x)==(30,1,2)
        assert x.peer_recovery_traffic_lower_bound_eqn[1,3].lb==max(0,2-max(1,lb))
        assert x.peer_recovery_traffic_upper_bound_eqn[1,3].ub==2+ub
        checks["cache_reuse"]+=1
    m=Model("EC",8,4,qlinearize=linear)
    groups = [(1,2,3,4), (1,4,5,7), (1,4,6,8), (2,5,6,7), (2,3,5,8), (3,6,7,8)]
    inc={(i,j):True for j,g in enumerate(groups,1) for i in g}
    x=m.validate_incidence(inc,"fixture")
    assert m.get_incidence_matrix(x)==inc
    assert check(m,x)==(72,1,3) and x.peer_recovery_traffic_upper_bound_eqn[1,4].ub==3
print(json.dumps(dict(checks=checks,python=platform.python_version(),platform=platform.system(),
                      pytest=pytest.__version__,pyomo=pyomo.__version__,highs=highspy.Highs().version())))
