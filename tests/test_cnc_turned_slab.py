"""Task 78: a slab that was turned by 180 degrees on the table since an earlier program cut it. The case (2026-12-23): a left-over lay the other
way round, and the seven pieces cut from it two days before were taken for stone still to cut: three false CRITICALs. The slabs, the pieces and
the programs here are made up."""
import json
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import cnc_synthetic as syn  # noqa: E402
from cnc import areas, cnc_check, limits, report  # noqa: E402

CMD = os.path.join(os.path.dirname(HERE), "cnc", "cnc_check.py")
BIG, NEXT, SMALL = (82, 4, 40, 20), (82, 26, 30, 9), (115, 26, 7, 9)        # what lies beside the vanity: x, y, width, height
FIRST = "made-up earlier program"


@pytest.fixture(autouse=True)
def _loud(monkeypatch):
    """A check that fails must fail the test, not turn into a NOTE."""
    monkeypatch.setenv("CNC_DEBUG", "1")
    monkeypatch.delenv("CNC_MACHINE", raising=False)


def job(cuts, beside=(BIG, NEXT), slab=None, name="made-up left-over", **kw):
    """The vanity (its top and its splash strip) with pieces beside it, on one slab. cuts: which of them this program cuts."""
    j = syn.vanity(slab=slab or syn.scan(126, 40), name=name, **kw)
    j.pieces += [syn.Piece(syn.rect(*b)) for b in beside]
    for k, p in enumerate(j.pieces):
        p.cut = k in cuts
    return j


def turned(j):
    """The same job with its slab the other way round: the slab and all that lies on it, about the middle of the slab's box."""
    xs, ys = [x for x, _ in j.slab], [y for _, y in j.slab]
    sx, sy = min(xs) + max(xs), min(ys) + max(ys)
    j.slab = [(sx - x, sy - y) for x, y in j.slab]
    for p in j.pieces:
        p.pts = [(sx - x, sy - y) for x, y in p.pts]
        for c in p.cutouts:
            c.x, c.y = sx - c.x - c.w, sy - c.y - (c.w if c.round else c.h)
    return j


def before(folder, j, sent="2026-01-04 10:00:00.000"):
    """The record of a program sent a day before on that slab."""
    folder.mkdir()
    prog, lay = syn.write(str(folder), j, sent=sent)
    return cnc_check.check(prog, lay)["job"].record


def after(folder, j, so_far=(), long=True):
    """The program that is checked, its front edge's cut run on by 6" toward what lies beside the vanity."""
    folder.mkdir()
    ops = syn.plan(j)
    if long:
        cut = next(o for o in ops if o["kind"] == "blade" and o["piece"] == 0 and o["edge"] == 0 and o["cutout"] is None)
        u = syn.unit(cut["a"], cut["b"])
        cut["b"] = (cut["b"][0] + u[0] * 6.0, cut["b"][1] + u[1] * 6.0)
    prog, lay = syn.write(str(folder), j, ops=ops)
    return cnc_check.check(prog, lay, so_far=list(so_far))


def found(res, rule, *levels):
    return [f for f in res["findings"] if f.rule == rule and (not levels or f.level in levels)]


def the_other_way(res):
    return [f for f in found(res, "A11") if f.title.startswith("The slab lies the other way round")]


def into(res):
    """The slot into what this program does not cut: [(level, title)]."""
    return [(f.level, f.title) for f in found(res, "C1") if "not cut in this program" in f.title or "that stone is gone" in f.title]


