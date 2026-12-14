"""
LifestyleAnalyzer + ReportGenerator  (SDD Section 5)  ->  FR-LA-02, UC-02
Scores diet / activity / sleep, builds the Lifestyle Impact Report and
correlates it with the predicted risk level.

Knowledge-based scoring grounded in WHO / ADA lifestyle guidance:
  diet:     healthy=0, mixed=1, junk=2         (added sugar & refined carbs)
  activity: high=0, average=1, low=2           (WHO: 150 min/week moderate)
  sleep:    7-9h=0, 6-7 or 9-10=1, else=2      (short sleep worsens insulin sensitivity)
"""

DIET_NOTES = {
    "healthy": "A balanced, low-sugar diet supports insulin sensitivity.",
    "mixed": "A mixed diet is acceptable, but frequent refined carbs and sugary drinks spike insulin demand.",
    "junk": "A junk-food-heavy diet is strongly linked to weight gain and insulin resistance.",
}
ACTIVITY_NOTES = {
    "high": "Regular activity makes muscles absorb glucose more efficiently - protective.",
    "average": "Moderate activity helps, but aim for WHO's 150 minutes of moderate exercise per week.",
    "low": "A sedentary lifestyle is one of the strongest modifiable risk factors for insulin resistance.",
}


def _sleep_note(hours: float) -> tuple[int, str]:
    if 7 <= hours <= 9:
        return 0, f"{hours:.1f} h of sleep is in the recommended 7-9 h window - protective for metabolism."
    if 6 <= hours < 7 or 9 < hours <= 10:
        return 1, f"{hours:.1f} h of sleep is slightly outside the ideal 7-9 h range."
    return 2, (f"{hours:.1f} h of sleep is far from the recommended 7-9 h; "
               "poor sleep measurably reduces insulin sensitivity.")


def analyze(diet_type: str, activity_level: str, sleep_hours: float,
            risk_level: str | None, defaults_applied: bool = False) -> dict:
    diet_points = {"healthy": 0, "mixed": 1, "junk": 2}[diet_type]
    activity_points = {"high": 0, "average": 1, "low": 2}[activity_level]
    sleep_points, sleep_note = _sleep_note(sleep_hours)

    total = diet_points + activity_points + sleep_points          # 0..6
    lifestyle_score = round(100 * (1 - total / 6), 1)             # higher = better
    contribution = "Low" if total <= 1 else ("Moderate" if total <= 3 else "High")

    def impact(points: int) -> str:
        return {0: "positive", 1: "neutral", 2: "negative"}[points]

    habits = {
        "diet": {"value": diet_type, "points": diet_points,
                 "impact": impact(diet_points), "note": DIET_NOTES[diet_type]},
        "activity": {"value": activity_level, "points": activity_points,
                     "impact": impact(activity_points), "note": ACTIVITY_NOTES[activity_level]},
        "sleep": {"value": sleep_hours, "points": sleep_points,
                  "impact": impact(sleep_points), "note": sleep_note},
    }

    if risk_level in ("Medium", "High") and contribution in ("Moderate", "High"):
        summary = (f"Your predicted risk is {risk_level} and your lifestyle contribution is "
                   f"{contribution}: your current habits are likely AMPLIFYING your risk. "
                   "The recommendations below target your weakest habits first.")
    elif risk_level in ("Medium", "High"):
        summary = (f"Your predicted risk is {risk_level}, but your lifestyle is relatively "
                   "protective - keep it up; your risk is likely driven more by "
                   "non-modifiable factors (age, family history, glucose).")
    elif contribution in ("Moderate", "High"):
        summary = ("Your predicted risk is Low, but your lifestyle habits are eroding that "
                   "advantage. Acting now is the easiest way to STAY low risk.")
    else:
        summary = ("Your predicted risk is Low and your lifestyle is protective. "
                   "Maintain these habits and re-assess monthly.")

    return {
        "habits": habits,
        "lifestyle_score": lifestyle_score,
        "contribution": contribution,
        "summary": summary,
        "defaults_applied": defaults_applied,
        "defaults_note": ("Some answers were missing, so default values "
                          "(Mixed diet / Average activity / 7 h sleep) were used, "
                          "as allowed by the SRS." if defaults_applied else ""),
    }
