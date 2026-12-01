# Synthetic phone-free schools teaching data

These are reproducible teaching data inspired by the study *Phone-Free Schools
and Achievement Growth*. The student, phone-activity, and staff-survey records
are synthetic and contain no source records; IDs and values are invented. The
NAEP trend file is an approximate digitized transcription of the paper's figure,
not official NAEP data. Student row counts match selected reported analytic
sample sizes so students can work with large-data workflows and paper-like panel
designs; matching counts does not recreate the paper's underlying dataset or
estimates.

## Generate

From this folder, install Python 3.10+, NumPy, and PyArrow, then run:

```sh
python generate_data.py --output data --seed 241
```

The default seed reproduces the same files. Changing `--seed` changes synthetic
values while retaining each dataset's row count. The student files are written
in chunks as Zstandard-compressed Parquet to limit memory use.
The NAEP trend file is converted from the bundled `data/naep_trends.csv`
transcription to `data/naep_trends.parquet`; it does not depend on the random
seed. The CSV is retained as the source transcription.

Policy adoption is assigned once per synthetic school and shared across math
and reading records. This supports school-level treatment analyses.

## Analysis mock-up

Open `analysis.qmd` in a Quarto/Jupyter-compatible editor to work through the
analysis chunk by chunk. All package imports are in the first chunk; later
chunks expose intermediate Polars tables and plots for discussion and
experimentation. Render the complete document from this folder with
`quarto render analysis.qmd`. It requires Quarto, a Python Jupyter kernel,
NumPy, Polars, Matplotlib, and SciPy. Generated figures and CSV summaries are
saved under `analysis_output/`. The document includes an exhibit-by-exhibit
crosswalk and identifies results that the synthetic files cannot support.

## Files and units

| File | Unit | Rows | Period / design |
|---|---|---:|---|
| `data/yondr_student_growth.parquet` | Student × school-year × subject | 9,941,182 | 4,688,902 math + 5,252,280 reading; 2021–22 to 2025–26 |
| `data/state_bell_to_bell_student_growth.parquet` | Student × school-year × subject | 5,150,390 | 2,407,229 math + 2,743,161 reading; state policy starts in 2025–26 |
| `data/state_instructional_time_student_growth.parquet` | Student × school-year × subject | 2,848,600 | 1,389,655 math + 1,458,945 reading; state policy starts in 2025–26 |
| `data/school_phone_activity.parquet` | School × week | 662,400 | 4,600 schools × 36 weeks × 2022–23 to 2025–26 |
| `data/staff_survey.parquet` | Staff respondent | 16,789 | 2025–26 wave-2 style sample across five states |
| `data/naep_trends.parquet` | Subject × percentile × assessment year | 78 | Approximate grade-8 trend series digitized from the paper's Figure 1; copied from the bundled CSV source |

The student row targets follow Table 2 for the Yondr sample and Table 6 for
state bans. State-ban samples are separate; the comparison populations may
therefore overlap across the two files, as they did in the paper's independently
constructed samples. Counts are analytic row counts, not unique student counts.

Student files include identifiers, school year, grade, subject, policy status
and adoption year, fall and spring RIT-like scores, standardized growth, gender,
race/ethnicity, and a mathematics test-version indicator. Yondr effects are
simulated at approximately 0.01 standard deviations per treated year. State
effects use modest synthetic values. Covariates and effects are generated for
instruction; they should not be treated as estimates or evidence about real
policies.

The phone activity panel contains weekly average hourly device counts per
student, a log transform, school, state, enrollment, and synthetic policy timing.
The survey contains respondent and school IDs, state, staff role, policy type,
recent policy change, and estimated in-class phone misuse share. The paper's
geolocation input was hourly and its survey included additional measures; these
teaching versions use simplified aggregates.

## Interpretation limits

The generator is not a replication package. It does not reproduce matching,
NWEA's deidentification or coverage rules, the paper's exact sample composition,
or its statistical estimates. Synthetic outcomes are randomly generated and
should be analyzed as simulated data. Paper-like row counts and variable names
are included to support practice with panel construction, event studies,
difference-in-differences, and data management at scale.

## Variable dictionary

The data types below are the stored Parquet types. Boolean fields are `true` or
`false`; numeric scores and proportions are stored as 32-bit floating-point
values unless otherwise stated.

### Student growth datasets

These three files share the same columns:

