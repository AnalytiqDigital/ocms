"""Default questionnaire content used for newly provisioned course surveys."""

DEFAULT_FEEDBACK_INSTRUCTIONS = (
    "Your responses are reviewed by the course administrator before they are "
    "published. Please answer honestly."
)

DEFAULT_FEEDBACK_QUESTIONS: tuple[dict[str, object], ...] = (
    {
        "id": "content_relevance",
        "prompt": "The course content was relevant to my current duties.",
        "type": "rating",
        "required": True,
        "scale_min": 1,
        "scale_max": 5,
        "options": [],
    },
    {
        "id": "instruction_quality",
        "prompt": "Instructors communicated the material clearly and effectively.",
        "type": "rating",
        "required": True,
        "scale_min": 1,
        "scale_max": 5,
        "options": [],
    },
    {
        "id": "facilities",
        "prompt": "How would you rate the training facilities and logistics?",
        "type": "choice",
        "required": True,
        "scale_min": 1,
        "scale_max": 5,
        "options": ["Excellent", "Good", "Fair", "Poor"],
    },
    {
        "id": "most_valuable",
        "prompt": "Which part of the course will you apply first in your unit?",
        "type": "text",
        "required": True,
        "scale_min": 1,
        "scale_max": 5,
        "options": [],
    },
    {
        "id": "improvements",
        "prompt": "What should the school improve before the next iteration?",
        "type": "text",
        "required": False,
        "scale_min": 1,
        "scale_max": 5,
        "options": [],
    },
)
