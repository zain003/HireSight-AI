"""
PDF Recruiter Report Generator Service for HireSIGHT.

Generates a hard 1-page HR decision sheet with 5-dimension bar chart, green/red
signals, coding & multimodal metrics, and lethal integrity breach banner.
"""

from __future__ import annotations

import io
from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.interview.domain.interview_models import (
    ObservableCVMetrics,
    ObservableVocalMetrics,
)
from app.interview.domain.scoring_models import (
    CandidateFitStatus,
    FiveDimensionScores,
    TailoredFeedback,
)
from app.interview.schemas import RecruiterReportExportPayload

if TYPE_CHECKING:
    from app.interview.models import InterviewSession


# ── Color Palette ───────────────────────────────────────────────────────────
PRIMARY_DARK = colors.HexColor("#0f172a")
BRAND_INDIGO = colors.HexColor("#4f46e5")
TEXT_DARK = colors.HexColor("#1e293b")
TEXT_MUTED = colors.HexColor("#64748b")
BORDER_COLOR = colors.HexColor("#cbd5e1")
BORDER_LIGHT = colors.HexColor("#e2e8f0")
BG_LIGHT = colors.HexColor("#f8fafc")
BG_CARD = colors.HexColor("#f1f5f9")

COLOR_STRONG_FIT = colors.HexColor("#059669")
BG_STRONG_FIT = colors.HexColor("#ecfdf5")
COLOR_POTENTIAL_FIT = colors.HexColor("#d97706")
BG_POTENTIAL_FIT = colors.HexColor("#fffbeb")
COLOR_NEEDS_GROWTH = colors.HexColor("#ea580c")
BG_NEEDS_GROWTH = colors.HexColor("#fff7ed")
COLOR_NOT_A_FIT = colors.HexColor("#dc2626")
BG_NOT_A_FIT = colors.HexColor("#fef2f2")
COLOR_BREACH = colors.HexColor("#991b1b")
BG_BREACH = colors.HexColor("#fee2e2")

# ADR-001 display weights for HR chart (sum = 1.0)
PDF_WEIGHTS: Dict[str, float] = {
    "technical_knowledge": 0.35,
    "coding_ability": 0.20,
    "role_fit": 0.15,
    "communication": 0.15,
    "behavioral_indicators": 0.15,
}

BAR_COLORS = {
    "technical_knowledge": colors.HexColor("#4f46e5"),
    "coding_ability": colors.HexColor("#0891b2"),
    "role_fit": colors.HexColor("#7c3aed"),
    "communication": colors.HexColor("#059669"),
    "behavioral_indicators": colors.HexColor("#d97706"),
}


