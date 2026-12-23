"""Advisory ionic balance hints + Alk/Ca/Mg dose-to-target calculator."""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

ChemistryMetric = Literal["alk", "ca", "mg"]
HintSeverity = Literal["ok", "info", "warn"]

# Soft ideal targets (also used as UI defaults)
IDEAL_ALK_DKH = 8.0
IDEAL_CA_PPM = 420.0
IDEAL_MG_PPM = 1300.0

# Default product strengths: units raised by 1 ml in 1 L of water
DEFAULT_STRENGTH: dict[ChemistryMetric, float] = {
    "alk": 0.1,  # dKH·L/ml
    "ca": 1.0,  # ppm·L/ml
    "mg": 1.0,  # ppm·L/ml
}

DEFAULT_DAYS = 7


class ChemistryHint(BaseModel):
    code: str
    severity: HintSeverity = "info"
    params: dict[str, str] = Field(default_factory=dict)


class BalanceSnapshot(BaseModel):
    alk_dkh: Optional[float] = None
    ca_ppm: Optional[float] = None
    mg_ppm: Optional[float] = None
    tank_volume_l: float = 0.0
    chemistry_tested_on: Optional[str] = None
    hints: list[ChemistryHint] = Field(default_factory=list)
    has_data: bool = False


class DosePreview(BaseModel):
    metric: ChemistryMetric
    current: float
    target: float
    volume_l: float
    strength: float
    days: int
    deficit: float
    ml: float
    ml_per_day: float
    unit: str
    already_at_or_above: bool = False


def _fmt(v: float, digits: int = 1) -> str:
    text = f"{v:.{digits}f}"
    # Trim only decimal zeros: 1360 must not become 136.
    return text.rstrip("0").rstrip(".") if "." in text else text


def balance_hints(
    *,
    alk_dkh: Optional[float],
    ca_ppm: Optional[float],
    mg_ppm: Optional[float],
) -> list[ChemistryHint]:
    """Advisory reef ionic-balance checks — not control logic."""
    hints: list[ChemistryHint] = []

    if alk_dkh is not None:
        if 7.0 <= alk_dkh <= 9.0:
            hints.append(
                ChemistryHint(
                    code="chem.alk_ok",
                    severity="ok",
                    params={"value": _fmt(alk_dkh, 2), "unit": "dKH"},
                )
            )
        elif alk_dkh < 6.5 or alk_dkh > 10.0:
            hints.append(
                ChemistryHint(
                    code="chem.alk_out",
                    severity="warn",
                    params={"value": _fmt(alk_dkh, 2), "unit": "dKH", "band": "6.5–10"},
                )
            )
        else:
            hints.append(
                ChemistryHint(
                    code="chem.alk_soft",
                    severity="info",
                    params={"value": _fmt(alk_dkh, 2), "unit": "dKH", "ideal": "7–9"},
                )
            )

    if ca_ppm is not None:
        if 380.0 <= ca_ppm <= 450.0:
            hints.append(
                ChemistryHint(
                    code="chem.ca_ok",
                    severity="ok",
                    params={"value": _fmt(ca_ppm, 0), "unit": "ppm"},
                )
            )
        elif ca_ppm < 360.0 or ca_ppm > 480.0:
            hints.append(
                ChemistryHint(
                    code="chem.ca_out",
                    severity="warn",
                    params={"value": _fmt(ca_ppm, 0), "unit": "ppm", "band": "360–480"},
                )
            )
        else:
            hints.append(
                ChemistryHint(
                    code="chem.ca_soft",
                    severity="info",
                    params={"value": _fmt(ca_ppm, 0), "unit": "ppm", "ideal": "380–450"},
                )
            )

    if mg_ppm is not None:
        if 1250.0 <= mg_ppm <= 1400.0:
            hints.append(
                ChemistryHint(
                    code="chem.mg_ok",
                    severity="ok",
                    params={"value": _fmt(mg_ppm, 0), "unit": "ppm"},
                )
            )
        elif mg_ppm < 1200.0 or mg_ppm > 1450.0:
            hints.append(
                ChemistryHint(
                    code="chem.mg_out",
                    severity="warn",
                    params={"value": _fmt(mg_ppm, 0), "unit": "ppm", "band": "1200–1450"},
                )
            )
        else:
            hints.append(
                ChemistryHint(
                    code="chem.mg_soft",
                    severity="info",
                    params={"value": _fmt(mg_ppm, 0), "unit": "ppm", "ideal": "1250–1400"},
                )
            )

    if ca_ppm is not None and mg_ppm is not None and ca_ppm > 0:
        ratio = mg_ppm / ca_ppm
        expected = 3.0
        # ±15% around 3.0×
        if abs(ratio - expected) / expected > 0.15:
            hints.append(
                ChemistryHint(
                    code="chem.mg_ca_ratio",
                    severity="warn",
                    params={
                        "ratio": _fmt(ratio, 2),
                        "expected": "3.0",
                        "mg": _fmt(mg_ppm, 0),
                        "ca": _fmt(ca_ppm, 0),
                    },
                )
            )
        else:
            hints.append(
                ChemistryHint(
                    code="chem.mg_ca_ok",
                    severity="ok",
                    params={"ratio": _fmt(ratio, 2)},
                )
            )

    # Alk high & Ca low (or reverse) beyond soft bands → ionic imbalance
    if alk_dkh is not None and ca_ppm is not None:
        alk_high = alk_dkh > 9.0
        alk_low = alk_dkh < 7.0
        ca_high = ca_ppm > 450.0
        ca_low = ca_ppm < 380.0
        if (alk_high and ca_low) or (alk_low and ca_high):
            hints.append(
                ChemistryHint(
                    code="chem.ionic_imbalance",
                    severity="warn",
                    params={
                        "alk": _fmt(alk_dkh, 2),
                        "ca": _fmt(ca_ppm, 0),
                    },
                )
            )

    return hints


