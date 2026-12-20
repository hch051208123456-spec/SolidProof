"""只读核验已存 SKP 的实体边。使用 SketchUp 安装目录附带的 C API。"""
import os, sys, pathlib, json, ctypes as C, collections
from ctypes import c_void_p as Ref, c_size_t as Size,byref as ptr
import argparse
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('model',type=pathlib.Path)
parser.add_argument('--install',required=True,type=pathlib.Path)
parser.add_argument('--out',required=True,type=pathlib.Path)
args=parser.parse_args()
path=args.install.resolve(strict=True)
if args.out.exists():raise FileExistsError(args.out)
cookie=os.add_dll_directory(str(path))
lib=C.CDLL(str(pathlib.Path(path)/'SketchUpAPI.dll'))
def fn(name,*args):
    k=getattr(lib,'SU'+name)(*args)
    if k:raise Exception(name,k)
def ref(name,*args):
    r=Ref();fn(name,*args,ptr(r));return r
def count(name,*args):
    r=Size();fn(name,*args,ptr(r));return r.value
def values(k,name,*args):
    n=count(k+'GetNum'+name,*args)
    if n:
        res=(Ref*n)();num=Size()
        fn(k+'Get'+name,*args,Size(n),res,ptr(num))
        assert num.value==n
        for i in res:yield Ref(i)
def title(d):
    st=ref('StringCreate')
    try:
        fn('ComponentInstanceGetName',d,ptr(st))
        n=count('StringGetUTF8Length',st)
        buf=C.create_string_buffer(n+1)
        fn('StringGetUTF8',st,Size(n+1),buf,ptr(Size()))
        return buf.value.decode('utf8')
    finally:fn('StringRelease',ptr(st))
def audit(f):
    lib.SUInitialize()
    m=Ref()
    fn('ModelCreateFromFile',ptr(m),str(f).encode('utf8'))
    try:
        data=[];bad=[]
        for d in values('Model','GroupDefinitions',m):
            e=ref('ComponentDefinitionGetEntities',d)
            faces=count('EntitiesGetNumFaces',e)
            if not faces:continue
            inst=next(values('ComponentDefinition','Instances',d),None)
            name=title(inst) if inst else 'unused'
            counts=collections.Counter(count('EdgeGetNumFaces',edge) for edge in values('Entities','Edges',e,C.c_bool(False)))
            if len(data)<2:print(name,faces,counts,flush=True)
            data.append([name,faces,counts])
            if set(counts)!={2}:bad.append(data[-1])
        res=dict(filename=f.name,groups=len(data),edges=sum(sum(x[2].values()) for x in data),bad=bad,details=data)
        print('groups',len(data),'edges',res['edges'],'bad',len(bad),bad[:5],flush=True)
        with args.out.open('x',encoding='utf-8') as dst:
            json.dump(res,dst,ensure_ascii=False,indent=2)
        return bool(data) and not bad
    finally:
        fn('ModelRelease',ptr(m));lib.SUTerminate()
if __name__=='__main__':sys.exit(0 if audit(args.model.resolve(strict=True)) else 1)
