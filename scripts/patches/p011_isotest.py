p='tests/bench/test_bench.py'
s=open(p).read()
a='''        r = iso._call(("eval", f"(lambda: (lambda f: f.read(1))(open('/proc/{os.getpid()}/mem','rb')))() if False else "
                               f"__import__('os').access('/proc/{os.getpid()}/mem', __import__('os').R_OK)"))
        assert r is False'''
b='''        assert iso._call(("eval", f"__import__('os').access('/proc/{os.getpid()}/mem', __import__('os').R_OK)")) is False
        with pytest.raises(RuntimeError):
            iso._call(("eval", f"open('/proc/{os.getpid()}/mem','rb').read(1)"))'''
assert a in s; s=s.replace(a,b); open(p,'w').write(s); print('ok')
