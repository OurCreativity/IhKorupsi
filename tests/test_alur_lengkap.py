"""Tes alur utuh: dari data masuk sampai laporan jadi."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from ih_korupsi.utils.data_loader import DataLoader

AKAR = Path(__file__).parent.parent


def jalankan(*argumen):
    return subprocess.run(
        [sys.executable, "main.py", *map(str, argumen)],
        cwd=AKAR,
        capture_output=True,
        text=True,
    )


def cek_laporan(berkas, jumlah_baris):
    laporan = json.loads(berkas.read_text())
    assert laporan["metadata"]["total_rows"] == jumlah_baris
    assert len(laporan["findings"]) == 4
    # Mesin menyimpan kegagalan pendeteksi sebagai "error", jadi harus dicek.
    gagal = {nama: h["error"] for nama, h in laporan["findings"].items() if "error" in h}
    assert gagal == {}


def test_data_contoh_jadi_laporan_json_dan_html(tmp_path):
    hasil = jalankan("--output", tmp_path / "l.json", "--html", tmp_path / "l.html")
    assert hasil.returncode == 0, hasil.stderr
    cek_laporan(tmp_path / "l.json", 500)
    assert "<html" in (tmp_path / "l.html").read_text(encoding="utf-8")


def test_csv_jadi_laporan(tmp_path):
    DataLoader.generate_sample_data(120).to_csv(tmp_path / "data.csv", index=False)
    hasil = jalankan(
        "--type", "csv", "--input", tmp_path / "data.csv", "--output", tmp_path / "l.json"
    )
    assert hasil.returncode == 0, hasil.stderr
    cek_laporan(tmp_path / "l.json", 120)


def test_csv_tanpa_input_ditolak():
    hasil = jalankan("--type", "csv")
    assert hasil.returncode == 1
    assert "--input is required" in hasil.stdout


def test_jenis_data_yang_nggak_dikenal_ditolak():
    with pytest.raises(ValueError):
        DataLoader.load("data.xml", "xml")


def test_sidik_jari_berkas(tmp_path):
    # Dilewati selama `requests` belum ada di requirements.txt (issue #2).
    pytest.importorskip("requests")
    from ih_korupsi.utils.reporter import EvidenceReporter

    berkas = tmp_path / "bukti.csv"
    berkas.write_bytes(b"a,b\n1,2\n")
    benar = "0x" + hashlib.sha256(b"a,b\n1,2\n").hexdigest()
    assert EvidenceReporter("http://contoh.test").calculate_file_hash(berkas) == benar
