"""Explicit research scenarios offered by the workstation and MLQ service."""

TUMOUR_SCENARIOS = {
    "C1": {
        "sf2": 0.4867522559599717, "alpha_beta_gy": 10.0,
        "alpha_per_gy": 0.3, "beta_per_gy2": 0.03,
        "parameter_source": "Zhang et al. Radiation Research 2020 Table 2",
        "doi": "10.1667/RADE-20-00047.1",
    },
    "C2": {
        "sf2": 0.5444386582392171, "alpha_beta_gy": 3.846,
        "alpha_per_gy": 0.2, "beta_per_gy2": 0.052,
        "parameter_source": "Zhang et al. Radiation Research 2020 Table 2",
        "doi": "10.1667/RADE-20-00047.1",
    },
    # C3 is absent from the 2020 RSS white-paper table. Its independently
    # sourced value is retained from the later GRID reference-table paper.
    "C3": {
        "sf2": 0.6993527601698318, "alpha_beta_gy": 10.0,
        "alpha_per_gy": 0.149, "beta_per_gy2": 0.0149,
        "parameter_source": "Zhang et al. Cancers 2022 Table 1",
        "doi": "10.3390/cancers14041037",
    },
}
NORMAL_SCENARIOS = {
    "N1": {"sf2": 0.2999918414087205, "alpha_beta_gy": 3.102, "alpha_per_gy": 0.366, "beta_per_gy2": 0.118},
    "N2": {"sf2": 0.499573772053545, "alpha_beta_gy": 3.103, "alpha_per_gy": 0.211, "beta_per_gy2": 0.068},
    "N3": {"sf2": 0.7004726202352524, "alpha_beta_gy": 3.086, "alpha_per_gy": 0.108, "beta_per_gy2": 0.035},
}
for _normal_scenario in NORMAL_SCENARIOS.values():
    _normal_scenario.update({
        "parameter_source": "Zhang et al. Radiation Research 2020 Table 2",
        "doi": "10.1667/RADE-20-00047.1",
    })

# Named parameter provenance used by configuration adapters.  Scenario choice
# fixes alpha, beta, alpha/beta and SF2 only.  Kinetic inputs remain a separate
# choice so an N1–N3 radiosensitivity scenario cannot silently inherit tumour
# repair assumptions.
SCENARIO_SOURCE = {
    "tumour": {
        "citation": "Zhang H et al. Radiation Research. 2020;194(6):665-677",
        "doi": "10.1667/RADE-20-00047.1",
        "parameter_set_prefix": "rss-grid-2020",
    },
    "normal_cell": {
        "citation": "Zhang H et al. Radiation Research. 2020;194(6):665-677",
        "doi": "10.1667/RADE-20-00047.1",
        "parameter_set_prefix": "rss-grid-2020",
    },
}

TUMOUR_KINETIC_PRESETS = {
    "rss_grid_reference": {
        "label": "RSS 2020 / Zhang 2022 GRID reproduction",
        "delta_per_gy": 0.15,
        "repair_half_time": 60.0,
        "time_unit": "minutes",
        "parameter_source": (
            "Zhang H et al. Radiation Research. 2020;194(6):665-677; "
            "Zhang H et al. Cancers (Basel). 2022;14(4):1037; "
            "Guerrero M, Li XA. Phys Med Biol. 2004;49:4825-4835"
        ),
        "parameter_set_id": "rss-grid-mlq-kinetics-v2",
    },
}

NORMAL_KINETIC_PRESETS = {
    "rss_grid_reference": {
        "label": "RSS 2020 GRID normal-tissue reproduction",
        "delta_per_gy": 0.15,
        "repair_half_time": 60.0,
        "time_unit": "minutes",
        "parameter_source": "Zhang H et al. Radiation Research. 2020;194(6):665-677",
        "parameter_set_id": "rss-grid-2020-normal-kinetics-v2",
    },
}
