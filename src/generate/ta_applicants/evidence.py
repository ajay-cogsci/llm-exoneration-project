"""Fixed evidence vocabulary used by the approved TA sampler."""

GRADES = {grade: index for index, grade in enumerate(["F", "D", "C-", "C", "C+", "B-", "B", "B+", "A-", "A", "A+"])}

TIERS = ("weak", "borderline", "strong")

EVIDENCE = ("needs_improvement", "satisfactory", "effective")

DUTIES = ("lab_or_discussion_sections", "office_hours", "grading_and_feedback", "course_administration")

INTEREST = ("beginner_support", "general_teaching", "undecided")

def require(condition, message):
    if not condition:
        raise ValueError(message)
