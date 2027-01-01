import copy
import io
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape as xml_escape
from pydantic import BaseModel, Field

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from docx import Document as DocxDocument
from docx.shared import Pt, Inches

from core.database import get_database, to_object_id, serialize_doc
from .ai_provider import ai_provider


class ImprovementSuggestionSchema(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    section: str  # "summary" | "skills" | "projects" | "experience" | "certifications"
    fieldLabel: str
    originalText: str = ""
    detectedIssue: str = ""
    whyItMatters: str = ""
    suggestedText: str = ""
    reason: str = ""
    missingInfoPrompt: Optional[str] = None
    evidenceUsed: List[str] = Field(default_factory=list)


class ImprovementPlanSchema(BaseModel):
    suggestions: List[ImprovementSuggestionSchema] = Field(default_factory=list)
    missingInfoQuestions: List[str] = Field(default_factory=list)


class ResumeImprovementService:
    @classmethod
    async def gather_user_evidence(cls, user_id: str) -> Dict[str, Any]:
        """Collect strictly verified data across resume, profile, projects, skills, certifications, and learning."""
        db = get_database()
        user_oid = to_object_id(user_id)
        if not user_oid:
            raise ValueError("Invalid user ID.")

        user = await db["users"].find_one({"_id": user_oid})
        if not user:
            raise ValueError("User not found.")

        resume_data = user.get("resumeData") or {}
        if not resume_data:
            raise ValueError("Please upload and extract your resume first before running AI Resume Improvement.")

        career = user.get("career") or {}
        academic = user.get("academic") or {}

        # Saved projects from Projects module
        saved_projects = await db["projects"].find({"userId": user_id}).to_list(20)
        project_summaries = [
            {
                "title": p.get("title", ""),
                "description": p.get("description", ""),
                "techStack": p.get("techStack", []),
                "githubUrl": p.get("githubUrl", "")
            }
            for p in saved_projects if p.get("title")
        ]

        # Completed learning topics
        progresses = await db["learningprogresses"].find(
            {"user": user_oid, "status": "completed"}
        ).to_list(30)
        completed_topics = [p.get("topicId") for p in progresses if p.get("topicId")]

        profile_skills = [
            s.get("name") if isinstance(s, dict) else str(s)
            for s in (career.get("skills") or [])
            if (isinstance(s, dict) and s.get("name")) or isinstance(s, str)
        ]
        confirmed_skills = list(dict.fromkeys((resume_data.get("skills") or []) + profile_skills))
        certifications = list(dict.fromkeys(
            (resume_data.get("certifications") or resume_data.get("certificates") or [])
            + (career.get("certifications") or [])
        ))

        return {
            "user": user,
            "resumeData": resume_data,
            "targetRole": career.get("targetRole") or resume_data.get("targetRole") or "Software Engineer",
            "academic": academic,
            "savedProjects": project_summaries,
            "confirmedSkills": confirmed_skills,
            "certifications": certifications,
            "completedTopics": completed_topics,
        }

    @classmethod
    async def generate_suggestions(
        cls,
        user_id: str,
        target_role: Optional[str] = None,
        additional_context: Optional[str] = None,
        section: Optional[str] = None
    ) -> Dict[str, Any]:
        ev = await cls.gather_user_evidence(user_id)
        resume_data = ev["resumeData"]
        resolved_role = (target_role or ev["targetRole"] or "Software Engineer").strip()
        extra_note = (additional_context or "").strip()
        section_filter = section.strip().lower() if isinstance(section, str) and section.strip() else None

        # Check weak or missing sections strictly from real data
        existing_summary = resume_data.get("summary", "").strip()
        existing_projects = resume_data.get("projects") or []
        existing_exp = (resume_data.get("workExperience") or []) + (resume_data.get("internships") or []) or (resume_data.get("experience") or [])
        existing_skills = resume_data.get("skills") or []

        prompt = f"""You are an ethical Resume Improvement Assistant for InterviewPilot AI.
Target Role: {resolved_role}

STRICT ANTI-FABRICATION RULES:
1. NEVER invent work experience, projects, skills, certifications, company names, or numeric metrics (percentages, user counts, latencies) that are NOT in the Verified Evidence below.
2. You may rewrite, clarify, and structure ONLY facts present in the Verified Evidence.
3. If impact metrics or personal contributions are missing from a project/experience, keep the suggestion truthful and add a `missingInfoPrompt` asking the candidate to supply their actual contribution/numbers.

VERIFIED EVIDENCE:
- Candidate Name: {resume_data.get('name') or ev['user'].get('name') or 'Candidate'}
- Existing Resume Summary: {existing_summary or 'None'}
- Confirmed Skills: {', '.join(existing_skills[:25]) or 'None'}
- Profile Skills: {', '.join(ev['confirmedSkills'][:25]) or 'None'}
- Education: {resume_data.get('education') or ev['academic']}
- Existing Resume Projects: {existing_projects[:5]}
- Saved Portfolio Projects (from user account): {ev['savedProjects'][:5]}
- Existing Work/Internship Experience: {existing_exp[:5]}
- Certifications: {ev['certifications'][:10]}
- Completed Learning Hub Topics: {', '.join(ev['completedTopics'][:10]) or 'None'}
- User-Provided Additional Details: {extra_note or 'None'}

Output valid JSON matching this schema:
{{
  "suggestions": [
    {{
      "id": "sug_summary",
      "section": "summary",
      "fieldLabel": "Professional Summary",
      "originalText": "exact original summary or '(Not present in resume)'",
      "suggestedText": "improved summary grounded strictly in verified evidence",
      "reason": "Why this helps recruiters/ATS",
      "missingInfoPrompt": null,
      "evidenceUsed": ["Confirmed Skills", "Education"]
    }}
  ],
  "missingInfoQuestions": [
    "Specific question asking user for missing factual details (e.g. your personal contribution or real outcome)"
  ]
}}"""

        plan: Optional[ImprovementPlanSchema] = None
        ai_source = "deterministic_fallback"
        ai_model = None
        ai_status_message = "Using evidence-based deterministic suggestions."
        try:
            ai_res = await ai_provider.generate_json(prompt)
            raw_data = ai_res.get("data")
            if isinstance(raw_data, dict):
                parsed = ImprovementPlanSchema(**raw_data)
                if parsed.suggestions:
                    plan = parsed
                    ai_source = "gemini"
                    ai_model = ai_res.get("model") or "gemini"
                    ai_status_message = f"AI suggestions generated cleanly via Gemini ({ai_model})."
        except Exception as exc:
            plan = None
            ai_status_message = f"Live AI temporarily unavailable ({str(exc)[:100]}); showing verified deterministic suggestions."

        if plan is None or not plan.suggestions:
            plan = cls._build_deterministic_suggestions(ev, resolved_role, extra_note)
            if ai_source == "gemini":
                ai_source = "deterministic_fallback"
                ai_model = None
                ai_status_message = "AI returned empty suggestions; showing verified deterministic suggestions."

        # Ensure unique IDs & detectedIssue/whyItMatters populated + optional section filter
        suggestions_out = []
        for idx, s in enumerate(plan.suggestions):
            d = s.model_dump()
            if section_filter and d.get("section", "").lower() != section_filter:
                continue
            if not d.get("id"):
                d["id"] = f"sug_{idx}_{uuid.uuid4().hex[:6]}"
            if not d.get("detectedIssue"):
                d["detectedIssue"] = d.get("missingInfoPrompt") or f"{d.get('fieldLabel', 'Section')} can be clarified using your verified evidence."
            if not d.get("whyItMatters"):
                d["whyItMatters"] = d.get("reason") or "Clear, verifiable phrasing improves recruiter readability and ATS alignment."
            suggestions_out.append(d)

        if section_filter and not suggestions_out:
            det_plan = cls._build_deterministic_suggestions(ev, resolved_role, extra_note)
            for idx, s in enumerate(det_plan.suggestions):
                if s.section.lower() == section_filter:
                    d = s.model_dump()
                    if not d.get("detectedIssue"):
                        d["detectedIssue"] = d.get("missingInfoPrompt") or f"{d.get('fieldLabel', 'Section')} needs clearer evidence alignment."
                    if not d.get("whyItMatters"):
                        d["whyItMatters"] = d.get("reason") or ""
                    suggestions_out.append(d)

        return {
            "targetRole": resolved_role,
            "aiSource": ai_source,
            "aiModel": ai_model,
            "aiStatusMessage": ai_status_message,
            "connectedEvidence": {
                "confirmedSkillsCount": len(ev["confirmedSkills"]),
                "savedProjectsCount": len(ev["savedProjects"]),
                "certificationsCount": len(ev["certifications"]),
                "completedTopicsCount": len(ev["completedTopics"]),
            },
            "suggestions": suggestions_out,
            "missingInfoQuestions": plan.missingInfoQuestions
        }

    @classmethod
    def _build_deterministic_suggestions(
        cls,
        ev: Dict[str, Any],
        target_role: str,
        extra_note: str
    ) -> ImprovementPlanSchema:
        resume_data = ev["resumeData"]
        suggestions: List[ImprovementSuggestionSchema] = []
        questions: List[str] = []

        # 1. Professional Summary suggestion grounded in verified skills + education + projects
        orig_summary = (resume_data.get("summary") or "").strip()
        top_skills = ", ".join((ev["confirmedSkills"] or [])[:6])
        edu_list = resume_data.get("education") or []
        edu_str = edu_list[0] if edu_list and isinstance(edu_list[0], str) else (
            ev["academic"].get("degree", "") if isinstance(ev["academic"], dict) else ""
        )
        summary_parts = [f"Aspiring {target_role}"]
        if edu_str:
            summary_parts.append(f"with background in {edu_str}")
        if top_skills:
            summary_parts.append(f"and hands-on skills in {top_skills}")
        suggested_summary = " ".join(summary_parts) + "."
        if extra_note:
            suggested_summary += f" {extra_note}"

        suggestions.append(ImprovementSuggestionSchema(
            id="sug_summary",
            section="summary",
            fieldLabel="Professional Summary",
            originalText=orig_summary or "(Not found in uploaded resume)",
            detectedIssue="Missing or generic role headline" if len(orig_summary) < 35 else "Summary can align more explicitly with target role & verified skills",
            whyItMatters="Recruiters and ATS screeners evaluate role fit in the top 5 lines of your resume.",
            suggestedText=suggested_summary,
            reason="Adds a clear role-targeted headline summarizing verified qualifications without inventing metrics.",
            missingInfoPrompt="Add your target domain focus or key verified achievement if you'd like to personalize this further." if not extra_note else None,
            evidenceUsed=[x for x in ["Confirmed Skills" if top_skills else "", "Education" if edu_str else "", "User Input" if extra_note else ""] if x]
        ))

        # 2. Skills alignment from User Profile (only verified skills user already added to profile)
        resume_skills = resume_data.get("skills") or []
        profile_only_skills = [s for s in ev["confirmedSkills"] if s not in resume_skills]
        if profile_only_skills:
            combined_skills = list(dict.fromkeys(resume_skills + profile_only_skills))
            suggestions.append(ImprovementSuggestionSchema(
                id="sug_skills",
                section="skills",
                fieldLabel="Technical Skills (Sync Verified Profile Skills)",
                originalText=", ".join(resume_skills) or "(None extracted)",
                detectedIssue=f"{len(profile_only_skills)} verified profile skill(s) missing from resume document",
                whyItMatters="ATS systems filter candidates on explicit technical skill matches.",
                suggestedText=", ".join(combined_skills),
                reason="Includes verified skills already saved in your InterviewPilot profile that were missing from the resume text.",
                evidenceUsed=["User Profile Skills", "Resume Skills"]
            ))

        # 3. Project bullet clarity (flag missing contribution/metrics honestly)
        projects = resume_data.get("projects") or []
        for idx, proj in enumerate(projects[:2]):
            ptitle = proj.get("title", f"Project {idx + 1}")
            pdesc = (proj.get("description") or "").strip()
            techs = ", ".join(proj.get("technologies") or [])
            has_metrics = any(ch.isdigit() for ch in pdesc)
            prompt_note = None
            if not has_metrics or len(pdesc) < 40:
                prompt_note = (
                    f"Your project '{ptitle}' mentions {techs or 'technical work'}, "
                    "but does not explain your personal contribution or measurable result. Add the actual features you implemented."
                )
                questions.append(prompt_note)

            improved_desc = pdesc if pdesc else f"Built {ptitle}"
            if techs and techs.lower() not in improved_desc.lower():
                improved_desc = f"{improved_desc} (Stack: {techs})"

            suggestions.append(ImprovementSuggestionSchema(
                id=f"sug_proj_{idx}",
                section="projects",
                fieldLabel=f"Project: {ptitle}",
                originalText=pdesc or ptitle,
                detectedIssue="Short or non-specific project description" if (not has_metrics or len(pdesc) < 45) else "Tech stack attribution can be clearer",
                whyItMatters="Hiring managers look for personal ownership, implementation details, and concrete stack usage.",
                suggestedText=improved_desc,
                reason="Structures project description clearly around stack and concrete deliverables without fabricating numbers.",
                missingInfoPrompt=prompt_note,
                evidenceUsed=["Resume Project Entry"]
            ))

        # 4. Suggest adding a saved Portfolio Project from /projects if not already in resume
        existing_titles = {p.get("title", "").lower() for p in projects}
        for s_idx, sp in enumerate(ev["savedProjects"][:2]):
            if sp["title"].lower() not in existing_titles:
                stack_str = ", ".join(sp.get("techStack") or [])
                text_val = f"{sp['title']} | {stack_str}\n{sp['description']}".strip()
                suggestions.append(ImprovementSuggestionSchema(
                    id=f"sug_saved_proj_{s_idx}",
                    section="projects",
                    fieldLabel=f"Add Saved Portfolio Project: {sp['title']}",
                    originalText="(Not included in uploaded resume)",
                    suggestedText=text_val,
                    reason="Connects a verified project already documented in your InterviewPilot Projects workspace.",
                    missingInfoPrompt="Specify your individual role and any real outcome before accepting." if len(sp.get("description", "")) < 30 else None,
                    evidenceUsed=["Saved Projects Workspace"]
                ))

        # 5. Certifications sync from Profile
        resume_certs = resume_data.get("certifications") or resume_data.get("certificates") or []
        profile_only_certs = [c for c in ev["certifications"] if c not in resume_certs]
        if profile_only_certs:
            suggestions.append(ImprovementSuggestionSchema(
                id="sug_certs",
                section="certifications",
                fieldLabel="Certifications",
                originalText=", ".join(resume_certs) or "(None listed in resume)",
                suggestedText=", ".join(list(dict.fromkeys(resume_certs + profile_only_certs))),
                reason="Adds verified certifications saved in your profile.",
                evidenceUsed=["User Profile Certifications"]
            ))

        existing_exp = (
            resume_data.get("experience")
            or resume_data.get("workExperience")
            or resume_data.get("internships")
            or []
        )
        if not existing_exp:
            questions.append("No work experience or internship section was found. If you completed an internship, hackathon, or open-source role, add the organization, role, and what you built.")

        return ImprovementPlanSchema(suggestions=suggestions, missingInfoQuestions=questions)

    @classmethod
    async def ensure_original_version_saved(cls, user_id: str, resume_data: Dict[str, Any]) -> None:
        db = get_database()
        existing_orig = await db["resumeversions"].find_one({"userId": user_id, "isOriginal": True})
        if not existing_orig:
            await db["resumeversions"].insert_one({
                "userId": user_id,
                "versionNumber": 1,
                "isOriginal": True,
                "label": "Original Uploaded Resume",
                "resumeSnapshot": copy.deepcopy(resume_data),
                "appliedChanges": [],
                "createdAt": datetime.utcnow()
            })

    @classmethod
    async def apply_approved_updates(
        cls,
        user_id: str,
        approved_items: List[Dict[str, Any]],
        version_label: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Applies ONLY user-approved or user-edited suggestions into a NEW versioned snapshot,
        preserving the original uploaded resume untouched in version history.
        """
        db = get_database()
        user_oid = to_object_id(user_id)
        user = await db["users"].find_one({"_id": user_oid}, {"resumeData": 1})
        current_resume = (user or {}).get("resumeData")
        if not current_resume:
            raise ValueError("No resume found. Please upload a resume first.")

        # Preserve original snapshot first
        await cls.ensure_original_version_saved(user_id, current_resume)

        # Keep only accepted or edited items with allowlisted sections (explicitly ignore rejected/pending)
        allowed_sections = {"summary", "skills", "certifications", "projects", "experience"}
        if not isinstance(approved_items, list):
            raise ValueError("approvedSuggestions must be a list.")

        accepted = []
        for item in approved_items:
            if not isinstance(item, dict):
                continue
            action = str(item.get("action", "")).lower().strip()
            section = str(item.get("section", "")).lower().strip()
            final_text = str(item.get("finalText", "")).strip()[:4000]
            if action in ("accepted", "edited") and final_text:
                if section not in allowed_sections:
                    raise ValueError(f"Unsupported resume section '{section}' in approvedSuggestions.")
                accepted.append({
                    **item,
                    "action": action,
                    "section": section,
                    "finalText": final_text,
                })
        if not accepted:
            raise ValueError("No accepted or edited suggestions selected. Rejections are safely discarded without modifying your resume.")

        updated_snapshot = copy.deepcopy(current_resume)
        applied_log = []

        for item in accepted:
            section = str(item.get("section", "")).lower().strip()
            final_text = str(item.get("finalText", "")).strip()
            field_label = str(item.get("fieldLabel", section))

            if section == "summary":
                updated_snapshot["summary"] = final_text
            elif section == "skills":
                new_skills = [s.strip() for s in final_text.split(",") if s.strip()]
                if new_skills:
                    updated_snapshot["skills"] = list(dict.fromkeys(new_skills))
            elif section == "certifications":
                new_certs = [c.strip() for c in final_text.replace("\n", ",").split(",") if c.strip()]
                updated_snapshot["certifications"] = new_certs
                updated_snapshot["certificates"] = new_certs
            elif section == "projects":
                projects = list(updated_snapshot.get("projects") or [])
                if field_label.startswith("Add Saved Portfolio Project:"):
                    title = field_label.replace("Add Saved Portfolio Project:", "").strip()
                    projects.append({"title": title, "description": final_text, "highlights": [], "technologies": []})
                elif field_label.startswith("Project:"):
                    target_title = field_label.replace("Project:", "").strip()
                    matched = False
                    for p in projects:
                        if p.get("title", "").strip().lower() == target_title.lower():
                            p["description"] = final_text
                            matched = True
                            break
                    if not matched:
                        projects.append({"title": target_title, "description": final_text, "highlights": [], "technologies": []})
                else:
                    projects.append({"title": field_label, "description": final_text, "highlights": [], "technologies": []})
                updated_snapshot["projects"] = projects
            elif section == "experience":
                exp_list = list(updated_snapshot.get("workExperience") or updated_snapshot.get("experience") or [])
                exp_list.append(final_text)
                updated_snapshot["workExperience"] = exp_list
                updated_snapshot["experience"] = exp_list

            applied_log.append({
                "id": item.get("id"),
                "section": section,
                "fieldLabel": field_label,
                "action": item.get("action")
            })

        latest_ver = await db["resumeversions"].find_one({"userId": user_id}, sort=[("versionNumber", -1)])
        next_num = (latest_ver.get("versionNumber", 1) if latest_ver else 1) + 1
        now = datetime.utcnow()

        ver_doc = {
            "userId": user_id,
            "versionNumber": next_num,
            "isOriginal": False,
            "label": (version_label or f"Guided Update v{next_num}").strip(),
            "resumeSnapshot": updated_snapshot,
            "appliedChanges": applied_log,
            "createdAt": now
        }
        ins = await db["resumeversions"].insert_one(ver_doc)
        ver_doc["_id"] = str(ins.inserted_id)

        # Update active working resumeData (never overwriting original version record)
        await db["users"].update_one(
            {"_id": user_oid},
            {"$set": {"resumeData": updated_snapshot, "activeResumeVersion": next_num}}
        )

        return serialize_doc(ver_doc)

    @classmethod
    async def list_versions(cls, user_id: str) -> List[Dict[str, Any]]:
        db = get_database()
        cursor = db["resumeversions"].find({"userId": user_id}).sort("versionNumber", -1)
        items = await cursor.to_list(30)
        return serialize_doc(items)

    @classmethod
    async def restore_version(cls, user_id: str, version_id: str) -> Dict[str, Any]:
        db = get_database()
        user_oid = to_object_id(user_id)
        v_oid = to_object_id(version_id)
        if not v_oid:
            raise ValueError("Invalid version ID.")

        ver = await db["resumeversions"].find_one({"_id": v_oid, "userId": user_id})
        if not ver:
            raise ValueError("Resume version not found.")

        restored_snapshot = copy.deepcopy(ver["resumeSnapshot"])
        await db["users"].update_one(
            {"_id": user_oid},
            {"$set": {"resumeData": restored_snapshot, "activeResumeVersion": ver.get("versionNumber", 1)}}
        )
        return {"restoredVersion": ver.get("versionNumber", 1), "label": ver.get("label"), "resumeData": restored_snapshot}

    @classmethod
    async def export_resume_bytes(
        cls,
        user_id: str,
        fmt: str = "pdf",
        version_id: Optional[str] = None,
        template: str = "classic"
    ) -> tuple[bytes, str, str]:
        db = get_database()
        user_oid = to_object_id(user_id)
        snapshot = None

        if version_id:
            v_oid = to_object_id(version_id)
            if not v_oid:
                raise ValueError("Invalid resume version ID.")
            ver = await db["resumeversions"].find_one({"_id": v_oid, "userId": user_id})
            if not ver or not ver.get("resumeSnapshot"):
                raise ValueError("Requested resume version not found.")
            snapshot = ver.get("resumeSnapshot")
        else:
            user = await db["users"].find_one({"_id": user_oid}, {"resumeData": 1})
            snapshot = (user or {}).get("resumeData")

        if not snapshot:
            raise ValueError("No resume data available to export.")

        tpl_clean = "modern" if str(template).lower().strip() == "modern" else "classic"
        fmt_clean = (fmt or "pdf").lower().strip()
        if fmt_clean == "docx":
            return cls._build_docx_bytes(snapshot, template=tpl_clean), "application/vnd.openxmlformats-officedocument.wordprocessingml.document", f"resume_{tpl_clean}.docx"
        return cls._build_pdf_bytes(snapshot, template=tpl_clean), "application/pdf", f"resume_{tpl_clean}.pdf"

    @staticmethod
    def _build_pdf_bytes(data: Dict[str, Any], template: str = "classic") -> bytes:
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=42, rightMargin=42, topMargin=38, bottomMargin=38)
        styles = getSampleStyleSheet()
        is_modern = template == "modern"
        accent_hex = "#4F46E5" if is_modern else "#1E1B4B"
        divider_hex = "#6366F1" if is_modern else "#CBD5E1"
        h_name = ParagraphStyle("NameH", parent=styles["Heading1"], fontSize=19 if is_modern else 18, textColor=colors.HexColor(accent_hex if is_modern else "#0F172A"), spaceAfter=4)
        meta_s = ParagraphStyle("MetaS", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#475569"), spaceAfter=8)
        sec_h = ParagraphStyle("SecH", parent=styles["Heading2"], fontSize=11, textColor=colors.HexColor(accent_hex), spaceBefore=8, spaceAfter=4)
        body_s = ParagraphStyle("BodyS", parent=styles["Normal"], fontSize=9.5, leading=13, textColor=colors.HexColor("#1E293B"))

        story = []
        story.append(Paragraph(xml_escape(str(data.get("name") or "Candidate Resume")), h_name))
        contacts = [xml_escape(str(x)) for x in [data.get("location"), data.get("email"), data.get("phone"), data.get("linkedin"), data.get("github")] if x]
        if contacts:
            story.append(Paragraph(" | ".join(contacts), meta_s))
        story.append(HRFlowable(width="100%", thickness=1.5 if is_modern else 1, color=colors.HexColor(divider_hex), spaceAfter=8))

        if data.get("summary"):
            story.append(Paragraph("PROFESSIONAL SUMMARY", sec_h))
            story.append(Paragraph(xml_escape(str(data["summary"])), body_s))
            story.append(Spacer(1, 4))

        if data.get("skills"):
            story.append(Paragraph("TECHNICAL SKILLS", sec_h))
            story.append(Paragraph(xml_escape(", ".join(str(s) for s in data["skills"])), body_s))
            story.append(Spacer(1, 4))

        exp_items = (data.get("workExperience") or []) + (data.get("internships") or []) or (data.get("experience") or [])
        if exp_items:
            story.append(Paragraph("EXPERIENCE", sec_h))
            for exp in exp_items:
                story.append(Paragraph(xml_escape(str(exp)).replace("\n", "<br/>"), body_s))
                story.append(Spacer(1, 3))

        if data.get("projects"):
            story.append(Paragraph("PROJECTS", sec_h))
            for proj in data["projects"]:
                title = xml_escape(str(proj.get("title") or proj.get("name") or "Project"))
                desc = xml_escape(str(proj.get("description") or ""))
                story.append(Paragraph(f"<b>{title}</b>", body_s))
                if desc:
                    story.append(Paragraph(desc, body_s))
                story.append(Spacer(1, 3))

        if data.get("education"):
            story.append(Paragraph("EDUCATION", sec_h))
            for edu in data["education"]:
                txt = edu if isinstance(edu, str) else f"{edu.get('degree', '')} - {edu.get('institution', '')}"
                story.append(Paragraph(xml_escape(str(txt)), body_s))

        certs = data.get("certifications") or data.get("certificates") or []
        if certs:
            story.append(Paragraph("CERTIFICATIONS", sec_h))
            for c in certs:
                story.append(Paragraph(f"&bull; {xml_escape(str(c))}", body_s))

        doc.build(story)
        return buf.getvalue()

    @staticmethod
    def _build_docx_bytes(data: Dict[str, Any], template: str = "classic") -> bytes:
        doc = DocxDocument()
        for sec in doc.sections:
            sec.top_margin = Inches(0.6)
            sec.bottom_margin = Inches(0.6)
            sec.left_margin = Inches(0.7)
            sec.right_margin = Inches(0.7)

        title = doc.add_heading(data.get("name") or "Candidate Resume", level=1)
        title.runs[0].font.size = Pt(19 if template == "modern" else 18)

        contacts = [x for x in [data.get("location"), data.get("email"), data.get("phone"), data.get("linkedin"), data.get("github")] if x]
        if contacts:
            p = doc.add_paragraph(" | ".join(contacts))
            p.runs[0].font.size = Pt(9.5)

        if data.get("summary"):
            doc.add_heading("Professional Summary", level=2)
            doc.add_paragraph(str(data["summary"]))

        if data.get("skills"):
            doc.add_heading("Technical Skills", level=2)
            doc.add_paragraph(", ".join(str(s) for s in data["skills"]))

        exp_items = (data.get("workExperience") or []) + (data.get("internships") or []) or (data.get("experience") or [])
        if exp_items:
            doc.add_heading("Experience", level=2)
            for exp in exp_items:
                doc.add_paragraph(str(exp))

        if data.get("projects"):
            doc.add_heading("Projects", level=2)
            for proj in data["projects"]:
                p = doc.add_paragraph()
                run = p.add_run(proj.get("title", "Project"))
                run.bold = True
                if proj.get("description"):
                    doc.add_paragraph(proj["description"], style="List Bullet")

        if data.get("education"):
            doc.add_heading("Education", level=2)
            for edu in data["education"]:
                txt = edu if isinstance(edu, str) else f"{edu.get('degree', '')} - {edu.get('institution', '')}"
                doc.add_paragraph(txt)

        certs = data.get("certifications") or data.get("certificates") or []
        if certs:
            doc.add_heading("Certifications", level=2)
            for c in certs:
                doc.add_paragraph(str(c), style="List Bullet")

        buf = io.BytesIO()
        doc.save(buf)
        return buf.getvalue()


resume_improvement_service = ResumeImprovementService()
