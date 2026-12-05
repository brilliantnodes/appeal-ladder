import pytest


def test_parse_flips_ok(mod):
    assert mod.parse_flips("") == []
    assert mod.parse_flips("10, 20,30") == [10, 20, 30]


@pytest.mark.parametrize("bad", ["10,10", "20,10", "x", "1.5", "-3", ",".join(str(i) for i in range(1, 11))])
def test_parse_flips_bad(mod, bad):
    with pytest.raises(mod._gl.vm.UserError):
        mod.parse_flips(bad)


@pytest.mark.parametrize("t,expect", [(9, "accept"), (10, "reject"), (19, "reject"), (20, "accept"), (99, "accept")])
def test_mode_at_accept_start(mod, t, expect):
    assert mod.mode_at(t, [10, 20], "accept") == expect


@pytest.mark.parametrize("t,expect", [(9, "reject"), (10, "accept"), (25, "reject")])
def test_mode_at_reject_start(mod, t, expect):
    assert mod.mode_at(t, [10, 20], "reject") == expect


def test_now_parses_trace(mod):
    mod._gl._web.clock[0] = 1796504831
    assert mod._now() == 1796504831


def test_now_falls_back_to_second_host(mod):
    mod._gl._web.fail.add(mod.TIME_URLS[0])
    assert mod._now() == 1_000_000
    assert mod._gl._web.calls == list(mod.TIME_URLS)


def test_now_raises_when_both_fail(mod):
    mod._gl._web.fail.update(mod.TIME_URLS)
    with pytest.raises(mod._gl.vm.UserError):
        mod._now()


def _contract(mod):
    c = mod.AppealLadder()
    c.__init__()
    return c


def test_gate_accepts_before_flip(mod):
    c = _contract(mod)
    mod._gl._web.clock[0] = 100
    c.gate("A", "200", "accept")
    assert mod._gl._ran["validator"] is True
    assert c.last == "A|100" and c.counter == 1


def test_gate_rejects_after_flip(mod):
    c = _contract(mod)
    mod._gl._web.clock[0] = 300
    c.gate("A", "200", "accept")
    assert mod._gl._ran["validator"] is False


def test_gate_reject_start_then_accepts_after_flip(mod):
    c = _contract(mod)
    mod._gl._web.clock[0] = 100
    c.gate("L", "200", "reject")
    assert mod._gl._ran["validator"] is False
    mod._gl._web.clock[0] = 250
    c.gate("L", "200", "reject")
    assert mod._gl._ran["validator"] is True


def test_validator_rejects_wrong_label(mod):
    c = _contract(mod)
    gl = mod._gl
    captured = {}

    def run(leader_fn, validator_fn):
        captured["v"] = validator_fn(gl.vm.Return("B|1"))
        captured["err"] = validator_fn("not a return")
        return "B|1"

    gl.vm.run_nondet = run
    c.gate("A", "", "accept")
    assert captured == {"v": False, "err": False}


@pytest.mark.parametrize("label", ["", "a|b", "x" * 65])
def test_gate_bad_label(mod, label):
    with pytest.raises(mod._gl.vm.UserError):
        _contract(mod).gate(label, "", "accept")


def test_gate_bad_start(mod):
    with pytest.raises(mod._gl.vm.UserError):
        _contract(mod).gate("A", "", "maybe")


def test_slow_loops_before_until(mod):
    c = _contract(mod)
    web = mod._gl._web
    web.clock[0] = 1000
    web.tick = 5
    c.slow("T", 2000, 75)
    t0, t1 = c.last.split("|")[1:]
    assert int(t1) - int(t0) >= 75
    assert mod._gl._ran["validator"] is True


def test_slow_fast_after_until(mod):
    c = _contract(mod)
    web = mod._gl._web
    web.clock[0] = 3000
    web.tick = 5
    c.slow("T", 2000, 75)
    assert len(web.calls) == 1
    assert c.last == "T|3000|3000"


def test_det_counts(mod):
    c = _contract(mod)
    c.det(); c.det()
    assert c.counter == 2 and c.state() == "2|"


def test_validator_clock_failure_is_disagreement(mod):
    c = _contract(mod)
    gl = mod._gl
    out = {}

    def run(leader_fn, validator_fn):
        res = leader_fn()
        gl._web.fail.update(mod.TIME_URLS)
        out["v"] = validator_fn(gl.vm.Return(res))
        return res

    gl.vm.run_nondet = run
    c.gate("A", "", "accept")
    assert out["v"] is False


def test_slow_keeps_holding_through_failed_reads(mod):
    c = _contract(mod)
    web = mod._gl._web
    web.clock[0] = 1000
    web.tick = 5
    real_get = web.get
    n = {"i": 0}

    def flaky(url):
        n["i"] += 1
        if n["i"] in (3, 4, 5):
            raise RuntimeError("blip")
        return real_get(url)

    web.get = flaky
    c.slow("T", 2000, 40)
    t0, t1 = c.last.split("|")[1:]
    assert int(t1) - int(t0) >= 40


@pytest.mark.parametrize("hold", [0, 601])
def test_slow_bad_hold(mod, hold):
    with pytest.raises(mod._gl.vm.UserError):
        _contract(mod).slow("T", 1, hold)