@pytest.mark.parametrize("drawn", [False, True])
def test_a_turned_slab_whose_pieces_an_earlier_program_cut(tmp_path, drawn):
    """The real case: that program cut what lies beside the vanity and left the vanity; now the slab lies the other way round and the vanity is cut.
    The slab scanned, or drawn by hand."""
    kw = dict(slab=syn.rect(0, 0, 126, 40), slab_kind="drawn") if drawn else {}
    rec = before(tmp_path / "1", job({2, 3}, name=FIRST, **kw))
    assert [o["bbox"] for o in rec["outlines"]] == [[82.0, 4.0, 122.0, 24.0], [82.0, 26.0, 112.0, 35.0]]
    assert rec["slab_box"] == ([0.0, 0.0, 126.0, 40.0] if drawn else [-0.09, 0.0, 126.07, 40.11])
    alone = after(tmp_path / "2", turned(job({0, 1}, **kw)))
    ((level, title),) = into(alone)                  # nothing on record: the slot is a CRITICAL
    assert level == "CRITICAL" and "still to cut as far as the record shows" in title and not the_other_way(alone)
    res = after(tmp_path / "3", turned(job({0, 1}, **kw)), [rec])
    assert not [f for f in res["findings"] if f.level in ("CRITICAL", "WARNING", "CHECK")]
    ((level, title),) = into(res)
    assert level == "INFO" and title.endswith(f' into where the 40" × 20" piece was cut on Jan 4 ("{FIRST}"): that stone is gone.')
    (line,) = the_other_way(res)
    assert line.level == "INFO" and line.title == f'The slab lies the other way round than in "{FIRST}", which cut these 2 pieces.'
    size = '126" × 40"' if drawn else '126 3/16" × 40 1/8"'
    assert line.lines == [f'Turned by 180° about the middle of the {size} slab, 2 outlines this program does not cut lie on pieces that program cut on '
                          'Jan 4: 40" × 20", 30" × 9". Not turned, none would.']
    assert (line.numbers["turned"], line.numbers["not_turned"]) == (2, 0) and line.at == pytest.approx((63.0, 20.0) if drawn else (62.99, 20.055))
    assert sorted((r.gone["label"], r.later["cls"]) for r in res["st"].no_cuts) == [("A", "cut before"), ("B", "cut before")]
    assert [f.title.split(" with no cuts")[0] for f in found(res, "S7")] == ['The outline of 40" × 20"', 'The outline of 30" × 9"']
    assert "[A11] The slab lies the other way round than in" in report.text(res)
    # what that program left for later is cut now: said with a tick, and no longer on record as still to cut, whichever way round one asks
    (tick,) = found(res, "A13")
    assert tick.level == "INFO" and tick.numbers["ok"] and tick.title == f'Cuts the 2 pieces left for later on Jan 4 ("{FIRST}"): 60" × 22", 60" × 4".'
    assert len(areas.still_to_cut([rec])) == 2 and areas.still_to_cut([rec, res["job"].record]) == []


def test_a_turned_slab_with_a_piece_that_was_left_there(tmp_path):
    """The slab is turned, and the outline the slot runs into was not cut by that program: the CRITICAL stays, and says who left it."""
    rec = before(tmp_path / "1", job({3, 4}, (BIG, NEXT, SMALL), name=FIRST))
    res = after(tmp_path / "2", turned(job({0, 1}, (BIG, NEXT, SMALL))), [rec])
    assert the_other_way(res)[0].title.endswith("which cut these 2 pieces.")
    ((level, title),) = into(res)
    assert level == "CRITICAL" and title.endswith(f'into the 40" × 20" piece left for later on Jan 4 ("{FIRST}") (not cut in this program): it would be spoiled.')
    # that outline is on record once, with the program that left it: this one does not write it down a second time, at its new place
    left = areas.still_to_cut([rec, res["job"].record])
    assert [(o["size"], o["from"], o["bbox"]) for o in left] == [('40" × 20"', FIRST, [82.0, 4.0, 122.0, 24.0])]


def test_a_layout_that_only_looks_alike_on_a_slab_of_another_size(tmp_path):
    """The same outlines on a slab 14" longer, at the same places, or 7" further along so that they would fit about the middle of both: not this
    slab, whichever way it lies. The CRITICAL stays."""
    this, longer = (dict(slab=syn.rect(0, 0, w, 40), slab_kind="drawn") for w in (126, 140))         # (drawn: no slab ID on them)
    for dx in (0, 7):
        beside = [(x + dx, y, w, h) for x, y, w, h in (BIG, NEXT)]
        rec = before(tmp_path / f"{dx} before", job({2, 3}, beside, at=(13.0 + dx, 8.0), name=FIRST, **longer))
        res = after(tmp_path / f"{dx} after", turned(job({0, 1}, **this)), [rec])
        assert [level for level, _ in into(res)] == ["CRITICAL"] and not the_other_way(res) and not found(res, "A13")
        assert not any(getattr(r, "gone", None) for r in res["st"].no_cuts)
    # a record that does not say how big its slab was shows nothing either
    old = {k: v for k, v in before(tmp_path / "3", job({2, 3}, name=FIRST)).items() if k != "slab_box"}
    res = after(tmp_path / "4", turned(job({0, 1})), [old])
    assert [level for level, _ in into(res)] == ["CRITICAL"] and not the_other_way(res)


def test_one_piece_alone_does_not_show_that_the_slab_was_turned(tmp_path):
    assert limits.GONE_TURNED == 2
    rec = before(tmp_path / "1", job({2}, name=FIRST))
    res = after(tmp_path / "2", turned(job({0, 1})), [rec])
    assert [level for level, _ in into(res)] == ["CRITICAL"] and not the_other_way(res)