def build_balance(
    *,
    alk_dkh: Optional[float],
    ca_ppm: Optional[float],
    mg_ppm: Optional[float],
    tank_volume_l: float,
    chemistry_tested_on: Optional[str] = None,
) -> BalanceSnapshot:
    has_data = alk_dkh is not None or ca_ppm is not None or mg_ppm is not None
    return BalanceSnapshot(
        alk_dkh=alk_dkh,
        ca_ppm=ca_ppm,
        mg_ppm=mg_ppm,
        tank_volume_l=tank_volume_l,
        chemistry_tested_on=chemistry_tested_on,
        hints=balance_hints(alk_dkh=alk_dkh, ca_ppm=ca_ppm, mg_ppm=mg_ppm) if has_data else [],
        has_data=has_data,
    )


def dose_preview(
    *,
    metric: ChemistryMetric,
    current: float,
    target: float,
    volume_l: float,
    strength: Optional[float] = None,
    days: int = DEFAULT_DAYS,
) -> DosePreview:
    if metric not in ("alk", "ca", "mg"):
        raise ValueError("metric must be alk, ca, or mg")
    if volume_l <= 0:
        raise ValueError("volume_l must be > 0")
    strength_v = float(strength) if strength is not None and strength > 0 else DEFAULT_STRENGTH[metric]
    if strength_v <= 0:
        raise ValueError("strength must be > 0")
    days_v = max(1, int(days))
    deficit = target - current
    unit = "dKH" if metric == "alk" else "ppm"
    if deficit <= 0:
        return DosePreview(
            metric=metric,
            current=current,
            target=target,
            volume_l=volume_l,
            strength=strength_v,
            days=days_v,
            deficit=0.0,
            ml=0.0,
            ml_per_day=0.0,
            unit=unit,
            already_at_or_above=True,
        )
    ml = round(deficit * volume_l / strength_v, 2)
    ml_per_day = round(ml / days_v, 2)
    return DosePreview(
        metric=metric,
        current=current,
        target=target,
        volume_l=volume_l,
        strength=strength_v,
        days=days_v,
        deficit=round(deficit, 3),
        ml=ml,
        ml_per_day=ml_per_day,
        unit=unit,
        already_at_or_above=False,
    )


def default_target(metric: ChemistryMetric) -> float:
    if metric == "alk":
        return IDEAL_ALK_DKH
    if metric == "ca":
        return IDEAL_CA_PPM
    return IDEAL_MG_PPM


def defaults_payload() -> dict[str, Any]:
    return {
        "ideals": {"alk": IDEAL_ALK_DKH, "ca": IDEAL_CA_PPM, "mg": IDEAL_MG_PPM},
        "strengths": dict(DEFAULT_STRENGTH),
        "days": DEFAULT_DAYS,
    }
