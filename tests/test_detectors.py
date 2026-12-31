"""Tes untuk tiap pendeteksi: yang janggal harus ketahuan, yang wajar harus lolos."""

import pandas as pd
import pytest

from ih_korupsi.detectors.chronologist import Chronologist
from ih_korupsi.detectors.connector import Connector
from ih_korupsi.detectors.mathematician import Mathematician
from ih_korupsi.detectors.string_detective import StringDetective


# Mathematician: pola angka

def test_benford_menandai_angka_yang_semuanya_berawalan_lima():
    hasil = Mathematician().benford_law_test(pd.Series([500, 5100, 52000] * 20))
    assert hasil["observed"][5] == 1.0
    assert hasil["conformity_status"] == "Non-conformity"


def test_benford_meloloskan_pangkat_dua():
    # Deret pangkat dua yang panjang dikenal mengikuti Hukum Benford.
    hasil = Mathematician().benford_law_test(pd.Series([2.0**n for n in range(1, 301)]))
    assert hasil["mad"] < 0.015


def test_rsf_menandai_vendor_dengan_satu_transaksi_raksasa():
    df = pd.DataFrame(
        {
            "vendor_id": ["janggal"] * 3 + ["wajar"] * 3,
            "amount": [100, 100, 5000, 100, 110, 120],
        }
    )
    hasil = Mathematician().relative_size_factor(df, "amount", "vendor_id")
    assert [v["entity"] for v in hasil["high_risk_entities"]] == ["janggal"]
    assert hasil["high_risk_entities"][0]["rsf_value"] == 50


def test_nilai_ekstrem_ketahuan():
    df = pd.DataFrame({"amount": list(range(100, 150)) + [100_000]})
    hasil = Mathematician().detect_outliers(df, "amount")
    assert hasil["z_score_outliers_count"] == 1
    assert hasil["top_outliers"] == [100_000]


# Connector: aliran uang

def aliran(pasangan):
    df = pd.DataFrame(pasangan, columns=["sender_id", "receiver_id"])
    return Connector().run(df.assign(amount=1))


def test_uang_yang_berputar_ketahuan():
    hasil = aliran([("A", "B"), ("B", "C"), ("C", "A")])["circular_trading"]
    assert hasil["cycles_count"] == 1
    assert set(hasil["sample_cycles"][0]) == {"A", "B", "C"}


def test_uang_yang_searah_lolos():
    hasil = aliran([("A", "B"), ("B", "C")])["circular_trading"]
    assert hasil["cycles_count"] == 0


# Chronologist: pola waktu

def belanja_bulanan(desember):
    return pd.DataFrame(
        {
            "date": [f"2025-{bulan:02d}-10" for bulan in range(1, 13)],
            "amount": [100] * 11 + [desember],
            "vendor_id": range(12),
        }
    )


@pytest.mark.parametrize(
    "desember, status",
    [(100, "Normal"), (200, "Significant Increase"), (1000, "Extreme Dumping")],
)
def test_belanja_akhir_tahun(desember, status):
    hasil = Chronologist().run(belanja_bulanan(desember))
    assert hasil["fiscal_cliff"]["status"] == status


@pytest.mark.parametrize("jumlah, ketahuan", [(5, 0), (6, 1)])
def test_transaksi_beruntun_dalam_sehari(jumlah, ketahuan):
    df = pd.DataFrame(
        {"date": ["2025-03-01"] * jumlah, "amount": 1, "vendor_id": "V1"}
    )
    hasil = Chronologist().run(df)["velocity_anomalies"]["high_velocity_events"]
    assert len(hasil) == ketahuan


# StringDetective: nama yang mirip

def test_nama_vendor_kembar_ketahuan():
    df = pd.DataFrame({"vendor_name": ["PT. Maju Jaya", "PT. Maju  Jaya", "CV. Lain"]})
    hasil = StringDetective().run(df)["potential_ghost_vendors"]
    assert [(v["name_1"], v["name_2"]) for v in hasil] == [
        ("PT. Maju Jaya", "PT. Maju  Jaya")
    ]


def test_kemiripan_nama():
    assert StringDetective().levenshtein_ratio("sama", "sama") == 1.0
    assert StringDetective().levenshtein_ratio("abcd", "abce") == pytest.approx(7 / 8)