def test_a_slab_that_was_not_turned_is_read_as_it_lies(tmp_path):
    """Two equal pieces that lie opposite each other fit both ways: not more of them turned, so the slab lies as it did."""
    slab = dict(slab=syn.rect(0, 0, 150, 70), slab_kind="drawn", at=(13.0, 18.0))
    pair = ((100, 5, 40, 12), (10, 53, 40, 12))                                    # each the other one turned about (75, 35)
    rec = before(tmp_path / "1", job({2, 3}, pair, name=FIRST, **slab))
    res = after(tmp_path / "2", job({0, 1}, pair, **slab), [rec], long=False)
    assert not the_other_way(res) and [r.gone["label"] for r in res["st"].no_cuts] == ["A", "B"]


def test_a_piece_over_stone_cut_out_of_a_turned_slab_is_critical(tmp_path):
    """A11 follows: the stone is missing where that program's piece lies now, not where it lay then."""
    rec = before(tmp_path / "1", job({2, 3, 4}, (BIG, NEXT, SMALL), name=FIRST))

    def on(x, y):
        """The turned layout without the big piece, and a new piece at (x, y) of the slab as it lay then."""
        j = job({0, 1, 4}, (NEXT, SMALL, (x, y, 15, 10)))
        return turned(j)
    (c,) = found(after(tmp_path / "2", on(95, 8), [rec], long=False), "A11", "CRITICAL")
    assert c.title == f'Piece C lies over stone cut out on Jan 4 in "{FIRST}": 150 sq in of it is missing.'
    assert c.lines[0].endswith("one of the outlines it cut is in this layout, not cut here. The slab lies the other way round now.")
    twin = after(tmp_path / "3", on(66, 8), [rec], long=False)                       # its clean twin: beside that stone
    assert not found(twin, "A11", "CRITICAL") and the_other_way(twin)


def test_the_sizes_a_store_is_asked_with_say_where_the_slab_is(tmp_path):
    prog, lay = syn.write(str(tmp_path), job({0, 1}))
    out = subprocess.run([sys.executable, "-I", CMD, prog, lay, "--shapes"], capture_output=True, text=True, encoding="utf-8")
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout)["slab_box"] == [-0.09, 0.0, 126.07, 40.11]
    out = subprocess.run([sys.executable, "-I", CMD, prog, "--shapes"], capture_output=True, text=True, encoding="utf-8")
    assert json.loads(out.stdout)["slab_box"] is None


def test_a_turned_record_is_the_whole_layout_about_the_slabs_middle():
    rec = dict(program="one", sent="2026-01-04 10:00:00", slab="9", slab_box=[0.0, 0.0, 100.0, 60.0], pieces=[dict(at=[20.0, 10.0])],
               outlines=[dict(label="A", bbox=[10.0, 5.0, 30.0, 15.0], area=150.0, outline=[[10.0, 5.0], [30.0, 5.0], [30.0, 15.0], [10.0, 5.0]])],
               later=[dict(bbox=[50.0, 20.0, 60.0, 30.0], area=100.0)], used=[])
    got = areas.turned_slab(rec, [0.0, 0.0, 100.0, 60.0])
    assert got["outlines"] == [dict(label="A", bbox=[70.0, 45.0, 90.0, 55.0], area=150.0, was=[10.0, 5.0, 30.0, 15.0],
                                    outline=[[90.0, 55.0], [70.0, 55.0], [70.0, 45.0], [90.0, 55.0]])]
    assert got["later"] == [dict(bbox=[40.0, 30.0, 50.0, 40.0], area=100.0, was=[50.0, 20.0, 60.0, 30.0])] and got["pieces"] == [] and got["turned"]
    assert rec["outlines"][0]["bbox"] == [10.0, 5.0, 30.0, 15.0]                    # the record itself stays as it is
    # a slab drawn a little off 0,0 is turned about its own middle; another size, or none known: not this slab
    assert areas.turned_slab(rec, [-0.2, 0.0, 99.8, 60.0])["outlines"][0]["bbox"] == [69.8, 45.0, 89.8, 55.0]
    assert areas.turned_slab(rec, [0.0, 0.0, 100.02, 60.0]) is None and areas.turned_slab(rec, None) is None
    assert areas.turned_slab(dict(rec, slab_box=None), [0.0, 0.0, 100.0, 60.0]) is None