- `data/yondr_student_growth.parquet`
- `data/state_bell_to_bell_student_growth.parquet`
- `data/state_instructional_time_student_growth.parquet`

One row represents a synthetic student in one school year and one subject.
The Yondr file contains math and reading records over 2021–22 to 2025–26. The
state-ban files represent separate samples for the 2025–26 policy comparison.

| Variable | Type | Description |
|---|---|---|
| `analysis` | string | Analysis label identifying the file's design: `yondr`, `bell_to_bell`, or `instructional_time`. |
| `analysis_group` | string | Synthetic treatment/comparison label. Yondr records use `Yondr` or `comparison`; state records use `ban_state` or `comparison_state`. |
| `student_id` | string | Invented student identifier used to represent repeated observations. It does not identify a real person. |
| `school_id` | string | Invented school identifier. |
| `state` | string | Two-character state abbreviation assigned to the synthetic school. |
| `school_year` | string | School year for the row, formatted like `2021-22`. |
| `grade` | int8 | Student grade. Values are in grades 6–10 in these generated files. |
| `subject` | string | Assessment subject: `math` or `reading`. |
| `treated` | boolean | Whether the synthetic record is treated in that school year. For Yondr this turns on at/after the assigned adoption year; for state bans it turns on in 2025–26 for assigned treatment schools. |
| `adoption_year` | string | Assigned policy start school year; Yondr records may be `never`. State-ban records use `2025-26`. |
| `baseline_fall_rit` | float32 | Synthetic baseline achievement score on an RIT-like scale. |
| `fall_rit` | float32 | Synthetic fall score for the current school year, on an RIT-like scale. |
| `spring_rit` | float32 | Synthetic spring score for the current school year, on an RIT-like scale. |
| `growth_sd` | float32 | Synthetic fall-to-spring score gain, expressed in standard-deviation-like units. This is the main modeled outcome. |
| `female` | boolean | Synthetic gender indicator. |
| `race_ethnicity` | string | Synthetic category: `White`, `Black`, `Hispanic`, `Asian`, or `Other`. |
| `eisa_math` | boolean | Synthetic indicator for a math assessment using the updated EISA version; typically false for reading and earlier years. |

### School phone activity dataset

File: `data/school_phone_activity.parquet`. One row represents one synthetic
school-week; it has 662,400 rows (4,600 schools × 36 weeks × 4 school years).
Weeks 1–18 are labeled fall and weeks 19–36 spring.

| Variable | Type | Description |
|---|---|---|
| `school_id` | string | Invented school identifier. |
| `state` | string | Synthetic two-character state abbreviation. |
| `school_year` | string | School year, from `2022-23` through `2025-26`. |
| `week` | int8 | Sequential week index from 1 through 36 within a school year. |
| `term` | string | Broad term label: `fall` or `spring`. |
| `enrollment` | int32 | Synthetic number of students enrolled at the school. |
| `policy` | string | Synthetic phone policy status: `strict_pouch` or `no_strict_ban`. |
| `avg_hourly_devices_per_student` | float32 | Synthetic average observed device count per student during core school hours. Nonnegative; a simplified weekly measure. |
| `log_devices_per_student` | float32 | Natural logarithm of the device-per-student measure. |

### Staff survey dataset

File: `data/staff_survey.parquet`. One row represents one synthetic staff
respondent; it has 16,789 rows.

| Variable | Type | Description |
|---|---|---|
| `respondent_id` | string | Invented respondent identifier. |
| `school_id` | string | Invented school identifier associated with the respondent. |
| `state` | string | Survey state: `DE`, `IL`, `MA`, `OH`, or `TN`. |
| `survey_wave` | string | Wave label, `2025-26_wave2`. |
| `role` | string | Synthetic staff role: `teacher` or `school_staff`. |
| `phone_policy` | string | Synthetic school policy category: `no_schoolwide_policy`, `instructional_time`, `bell_to_bell`, or `strict_pouch`. |
| `policy_changed_recently` | boolean | Synthetic indicator that a respondent's school recently changed its policy. |
| `policy_change_period` | string | Coarse timing category: `2025-26` or `before_2025`. |
| `estimated_in_class_misuse_share` | float32 | Synthetic estimated share of students misusing phones in class, from 0 to 1. |

These fields are simplified teaching analogues of measures discussed in the
paper. Their categories, values, and relationships are generated for practice
and should not be interpreted as observations about actual people or schools.
