# D:\CivicPulseProject\scripts\sla_priority.py
# ------------------------------------------------------------
# CivicPulse – SLA & Priority Prediction Module
# ------------------------------------------------------------
# Predicts approximate SLA (time-to-resolve) and computes
# priority levels for complaints automatically.
# ------------------------------------------------------------

import pandas as pd

def predict_sla_hours(categoryid):
    """
    Predict SLA in hours based on complaint category.
    You can adjust these values later based on real data.
    """
    default_sla = {
        "CAT_E_001": 12,  # Power Cut
        "CAT_E_002": 18,  # Transformer Issue
        "CAT_R_001": 48,  # Potholes
        "CAT_R_002": 36,  # Road Damage
        "CAT_W_001": 24,  # Leakage
        "CAT_W_002": 24,  # No Water Supply
        "CAT_S_001": 30,  # Garbage Dumping
        "CAT_S_002": 24,  # Blocked Drain
        "CAT_L_001": 24,  # Street Light Not Working
        "CAT_L_002": 20,  # Flickering Light
        "CAT_H_001": 6,   # Public Health Hazard
        "CAT_H_002": 4,   # Medical Emergency
    }
    return default_sla.get(categoryid, 24)  # Default SLA = 24 hours


def compute_priority(complaint_df):
    """
    Compute priority level for complaints based on text keywords
    and repeated complaints in the same area.
    """
    df = complaint_df.copy()
    if "complaintdetails" not in df:
        df["priority"] = "Low"
        return df

    df["priority"] = "Low"

    for i, row in df.iterrows():
        text = (row["complaintdetails"] or "").lower()

        # High priority if severe terms are found
        if any(word in text for word in ["emergency", "urgent", "critical", "fire", "accident", "hazard"]):
            df.at[i, "priority"] = "High"
        elif any(word in text for word in ["leakage", "unsafe", "danger", "risk", "collapse"]):
            df.at[i, "priority"] = "Medium"

    # Boost priority if same area appears multiple times
    if "complaintdetails" in df:
        df["area"] = df["complaintdetails"].str.extract(r"(?i)Location[:\-]?\s*([A-Za-z0-9\s,.-]+)")[0]
        area_counts = df["area"].value_counts()
        high_areas = area_counts[area_counts > 1].index.tolist()
        df.loc[df["area"].isin(high_areas), "priority"] = "High"

    return df
