"""
RecommendationService  (SDD Section 5)  ->  FR-RS-03, UC-02
A knowledge-based (expert-system) recommender: rules encode WHO/ADA
lifestyle guidance, then tips are PRIORITISED for this specific user.

SRS priority rule implemented: "Diet > Exercise if sugar is high."
SRS error handling implemented: no lifestyle data -> general guidelines.
"""


def _tip(category, title, detail, rationale, weight):
    return {"category": category, "title": title, "detail": detail,
            "rationale": rationale, "_weight": weight}


def general_guidelines(risk_level: str, glucose: float) -> list[dict]:
    tips = [
        _tip("diet", "Cut added sugar and refined carbs",
             "Replace sugary drinks with water; choose whole grains, vegetables and lean protein.",
             "Lower glycaemic load reduces the insulin your body must produce.", 3),
        _tip("exercise", "Move 150 minutes per week",
             "Brisk walking 30 min x 5 days, plus 2 short strength sessions (WHO guideline).",
             "Muscle contractions absorb glucose without needing extra insulin.", 2),
        _tip("sleep", "Sleep 7-9 hours on a regular schedule",
             "Fixed bed/wake times; avoid screens and caffeine late in the evening.",
             "Short or irregular sleep reduces insulin sensitivity.", 1),
        _tip("monitoring", "Re-assess monthly",
             "Repeat the risk assessment every 4 weeks so trends and alerts stay meaningful.",
             "Early insulin resistance is silent - trends reveal it before symptoms.", 0),
    ]
    if risk_level == "High" or glucose >= 126:
        tips.append(_tip("medical", "Consult a doctor soon",
                         "Ask about fasting insulin, HbA1c or an oral glucose tolerance test.",
                         "Your inputs are in a range where clinical confirmation is important.", 6))
    return tips


def generate(risk_level: str, glucose: float, lifestyle_report: dict | None) -> list[dict]:
    if lifestyle_report is None:
        tips = general_guidelines(risk_level, glucose)
    else:
        habits = lifestyle_report["habits"]
        tips = []
        if habits["diet"]["points"] >= 1:
            tips.append(_tip(
                "diet",
                "Upgrade your diet quality" if habits["diet"]["points"] == 1 else "Reduce junk food urgently",
                "Target: half the plate vegetables, quarter whole grains, quarter protein. "
                "Swap sugary drinks for water; keep fried/processed food to <= 1 meal per week.",
                habits["diet"]["note"], 3 + habits["diet"]["points"]))
        else:
            tips.append(_tip("diet", "Keep your healthy diet",
                             "Your diet is already protective - maintain it consistently.",
                             habits["diet"]["note"], 0.5))
        if habits["activity"]["points"] >= 1:
            tips.append(_tip(
                "exercise",
                "Build up to 150 active minutes per week" if habits["activity"]["points"] == 1
                else "Break up your sitting time",
                "Start with a 10-minute walk after each meal (great for post-meal glucose), "
                "then grow to 30 min x 5 days plus 2 strength sessions.",
                habits["activity"]["note"], 2 + habits["activity"]["points"]))
        else:
            tips.append(_tip("exercise", "Maintain your activity level",
                             "Keep your regular exercise - it is one of your strongest protections.",
                             habits["activity"]["note"], 0.4))
        if habits["sleep"]["points"] >= 1:
            tips.append(_tip("sleep", "Fix your sleep window",
                             "Aim for 7-9 hours with consistent bed/wake times; no caffeine after 4 pm.",
                             habits["sleep"]["note"], 1 + habits["sleep"]["points"]))
        tips.append(_tip("monitoring", "Re-assess in 4 weeks",
                         "Track whether your risk score moves after these changes.",
                         "Trend tracking powers the smart alert system.", 0.3))
        if risk_level == "High" or glucose >= 126:
            tips.append(_tip("medical", "Consult a doctor",
                             "Discuss fasting insulin / HbA1c testing to confirm your metabolic status.",
                             "High predicted risk warrants clinical confirmation.", 6))

    # SRS: prioritise Diet above Exercise when sugar is high.
    sugar_high = glucose >= 100 or risk_level == "High"
    for t in tips:
        if sugar_high and t["category"] == "diet":
            t["_weight"] += 2
    tips.sort(key=lambda t: -t["_weight"])
    out = []
    for i, t in enumerate(tips[:5], start=1):
        t.pop("_weight")
        t["priority"] = i
        out.append(t)
    return out
