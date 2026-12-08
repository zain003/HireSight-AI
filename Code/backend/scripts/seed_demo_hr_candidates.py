"""
Seed four Zain Ali Khan demo candidates into MongoDB for the Admin Dashboard.

Creates User + Profile + InterviewSession with full recruiter_report so HR can
open dossiers and download PDF/JSON from the admin UI (teacher panel demo).

Idempotent: re-running replaces the same demo emails / session_ids.

Usage (from backend/):
  py -3.12 scripts/seed_demo_hr_candidates.py
"""

from __future__ import annotations

import asyncio
import importlib.util
import sys
import types
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest.mock import MagicMock

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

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

# Load dummy payload builders without pulling services/__init__.py
_dummy_path = BACKEND_ROOT / "scripts" / "generate_dummy_hr_reports.py"
_spec = importlib.util.spec_from_file_location("generate_dummy_hr_reports", _dummy_path)
_dummy = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
# Avoid executing full dummy script main; preload package stubs used by that module
sys.modules["generate_dummy_hr_reports"] = _dummy
_spec.loader.exec_module(_dummy)

from app.auth.models import Profile, User
from app.core.security import get_password_hash
from app.db.mongodb import MongoDB
from app.interview.domain.interview_models import (
    AnswerEvaluation,
    InterviewReport,
    InterviewStatus,
    QuestionType,
)
from app.interview.models import InterviewSession
from app.interview.schemas import RecruiterReportExportPayload


DEMO_PASSWORD = "Demo@1234"
DEMO_TAG = "demo_panel_zain"


SCENARIOS = [
    {
        "key": "strong",
        "email": "zain.strong@hiresight.demo",
        "username": "zain_strong_demo",
        "display_name": "Zain Ali Khan (Strong Fit)",
        "builder": _dummy.build_strong,
        "session_id": "demo_panel_zain_strong_001",
        "experience_years": 4,
        "skills": ["Python", "FastAPI", "PostgreSQL", "React", "Docker"],
        "blacklist": False,
    },
    {
        "key": "mid",
        "email": "zain.mid@hiresight.demo",
        "username": "zain_mid_demo",
        "display_name": "Zain Ali Khan (Needs Growth)",
        "builder": _dummy.build_mid,
        "session_id": "demo_panel_zain_mid_002",
        "experience_years": 2,
        "skills": ["JavaScript", "Node.js", "MongoDB", "REST"],
        "blacklist": False,
    },
    {
        "key": "weak",
        "email": "zain.weak@hiresight.demo",
        "username": "zain_weak_demo",
        "display_name": "Zain Ali Khan (Not a Fit)",
        "builder": _dummy.build_weak,
        "session_id": "demo_panel_zain_weak_003",
        "experience_years": 1,
        "skills": ["HTML", "CSS", "Python basics"],
        "blacklist": False,
    },
    {
        "key": "lethal",
        "email": "zain.breach@hiresight.demo",
        "username": "zain_breach_demo",
        "display_name": "Zain Ali Khan (Tab-Switch Blacklisted)",
        "builder": _dummy.build_lethal_tab_switch,
        "session_id": "demo_panel_zain_lethal_004",
        "experience_years": 3,
        "skills": ["Java", "Spring Boot", "SQL"],
        "blacklist": True,
    },
]


def _enum_dump(obj: Any) -> Any:
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json")
    if hasattr(obj, "value"):
        return obj.value
    return obj


def _questions_from_payload(payload: RecruiterReportExportPayload) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for q in payload.questions_summary or []:
        out.append({
            "question_id": f"q_{q.get('question_index', 0)}",
            "question_index": q.get("question_index", 0),
            "question_text": q.get("question_text", ""),
            "question_type": q.get("question_type", "technical"),
            "stage": q.get("stage", "core_technical"),
            "competency_area": q.get("competency_area", "General"),
            "difficulty": q.get("difficulty", "mid"),
            "rubric": q.get("rubric") or {},
        })
    return out


