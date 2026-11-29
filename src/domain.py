"""Retention Intelligence — Centralized Domain Constants & Dictionaries.

Single source of truth for:
- Course name mappings
- Application mode and parent qualification mappings
- Canonical synthetic personas for testing and UI demonstration
- Official holdout cost benchmark metrics
"""
from typing import Any, Dict, Optional

# Course ID to readable academic degree program name
COURSE_MAP: Dict[int, str] = {
    33: "Biofuel Production Technologies",
    171: "Animation & Multimedia Design",
    8014: "Social Service (Evening)",
    9003: "Agronomy",
    9070: "Communication Design",
    9085: "Veterinary Nursing",
    9119: "Informatics Engineering",
    9130: "Equinculture",
    9147: "Management",
    9238: "Social Service (Daytime)",
    9254: "Tourism",
    9500: "Nursing",
    9556: "Oral Hygiene",
    9670: "Advertising & Marketing",
    9773: "Journalism & Communication",
    9853: "Basic Education",
    9991: "Management (Evening)",
}

# Portuguese HE application quota / access mode
APPLICATION_MODE_MAP: Dict[int, str] = {
    1: "1st Phase - General Contingent",
    2: "Ordinance No. 612/93",
    5: "1st Phase - Azores",
    7: "Holders of Other Higher Courses",
    10: "Ordinance No. 854-B/99",
    15: "International Student",
    16: "1st Phase - Madeira",
    17: "2nd Phase - General Contingent",
    18: "3rd Phase - General Contingent",
    26: "Ordinance No. 533-A/99 - Plan b2",
    27: "Ordinance No. 533-A/99 - Plan b3",
    39: "Over 23 Years Old",
    42: "Transfer",
    43: "Change of Course",
    44: "Technological Specialization Diploma",
    51: "Change of Institution/Course",
    53: "Short Cycle Diploma",
    57: "Change of Institution/Course (Intl)",
}

# Parent qualification codes
PARENT_QUAL_MAP: Dict[int, str] = {
    1: "Secondary Education (12th Year)",
    2: "Higher Education - Bachelor's",
    3: "Higher Education - Degree",
    4: "Higher Education - Master's",
    5: "Higher Education - Doctorate",
    6: "Frequency of Higher Education",
    9: "12th Year (Incomplete)",
    10: "11th Year (Incomplete)",
    11: "7th Year (Old System)",
    12: "Other - 11th Year",
    14: "10th Year",
    18: "General Commerce Course",
    19: "Basic Education 3rd Cycle (9th-11th)",
    22: "Technical-Professional Course",
    26: "7th Year of Schooling",
    27: "2nd Cycle General High School",
    29: "9th Year of Schooling",
    30: "8th Year of Schooling",
    34: "Unknown",
    35: "Cannot Read or Write",
    36: "Can Read Without 4th Year",
    37: "Basic Education 1st Cycle (4th Year)",
    38: "Basic Education 2nd Cycle (6th Year)",
    39: "Technological Specialization Course",
    40: "Higher Education Degree (1st Cycle)",
    41: "Specialized Higher Studies (ESE)",
    42: "Professional Higher Technical Course",
    43: "Higher Education Master (2nd Cycle)",
    44: "Higher Education Doctorate (3rd Cycle)",
}

