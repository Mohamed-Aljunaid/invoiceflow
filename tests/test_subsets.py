"""Tests for evaluation subset selection, on a tiny fake data folder."""

from eval.subsets import check, fatura, sroie


def _fatura_split(data, templates=5, per_template=10):
    rows = ["img_path,annot_path"] + [
        f"Template{t}_Instance{i}.jpg,Template{t}_Instance{i}.json"
        for t in range(1, templates + 1) for i in range(per_template)
    ]
    (data / "raw/fatura").mkdir(parents=True)
    (data / "raw/fatura/strat1_test.csv").write_text("\n".join(rows), encoding="utf-8")


def test_fatura_spreads_evenly_over_templates(tmp_path):
    _fatura_split(tmp_path)
    picked = fatura(tmp_path, 12)
    templates = [p.stem.split("_")[0] for p, _ in picked]
    assert len(picked) == len(set(picked)) == 12
    assert all(2 <= templates.count(f"Template{t}") <= 3 for t in range(1, 6))
    assert picked == fatura(tmp_path, 12)  # deterministic


def test_sroie_sample_is_deterministic(tmp_path):
    gt = tmp_path / "sroie/ground_truth"
    gt.mkdir(parents=True)
    for i in range(30):
        (gt / f"X{i:03d}.json").write_text("{}")
    assert len(sroie(tmp_path, 10)) == 10
    assert sroie(tmp_path, 10) == sroie(tmp_path, 10)


def test_check_reports_missing_file_and_bad_ground_truth(tmp_path):
    good, bad = tmp_path / "good.json", tmp_path / "bad.json"
    good.write_text('{"total": "1.00"}')
    bad.write_text('{"totl": "1.00"}')
    img = tmp_path / "a.jpg"
    img.write_bytes(b"x")
    assert check([(img, good)]) == []
    problems = check([(tmp_path / "missing.jpg", bad)])
    assert len(problems) == 2
