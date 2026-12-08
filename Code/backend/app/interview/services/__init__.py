"""Services package for the live interview module.

Heavy ML dependencies (MediaPipe / Librosa / etc.) are imported lazily so the
FastAPI app can boot for admin/report workflows even when those stacks are broken.
"""

from __future__ import annotations

from typing import Any

__all__ = [
    "AnalysisService",
    "FaceService",
    "LLMService",
    "LIVE_INTERVIEW_TOTAL_QUESTIONS",
    "STTService",
    "TTSService",
    "BehavioralAnalysisService",
    "BehavioralMetrics",
    "VocalAnalysisService",
    "VocalMetrics",
    "RecruiterReportGenerator",
    "RecruiterReport",
    "calculate_five_dimension_scores",
    "generate_tailored_feedback",
    "TailoredFeedback",
    "analyze_emotions",
    "evaluate_answer",
    "evaluate_answer_interview",
    "generate_followup_question",
    "generate_interview_question",
    "generate_question_plan",
    "generate_report_summary",
    "generate_rubric_backed_plan",
    "allocate_phase_counts",
    "text_to_speech",
    "transcribe_audio",
    "verify_face_frame",
]


def __getattr__(name: str) -> Any:
    if name == "AnalysisService":
        from .analysis_service import AnalysisService
        return AnalysisService
    if name in {"FaceService", "analyze_emotions", "verify_face_frame"}:
        from . import face_service as _face
        return getattr(_face, name)
    if name in {
        "LLMService",
        "LIVE_INTERVIEW_TOTAL_QUESTIONS",
        "allocate_phase_counts",
        "evaluate_answer",
        "evaluate_answer_interview",
        "generate_followup_question",
        "generate_interview_question",
        "generate_question_plan",
        "generate_report_summary",
        "generate_rubric_backed_plan",
    }:
        from . import llm_service as _llm
        return getattr(_llm, name)
    if name in {"STTService", "transcribe_audio"}:
        from . import stt_service as _stt
        return getattr(_stt, name)
    if name in {"TTSService", "text_to_speech"}:
        from . import tts_service as _tts
        return getattr(_tts, name)
    if name in {"BehavioralAnalysisService", "BehavioralMetrics"}:
        from . import behavioral_analysis as _beh
        return getattr(_beh, name)
    if name in {"VocalAnalysisService", "VocalMetrics"}:
        from . import vocal_analysis as _voc
        return getattr(_voc, name)
    if name in {"RecruiterReportGenerator", "RecruiterReport", "calculate_five_dimension_scores"}:
        from . import recruiter_report as _rr
        return getattr(_rr, name)
    if name in {"generate_tailored_feedback", "TailoredFeedback"}:
        from . import feedback_generator as _fb
        return getattr(_fb, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