# Canonical demo personas derived from holdout data profiles
PERSONAS: Dict[str, Dict[str, Any]] = {
    "Custom Input": {
        "desc": "Active profile with custom or sampled student parameters.",
        "target": None,
        "values": None,
    },
    "High-Risk Attrition": {
        "desc": "Student profile with elevated academic and financial risk.",
        "target": "Dropout (Synthetic Persona)",
        "values": {
            "Curricular units 1st sem (credited)": 0,
            "Curricular units 1st sem (enrolled)": 6,
            "Curricular units 1st sem (evaluations)": 6,
            "Curricular units 1st sem (approved)": 0,
            "Curricular units 1st sem (grade)": 0.0,
            "Curricular units 1st sem (without evaluations)": 0,
            "Curricular units 2nd sem (credited)": 0,
            "Curricular units 2nd sem (enrolled)": 6,
            "Curricular units 2nd sem (evaluations)": 6,
            "Curricular units 2nd sem (approved)": 0,
            "Curricular units 2nd sem (grade)": 0.0,
            "Curricular units 2nd sem (without evaluations)": 0,
            "Tuition fees up to date": 0,
            "Debtor": 1,
            "Scholarship holder": 0,
            "Age at enrollment": 28,
            "Gender": 1,
            "Admission grade": 105.0,
            "Previous qualification (grade)": 110.0,
            "Course": 9147,
            "Application order": 1,
            "Application mode": 39,
            "Daytime/evening attendance": 0,
            "Displaced": 0,
            "Educational special needs": 0,
            "International": 0,
            "Marital status": 2,
            "Nacionality": 1,
            "Previous qualification": 1,
            "Mother's qualification": 37,
            "Father's qualification": 37,
            "Mother's occupation": 9,
            "Father's occupation": 9,
            "Unemployment rate": 13.9,
            "Inflation rate": -0.3,
            "GDP": 0.79,
        },
    },
    "High-Performing Scholar": {
        "desc": "Strong academic standing, scholarship, tuition current.",
        "target": "Graduate (Synthetic Persona)",
        "values": {
            "Curricular units 1st sem (credited)": 0,
            "Curricular units 1st sem (enrolled)": 6,
            "Curricular units 1st sem (evaluations)": 8,
            "Curricular units 1st sem (approved)": 6,
            "Curricular units 1st sem (grade)": 16.2,
            "Curricular units 1st sem (without evaluations)": 0,
            "Curricular units 2nd sem (credited)": 0,
            "Curricular units 2nd sem (enrolled)": 6,
            "Curricular units 2nd sem (evaluations)": 8,
            "Curricular units 2nd sem (approved)": 6,
            "Curricular units 2nd sem (grade)": 16.5,
            "Curricular units 2nd sem (without evaluations)": 0,
            "Tuition fees up to date": 1,
            "Debtor": 0,
            "Scholarship holder": 1,
            "Age at enrollment": 19,
            "Gender": 0,
            "Admission grade": 158.0,
            "Previous qualification (grade)": 160.0,
            "Course": 9500,
            "Application order": 1,
            "Application mode": 1,
            "Daytime/evening attendance": 1,
            "Displaced": 1,
            "Educational special needs": 0,
            "International": 0,
            "Marital status": 1,
            "Nacionality": 1,
            "Previous qualification": 1,
            "Mother's qualification": 1,
            "Father's qualification": 1,
            "Mother's occupation": 4,
            "Father's occupation": 4,
            "Unemployment rate": 10.8,
            "Inflation rate": 1.4,
            "GDP": 1.74,
        },
    },
    "Borderline Struggling": {
        "desc": "Mixed unit pass rate with moderate retention risk.",
        "target": "Enrolled / At Risk (Synthetic Persona)",
        "values": {
            "Curricular units 1st sem (credited)": 0,
            "Curricular units 1st sem (enrolled)": 6,
            "Curricular units 1st sem (evaluations)": 7,
            "Curricular units 1st sem (approved)": 3,
            "Curricular units 1st sem (grade)": 11.4,
            "Curricular units 1st sem (without evaluations)": 0,
            "Curricular units 2nd sem (credited)": 0,
            "Curricular units 2nd sem (enrolled)": 6,
            "Curricular units 2nd sem (evaluations)": 7,
            "Curricular units 2nd sem (approved)": 3,
            "Curricular units 2nd sem (grade)": 11.0,
            "Curricular units 2nd sem (without evaluations)": 0,
            "Tuition fees up to date": 1,
            "Debtor": 0,
            "Scholarship holder": 0,
            "Age at enrollment": 24,
            "Gender": 0,
            "Admission grade": 120.0,
            "Previous qualification (grade)": 125.0,
            "Course": 9254,
            "Application order": 2,
            "Application mode": 1,
            "Daytime/evening attendance": 1,
            "Displaced": 1,
            "Educational special needs": 0,
            "International": 0,
            "Marital status": 1,
            "Nacionality": 1,
            "Previous qualification": 1,
            "Mother's qualification": 19,
            "Father's qualification": 19,
            "Mother's occupation": 4,
            "Father's occupation": 7,
            "Unemployment rate": 11.1,
            "Inflation rate": 1.4,
            "GDP": 0.32,
        },
    },
}

# Verified Holdout Cost Benchmarks (Test Set: N=885, 284 dropouts, 601 non-dropouts)
# Cost matrix: C(FN) = 5, C(FP) = 1
COST_BENCHMARKS = {
    "cost_nobody_flagged": 1420.0,  # 284 * 5
    "cost_everyone_flagged": 601.0,  # 601 * 1
    "early": {
        "threshold": 0.16,
        "cost_at_threshold": 324.0,  # 30 FN * 5 + 174 FP * 1
        "cost_reduction_vs_nobody": 0.7718,  # 77.2%
        "cost_reduction_vs_everyone": 0.4609,  # 46.1%
    },
    "full": {
        "threshold": 0.18,
        "cost_at_threshold": 327.0,  # 38 FN * 5 + 137 FP * 1
        "cost_reduction_vs_nobody": 0.7697,  # 77.0%
        "cost_reduction_vs_everyone": 0.4559,  # 45.6%
    },
}


def map_label(mapping: Dict[int, str], key: Any, fallback_prefix: str = "Code") -> str:
    """Format dictionary code into readable label safely."""
    try:
        return mapping.get(int(key), f"{fallback_prefix} {key}")
    except (ValueError, TypeError):
        return f"{fallback_prefix} {key}"


def friendly_feature_label(feature: str, val: Any) -> str:
    """Format a feature name and value into readable presentation string."""
    if feature == "Course":
        return f"Course: {COURSE_MAP.get(int(val), f'Code {val}')}"
    if feature == "Tuition fees up to date":
        return f"Tuition: {'Current' if int(val) == 1 else 'Overdue'}"
    if feature == "Debtor":
        return f"Debt: {'Yes' if int(val) == 1 else 'None'}"
    if feature == "Scholarship holder":
        return f"Scholarship: {'Yes' if int(val) == 1 else 'No'}"
    if feature == "Gender":
        return f"Gender: {'Male' if int(val) == 1 else 'Female'}"
    if feature == "Age at enrollment":
        return f"Age at enrollment: {int(val)}"
    if feature == "Daytime/evening attendance":
        return f"Schedule: {'Daytime' if int(val) == 1 else 'Evening'}"
    if feature == "Displaced":
        return f"Displaced: {'Yes' if int(val) == 1 else 'No'}"
    clean = (
        feature.replace("Curricular units ", "")
        .replace("1st sem ", "Sem 1 ")
        .replace("2nd sem ", "Sem 2 ")
    )
    return f"{clean}: {val}"