def _evaluations_from_payload(payload: RecruiterReportExportPayload) -> List[AnswerEvaluation]:
    evals: List[AnswerEvaluation] = []
    for q in payload.questions_summary or []:
        acc = float(q.get("accuracy_score", 0) or 0)
        try:
            qtype = QuestionType(str(q.get("question_type", "technical")).lower())
        except ValueError:
            qtype = QuestionType.TECHNICAL
        evals.append(
            AnswerEvaluation(
                question_index=int(q.get("question_index", 0)),
                question_text=str(q.get("question_text", "")),
                question_type=qtype,
                candidate_transcript=str(q.get("transcript", "")),
                relevance_score=float(q.get("relevance_score", 0) or 0),
                depth_score=float(q.get("depth_score", 0) or 0),
                communication_score=float(q.get("communication_score", 0) or 0),
                accuracy_score=acc,
                is_correct=acc >= 60,
                key_points_covered=list(q.get("key_points_covered") or []),
                missed_points=list(q.get("missed_points") or []),
                evaluator_notes=str(q.get("evaluator_notes", "")),
            )
        )
    return evals


def _build_recruiter_report(payload: RecruiterReportExportPayload) -> Dict[str, Any]:
    scores = payload.scores
    fb = payload.feedback
    cv = payload.cv_summary
    vocal = payload.vocal_summary

    report: Dict[str, Any] = {
        "overall_score": float(scores.overall_composite_score),
        "fit_status": scores.fit_status.value if hasattr(scores.fit_status, "value") else str(scores.fit_status),
        "hiring_recommendation": payload.hiring_recommendation or scores.fit_status.value,
        "five_dimension_scores": _enum_dump(scores),
        "tailored_feedback": _enum_dump(fb),
        "session_duration_minutes": 38.0 if not payload.violation_detected else 12.0,
        "cv_summary": _enum_dump(cv),
        "vocal_summary": _enum_dump(vocal),
        "coding_summary": payload.coding_summary,
        "questions_summary": payload.questions_summary,
        "demo_seed": DEMO_TAG,
    }
    if payload.violation_detected:
        report["violation_detected"] = True
        report["violation_type"] = payload.violation_type or "TAB_SWITCHING"
        report["violation_reason"] = payload.violation_reason
        report["violation_feedback"] = (
            "Candidate violated examination integrity by switching tabs during the active interview. "
            "Assessment immediately terminated, candidate blacklisted for cheating, and overall score set to 0."
        )
        report["hiring_recommendation"] = "Blacklisted (Cheating)"
        report["fit_status"] = "Blacklisted"
        report["overall_score"] = 0.0
    return report


async def _upsert_user(scenario: Dict[str, Any]) -> User:
    email = scenario["email"]
    existing = await User.find_one({"email": email})
    hashed = get_password_hash(DEMO_PASSWORD)
    if existing:
        existing.username = scenario["username"]
        existing.full_name = scenario["display_name"]
        existing.hashed_password = hashed
        existing.is_active = True
        existing.is_blacklisted = bool(scenario["blacklist"])
        existing.blacklist_reason = (
            "Integrity violation (TAB_SWITCHING): Tab switching during live proctored interview."
            if scenario["blacklist"]
            else None
        )
        existing.updated_at = datetime.utcnow()
        await existing.save()
        return existing

    user = User(
        email=email,
        username=scenario["username"],
        full_name=scenario["display_name"],
        hashed_password=hashed,
        is_active=True,
        is_blacklisted=bool(scenario["blacklist"]),
        blacklist_reason=(
            "Integrity violation (TAB_SWITCHING): Tab switching during live proctored interview."
            if scenario["blacklist"]
            else None
        ),
    )
    await user.insert()
    return user


