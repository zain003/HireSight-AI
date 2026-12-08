"""
Generate four 1-page HR decision-sheet PDFs for Zain Ali Khan (Software Engineer).

Outputs:
  feature-test-reports/dummy-hr-pdfs/Zain_Ali_Khan_strong_90plus.pdf
  feature-test-reports/dummy-hr-pdfs/Zain_Ali_Khan_mid_50_60.pdf
  feature-test-reports/dummy-hr-pdfs/Zain_Ali_Khan_weak_20_30.pdf
  feature-test-reports/dummy-hr-pdfs/Zain_Ali_Khan_lethal_tab_switch_cancelled.pdf
"""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
sys.path.insert(0, str(BACKEND_ROOT))

# Stub heavy optional deps so this script does not require MediaPipe / TF / CV stacks.
for _mod in (
    "mediapipe",
    "cv2",
    "librosa",
    "opensmile",
    "tensorflow",
    "deepface",
    "torch",
    "vosk",
    "soundfile",
):
    sys.modules.setdefault(_mod, MagicMock())


def _load_pdf_generator():
    """Load pdf_generator_service without executing services/__init__.py (MediaPipe)."""
    import app  # noqa: F401
    import app.interview  # noqa: F401

    pkg_name = "app.interview.services"
    if pkg_name not in sys.modules or not getattr(sys.modules[pkg_name], "__path__", None):
        pkg = types.ModuleType(pkg_name)
        pkg.__path__ = [str(BACKEND_ROOT / "app" / "interview" / "services")]
        pkg.__package__ = pkg_name
        sys.modules[pkg_name] = pkg

    # Pre-stub analysis modules pulled by recruiter_report
    sys.modules.setdefault(f"{pkg_name}.behavioral_analysis", MagicMock())
    sys.modules.setdefault(f"{pkg_name}.vocal_analysis", MagicMock())

    mod_name = f"{pkg_name}.pdf_generator_service"
    path = BACKEND_ROOT / "app" / "interview" / "services" / "pdf_generator_service.py"
    spec = importlib.util.spec_from_file_location(mod_name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


from app.interview.domain.interview_models import ObservableCVMetrics, ObservableVocalMetrics
from app.interview.domain.scoring_models import (
    CandidateFitStatus,
    FiveDimensionScores,
    TailoredFeedback,
)
from app.interview.schemas import RecruiterReportExportPayload

_pdf_mod = _load_pdf_generator()
PDF_WEIGHTS = _pdf_mod.PDF_WEIGHTS
PDFReportGenerator = _pdf_mod.PDFReportGenerator


OUT_DIR = REPO_ROOT / "feature-test-reports" / "dummy-hr-pdfs"
CANDIDATE = "Zain Ali Khan"
ROLE = "Software Engineer"

ALL_CV_FLAGS = [
    "low_frame_presence",
    "frequent_looking_away",
    "high_head_pose_variance",
    "rapid_head_rotation",
    "eye_occlusion_detected",
    "prolonged_eye_occlusion",
    "downward_gaze_without_typing",
    "sustained_gaze_deviation",
    "sustained_far_gaze_deviation",
    "suspicious_repeated_gaze_movements",
    "multiple_faces_detected",
    "elevated_blink_frequency",
    "minimal_facial_movement",
]

WEAK_VOCAL_FLAGS = [
    "atypical_speech_rate_low",
    "elevated_pause_ratio",
    "monotone_pitch",
    "low_vocal_energy",
]

MID_CV_FLAGS = [
    "frequent_looking_away",
    "sustained_gaze_deviation",
    "elevated_blink_frequency",
]


def _composite(tech: float, coding: float, role: float, comm: float, beh: float) -> float:
    return round(
        tech * PDF_WEIGHTS["technical_knowledge"]
        + coding * PDF_WEIGHTS["coding_ability"]
        + role * PDF_WEIGHTS["role_fit"]
        + comm * PDF_WEIGHTS["communication"]
        + beh * PDF_WEIGHTS["behavioral_indicators"],
        2,
    )


def _questions(acc_scores: list[float]) -> list[dict]:
    topics = [
        ("Explain REST vs GraphQL trade-offs for a product API.", "API Design"),
        ("How do you index a high-read PostgreSQL table?", "Database Design"),
        ("Describe concurrency hazards and how you prevent them.", "Concurrency"),
        ("Walk through your approach to debugging production latency.", "Reliability"),
        ("Design a simple rate limiter for an edge service.", "System Design"),
    ]
    out = []
    for i, acc in enumerate(acc_scores):
        q_text, area = topics[i % len(topics)]
        out.append({
            "question_index": i,
            "question_text": q_text,
            "question_type": "technical",
            "stage": "core_technical",
            "competency_area": area,
            "difficulty": "mid",
            "rubric": {"key_concepts_expected": [area]},
            "transcript": f"Candidate answer sample for Q{i + 1}.",
            "accuracy_score": float(acc),
            "relevance_score": float(min(100.0, acc + 5)),
            "depth_score": float(max(0.0, acc - 5)),
            "communication_score": float(acc),
            "key_points_covered": [area] if acc >= 60 else [],
            "missed_points": [] if acc >= 70 else ["Insufficient depth"],
            "evaluator_notes": "Dummy evaluation.",
        })
    return out


def _coding(score: float, public_p: int, public_t: int, hidden_p: int, hidden_t: int) -> dict:
    return {
        "skipped": False,
        "challenge_id": "two_sum",
        "language": "python",
        "compile_success": score > 0,
        "public_tests_passed": public_p,
        "public_tests_total": public_t,
        "hidden_tests_passed": hidden_p,
        "hidden_tests_total": hidden_t,
        "overall_coding_score": score,
        "execution_time_total_ms": 42.0 if score > 0 else 0.0,
        "peak_memory_kb": 1024.0,
    }


def build_strong() -> RecruiterReportExportPayload:
    tech, coding, role, comm, beh = 94.0, 96.0, 90.0, 92.0, 91.0
    overall = _composite(tech, coding, role, comm, beh)
    return RecruiterReportExportPayload(
        session_id="dummy_strong_zain_001",
        candidate_name=CANDIDATE,
        target_role=ROLE,
        scores=FiveDimensionScores(
            technical_knowledge_score=tech,
            coding_ability_score=coding,
            role_fit_score=role,
            communication_score=comm,
            behavioral_indicators_score=beh,
            overall_composite_score=overall,
            fit_status=CandidateFitStatus.STRONG_FIT,
            scoring_formula_audit={
                "formula": "0.35*T + 0.20*C + 0.15*R + 0.15*Comm + 0.15*B",
                "overall": overall,
            },
        ),
        feedback=TailoredFeedback(
            strongest_technical_areas=[
                "API design & trade-offs",
                "Database indexing",
                "Clean concurrency reasoning",
            ],
            weakest_technical_areas=["Minor gRPC depth gap"],
            coding_analysis_summary="Passed all public and hidden tests with clean compile.",
            communication_observations=["Speaking rate within conversational band; high clarity."],
            behavioral_observations=["Strong gaze stability and frame presence."],
            missing_role_skills=[],
            actionable_improvement_recommendations=[
                "Advance to system-design panel; optional gRPC deep-dive.",
            ],
        ),
        questions_summary=_questions([92, 95, 90, 94, 91]),
        coding_summary=_coding(96.0, 2, 2, 3, 3),
        cv_summary=ObservableCVMetrics(
            gaze_stability_ratio=92.0,
            head_pose_variance=88.0,
            facial_movement_dynamics=80.0,
            frame_presence_ratio=97.0,
            blink_frequency_cpm=15.0,
            observable_flags=[],
        ),
        vocal_summary=ObservableVocalMetrics(
            speaking_rate_wpm=142.0,
            pause_duration_ratio=0.14,
            pitch_semitone_variance=3.8,
            vocal_energy_rms=0.19,
            speech_clarity_score=90.0,
            acoustic_flags=[],
        ),
        violation_detected=False,
        hiring_recommendation="Strong Fit — Schedule",
        session_status="completed",
    )


def build_mid() -> RecruiterReportExportPayload:
    tech, coding, role, comm, beh = 58.0, 55.0, 52.0, 48.0, 50.0
    overall = _composite(tech, coding, role, comm, beh)
    # Force into 50–60 band if rounding drifts
    overall = max(50.0, min(60.0, overall))
    return RecruiterReportExportPayload(
        session_id="dummy_mid_zain_002",
        candidate_name=CANDIDATE,
        target_role=ROLE,
        scores=FiveDimensionScores(
            technical_knowledge_score=tech,
            coding_ability_score=coding,
            role_fit_score=role,
            communication_score=comm,
            behavioral_indicators_score=beh,
            overall_composite_score=overall,
            fit_status=CandidateFitStatus.NEEDS_GROWTH,
            scoring_formula_audit={"overall": overall, "band": "50-60"},
        ),
        feedback=TailoredFeedback(
            strongest_technical_areas=["Basic REST familiarity", "Partial indexing awareness"],
            weakest_technical_areas=[
                "Concurrency depth",
                "System design completeness",
            ],
            coding_analysis_summary="Passed 1/2 public tests; 1/3 hidden tests failed on edge cases.",
            communication_observations=[
                "Below-optimal clarity; elevated pause ratio; atypical slower WPM.",
            ],
            behavioral_observations=[
                "Mid-level camera flags: looking away and gaze deviation periods.",
            ],
            missing_role_skills=["Distributed locking", "Query plan analysis"],
            actionable_improvement_recommendations=[
                "Hold for growth track; request follow-up on concurrency + coding edge cases.",
            ],
        ),
        questions_summary=_questions([55, 60, 52, 58, 54]),
        coding_summary=_coding(55.0, 1, 2, 1, 3),
        cv_summary=ObservableCVMetrics(
            gaze_stability_ratio=48.0,
            head_pose_variance=55.0,
            facial_movement_dynamics=50.0,
            frame_presence_ratio=72.0,
            blink_frequency_cpm=28.0,
            observable_flags=list(MID_CV_FLAGS),
        ),
        vocal_summary=ObservableVocalMetrics(
            speaking_rate_wpm=98.0,
            pause_duration_ratio=0.32,
            pitch_semitone_variance=1.4,
            vocal_energy_rms=0.09,
            speech_clarity_score=58.0,
            acoustic_flags=["atypical_speech_rate_low", "elevated_pause_ratio"],
        ),
        violation_detected=False,
        hiring_recommendation="Needs Growth — Hold",
        session_status="completed",
    )


def build_weak() -> RecruiterReportExportPayload:
    tech, coding, role, comm, beh = 28.0, 22.0, 25.0, 20.0, 18.0
    overall = _composite(tech, coding, role, comm, beh)
    overall = max(20.0, min(30.0, overall))
    return RecruiterReportExportPayload(
        session_id="dummy_weak_zain_003",
        candidate_name=CANDIDATE,
        target_role=ROLE,
        scores=FiveDimensionScores(
            technical_knowledge_score=tech,
            coding_ability_score=coding,
            role_fit_score=role,
            communication_score=comm,
            behavioral_indicators_score=beh,
            overall_composite_score=overall,
            fit_status=CandidateFitStatus.NOT_A_FIT,
            scoring_formula_audit={"overall": overall, "band": "20-30"},
        ),
        feedback=TailoredFeedback(
            strongest_technical_areas=[],
            weakest_technical_areas=[
                "Core CS fundamentals",
                "Coding correctness",
                "Role competency coverage",
            ],
            coding_analysis_summary="Compile issues / most tests failed; score near floor.",
            communication_observations=[
                "Low vocal energy, monotone pitch, elevated pauses, slow speech rate.",
            ],
            behavioral_observations=[
                "Saturated MediaPipe observable flags across gaze, presence, occlusion, multi-face.",
            ],
            missing_role_skills=["APIs", "SQL", "Concurrency", "Testing"],
            actionable_improvement_recommendations=[
                "Do not schedule; foundational remediation required before re-assessment.",
            ],
        ),
        questions_summary=_questions([25, 30, 18, 22, 28]),
        coding_summary=_coding(22.0, 0, 2, 0, 3),
        cv_summary=ObservableCVMetrics(
            gaze_stability_ratio=22.0,
            head_pose_variance=18.0,
            facial_movement_dynamics=15.0,
            frame_presence_ratio=28.0,
            blink_frequency_cpm=42.0,
            observable_flags=list(ALL_CV_FLAGS),
        ),
        vocal_summary=ObservableVocalMetrics(
            speaking_rate_wpm=78.0,
            pause_duration_ratio=0.48,
            pitch_semitone_variance=0.6,
            vocal_energy_rms=0.04,
            speech_clarity_score=32.0,
            acoustic_flags=list(WEAK_VOCAL_FLAGS),
        ),
        violation_detected=False,
        hiring_recommendation="Not a Fit — Reject",
        session_status="completed",
    )


def build_lethal_tab_switch() -> RecruiterReportExportPayload:
    reason = (
        "Candidate switched tabs during the live proctored interview. "
        "Cheating violation. Assessment terminated immediately."
    )
    return RecruiterReportExportPayload(
        session_id="dummy_lethal_tab_zain_004",
        candidate_name=CANDIDATE,
        target_role=ROLE,
        scores=FiveDimensionScores(
            technical_knowledge_score=0.0,
            coding_ability_score=0.0,
            role_fit_score=0.0,
            communication_score=0.0,
            behavioral_indicators_score=0.0,
            overall_composite_score=0.0,
            fit_status=CandidateFitStatus.NOT_A_FIT,
            scoring_formula_audit={
                "status": "CANCELLED_CHEATING",
                "note": "All scores zeroed after TAB_SWITCHING integrity breach.",
            },
        ),
        feedback=TailoredFeedback(
            strongest_technical_areas=[],
            weakest_technical_areas=["Integrity breach — assessment void"],
            coding_analysis_summary="Coding not completed — session cancelled on tab switch.",
            communication_observations=["Session aborted before reliable vocal baseline."],
            behavioral_observations=["Proctoring kill-switch triggered on window/tab hide."],
            missing_role_skills=["N/A — cancelled"],
            actionable_improvement_recommendations=[
                "Do not schedule. Candidate blacklisted for cheating (tab switching).",
            ],
        ),
        # Pre-breach answers kept for HR context (do not override blacklist)
        questions_summary=_questions([42, 34]),
        coding_summary={
            "skipped": True,
            "note": "Session cancelled before coding submission.",
        },
        cv_summary=ObservableCVMetrics(
            gaze_stability_ratio=55.0,
            head_pose_variance=48.0,
            facial_movement_dynamics=40.0,
            frame_presence_ratio=70.0,
            blink_frequency_cpm=18.0,
            observable_flags=["session_terminated_integrity_breach"],
        ),
        vocal_summary=ObservableVocalMetrics(
            speaking_rate_wpm=130.0,
            pause_duration_ratio=0.22,
            pitch_semitone_variance=2.5,
            vocal_energy_rms=0.12,
            speech_clarity_score=62.0,
            acoustic_flags=["session_aborted_mid_answer"],
        ),
        violation_detected=True,
        violation_type="TAB_SWITCHING",
        violation_reason=reason,
        hiring_recommendation="Blacklisted (Cheating)",
        session_status="cancelled",
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    gen = PDFReportGenerator()
    jobs = [
        ("Zain_Ali_Khan_strong_90plus.pdf", build_strong),
        ("Zain_Ali_Khan_mid_50_60.pdf", build_mid),
        ("Zain_Ali_Khan_weak_20_30.pdf", build_weak),
        ("Zain_Ali_Khan_lethal_tab_switch_cancelled.pdf", build_lethal_tab_switch),
    ]
    for filename, builder in jobs:
        payload = builder()
        pdf_bytes = gen.generate_pdf(payload)
        path = OUT_DIR / filename
        path.write_bytes(pdf_bytes)
        pages = pdf_bytes.count(b"/Type /Page") - pdf_bytes.count(b"/Type /Pages")
        print(f"Wrote {path} ({len(pdf_bytes)} bytes, page_objs≈{pages})")
        if pages > 1:
            print(f"WARNING: {filename} appears multi-page (count={pages})")


if __name__ == "__main__":
    main()