class NumberedCanvas(canvas.Canvas):
    """Single-page decorations: confidential footer + page stamp."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: List[dict] = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count: int):
        self.saveState()
        self.setFont("Helvetica", 7)
        self.setFillColor(TEXT_MUTED)
        self.setStrokeColor(BORDER_LIGHT)
        self.setLineWidth(0.5)
        self.line(24, 24, 588, 24)
        self.drawString(
            24,
            14,
            "CONFIDENTIAL — HireSIGHT AI • 1-Page HR Decision Sheet • Explainable Scores",
        )
        self.drawRightString(588, 14, f"Page {self._pageNumber} of {page_count}")
        self.restoreState()


class PDFReportGenerator:
    """Hard 1-page HR recruiter PDF generator."""

    def __init__(self):
        self._init_styles()

    def _init_styles(self):
        self.base_styles = getSampleStyleSheet()
        self.style_sec = ParagraphStyle(
            "HrSec",
            parent=self.base_styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            textColor=PRIMARY_DARK,
            spaceBefore=0,
            spaceAfter=2,
        )
        self.style_body = ParagraphStyle(
            "HrBody",
            parent=self.base_styles["Normal"],
            fontName="Helvetica",
            fontSize=7,
            leading=9,
            textColor=TEXT_DARK,
        )
        self.style_body_bold = ParagraphStyle(
            "HrBodyBold",
            parent=self.base_styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7,
            leading=9,
            textColor=TEXT_DARK,
        )
        self.style_muted = ParagraphStyle(
            "HrMuted",
            parent=self.base_styles["Normal"],
            fontName="Helvetica",
            fontSize=6.5,
            leading=8.5,
            textColor=TEXT_MUTED,
        )
        self.style_th = ParagraphStyle(
            "HrTH",
            parent=self.base_styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7,
            leading=9,
            textColor=colors.white,
        )

    def build_export_payload(
        self,
        session: "InterviewSession",
        user: Optional[Any] = None,
        profile: Optional[Any] = None,
    ) -> RecruiterReportExportPayload:
        """Assemble RecruiterReportExportPayload from an InterviewSession."""
        from app.interview.services.recruiter_report import calculate_five_dimension_scores

        if session.recruiter_report and session.recruiter_report.get("five_dimension_scores"):
            try:
                scores = FiveDimensionScores(**session.recruiter_report["five_dimension_scores"])
            except Exception:
                scores = calculate_five_dimension_scores(
                    evaluations=session.evaluations,
                    coding_results=session.coding_results,
                    role_fit_data=session.aggregate_scores.get("role_fit_data") if session.aggregate_scores else None,
                    vocal_metrics=session.vocal_metrics,
                    cv_metrics=session.behavioral_metrics,
                )
        else:
            scores = calculate_five_dimension_scores(
                evaluations=session.evaluations,
                coding_results=session.coding_results,
                role_fit_data=session.aggregate_scores.get("role_fit_data") if session.aggregate_scores else None,
                vocal_metrics=session.vocal_metrics,
                cv_metrics=session.behavioral_metrics,
            )

        # Zero / blacklist overlay when session was integrity-cancelled
        is_violated = bool(getattr(session, "is_violated", False))
        if is_violated or (
            session.recruiter_report
            and session.recruiter_report.get("violation_detected")
        ):
            scores = FiveDimensionScores(
                technical_knowledge_score=0.0,
                coding_ability_score=0.0,
                role_fit_score=0.0,
                communication_score=0.0,
                behavioral_indicators_score=0.0,
                overall_composite_score=0.0,
                fit_status=CandidateFitStatus.NOT_A_FIT,
                scoring_formula_audit={
                    "status": "CANCELLED_CHEATING",
                    "note": "Scores zeroed due to integrity violation.",
                    **(scores.scoring_formula_audit or {}),
                },
            )

        if session.recruiter_report and session.recruiter_report.get("tailored_feedback"):
            try:
                feedback = TailoredFeedback(**session.recruiter_report["tailored_feedback"])
            except Exception:
                feedback = self._fallback_feedback(session)
        else:
            feedback = self._fallback_feedback(session)

        questions_summary = []
        eval_map = {getattr(e, "question_index", idx): e for idx, e in enumerate(session.evaluations)}
        for idx, q in enumerate(session.questions):
            q_idx = q.get("question_index", idx)
            ev = eval_map.get(q_idx)
            rubric_dict = q.get("rubric", {})
            if hasattr(rubric_dict, "model_dump"):
                rubric_dict = rubric_dict.model_dump()
            elif not isinstance(rubric_dict, dict):
                rubric_dict = {}
            questions_summary.append({
                "question_index": q_idx,
                "question_text": q.get("question_text", ""),
                "question_type": q.get("question_type", "technical"),
                "stage": q.get("stage", "core_technical"),
                "competency_area": q.get("competency_area", "General Technical"),
                "difficulty": q.get("difficulty", "mid"),
                "rubric": rubric_dict,
                "transcript": getattr(ev, "candidate_transcript", "") if ev else "",
                "accuracy_score": float(getattr(ev, "accuracy_score", 0.0) or 0.0) if ev else 0.0,
                "relevance_score": float(getattr(ev, "relevance_score", 0.0) or 0.0) if ev else 0.0,
                "depth_score": float(getattr(ev, "depth_score", 0.0) or 0.0) if ev else 0.0,
                "communication_score": float(getattr(ev, "communication_score", 0.0) or 0.0) if ev else 0.0,
                "key_points_covered": list(getattr(ev, "key_points_covered", [])) if ev else [],
                "missed_points": list(getattr(ev, "missed_points", [])) if ev else [],
                "evaluator_notes": getattr(ev, "evaluator_notes", "") if ev else "",
            })

        coding_summary = None
        if session.coding_results:
            c_res = session.coding_results[0] if len(session.coding_results) == 1 else session.coding_results[-1]
            if isinstance(c_res, dict):
                coding_summary = {
                    "skipped": False,
                    "challenge_id": c_res.get("challenge_id", "coding_challenge"),
                    "language": c_res.get("language", "python"),
                    "compile_success": c_res.get("compile_success", True),
                    "public_tests_passed": c_res.get("public_tests_passed", 0),
                    "public_tests_total": c_res.get("public_tests_total", 0),
                    "hidden_tests_passed": c_res.get("hidden_tests_passed", 0),
                    "hidden_tests_total": c_res.get("hidden_tests_total", 0),
                    "overall_coding_score": c_res.get("overall_coding_score", 0.0),
                    "execution_time_total_ms": c_res.get("execution_time_total_ms", 0.0),
                    "peak_memory_kb": c_res.get("peak_memory_kb", 0.0),
                }
            elif hasattr(c_res, "model_dump"):
                coding_summary = c_res.model_dump()
                coding_summary["skipped"] = False

        rr = session.recruiter_report if isinstance(session.recruiter_report, dict) else {}
        violation_detected = bool(
            getattr(session, "is_violated", False) or rr.get("violation_detected")
        )
        hiring_rec = rr.get("hiring_recommendation")
        if violation_detected and not hiring_rec:
            hiring_rec = "Blacklisted (Cheating)"

        return RecruiterReportExportPayload(
            session_id=session.session_id,
            candidate_name=session.candidate_name or (user.full_name if user else "Candidate"),
            target_role=session.job_role or "Software Engineer",
            scores=scores,
            feedback=feedback,
            questions_summary=questions_summary,
            coding_summary=coding_summary,
            cv_summary=self._aggregate_cv_metrics(session.behavioral_metrics),
            vocal_summary=self._aggregate_vocal_metrics(session.vocal_metrics),
            violation_detected=violation_detected,
            violation_type=getattr(session, "violation_type", None) or rr.get("violation_type"),
            violation_reason=getattr(session, "violation_reason", None) or rr.get("violation_reason"),
            hiring_recommendation=hiring_rec,
            session_status=str(getattr(session, "status", "") or ""),
        )

    def _fallback_feedback(self, session: "InterviewSession") -> TailoredFeedback:
        from app.interview.domain.role_taxonomy import (
            get_role_competency_matrix,
            parse_standard_role,
        )
        from app.interview.services.feedback_generator import generate_tailored_feedback

        role_comps = get_role_competency_matrix(parse_standard_role(session.job_role))
        return generate_tailored_feedback(
            evaluations=session.evaluations,
            coding_evaluation=session.coding_results[0] if session.coding_results else None,
            role_competencies=role_comps,
            vocal_metrics=session.vocal_metrics,
            cv_metrics=session.behavioral_metrics,
        )

    def _aggregate_cv_metrics(self, behavioral_metrics: List[Any]) -> ObservableCVMetrics:
        if not behavioral_metrics:
            return ObservableCVMetrics(
                gaze_stability_ratio=0.0,
                head_pose_variance=0.0,
                facial_movement_dynamics=0.0,
                frame_presence_ratio=0.0,
                blink_frequency_cpm=0.0,
                observable_flags=["Video tracking uncalibrated / No video frames provided"],
            )

        gazes, heads, dynamics, presences, blinks, flags = [], [], [], [], [], []
        for m in behavioral_metrics:
            if isinstance(m, dict):
                obs = m.get("observable_cv_metrics") if isinstance(m.get("observable_cv_metrics"), dict) else {}
                details = m.get("analysis_details") if isinstance(m.get("analysis_details"), dict) else {}
                gazes.append(float(
                    obs.get("gaze_stability_ratio")
                    or details.get("gaze_stability_ratio")
                    or m.get("gaze_stability_ratio")
                    or m.get("eye_contact_score")
                    or 0.0
                ))
                heads.append(float(
                    obs.get("head_pose_variance")
                    or details.get("head_pose_variance")
                    or m.get("head_pose_variance")
                    or m.get("head_stability_score")
                    or 0.0
                ))
                dynamics.append(float(
                    obs.get("facial_movement_dynamics")
                    or details.get("facial_movement_dynamics")
                    or m.get("facial_movement_dynamics")
                    or m.get("facial_engagement_score")
                    or 0.0
                ))
                presences.append(float(
                    obs.get("frame_presence_ratio")
                    or details.get("frame_presence_ratio")
                    or m.get("frame_presence_ratio")
                    or m.get("attention_span_score")
                    or 0.0
                ))
                blinks.append(float(
                    obs.get("blink_frequency_cpm")
                    or details.get("blink_frequency_cpm")
                    or m.get("blink_frequency_cpm")
                    or 0.0
                ))
                flags.extend(obs.get("observable_flags") or m.get("observable_flags") or m.get("red_flags") or [])
            elif hasattr(m, "gaze_stability_ratio"):
                gazes.append(float(getattr(m, "gaze_stability_ratio", 0.0) or 0.0))
                heads.append(float(getattr(m, "head_pose_variance", 0.0) or 0.0))
                dynamics.append(float(getattr(m, "facial_movement_dynamics", 0.0) or 0.0))
                presences.append(float(getattr(m, "frame_presence_ratio", 0.0) or 0.0))
                blinks.append(float(getattr(m, "blink_frequency_cpm", 0.0) or 0.0))
                flags.extend(getattr(m, "observable_flags", []))
            elif hasattr(m, "eye_contact_score"):
                gazes.append(float(getattr(m, "eye_contact_score", 0.0) or 0.0))
                heads.append(float(getattr(m, "head_stability_score", 0.0) or 0.0))
                dynamics.append(float(getattr(m, "facial_engagement_score", 0.0) or 0.0))
                presences.append(float(getattr(m, "attention_span_score", 0.0) or 0.0))
                blinks.append(float(getattr(m, "blink_frequency_cpm", 0.0) or 0.0))
                flags.extend(getattr(m, "red_flags", []))
            else:
                gazes.append(0.0)
                heads.append(0.0)
                dynamics.append(0.0)
                presences.append(0.0)
                blinks.append(0.0)

        n = max(1, len(behavioral_metrics))
        avg_presence = sum(presences) / n
        obs_flags = list(dict.fromkeys(flags))
        if avg_presence < 25.0 and not obs_flags:
            obs_flags.append("Video tracking uncalibrated (Face presence < 25%)")

        return ObservableCVMetrics(
            gaze_stability_ratio=round(sum(gazes) / n, 1),
            head_pose_variance=round(sum(heads) / n, 1),
            facial_movement_dynamics=round(sum(dynamics) / n, 1),
            frame_presence_ratio=round(avg_presence, 1),
            blink_frequency_cpm=round(sum(blinks) / n, 1),
            observable_flags=obs_flags,
        )

    def _aggregate_vocal_metrics(self, vocal_metrics: List[Any]) -> ObservableVocalMetrics:
        if not vocal_metrics:
            return ObservableVocalMetrics(
                speaking_rate_wpm=140.0,
                pause_duration_ratio=0.18,
                pitch_semitone_variance=3.5,
                vocal_energy_rms=0.15,
                speech_clarity_score=75.0,
                acoustic_flags=[],
            )

        wpms, pauses, pitches, energies, clarities, flags = [], [], [], [], [], []
        for m in vocal_metrics:
            if isinstance(m, dict):
                wpms.append(float(m.get("speaking_rate_wpm", m.get("speech_rate", 140.0))))
                pauses.append(float(m.get("pause_duration_ratio", m.get("pause_pattern", 0.18))))
                pitches.append(float(m.get("pitch_semitone_variance", m.get("pitch_variance", 3.5))))
                energies.append(float(m.get("vocal_energy_rms", 0.15)))
                clarities.append(float(m.get("speech_clarity_score", m.get("clarity", 75.0))))
                flags.extend(m.get("acoustic_flags", m.get("red_flags", [])))
            elif hasattr(m, "speaking_rate_wpm"):
                wpms.append(float(m.speaking_rate_wpm))
                pauses.append(float(m.pause_duration_ratio))
                pitches.append(float(m.pitch_semitone_variance))
                energies.append(float(m.vocal_energy_rms))
                clarities.append(float(m.speech_clarity_score))
                flags.extend(getattr(m, "acoustic_flags", []))
            else:
                wpms.append(140.0)
                pauses.append(0.18)
                pitches.append(3.5)
                energies.append(0.15)
                clarities.append(75.0)

        n = max(1, len(vocal_metrics))
        return ObservableVocalMetrics(
            speaking_rate_wpm=round(sum(wpms) / n, 1),
            pause_duration_ratio=round(sum(pauses) / n, 2),
            pitch_semitone_variance=round(sum(pitches) / n, 2),
            vocal_energy_rms=round(sum(energies) / n, 3),
            speech_clarity_score=round(sum(clarities) / n, 1),
            acoustic_flags=list(dict.fromkeys(flags)),
        )

    # ── PDF generation ──────────────────────────────────────────────────────

    def generate_pdf(self, payload: RecruiterReportExportPayload) -> bytes:
        """Compile a hard 1-page HR decision sheet PDF."""
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            leftMargin=22,
            rightMargin=22,
            topMargin=14,
            bottomMargin=28,
        )

        story: List[Any] = []
        story.extend(self._build_header_section(payload))
        story.append(Spacer(1, 8))

        breach = self._build_breach_banner(payload)
        if breach:
            story.extend(breach)
            story.append(Spacer(1, 6))

        story.extend(self._build_chart_and_status_row(payload))
        story.append(Spacer(1, 5))
        story.extend(self._build_flags_section(payload))
        story.append(Spacer(1, 5))
        story.extend(self._build_metrics_row(payload))
        story.append(Spacer(1, 5))
        story.extend(self._build_question_snapshot(payload))
        story.append(Spacer(1, 5))
        story.extend(self._build_hr_checklist(payload))
        story.append(Spacer(1, 5))
        story.extend(self._build_verdict_section(payload))

        doc.build(story, canvasmaker=NumberedCanvas)
        pdf_bytes = buffer.getvalue()
        buffer.close()
        return pdf_bytes

    def _display_fit_label(self, payload: RecruiterReportExportPayload) -> str:
        if payload.violation_detected or (
            payload.hiring_recommendation
            and "blacklist" in payload.hiring_recommendation.lower()
        ):
            return "Blacklisted (Cheating)"
        return payload.scores.fit_status.value

    def _get_fit_colors(self, payload: RecruiterReportExportPayload) -> Tuple[Any, Any]:
        if payload.violation_detected:
            return COLOR_BREACH, BG_BREACH
        fit = payload.scores.fit_status
        if fit == CandidateFitStatus.STRONG_FIT:
            return COLOR_STRONG_FIT, BG_STRONG_FIT
        if fit == CandidateFitStatus.POTENTIAL_FIT:
            return COLOR_POTENTIAL_FIT, BG_POTENTIAL_FIT
        if fit == CandidateFitStatus.NEEDS_GROWTH:
            return COLOR_NEEDS_GROWTH, BG_NEEDS_GROWTH
        return COLOR_NOT_A_FIT, BG_NOT_A_FIT

    def _hr_action(self, payload: RecruiterReportExportPayload) -> str:
        if payload.violation_detected:
            return "DO NOT SCHEDULE — Reject / Blacklisted"
        fit = payload.scores.fit_status
        if fit == CandidateFitStatus.STRONG_FIT:
            return "SCHEDULE — Advance to next interview"
        if fit == CandidateFitStatus.POTENTIAL_FIT:
            return "SCHEDULE WITH NOTES — Secondary review"
        if fit == CandidateFitStatus.NEEDS_GROWTH:
            return "HOLD — Growth path / junior track only"
        return "DO NOT SCHEDULE — Not a fit"

    def _build_header_section(self, payload: RecruiterReportExportPayload) -> List[Any]:
        score_val = payload.scores.overall_composite_score
        fit_label = self._display_fit_label(payload)
        text_col, bg_col = self._get_fit_colors(payload)

        brand = Paragraph(
            "<b>HireSIGHT</b> — HR Decision Sheet"
            " &nbsp;&nbsp;<font size='7' color='#4f46e5'><b>CONFIDENTIAL HR</b></font>",
            ParagraphStyle(
                "HBrand",
                parent=self.base_styles["Normal"],
                fontName="Helvetica-Bold",
                fontSize=12,
                leading=14,
                textColor=BRAND_INDIGO,
            ),
        )
        meta = Paragraph(
            f"<b>{payload.candidate_name}</b> &nbsp;|&nbsp; "
            f"<b>Role:</b> {payload.target_role} &nbsp;|&nbsp; "
            f"<b>Date:</b> {datetime.utcnow().strftime('%Y-%m-%d')} &nbsp;|&nbsp; "
            f"<b>Session:</b> {payload.session_id[:20]}",
            self.style_muted,
        )
        left = Table([[brand], [meta]], colWidths=[400])
        left.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ]))

        # Two stacked rows inside the badge: score on top, fit label below.
        # Auto row heights + padding keep long labels fully inside the border.
        score_para = Paragraph(
            f"<font size='16'><b>{score_val:.0f}</b></font>"
            f"<font size='8' color='#64748b'> / 100</font>",
            ParagraphStyle(
                "HBadgeScore",
                parent=self.base_styles["Normal"],
                fontName="Helvetica-Bold",
                fontSize=12,
                leading=16,
                alignment=1,
            ),
        )
        fit_display = fit_label.upper()
        # Prefer a short 2-line form for long blacklist label
        if "BLACKLISTED" in fit_display:
            fit_html = (
                f"<font color='{text_col.hexval()}'><b>BLACKLISTED</b></font><br/>"
                f"<font color='{text_col.hexval()}' size='6'><b>(CHEATING)</b></font>"
            )
            fit_size, fit_leading = 7, 9
        else:
            fit_html = f"<font color='{text_col.hexval()}'><b>{fit_display}</b></font>"
            fit_size, fit_leading = 7, 9

        fit_para = Paragraph(
            fit_html,
            ParagraphStyle(
                "HBadgeFit",
                parent=self.base_styles["Normal"],
                fontName="Helvetica-Bold",
                fontSize=fit_size,
                leading=fit_leading,
                alignment=1,
            ),
        )
        badge_cell = Table([[score_para], [fit_para]], colWidths=[152])
        badge_cell.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), bg_col),
            ("BOX", (0, 0), (-1, -1), 1.0, text_col),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("TOPPADDING", (0, 0), (0, 0), 6),
            ("BOTTOMPADDING", (0, 0), (0, 0), 2),
            ("TOPPADDING", (0, 1), (0, 1), 2),
            ("BOTTOMPADDING", (0, 1), (0, 1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ]))

        t = Table([[left, badge_cell]], colWidths=[402, 162])
        t.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]))
        return [t]

    def _build_breach_banner(self, payload: RecruiterReportExportPayload) -> List[Any]:
        if not payload.violation_detected:
            return []
        vtype = payload.violation_type or "TAB_SWITCHING"
        reason = payload.violation_reason or (
            "Candidate switched tabs during the live proctored interview. Cheating violation."
        )
        style = ParagraphStyle(
            "Breach",
            parent=self.base_styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            textColor=COLOR_BREACH,
        )
        body = Paragraph(
            f"<b>LETHAL INTEGRITY BREACH — {vtype}</b><br/>"
            f"<font name='Helvetica' size='7'>{reason}</font><br/>"
            f"<font name='Helvetica' size='7'>Session CANCELLED • Scores zeroed • Candidate BLACKLISTED • Do not schedule.</font>",
            style,
        )
        t = Table([[body]], colWidths=[564])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), BG_BREACH),
            ("BOX", (0, 0), (-1, -1), 1.5, COLOR_BREACH),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ]))
        return [t]

    def _score_bar_chart(self, payload: RecruiterReportExportPayload) -> Drawing:
        """Horizontal 5-dimension bar chart (ADR weights)."""
        scores = payload.scores
        rows = [
            ("Tech Knowledge", "technical_knowledge", scores.technical_knowledge_score, PDF_WEIGHTS["technical_knowledge"]),
            ("Coding Ability", "coding_ability", scores.coding_ability_score, PDF_WEIGHTS["coding_ability"]),
            ("Role Fit", "role_fit", float(scores.role_fit_score or 0.0), PDF_WEIGHTS["role_fit"]),
            ("Communication", "communication", scores.communication_score, PDF_WEIGHTS["communication"]),
            ("Behavioral", "behavioral_indicators", scores.behavioral_indicators_score, PDF_WEIGHTS["behavioral_indicators"]),
        ]

        width, height = 340, 118
        d = Drawing(width, height)
        left, bar_max, row_h = 88, 200, 20
        base_y = height - 18

        d.add(String(0, height - 10, "5-Dimension Scores (ADR weights)", fontName="Helvetica-Bold", fontSize=7, fillColor=PRIMARY_DARK))

        for i, (label, key, raw, weight) in enumerate(rows):
            y = base_y - i * row_h - 6
            d.add(String(0, y + 3, f"{label} {int(weight*100)}%", fontName="Helvetica", fontSize=6.5, fillColor=TEXT_DARK))
            d.add(Rect(left, y, bar_max, 10, fillColor=BORDER_LIGHT, strokeColor=None))
            fill_w = max(0.0, min(100.0, float(raw))) / 100.0 * bar_max
            if fill_w > 0:
                d.add(Rect(left, y, fill_w, 10, fillColor=BAR_COLORS[key], strokeColor=None))
            contrib = raw * weight
            d.add(String(
                left + bar_max + 6,
                y + 2,
                f"{raw:.0f}  (+{contrib:.1f})",
                fontName="Helvetica",
                fontSize=6.5,
                fillColor=TEXT_DARK,
            ))
        return d

    def _status_chips_drawing(self, payload: RecruiterReportExportPayload) -> Drawing:
        cv = payload.cv_summary
        vocal = payload.vocal_summary
        width, height = 210, 118
        d = Drawing(width, height)
        d.add(String(0, height - 10, "Integrity / CV / Vocal", fontName="Helvetica-Bold", fontSize=7, fillColor=PRIMARY_DARK))

        def chip(y: float, label: str, status: str, ok: bool, warn: bool = False) -> None:
            if payload.violation_detected and label.startswith("Integrity"):
                fill, stroke = BG_BREACH, COLOR_BREACH
            elif ok:
                fill, stroke = BG_STRONG_FIT, COLOR_STRONG_FIT
            elif warn:
                fill, stroke = BG_POTENTIAL_FIT, COLOR_POTENTIAL_FIT
            else:
                fill, stroke = BG_NOT_A_FIT, COLOR_NOT_A_FIT
            d.add(Rect(0, y, width - 4, 18, fillColor=fill, strokeColor=stroke, strokeWidth=0.6))
            d.add(String(6, y + 5, f"{label}: {status}", fontName="Helvetica-Bold", fontSize=6.5, fillColor=stroke))

        integrity_ok = not payload.violation_detected
        chip(
            88,
            "Integrity",
            "BREACH" if payload.violation_detected else "PASS",
            integrity_ok,
        )
        gaze_ok = cv.gaze_stability_ratio >= 60
        gaze_warn = 40 <= cv.gaze_stability_ratio < 60
        chip(66, "Gaze", f"{cv.gaze_stability_ratio:.0f}%", gaze_ok, gaze_warn)
        presence_ok = cv.frame_presence_ratio >= 50
        presence_warn = 30 <= cv.frame_presence_ratio < 50
        chip(44, "Presence", f"{cv.frame_presence_ratio:.0f}%", presence_ok, presence_warn)
        clarity_ok = vocal.speech_clarity_score >= 70
        clarity_warn = 50 <= vocal.speech_clarity_score < 70
        chip(22, "Vocal clarity", f"{vocal.speech_clarity_score:.0f}", clarity_ok, clarity_warn)
        wpm_ok = 110 <= vocal.speaking_rate_wpm <= 180
        chip(0, "Speech rate", f"{vocal.speaking_rate_wpm:.0f} WPM", wpm_ok, not wpm_ok)
        return d

    def _build_chart_and_status_row(self, payload: RecruiterReportExportPayload) -> List[Any]:
        chart = self._score_bar_chart(payload)
        chips = self._status_chips_drawing(payload)
        t = Table([[chart, chips]], colWidths=[350, 214])
        t.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BOX", (0, 0), (-1, -1), 0.6, BORDER_COLOR),
            ("BACKGROUND", (0, 0), (-1, -1), BG_LIGHT),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ]))
        return [
            Paragraph("<b>1. SCORES &amp; INTEGRITY SNAPSHOT</b>", self.style_sec),
            t,
        ]

    def _build_flags_section(self, payload: RecruiterReportExportPayload) -> List[Any]:
        fb = payload.feedback
        green = [f"• {s}" for s in (fb.strongest_technical_areas or [])[:4]]
        if payload.scores.coding_ability_score >= 80 and not payload.violation_detected:
            green.append("• Strong sandbox coding reliability")
        if not green:
            green = ["• No standout strengths recorded"]

        red: List[str] = [f"• {w}" for w in (fb.weakest_technical_areas or [])[:3]]
        if fb.missing_role_skills:
            red.append(f"• Role gaps: {', '.join(fb.missing_role_skills[:2])}")
        cv_flags = list(payload.cv_summary.observable_flags or [])[:3]
        vocal_flags = list(payload.vocal_summary.acoustic_flags or [])[:2]
        for f in cv_flags + vocal_flags:
            red.append(f"• {f}")
        if payload.violation_detected:
            red.insert(0, f"• LETHAL: {payload.violation_type or 'TAB_SWITCHING'}")
        red = red[:6]
        if not red:
            red = ["• No critical red flags"]

        green_style = ParagraphStyle(
            "GreenCell", parent=self.style_body, textColor=colors.HexColor("#065f46"), leading=9
        )
        red_style = ParagraphStyle(
            "RedCell", parent=self.style_body, textColor=colors.HexColor("#991b1b"), leading=9
        )
        data = [
            [
                Paragraph("<b>GREEN FLAGS</b>", self.style_th),
                Paragraph("<b>RED FLAGS / GAPS / BREACHES</b>", self.style_th),
            ],
            [
                Paragraph("<br/>".join(green), green_style),
                Paragraph("<br/>".join(red), red_style),
            ],
        ]
        t = Table(data, colWidths=[282, 282])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), colors.HexColor("#065f46")),
            ("BACKGROUND", (1, 0), (1, 0), colors.HexColor("#991b1b")),
            ("BACKGROUND", (0, 1), (0, 1), BG_STRONG_FIT),
            ("BACKGROUND", (1, 1), (1, 1), BG_NOT_A_FIT),
            ("BOX", (0, 0), (-1, -1), 0.6, BORDER_COLOR),
            ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER_LIGHT),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ]))
        return [
            Paragraph("<b>2. GREEN VS RED SIGNALS</b>", self.style_sec),
            t,
        ]

    def _build_metrics_row(self, payload: RecruiterReportExportPayload) -> List[Any]:
        cs = payload.coding_summary or {}
        cv = payload.cv_summary
        vocal = payload.vocal_summary
        skipped = bool(cs.get("skipped")) or not cs

        if skipped:
            coding_txt = "Coding skipped / not run"
        else:
            coding_txt = (
                f"{str(cs.get('language', 'py')).upper()} | "
                f"Public {cs.get('public_tests_passed', 0)}/{cs.get('public_tests_total', 0)} | "
                f"Hidden {cs.get('hidden_tests_passed', 0)}/{cs.get('hidden_tests_total', 0)} | "
                f"Score {float(cs.get('overall_coding_score', 0.0)):.0f} | "
                f"{float(cs.get('execution_time_total_ms', 0.0)):.0f}ms"
            )

        # Question mark snapshot (avg accuracy of answered questions)
        q_scores = [
            float(q.get("accuracy_score", 0) or 0)
            for q in (payload.questions_summary or [])
            if q.get("accuracy_score") is not None
        ]
        avg_q = sum(q_scores) / len(q_scores) if q_scores else 0.0

        data = [
            [
                Paragraph("<b>Metric</b>", self.style_th),
                Paragraph("<b>Value</b>", self.style_th),
                Paragraph("<b>Metric</b>", self.style_th),
                Paragraph("<b>Value</b>", self.style_th),
            ],
            [
                Paragraph("Coding sandbox", self.style_body_bold),
                Paragraph(coding_txt, self.style_body),
                Paragraph("Avg Q accuracy", self.style_body_bold),
                Paragraph(f"{avg_q:.0f}/100 ({len(q_scores)} Qs)", self.style_body),
            ],
            [
                Paragraph("Gaze / Presence", self.style_body_bold),
                Paragraph(
                    f"{cv.gaze_stability_ratio:.0f}% gaze · {cv.frame_presence_ratio:.0f}% present",
                    self.style_body,
                ),
                Paragraph("Head / Blink", self.style_body_bold),
                Paragraph(
                    f"Pose {cv.head_pose_variance:.0f} · Blink {cv.blink_frequency_cpm:.0f} cpm",
                    self.style_body,
                ),
            ],
            [
                Paragraph("Speech WPM / Pause", self.style_body_bold),
                Paragraph(
                    f"{vocal.speaking_rate_wpm:.0f} WPM · pause {vocal.pause_duration_ratio:.2f}",
                    self.style_body,
                ),
                Paragraph("Clarity / Energy", self.style_body_bold),
                Paragraph(
                    f"Clarity {vocal.speech_clarity_score:.0f} · RMS {vocal.vocal_energy_rms:.3f}",
                    self.style_body,
                ),
            ],
        ]
        t = Table(data, colWidths=[100, 182, 100, 182])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), PRIMARY_DARK),
            ("BACKGROUND", (0, 1), (-1, -1), BG_LIGHT),
            ("BOX", (0, 0), (-1, -1), 0.6, BORDER_COLOR),
            ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER_LIGHT),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ]))
        return [
            Paragraph("<b>3. CODING &amp; MULTIMODAL METRICS</b>", self.style_sec),
            t,
        ]

    def _build_question_snapshot(self, payload: RecruiterReportExportPayload) -> List[Any]:
        """Compact Q-by-Q accuracy snapshot useful for HR screening."""
        questions = list(payload.questions_summary or [])
        answered = [q for q in questions if q.get("accuracy_score") is not None]
        total_planned = max(len(questions), len(answered))
        avg = (
            sum(float(q.get("accuracy_score", 0) or 0) for q in answered) / len(answered)
            if answered
            else 0.0
        )

        progress = Paragraph(
            f"<b>Progress:</b> {len(answered)} answered"
            + (
                " · session aborted before completion"
                if payload.violation_detected
                else f" · avg accuracy {avg:.0f}/100"
            )
            + (
                f" · breach: <b>{payload.violation_type or 'TAB_SWITCHING'}</b>"
                if payload.violation_detected
                else ""
            ),
            self.style_body,
        )

        header = [
            Paragraph("<b>#</b>", self.style_th),
            Paragraph("<b>Competency / Topic</b>", self.style_th),
            Paragraph("<b>Stage</b>", self.style_th),
            Paragraph("<b>Acc</b>", self.style_th),
            Paragraph("<b>Rel</b>", self.style_th),
            Paragraph("<b>Depth</b>", self.style_th),
            Paragraph("<b>Result</b>", self.style_th),
        ]
        rows = [header]
        show = answered[:6] if answered else questions[:6]
        if not show:
            rows.append([
                Paragraph("-", self.style_body),
                Paragraph("No question evaluations recorded", self.style_body),
                Paragraph("-", self.style_body),
                Paragraph("-", self.style_body),
                Paragraph("-", self.style_body),
                Paragraph("-", self.style_body),
                Paragraph("N/A", self.style_body),
            ])
        else:
            for q in show:
                acc = float(q.get("accuracy_score", 0) or 0)
                rel = float(q.get("relevance_score", 0) or 0)
                depth = float(q.get("depth_score", 0) or 0)
                if payload.violation_detected and acc == 0 and not q.get("transcript"):
                    result = "Void"
                elif acc >= 80:
                    result = "Strong"
                elif acc >= 60:
                    result = "OK"
                elif acc >= 40:
                    result = "Weak"
                else:
                    result = "Fail"
                topic = (
                    q.get("competency_area")
                    or (q.get("question_text") or "")[:42]
                    or "Technical"
                )
                rows.append([
                    Paragraph(str(int(q.get("question_index", 0)) + 1), self.style_body),
                    Paragraph(str(topic)[:48], self.style_body),
                    Paragraph(str(q.get("stage", "-")).replace("_", " ")[:14], self.style_muted),
                    Paragraph(f"{acc:.0f}", self.style_body_bold),
                    Paragraph(f"{rel:.0f}", self.style_body),
                    Paragraph(f"{depth:.0f}", self.style_body),
                    Paragraph(result, self.style_body_bold),
                ])

        t = Table(rows, colWidths=[22, 210, 78, 40, 40, 48, 126])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), PRIMARY_DARK),
            ("BACKGROUND", (0, 1), (-1, -1), BG_LIGHT),
            ("BOX", (0, 0), (-1, -1), 0.6, BORDER_COLOR),
            ("INNERGRID", (0, 0), (-1, -1), 0.35, BORDER_LIGHT),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ]))
        return [
            Paragraph("<b>4. QUESTION PERFORMANCE SNAPSHOT</b>", self.style_sec),
            progress,
            Spacer(1, 2),
            t,
        ]

    def _build_hr_checklist(self, payload: RecruiterReportExportPayload) -> List[Any]:
        """Scheduling checklist so HR can act from the sheet alone."""
        fit = self._display_fit_label(payload)
        action = self._hr_action(payload)

        if payload.violation_detected:
            checks = [
                ("Integrity clear?", "NO — lethal breach"),
                ("Eligible to schedule?", "NO — blacklisted"),
                ("Re-open assessment?", "NO — void session"),
                ("HR follow-up", "Log incident · notify hiring manager"),
            ]
            panel_note = (
                "Tab/window switch triggered automatic cancellation. "
                "Pre-breach answers are informational only and do not override blacklist."
            )
        elif payload.scores.fit_status == CandidateFitStatus.STRONG_FIT:
            checks = [
                ("Integrity clear?", "YES"),
                ("Eligible to schedule?", "YES — advance"),
                ("Panel focus", "System design / role depth"),
                ("HR follow-up", "Book next round within 3–5 days"),
            ]
            panel_note = "Strong composite — prioritize calendar hold for technical panel."
        elif payload.scores.fit_status == CandidateFitStatus.POTENTIAL_FIT:
            checks = [
                ("Integrity clear?", "YES"),
                ("Eligible to schedule?", "YES — with notes"),
                ("Panel focus", "Weak dimensions below"),
                ("HR follow-up", "Share score sheet with interviewer"),
            ]
            panel_note = "Borderline-strong — schedule with interviewer brief on gaps."
        elif payload.scores.fit_status == CandidateFitStatus.NEEDS_GROWTH:
            checks = [
                ("Integrity clear?", "Review flags"),
                ("Eligible to schedule?", "HOLD / junior track only"),
                ("Panel focus", "Fundamentals + coding"),
                ("HR follow-up", "Defer or growth-program route"),
            ]
            panel_note = "Needs growth — do not fast-track senior loops."
        else:
            checks = [
                ("Integrity clear?", "Review red flags"),
                ("Eligible to schedule?", "NO — not a fit"),
                ("Panel focus", "N/A"),
                ("HR follow-up", "Send polite decline / archive"),
            ]
            panel_note = "Composite below bar — reject unless exceptional override documented."

        fb = payload.feedback
        top_gaps = ", ".join((fb.weakest_technical_areas or fb.missing_role_skills or ["—"])[:3])
        left_rows = [[Paragraph("<b>HR scheduling checklist</b>", self.style_body_bold)]]
        for label, value in checks:
            left_rows.append([
                Paragraph(f"<b>{label}</b> {value}", self.style_body),
            ])
        left = Table(left_rows, colWidths=[280])
        left.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), BG_CARD),
            ("BACKGROUND", (0, 1), (-1, -1), BG_LIGHT),
            ("BOX", (0, 0), (-1, -1), 0.6, BORDER_COLOR),
            ("INNERGRID", (0, 0), (-1, -1), 0.35, BORDER_LIGHT),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ]))

        right_body = Paragraph(
            f"<b>Recommended action</b><br/>{action}<br/><br/>"
            f"<b>Fit label:</b> {fit}<br/>"
            f"<b>Priority gaps:</b> {top_gaps}<br/><br/>"
            f"<font color='#64748b'>{panel_note}</font>",
            self.style_body,
        )
        right = Table([[right_body]], colWidths=[274])
        right.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), BG_LIGHT),
            ("BOX", (0, 0), (-1, -1), 0.6, BORDER_COLOR),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]))

        row = Table([[left, right]], colWidths=[286, 278])
        row.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ]))
        return [
            Paragraph("<b>5. HR ACTION CHECKLIST</b>", self.style_sec),
            row,
        ]

    def _build_verdict_section(self, payload: RecruiterReportExportPayload) -> List[Any]:
        action = self._hr_action(payload)
        fit_label = self._display_fit_label(payload)
        text_col, bg_col = self._get_fit_colors(payload)
        next_step = "Terminate process; integrity violation logged for recruiter audit."
        if not payload.violation_detected:
            recs = payload.feedback.actionable_improvement_recommendations or []
            next_step = recs[0] if recs else "Review dimension bars and schedule accordingly."

        title = Paragraph(
            f"<b>HR ACTION: {action}</b>",
            ParagraphStyle(
                "VerdictTitle",
                parent=self.base_styles["Normal"],
                fontName="Helvetica-Bold",
                fontSize=9,
                leading=11,
                textColor=text_col,
            ),
        )
        detail = Paragraph(
            f"<b>Fit:</b> {fit_label} &nbsp;|&nbsp; "
            f"<b>Composite:</b> {payload.scores.overall_composite_score:.1f}/100 &nbsp;|&nbsp; "
            f"<b>Next:</b> {next_step}",
            self.style_body,
        )
        note = Paragraph(
            "Explainable model: Tech 35% + Coding 20% + Role Fit 15% + Comm 15% + Behavioral 15%. "
            "Physical metrics only — no psychological claims. Page 1 of 1.",
            self.style_muted,
        )
        t = Table([[title], [detail], [note]], colWidths=[564])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), bg_col),
            ("BACKGROUND", (0, 1), (-1, -1), BG_LIGHT),
            ("BOX", (0, 0), (-1, -1), 1.0, text_col),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]))
        return [
            Paragraph("<b>6. RECRUITER VERDICT</b>", self.style_sec),
            KeepTogether([t]),
        ]


pdf_generator_service = PDFReportGenerator()
