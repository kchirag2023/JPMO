"""
Energy Estimation (Section 6.5)
- Local models: CodeCarbon / pyNVML
- API models: E = T_output * epsilon_model (from MELODI literature)
"""

import os
from typing import Optional, Tuple

from BTP_transfer_mac.config import ENERGY_PER_TOKEN_JOULE, CO2_EMISSION_FACTOR_G_PER_KWH, JOULES_TO_KWH


def estimate_energy_from_tokens(
    model: str,
    n_output_tokens: int,
    prompt_level: int = 0,
) -> float:
    """
    Estimate energy (Joules) from output token count.
    E_estimated = T_output * epsilon_model
    Prompt level reduces effective energy (shorter, more constrained outputs).
    """
    base = ENERGY_PER_TOKEN_JOULE.get(model, 0.001)
    # Prompt optimization reduces output length (literature: 20-45% with EAPO)
    level_factor = {0: 1.0, 1: 0.85, 2: 0.70, 3: 0.55}.get(prompt_level, 1.0)
    return n_output_tokens * base * level_factor


def joules_to_co2_grams(joules: float) -> float:
    """Convert energy (J) to CO2 equivalent (g)."""
    kwh = joules * JOULES_TO_KWH
    return kwh * CO2_EMISSION_FACTOR_G_PER_KWH


def get_energy_with_codecarbon(
    func,
    *args,
    **kwargs,
) -> Tuple[float, any]:
    """
    Run a function and measure energy via CodeCarbon.
    Returns (energy_joules, result).
    """
    try:
        from codecarbon import EmissionsTracker

        tracker = EmissionsTracker(
            measure_power_secs=1,
            save_to_file=False,
            log_level="ERROR",
        )
        tracker.start()
        result = func(*args, **kwargs)
        emissions = tracker.stop()
        # CodeCarbon returns emissions in kg; convert to joules via 400g/kWh
        # emissions_kg * 1000 / 0.4 = kWh, then * 3.6e6 = J
        if hasattr(emissions, "emissions") and emissions.emissions:
            kg_co2 = emissions.emissions
            # kg_CO2 = kWh * (400g/kWh)/1000 = kWh * 0.4 => kWh = kg_CO2 / 0.4
            kwh = kg_co2 / (CO2_EMISSION_FACTOR_G_PER_KWH / 1000)
            joules = kwh / JOULES_TO_KWH  # 1 kWh = 3.6e6 J
        else:
            joules = 0.0
        return joules, result
    except ImportError:
        return 0.0, func(*args, **kwargs)


def estimate_api_energy(model: str, n_output_tokens: int, prompt_level: int = 0) -> float:
    """Convenience wrapper for API model energy estimation."""
    return estimate_energy_from_tokens(model, n_output_tokens, prompt_level)
