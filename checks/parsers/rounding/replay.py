"""Use fixed upstream source and an in-memory two-bound substitution."""
import argparse,ast,math,hashlib,json,sys
from pathlib import Path
from typing import NamedTuple
from fractions import Fraction
import runpy
from collections import Counter
R=Path(__file__).resolve().parent
v=runpy.run_path(str(R/'verify.py'))
require=v['require']
pins={'base':'0145a693f28af945821635e09b05f5279c2978e6d123be57e760ad02bbd22c09',
      'head':'79c09cdeef3008e62558eb673105eda6cc0e1e137d7770be830820d3f8cb09f1',
      'tests':'82a7030ec8da313d19552a48b33da727ade66471775f787fd8c461cc23f0d923',
      'golden':'f97f2538474ee34bbafac4942d2d8dd671598943ade0a753bc8d852b77211c05'}

def read(name):
    data=(source/(name+'.txt')).read_bytes()
    require(hashlib.sha256(data).hexdigest()==pins[name])
    return data.decode()


def variant(s):
    start=s.index('    r = height / width')
    end=s.index('    if max_w_float < 1.0:',start)
    s=s[:start]+'''    budget = max_n_token - 2
    # Largest x, y with x(x+1)H <= BW and y(yW+H) <= BH.
    max_w = (math.isqrt(1 + 4 * (budget * width // height)) - 1) // 2
    max_h = (math.isqrt(height * height + 4 * budget * width * height) - height) // (2 * width)

'''+s[end:]
    for side in ('w','h'):
        s=s.replace(f'max_{side}_float < 1.0',f'max_{side} < 1')
        s=s.replace(f'        max_{side} = math.floor(max_{side}_float)\n','')
    return s


def prepare(s):
    names=('ImageLayout','expanded_image_token_len','_layout_from_pixels','solve_resize_ratio','safe_resize','compute_image_layout')
    body=[n for n in ast.parse(s).body if isinstance(n,(ast.ClassDef,ast.FunctionDef)) and n.name in names]
    require(tuple(n.name for n in body)==names)
    scope=dict(NamedTuple=NamedTuple,math=math,Fraction=Fraction)
    exec(compile(ast.Module(body,[]),'geometry','exec'),scope)
    return scope


def compatibility(scope):
    tests=[n for n in ast.parse(read('tests')).body if isinstance(n,ast.FunctionDef)]
    golden=ast.parse(read('golden')).body
    table,=[ast.literal_eval(n.value) for n in golden if isinstance(n,ast.Assign) and n.targets[0].id=='GOLDEN']
    initial,upscale=[n for n in golden if isinstance(n,ast.FunctionDef) and
                     n.name in ('test_geometry_is_stable','test_min_pixels_and_max_wh_ratio_change_the_layout')]
    specs={}
    for i,fn in enumerate(tests+[initial,upscale]):
        if i<2:
            inputs=ast.literal_eval(fn.decorator_list[0].args[1])
        elif i==2:
            inputs=list(table.items())
        else:
            inputs=[()]
        fn.decorator_list=[]
        if i==0:
            # Stop before the first tensor call. No torch import or substitution.
            j,=[j for j,n in enumerate(fn.body) if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Tuple)]
            fn.body=fn.body[:j]
        exec(compile(ast.Module([fn],[]),'selected_tests','exec',optimize=0),scope)
        n_asserts=sum(isinstance(n,ast.Assert) for n in ast.walk(fn))
        for args in inputs:scope[fn.name](*args)
        specs[fn.name]=[len(inputs),len(inputs)*n_asserts]
    return specs


def main():
    head=read('head')
    adjusted=variant(head)
    require(len(adjusted)!=len(head))
    old=prepare(read('base'))['compute_image_layout']
    left,right=prepare(head),prepare(adjusted)
    specs=[compatibility(s) for s in (left,right)]
    require(specs[0]==specs[1])
    f,g=left['compute_image_layout'],right['compute_image_layout']
    def result(l):return l.n_vit_w,l.n_vit_h,l.num_tokens
    diagnostics=Counter()
    def compare(group,case,before,after):
        w,h,p,d,cap=case
        for fun,ref in ((f,before),(g,after)):
            layout=fun(*case)
            require(result(layout)==ref)
            require((layout.best_width,layout.best_height)==(ref[0]*p,ref[1]*p))
            require((layout.n_llm_w,layout.n_llm_h)==((ref[0]+d-1)//d,(ref[1]+d-1)//d))
        if group=='grid':
            a=result(old(*case))
            diagnostics['grid_calls']+=1
            diagnostics['base_diff']+=int(a!=after)
            diagnostics['pr_diff']+=int(before!=after)
        if before!=after:
            diagnostics['different_from_float_bound_policy']+=1
    output=v['compute'](compare)
    require(diagnostics['grid_calls']==49152 and diagnostics['base_diff']==1379)
    record=dict(summary=output,specs=specs[0],diagnostics=diagnostics)
    if args.check:
        require(record==json.loads((R/'results.json').read_bytes()))
    print(json.dumps(record,sort_keys=True,indent=2))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('input_dir',type=Path)
    cli.add_argument('--check',action='store_true')
    args=cli.parse_args()
    source=args.input_dir
    main()
