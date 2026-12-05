# v0.4.0
# { "Depends": "py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0" }
"""AppealLadder: a test contract whose consensus outcome follows a public clock,
so that an appeal can genuinely overturn a decision.

TEST HARNESS FOR FEE-PATH MEASUREMENT. NOT FOR PRODUCTION.

Why a clock: an appeal only changes the outcome if the appeal jury judges differently
from the original committee. A deterministic contract (as in earlier fee tests) can
never flip, so successful appeals were never observed on chain. Here every validator
reads the current UTC time from Cloudflare's public /cdn-cgi/trace endpoint (field
"ts") and the accept/reject rule changes at flip times written into the call itself.
The schedule is on chain in the transaction's calldata, so anyone can check why each
vote went the way it did. No server of ours is involved.

Methods
  gate(label, flips, start)   leader returns "label|ts"; a validator accepts iff the
                              leader returned that label and the mode at the
                              validator's own clock is "accept". The mode starts as
                              `start` ("accept" or "reject") and toggles at each unix
                              time in `flips` (comma-separated, increasing).
  slow(label, slow_until, hold)  while the leader's clock is before slow_until it keeps
                              re-reading the clock for `hold` seconds (to overrun the
                              propose deadline), else returns at once; validators accept
                              the label without delay. Only the first leader is meant
                              to be slow: slow_until is set a few seconds after sending.
  det()                       deterministic write (a control).
"""
import genlayer as gl
from genlayer.types import *

TIME_URLS = (
    "https://www.cloudflare.com/cdn-cgi/trace",
    "https://1.1.1.1/cdn-cgi/trace",
)
MAX_HOLD = 600
MAX_FLIPS = 8


def _now() -> int:
    """Current unix time (seconds) from Cloudflare's trace endpoint; raises if both fail."""
    last = ""
    for url in TIME_URLS:
        try:
            resp = gl.nondet.web.get(url)
            body = resp.body.decode("utf-8", "replace") if resp.body else ""
            for line in body.splitlines():
                if line.startswith("ts="):
                    return int(float(line[3:].strip()))
            last = "no ts line"
        except Exception as e:  # try the next host
            last = str(e)[:80]
    raise gl.vm.UserError("clock unavailable: " + last)


def parse_flips(flips: str) -> list:
    out = []
    for part in flips.split(","):
        part = part.strip()
        if not part:
            continue
        if not part.isdigit():
            raise gl.vm.UserError("flips must be unix seconds separated by commas")
        out.append(int(part))
    if len(out) > MAX_FLIPS:
        raise gl.vm.UserError("too many flips")
    for a, b in zip(out, out[1:]):
        if b <= a:
            raise gl.vm.UserError("flips must increase")
    return out


def mode_at(t: int, flips: list, start: str) -> str:
    """The accept/reject mode at unix time t: start, toggled once per flip time <= t."""
    n = sum(1 for f in flips if f <= t)
    if n % 2 == 0:
        return start
    return "reject" if start == "accept" else "accept"


class AppealLadder(gl.contract.Contract):
    counter: u256
    last: str

    def __init__(self):
        self.counter = u256(0)
        self.last = ""

    @gl.public.write
    def gate(self, label: str, flips: str, start: str) -> None:
        if start not in ("accept", "reject"):
            raise gl.vm.UserError("start must be accept or reject")
        if not label or len(label) > 64 or "|" in label:
            raise gl.vm.UserError("label must be 1-64 characters without |")
        fl = parse_flips(flips)

        def leader_fn() -> str:
            return label + "|" + str(_now())

        def validator_fn(leader_res) -> bool:
            if not isinstance(leader_res, gl.vm.Return):
                return False
            got = leader_res.calldata
            if not isinstance(got, str) or got.split("|")[0] != label:
                return False
            try:
                t = _now()
            except Exception:  # no clock: a clean disagreement, never an error vote
                return False
            return mode_at(t, fl, start) == "accept"

        self.last = gl.vm.run_nondet(leader_fn, validator_fn)
        self.counter = u256(int(self.counter) + 1)

    @gl.public.write
    def slow(self, label: str, slow_until: int, hold: int) -> None:
        if not label or len(label) > 64 or "|" in label:
            raise gl.vm.UserError("label must be 1-64 characters without |")
        if hold < 1 or hold > MAX_HOLD:
            raise gl.vm.UserError("hold must be 1-600 seconds")

        def leader_fn() -> str:
            t0 = _now()
            t = t0
            if t0 < slow_until:
                while t < t0 + hold:
                    try:
                        t = _now()
                    except Exception:  # keep holding: a failed read must not end the wait early
                        pass
            return label + "|" + str(t0) + "|" + str(t)

        def validator_fn(leader_res) -> bool:
            if not isinstance(leader_res, gl.vm.Return):
                return False
            got = leader_res.calldata
            return isinstance(got, str) and got.split("|")[0] == label

        self.last = gl.vm.run_nondet(leader_fn, validator_fn)
        self.counter = u256(int(self.counter) + 1)

    @gl.public.write
    def det(self) -> None:
        self.counter = u256(int(self.counter) + 1)

    @gl.public.view
    def state(self) -> str:
        return str(int(self.counter)) + "|" + self.last
