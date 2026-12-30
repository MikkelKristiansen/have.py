"""HAVEN_UD: byg sitet et andet sted end i projektets egen out/ (bruges på apps-mk)."""
from haven.config import PROJECT_ROOT, out_mappe

CONFIG = {"stier": {"out": "out"}, "aktivt_år": 2027}


def test_standard_er_projektets_out(monkeypatch):
    monkeypatch.delenv("HAVEN_UD", raising=False)
    assert out_mappe(CONFIG) == PROJECT_ROOT / "out" / "2027"


def test_haven_ud_vinder(monkeypatch, tmp_path):
    monkeypatch.setenv("HAVEN_UD", str(tmp_path))
    assert out_mappe(CONFIG) == tmp_path.resolve() / "2027"
