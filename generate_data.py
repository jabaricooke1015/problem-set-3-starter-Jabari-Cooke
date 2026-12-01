"""Generate phone-ban teaching datasets.

Student, phone-activity, and survey records are seeded synthetic data, not
source records. The NAEP trend series is a bundled digitized transcription.
Requires numpy and pyarrow.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.csv as pacsv
import pyarrow.parquet as pq

YEARS = ["2021-22", "2022-23", "2023-24", "2024-25", "2025-26"]
SUBJECT_COUNTS = {
    "yondr": {"math": 4_688_902, "reading": 5_252_280},
    "state_bell_to_bell": {"math": 2_407_229, "reading": 2_743_161},
    "state_instructional": {"math": 1_389_655, "reading": 1_458_945},
}
CHUNK_SIZE = 250_000
NAEP_SOURCE = Path(__file__).resolve().parent / "data" / "naep_trends.csv"


def write_batches(path: Path, schema: pa.Schema, batches):
    path.parent.mkdir(parents=True, exist_ok=True)
    with pq.ParquetWriter(path, schema, compression="zstd") as writer:
        for batch in batches:
            writer.write_table(batch if isinstance(batch, pa.Table) else pa.Table.from_pydict(batch, schema=schema))


def make_school_frame(rng: np.random.Generator, n: int, prefix: str):
    states = np.array(["CA", "TX", "FL", "NY", "IL", "OH", "TN", "MA", "CO", "WA", "PA", "GA"])
    state_idx = rng.integers(0, len(states), n)
    enrollment = np.maximum(150, rng.lognormal(np.log(850), .55, n).astype(int))
    school_type = rng.choice(["middle", "high", "combined"], n, p=[.53, .32, .15])
    return {
        "school_id": np.array([f"{prefix}{i:05d}" for i in range(n)]),
        "state": states[state_idx], "enrollment": enrollment,
        "school_type": school_type,
        "pct_frpl": np.round(rng.beta(3, 2, n), 3),
        "pct_english_learner": np.round(rng.beta(1.5, 10, n), 3),
        "urbanicity": rng.choice(["city", "suburb", "town_rural"], n, p=[.31, .39, .30]),
    }


def student_schema():
    return pa.schema([
        ("analysis", pa.string()), ("analysis_group", pa.string()),
        ("student_id", pa.string()), ("school_id", pa.string()), ("state", pa.string()),
        ("school_year", pa.string()), ("grade", pa.int8()), ("subject", pa.string()),
        ("treated", pa.bool_()), ("adoption_year", pa.string()),
        ("baseline_fall_rit", pa.float32()), ("fall_rit", pa.float32()),
        ("spring_rit", pa.float32()), ("growth_sd", pa.float32()),
        ("female", pa.bool_()), ("race_ethnicity", pa.string()),
        ("eisa_math", pa.bool_()),
    ])


def student_batches(rng, analysis, group, target, schools, policy_kind, school_policy):
    schema = student_schema()
    nschools = len(schools["school_id"])
    school_effect = rng.normal(0, .10, nschools)
    student_base = rng.normal(0, 1, nschools)
    year_counts = np.full(len(YEARS), target // len(YEARS), dtype=np.int64)
    year_counts[:target % len(YEARS)] += 1
    for yi, year_n in enumerate(year_counts):
        year = YEARS[yi]
        remaining = int(year_n)
        while remaining:
            n = min(CHUNK_SIZE, remaining)
            si = rng.integers(0, nschools, n)
            school_ids = schools["school_id"][si]
            school_type = schools["school_type"][si]
            grade = np.where(school_type == "middle", rng.integers(6, 9, n),
                             np.where(school_type == "high", rng.integers(9, 11, n), rng.integers(6, 11, n)))
            if analysis == "yondr":
                adoption_idx = school_policy[si]
                treated = adoption_idx <= yi
                adoption = np.where(adoption_idx < 5, np.array(YEARS + ["never"])[adoption_idx], "never")
                group_values = np.where(treated, "Yondr", "comparison")
                effect = treated.astype(float) * (0.009 if "math" in group else 0.010)
            else:
                adoption = np.full(n, "2025-26", dtype=object)
                treated = school_policy[si] & (yi == 4)
                group_values = np.where(treated, "ban_state", "comparison_state")
                effect = treated.astype(float) * (0.015 if policy_kind == "bell_to_bell" and "reading" in group else
                                                    0.019 if policy_kind == "instructional" and "math" in group else .006)
            subject = group
            baseline = student_base[si] + (grade - 8) * .28 + rng.normal(0, .28, n)
            prior = np.where(yi == 0, baseline + rng.normal(0, .12, n), baseline + rng.normal(0, .13, n))
            trend = .31 + .006 * yi + school_effect[si]
            growth = trend + effect + rng.normal(0, .20, n)
            spring = prior + growth
            race = rng.choice(["White", "Black", "Hispanic", "Asian", "Other"], n,
                              p=[.43, .18, .27, .06, .06])
            student_local = rng.integers(0, 2200, n)
            eisa = (subject == "math") & (yi >= 1) & (rng.random(n) < .55)
            batch = {
                "analysis": np.full(n, analysis), "analysis_group": group_values,
                "student_id": np.char.add(np.char.add(school_ids, "_S"), student_local.astype(str)),
                "school_id": school_ids, "state": schools["state"][si],
                "school_year": np.full(n, year), "grade": grade.astype(np.int8),
                "subject": np.full(n, subject), "treated": treated,
                "adoption_year": adoption, "baseline_fall_rit": baseline.astype(np.float32),
                "fall_rit": prior.astype(np.float32), "spring_rit": spring.astype(np.float32),
                "growth_sd": growth.astype(np.float32), "female": rng.random(n) < .50,
                "race_ethnicity": race, "eisa_math": eisa,
            }
            yield pa.Table.from_pydict(batch, schema=schema)
            remaining -= n


def generate(outdir: Path, seed: int):
    outdir.mkdir(parents=True, exist_ok=True)
    seeds = np.random.SeedSequence(seed).spawn(8)
    rngs = [np.random.default_rng(s) for s in seeds]

    # Yondr sample: math and reading counts match the paper's Table 2.
    schools = make_school_frame(rngs[0], 800, "Y")
    yondr_adoption = rngs[0].choice(np.array([1, 2, 3, 4, 5]), len(schools["school_id"]), p=[.22, .25, .24, .21, .08])
    tables = (batch for subject, count in SUBJECT_COUNTS["yondr"].items()
              for batch in student_batches(rngs[1 if subject == "math" else 2], "yondr", subject,
                                           count, schools, None, yondr_adoption))
    # One persistent writer across both subject blocks; schemas match.
    write_batches(outdir / "yondr_student_growth.parquet", student_schema(), tables)

    # State estimates are separate, independent samples as in the report.
    for name, policy in [("bell_to_bell", "bell_to_bell"), ("instructional_time", "instructional")]:
        state_rng = rngs[3 if name == "bell_to_bell" else 4]
        state_schools = make_school_frame(state_rng, 2800, "B" if name == "bell_to_bell" else "I")
        state_policy = state_rng.random(len(state_schools["school_id"])) < (.48 if name == "bell_to_bell" else .16)
        counts = SUBJECT_COUNTS["state_instructional" if name == "instructional_time" else "state_bell_to_bell"]
        batches = (batch for subject, count in counts.items()
                   for batch in student_batches(rngs[5 if name == "bell_to_bell" else 6], name, subject,
                                                count, state_schools, policy, state_policy))
        write_batches(outdir / f"state_{name}_student_growth.parquet", student_schema(), batches)

    make_phone_activity(outdir / "school_phone_activity.parquet", rngs[7])
    make_survey(outdir / "staff_survey.parquet", np.random.default_rng(seed + 241))
    make_naep_trends(outdir / "naep_trends.parquet")


def make_naep_trends(path: Path):
    """Write the bundled, digitized NAEP trend series as Parquet.

    The CSV is the maintained source transcription; these are approximate
    values digitized from the paper's figure, not official NAEP microdata.
    """
    table = pacsv.read_csv(NAEP_SOURCE)
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, path, compression="zstd")


def make_phone_activity(path, rng):
    schools = make_school_frame(rng, 4600, "P")
    years = ["2022-23", "2023-24", "2024-25", "2025-26"]
    weeks = np.arange(1, 37)
    rows = []
    schema = pa.schema([("school_id", pa.string()), ("state", pa.string()), ("school_year", pa.string()),
                        ("week", pa.int8()), ("term", pa.string()), ("enrollment", pa.int32()),
                        ("policy", pa.string()), ("avg_hourly_devices_per_student", pa.float32()),
                        ("log_devices_per_student", pa.float32())])
    with pq.ParquetWriter(path, schema, compression="zstd") as writer:
        for si in range(len(schools["school_id"])):
            adopt = rng.choice(["2023-24", "2024-25", "2025-26", "never"], p=[.22,.25,.27,.26])
            for yi, year in enumerate(years):
                for wk in weeks:
                    treated = adopt != "never" and year >= adopt
                    value = np.exp(rng.normal(np.log(.42) - (.22 if treated and year == adopt else .40 if treated else 0), .25))
                    term = "fall" if wk <= 18 else "spring"
                    rows.append((schools["school_id"][si], schools["state"][si], year, int(wk), term,
                                 int(schools["enrollment"][si]), "strict_pouch" if treated else "no_strict_ban",
                                 float(value), float(np.log(value))))
                    if len(rows) >= 50000:
                        writer.write_table(pa.Table.from_pylist([dict(zip(schema.names, r)) for r in rows], schema=schema)); rows.clear()
        if rows:
            writer.write_table(pa.Table.from_pylist([dict(zip(schema.names, r)) for r in rows], schema=schema))


def make_survey(path, rng):
    n = 16_789
    states = np.array(["DE", "IL", "MA", "OH", "TN"])
    state = np.concatenate([np.repeat(s, k) for s, k in zip(states, [538, 8009, 2266, 4963, 1013])])
    rng.shuffle(state)
    schools = np.array([f"S_{s}_{i:04d}" for s in states for i in range({"DE":98,"IL":1931,"MA":600,"OH":1325,"TN":401}[s])])
    school_ids = rng.choice(schools, n)
    policy = rng.choice(["no_schoolwide_policy", "instructional_time", "bell_to_bell", "strict_pouch"], n,
                        p=[.22, .20, .34, .24])
    misuse_means = {"no_schoolwide_policy": .46, "instructional_time": .35, "bell_to_bell": .28, "strict_pouch": .18}
    misuse = np.array([np.clip(rng.normal(misuse_means[p], .14), 0, 1) for p in policy])
    changed = rng.random(n) < .45
    effective = np.array(["2025-26" if x else "before_2025" for x in changed])
    table = pa.table({"respondent_id": [f"R{i:06d}" for i in range(n)], "school_id": school_ids,
                      "state": state, "survey_wave": np.full(n, "2025-26_wave2"),
                      "role": rng.choice(["teacher", "school_staff"], n, p=[.78,.22]),
                      "phone_policy": policy, "policy_changed_recently": changed,
                      "policy_change_period": effective, "estimated_in_class_misuse_share": misuse.astype(np.float32)})
    pq.write_table(table, path, compression="zstd")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("data"))
    parser.add_argument("--seed", type=int, default=241)
    args = parser.parse_args()
    generate(args.output, args.seed)