async def _upsert_profile(user: User, scenario: Dict[str, Any]) -> Profile:
    uid = str(user.id)
    existing = await Profile.find_one({"user_id": uid})
    fields = dict(
        user_id=uid,
        job_role="Software Engineer",
        difficulty_level="medium",
        skills=list(scenario["skills"]),
        experienced_skills=list(scenario["skills"][:3]),
        known_skills=list(scenario["skills"]),
        experience_years=int(scenario["experience_years"]),
        domain="software_engineering",
        job_titles=["Software Engineer"],
        is_blacklisted=bool(scenario["blacklist"]),
        blacklist_reason=(
            "Integrity violation (TAB_SWITCHING): Tab switching during live proctored interview."
            if scenario["blacklist"]
            else None
        ),
        updated_at=datetime.utcnow(),
    )
    if existing:
        for k, v in fields.items():
            setattr(existing, k, v)
        await existing.save()
        return existing
    profile = Profile(**fields)
    await profile.insert()
    return profile


async def _upsert_session(user: User, scenario: Dict[str, Any], payload: RecruiterReportExportPayload) -> InterviewSession:
    uid = str(user.id)
    session_id = scenario["session_id"]
    # Align payload identity with seeded session
    payload.session_id = session_id
    payload.candidate_name = scenario["display_name"]
    payload.target_role = "Software Engineer"

    recruiter_report = _build_recruiter_report(payload)
    questions = _questions_from_payload(payload)
    evaluations = _evaluations_from_payload(payload)

    ended = datetime.utcnow() - timedelta(hours=scenario.get("ended_hours_ago", 2))
    started = ended - timedelta(minutes=float(recruiter_report.get("session_duration_minutes") or 35))

    is_violated = bool(payload.violation_detected)
    status = InterviewStatus.CANCELLED.value if is_violated else InterviewStatus.COMPLETED.value

    coding_results: List[Dict[str, Any]] = []
    if payload.coding_summary and not payload.coding_summary.get("skipped"):
        coding_results = [dict(payload.coding_summary)]

    behavioral_metrics = [{
        "gaze_stability_ratio": payload.cv_summary.gaze_stability_ratio,
        "head_pose_variance": payload.cv_summary.head_pose_variance,
        "facial_movement_dynamics": payload.cv_summary.facial_movement_dynamics,
        "frame_presence_ratio": payload.cv_summary.frame_presence_ratio,
        "blink_frequency_cpm": payload.cv_summary.blink_frequency_cpm,
        "observable_flags": list(payload.cv_summary.observable_flags or []),
        "red_flags": list(payload.cv_summary.observable_flags or []),
    }]
    vocal_metrics = [{
        "speaking_rate_wpm": payload.vocal_summary.speaking_rate_wpm,
        "pause_duration_ratio": payload.vocal_summary.pause_duration_ratio,
        "pitch_semitone_variance": payload.vocal_summary.pitch_semitone_variance,
        "vocal_energy_rms": payload.vocal_summary.vocal_energy_rms,
        "speech_clarity_score": payload.vocal_summary.speech_clarity_score,
        "acoustic_flags": list(payload.vocal_summary.acoustic_flags or []),
        "red_flags": list(payload.vocal_summary.acoustic_flags or []),
    }]

    aggregate_scores = {
        "technical_knowledge": float(payload.scores.technical_knowledge_score),
        "coding_ability": float(payload.scores.coding_ability_score),
        "role_fit": float(payload.scores.role_fit_score or 0.0),
        "communication": float(payload.scores.communication_score),
        "behavioral_indicators": float(payload.scores.behavioral_indicators_score),
        "overall_composite_score": float(payload.scores.overall_composite_score),
        "overall_score": float(payload.scores.overall_composite_score),
        "fit_status": payload.scores.fit_status.value,
        "status": "CANCELLED_CHEATING" if is_violated else "COMPLETED",
    }
    if is_violated:
        for k in (
            "technical_knowledge",
            "coding_ability",
            "role_fit",
            "communication",
            "behavioral_indicators",
            "overall_composite_score",
            "overall_score",
        ):
            aggregate_scores[k] = 0.0
        aggregate_scores["fit_status"] = "Blacklisted"
        aggregate_scores["violation_reason"] = payload.violation_reason

    report = InterviewReport(
        session_id=session_id,
        candidate_id=uid,
        candidate_name=scenario["display_name"],
        job_role="Software Engineer",
        interview_date=ended,
        status=InterviewStatus.CANCELLED if is_violated else InterviewStatus.COMPLETED,
        total_questions_asked=len(questions),
        overall_score=float(aggregate_scores["overall_score"]),
        technical_score=float(aggregate_scores["technical_knowledge"]),
        communication_score=float(aggregate_scores["communication"]),
        behavioral_score=float(aggregate_scores["behavioral_indicators"]),
        video_integrity_score=0.0 if is_violated else float(payload.cv_summary.gaze_stability_ratio),
        evaluations=evaluations,
        behavioral_summary="; ".join(payload.feedback.behavioral_observations or []) or "Observable CV metrics recorded.",
        strengths=list(payload.feedback.strongest_technical_areas or []),
        weaknesses=list(payload.feedback.weakest_technical_areas or []),
        recommendation=recruiter_report.get("hiring_recommendation") or "",
        red_flags=list(payload.cv_summary.observable_flags or [])[:5],
        hiring_decision_notes=(
            "Demo seed for teacher panel — lethal integrity breach."
            if is_violated
            else "Demo seed for teacher panel — downloadable recruiter PDF."
        ),
    )

    existing = await InterviewSession.find_one({"session_id": session_id})
    fields = dict(
        session_id=session_id,
        user_id=uid,
        candidate_id=uid,
        candidate_name=scenario["display_name"],
        job_role="Software Engineer",
        job_description="Demo Software Engineer assessment for HireSIGHT teacher panel.",
        candidate_skills=list(scenario["skills"]),
        status=status,
        questions=questions,
        current_question_index=len(questions),
        evaluations=evaluations,
        behavioral_metrics=behavioral_metrics,
        vocal_metrics=vocal_metrics,
        coding_results=coding_results,
        recruiter_report=recruiter_report,
        aggregate_scores=aggregate_scores,
        report=report,
        is_violated=is_violated,
        violation_type=payload.violation_type if is_violated else None,
        violation_reason=payload.violation_reason if is_violated else None,
        violated_at=ended if is_violated else None,
        started_at=started,
        ended_at=ended,
        updated_at=datetime.utcnow(),
    )

    if existing:
        for k, v in fields.items():
            setattr(existing, k, v)
        await existing.save()
        return existing

    session = InterviewSession(**fields)
    await session.insert()
    return session


async def main() -> None:
    print("Connecting to MongoDB...")
    await MongoDB.connect_db()
    try:
        print(f"Seeding {len(SCENARIOS)} demo candidates (password for all: {DEMO_PASSWORD})")
        for i, scenario in enumerate(SCENARIOS):
            scenario = {**scenario, "ended_hours_ago": 1 + i}
            payload: RecruiterReportExportPayload = scenario["builder"]()
            user = await _upsert_user(scenario)
            await _upsert_profile(user, scenario)
            session = await _upsert_session(user, scenario, payload)
            score = (session.recruiter_report or {}).get("overall_score")
            print(
                f"  OK  {scenario['display_name']}\n"
                f"      email={scenario['email']}  session_id={session.session_id}\n"
                f"      status={session.status}  score={score}  blacklisted={scenario['blacklist']}"
            )
        print("\nDone. Log into Admin Dashboard and open Candidates to view/download reports.")
        print("Admin login remains: admin@fyp.com (existing admin credentials).")
    finally:
        await MongoDB.close_db()


if __name__ == "__main__":
    asyncio.run(main())
