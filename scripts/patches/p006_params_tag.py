p='qmp/bench/runner.py'
s=open(p).read()
a='''    res.update(policy=name, family=fam["name"], stream=stream, index=index)'''
b='''    res.update(policy=name, family=fam["name"], stream=stream, index=index,
               params=json.dumps(params or {}, sort_keys=True), ctrl_model=ctrl_model)'''
assert a in s; s=s.replace(a,b)
s=s.replace('import multiprocessing as mp\n','import json\nimport multiprocessing as mp\n',1)
open(p,'w').write(s); print('ok')
