"""Load contracts/appeal_ladder.py with a minimal stand-in for the genlayer SDK, so the pure
helpers (parse_flips, mode_at, the clock parser) and the leader/validator functions can be tested
without GenVM. The stand-in records web requests and lets a test choose the clock."""
import importlib.util
import pathlib
import sys
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class UserError(Exception):
    pass


class Return:
    def __init__(self, calldata):
        self.calldata = calldata


class Resp:
    def __init__(self, body):
        self.body = body


class Web:
    def __init__(self):
        self.clock = [1_000_000]
        self.calls = []
        self.fail = set()
        self.tick = 0

    def get(self, url):
        self.calls.append(url)
        if url in self.fail:
            raise RuntimeError("network down")
        t = self.clock[0]
        self.clock[0] += self.tick
        return Resp(f"fl=1\nh=www.cloudflare.com\nts={t}.123\nvisit_scheme=https\n".encode())


def make_gl():
    gl = types.ModuleType("genlayer")
    web = Web()
    gl._web = web
    gl.nondet = types.SimpleNamespace(web=web)
    ran = {}

    def run_nondet(leader_fn, validator_fn):
        res = leader_fn()
        ran["leader"] = res
        ran["validator"] = validator_fn(Return(res))
        return res

    gl._ran = ran
    gl.vm = types.SimpleNamespace(UserError=UserError, Return=Return, run_nondet=run_nondet)

    class Contract:
        pass

    gl.contract = types.SimpleNamespace(Contract=Contract)
    deco = lambda f: f
    gl.public = types.SimpleNamespace(write=deco, view=deco)
    gtypes = types.ModuleType("genlayer.types")
    gtypes.u256 = int
    gl.types = gtypes
    return gl, gtypes


@pytest.fixture
def mod():
    gl, gtypes = make_gl()
    sys.modules["genlayer"] = gl
    sys.modules["genlayer.types"] = gtypes
    spec = importlib.util.spec_from_file_location("appeal_ladder", ROOT / "contracts" / "appeal_ladder.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m._gl = gl
    return m
