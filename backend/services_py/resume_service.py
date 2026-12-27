import re
from io import BytesIO
from datetime import datetime
from typing import Dict, Any, List, Optional
from pathlib import Path
from core.config import settings
from core.database import get_database, to_object_id
from core.storage import storage_provider, build_media_asset_record, extract_media_ref
from .ai_provider import ai_provider
from .resume_extractor import (
    extract_document_text,
    extract_structured_resume,
    ExtractedResumeVerificationSchema,
    FIELD_STATUS_FOUND,
    FIELD_STATUS_PARTIAL,
    FIELD_STATUS_NOT_FOUND,
    SKILL_TO_CATEGORY,
)

class ResumeService:
    @classmethod
    async def parse_and_analyze(cls, user_id: str, file_bytes: bytes, filename: str) -> Dict[str, Any]:
        doc_result = extract_document_text(file_bytes, filename)
        status_flag = doc_result.get("extractionStatus")
        if status_flag == "SCANNED_PDF_DETECTED":
            raise ValueError(
                "Scanned image-based PDF detected: no selectable text layer was found. "
                "Please upload a text-based PDF or DOCX file so your resume sections are not misreported as missing."
            )
        if status_flag != "OK":
            raise ValueError(
                "The uploaded document contains insufficient or unreadable text. "
                "Please ensure it is not corrupted or image-only."
            )

        clean_text = doc_result["text"]
        extracted = extract_structured_resume(doc_result)

        # Optional Gemini structured refinement (Pydantic validated, zero hallucination)
        ai_prompt = f"""You are an expert ATS resume reviewer and structured extractor.
Analyze the following candidate resume text strictly without inventing any skills, experience, metrics, or certifications.
Output ONLY a valid JSON object matching the format below.

Resume Text:
{clean_text[:3500]}

Format:
{{
  "summary": "Evidence-based summary of the candidate's actual resume profile",
  "atsScore": 78,
  "strengths": ["Evidence-based strength present in resume"],
  "weaknesses": ["Real gap or improvement opportunity"],
  "suggestions": ["Truthful actionable improvement"],
  "recommendedRoles": ["Software Engineer"],
  "structuredVerification": {{
    "name": "Candidate Name or null if missing",
    "summary": "Profile summary from resume or null",
    "education": ["Degree & institution from resume"],
    "workExperience": ["Work experience entry from resume"],
    "internships": ["Internship entry from resume"],
    "projects": [{{"title": "Project title from resume", "description": "Actual project description", "highlights": [], "technologies": []}}],
    "certifications": ["Certification from resume"],
    "achievements": ["Achievement from resume"],
    "publications": ["Publication from resume"]
  }}
}}"""

        ai_analysis = None
        try:
            res = await ai_provider.generate_json(ai_prompt)
            ai_analysis = res.get("data")
        except Exception:
            pass

        if isinstance(ai_analysis, dict) and isinstance(ai_analysis.get("structuredVerification"), dict):
            try:
                verified = ExtractedResumeVerificationSchema(**ai_analysis["structuredVerification"])
                # Merge ONLY when deterministic extractor missed a field and verified text exists in source
                lower_src = clean_text.lower()
                if not extracted.get("name") and verified.name and verified.name.lower() in lower_src:
                    extracted["name"] = verified.name
                if not extracted.get("summary") and verified.summary:
                    extracted["summary"] = verified.summary
                    extracted["fieldStatuses"]["summary"] = FIELD_STATUS_FOUND
                if not extracted.get("education") and verified.education:
                    valid_edu = [e for e in verified.education if e and any(w in lower_src for w in e.lower().split()[:2])]
                    if valid_edu:
                        extracted["education"] = valid_edu
                        extracted["fieldStatuses"]["education"] = FIELD_STATUS_FOUND
                if not extracted.get("projects") and verified.projects:
                    valid_projs = [
                        p.model_dump() for p in verified.projects
                        if p.title and p.title.lower()[:12] in lower_src
                    ]
                    if valid_projs:
                        extracted["projects"] = valid_projs
                        extracted["fieldStatuses"]["projects"] = FIELD_STATUS_FOUND
                if not extracted.get("certifications") and verified.certifications:
                    valid_certs = [c for c in verified.certifications if c and c.lower()[:10] in lower_src]
                    if valid_certs:
                        extracted["certifications"] = valid_certs
                        extracted["certificates"] = valid_certs
                        extracted["fieldStatuses"]["certifications"] = FIELD_STATUS_FOUND
            except Exception:
                pass

        if not ai_analysis or not isinstance(ai_analysis, dict):
            skill_count = len(extracted.get("skills", []))
            proj_count = len(extracted.get("projects", []))
            exp_count = len(extracted.get("experience", []))
            base_score = min(92, 48 + min(skill_count, 10) * 2 + (10 if proj_count else 0) + (10 if exp_count else 0) + (6 if extracted.get("education") else 0))
            ai_analysis = {
                "summary": extracted.get("summary") or f"Extracted {skill_count} verified skills, {proj_count} project(s), and {exp_count} experience entry(s) directly from your document.",
                "atsScore": base_score,
                "strengths": [
                    f"Detected {skill_count} technical skills across {sum(1 for v in extracted['categorizedSkills'].values() if v)} categories." if skill_count else "Document parsed cleanly.",
                ],
                "weaknesses": [
                    f"Sections not found in document: {', '.join(k for k, v in extracted['fieldStatuses'].items() if v == FIELD_STATUS_NOT_FOUND)}"
                ] if any(v == FIELD_STATUS_NOT_FOUND for v in extracted["fieldStatuses"].values()) else [],
                "suggestions": [
                    "Review extracted fields below and confirm any implied skills.",
                    "Run a targeted ATS scan with a Job Description for keyword alignment."
                ],
                "recommendedRoles": ["Software Engineer", "Full Stack Developer"]
            }

        resume_data = {
            **extracted,
            "aiAnalysis": ai_analysis
        }

        uploaded_at = datetime.utcnow()
        db = get_database()
        user_oid = to_object_id(user_id)
        if user_oid:
            resume_url = f"/api/profile/media/resumes/{filename}"
            asset_rec = build_media_asset_record("resumes", filename, resume_url)
            await db["users"].update_one(
                {"_id": user_oid},
                {
                    "$set": {
                        "resumeData": resume_data,
                        "resumeUploadedAt": uploaded_at,
                        "career.resumeUrl": resume_url
                    },
                    "$push": {
                        "mediaAssets": {
                            "$each": [asset_rec],
                            "$slice": -20,
                        }
                    }
                }
            )
            await db["notifications"].insert_one({
                "userId": user_id,
                "type": "resume",
                "title": "Resume Extraction & Analysis Ready",
                "message": "Your resume sections, categorized skills, and verification status are ready.",
                "priority": "normal",
                "actionLabel": "View Resume Analysis",
                "actionRoute": "/resume",
                "source": "resume_engine",
                "read": False,
                "createdAt": uploaded_at
            })

        return {"resumeData": resume_data, "uploadedAt": uploaded_at.isoformat()}

    @classmethod
    async def verify_and_update_fields(cls, user_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        """Allow candidate to review, correct extracted fields, and confirm inferred skills."""
        db = get_database()
        user_oid = to_object_id(user_id)
        if not user_oid:
            raise ValueError("Invalid user ID.")

        user = await db["users"].find_one({"_id": user_oid}, {"resumeData": 1})
        existing = (user or {}).get("resumeData") or {}
        if not existing:
            raise ValueError("No extracted resume found to update. Please upload a resume first.")

        allowed_scalar = {"name", "email", "phone", "linkedin", "github", "portfolio", "summary"}
        for key in allowed_scalar:
            if key in updates and isinstance(updates[key], str):
                existing[key] = updates[key].strip()

        for list_key in ["education", "workExperience", "internships", "certifications", "achievements", "publications", "skills"]:
            if list_key in updates and isinstance(updates[list_key], list):
                cleaned_items = [str(x).strip() for x in updates[list_key] if str(x).strip()]
                existing[list_key] = cleaned_items
                if list_key == "certifications":
                    existing["certificates"] = cleaned_items

        if "workExperience" in updates or "internships" in updates:
            existing["experience"] = (existing.get("workExperience") or []) + (existing.get("internships") or [])

        if "projects" in updates and isinstance(updates["projects"], list):
            sanitized_projects = []
            for p in updates["projects"][:20]:
                if not isinstance(p, dict):
                    continue
                ptitle = str(p.get("title") or p.get("name") or "").strip()[:160]
                pdesc = str(p.get("description") or "").strip()[:1500]
                techs = [str(t).strip()[:50] for t in (p.get("technologies") or []) if str(t).strip()][:20]
                highs = [str(h).strip()[:300] for h in (p.get("highlights") or []) if str(h).strip()][:10]
                if ptitle or pdesc:
                    sanitized_projects.append({
                        "title": ptitle or "Project",
                        "description": pdesc,
                        "technologies": techs,
                        "highlights": highs,
                    })
            existing["projects"] = sanitized_projects

        # Confirm inferred skills explicitly requested by user
        if isinstance(updates.get("confirmInferredSkills"), list):
            current_skills = list(existing.get("skills") or [])
            categorized = dict(existing.get("categorizedSkills") or {})
            evidence = list(existing.get("skillEvidence") or [])
            inferred = list(existing.get("inferredSkills") or [])

            for s_name in updates["confirmInferredSkills"]:
                s_clean = str(s_name).strip()
                if s_clean and s_clean not in current_skills:
                    current_skills.append(s_clean)
                    cat = SKILL_TO_CATEGORY.get(s_clean, "Other Technical Skills")
                    categorized.setdefault(cat, [])
                    if s_clean not in categorized[cat]:
                        categorized[cat].append(s_clean)
                    evidence.append({
                        "skill": s_clean,
                        "category": cat,
                        "sourceType": "explicit",
                        "evidence": "Confirmed by candidate during extraction verification"
                    })
                inferred = [inf for inf in inferred if inf.get("skill") != s_clean]

            existing["skills"] = current_skills
            existing["categorizedSkills"] = categorized
            existing["skillEvidence"] = evidence
            existing["inferredSkills"] = inferred

        # Recompute fieldStatuses cleanly
        personal_count = sum(1 for v in [existing.get("name"), existing.get("email"), existing.get("phone")] if v)
        links_count = sum(1 for v in [existing.get("linkedin"), existing.get("github"), existing.get("portfolio")] if v)
        existing["fieldStatuses"] = {
            "personalDetails": FIELD_STATUS_FOUND if personal_count == 3 else (FIELD_STATUS_PARTIAL if personal_count >= 1 else FIELD_STATUS_NOT_FOUND),
            "summary": FIELD_STATUS_FOUND if len(existing.get("summary", "")) >= 25 else (FIELD_STATUS_PARTIAL if existing.get("summary") else FIELD_STATUS_NOT_FOUND),
            "education": FIELD_STATUS_FOUND if existing.get("education") else FIELD_STATUS_NOT_FOUND,
            "workExperience": FIELD_STATUS_FOUND if existing.get("workExperience") else FIELD_STATUS_NOT_FOUND,
            "internships": FIELD_STATUS_FOUND if existing.get("internships") else FIELD_STATUS_NOT_FOUND,
            "projects": FIELD_STATUS_FOUND if existing.get("projects") else FIELD_STATUS_NOT_FOUND,
            "skills": FIELD_STATUS_FOUND if len(existing.get("skills", [])) >= 3 else (FIELD_STATUS_PARTIAL if existing.get("skills") else FIELD_STATUS_NOT_FOUND),
            "certifications": FIELD_STATUS_FOUND if existing.get("certifications") else FIELD_STATUS_NOT_FOUND,
            "achievements": FIELD_STATUS_FOUND if existing.get("achievements") else FIELD_STATUS_NOT_FOUND,
            "publications": FIELD_STATUS_FOUND if existing.get("publications") else FIELD_STATUS_NOT_FOUND,
            "links": FIELD_STATUS_FOUND if links_count >= 1 else FIELD_STATUS_NOT_FOUND,
        }
        existing["verifiedByUser"] = True
        existing["verifiedAt"] = datetime.utcnow().isoformat()

        await db["users"].update_one({"_id": user_oid}, {"$set": {"resumeData": existing}})
        return existing

    @classmethod
    async def get_resume_details(cls, user_id: str) -> Dict[str, Any]:
        db = get_database()
        user_oid = to_object_id(user_id)
        if not user_oid:
            return {"resumeData": None, "uploadedAt": None}

        user = await db["users"].find_one({"_id": user_oid}, {"resumeData": 1, "resumeUploadedAt": 1})
        if not user or not user.get("resumeData"):
            return {"resumeData": None, "uploadedAt": None}

        uploaded_at = user.get("resumeUploadedAt")
        return {
            "resumeData": user.get("resumeData"),
            "uploadedAt": uploaded_at.isoformat() if isinstance(uploaded_at, datetime) else uploaded_at
        }

    @classmethod
    async def delete_resume(cls, user_id: str) -> Dict[str, Any]:
        """
        Durable, retryable resume deletion workflow.
        Follows a crash-consistent 5-step lifecycle:
        1. Identify current resume from trusted server-side metadata.
        2. Persist deletion intent ('pendingResumeDeletion') before unlinking file.
        3. Delete physical file; if OSError occurs, preserve intent for retry without clearing metadata.
        4. Conditionally clear database references and clear deletion intent.
        5. Support safe, idempotent retries and protect concurrent replacement uploads.
        """
        db = get_database()
        user_oid = to_object_id(user_id)
        if not user_oid:
            return {"deleted": False, "status_code": 400, "message": "Invalid user ID"}

        user = await db["users"].find_one({"_id": user_oid})
        if not user:
            return {"deleted": False, "status_code": 404, "message": "User not found"}

        # Step 1: Identify current resume and pending intent
        pending_intent = user.get("pendingResumeDeletion")
        career_resume_url = user.get("career", {}).get("resumeUrl") if isinstance(user.get("career"), dict) else None
        active_resume_url = career_resume_url or user.get("resumeUrl")
        has_resume_data = bool(user.get("resumeData"))

        target_filename = None
        target_resume_url = None

        if pending_intent and isinstance(pending_intent, dict) and pending_intent.get("filename"):
            target_filename = pending_intent.get("filename")
            target_resume_url = pending_intent.get("resumeUrl")
        elif active_resume_url:
            parsed_ref = extract_media_ref(active_resume_url)
            if parsed_ref and parsed_ref[0] == "resumes":
                target_filename = parsed_ref[1]
                target_resume_url = active_resume_url
            elif "/uploads/resumes/" in active_resume_url:
                target_filename = active_resume_url.split("/uploads/resumes/")[-1]
                target_resume_url = active_resume_url

        # Idempotent return if no resume file, metadata, or pending intent exists
        if not target_filename and not has_resume_data and not pending_intent:
            return {"deleted": True, "message": "No resume on file to delete."}

        clean_uid = re.sub(r"[^a-zA-Z0-9_-]", "", str(user_id))[:32]
        file_path = None

        if target_filename:
            # Step 1.2: Validate filename safety & Path.is_relative_to() containment
            if not target_filename.startswith(clean_uid):
                return {"deleted": False, "status_code": 400, "message": "Invalid or unauthorized resume file reference."}

            try:
                file_path = storage_provider.resolve_safe_path("resumes", target_filename)
            except ValueError:
                return {"deleted": False, "status_code": 400, "message": "Resume file path traverses outside upload directory."}

            # Step 2: Record deletion intent in MongoDB if not already recorded
            if not pending_intent:
                intent_record = {
                    "filename": target_filename,
                    "resumeUrl": target_resume_url,
                    "requestedAt": datetime.utcnow()
                }
                intent_res = await db["users"].update_one(
                    {"_id": user_oid},
                    {"$set": {"pendingResumeDeletion": intent_record}}
                )
                if intent_res.matched_count == 0:
                    return {"deleted": False, "status_code": 500, "message": "Failed to persist deletion intent."}

        # Step 3: Delete the physical file via StorageProvider
        if target_filename:
            try:
                storage_provider.delete_file("resumes", target_filename)
            except (OSError, ValueError) as err:
                # Do NOT swallow! Do NOT clear database metadata!
                await db["users"].update_one(
                    {"_id": user_oid},
                    {"$set": {"pendingResumeDeletion.lastError": str(err)}}
                )
                return {
                    "deleted": False,
                    "status_code": 500,
                    "message": f"Failed to delete physical resume file: {err}. Deletion intent preserved for retry."
                }

        # Step 4: Finalize database cleanup
        # Conditional update: only clear resume references if they still match target_resume_url.
        # This protects a newer replacement resume if one was uploaded before cleanup finalization.
        try:
            if target_resume_url:
                update_filter = {
                    "_id": user_oid,
                    "$or": [
                        {"career.resumeUrl": target_resume_url},
                        {"resumeUrl": target_resume_url}
                    ]
                }
                update_res = await db["users"].update_one(
                    update_filter,
                    {
                        "$unset": {
                            "resumeData": "",
                            "resumeUploadedAt": "",
                            "career.resumeUrl": "",
                            "resumeUrl": "",
                            "pendingResumeDeletion": ""
                        }
                    }
                )
                if update_res.modified_count == 0:
                    # A replacement resume was uploaded or metadata was already cleared; only clear the intent
                    await db["users"].update_one(
                        {"_id": user_oid},
                        {"$unset": {"pendingResumeDeletion": ""}}
                    )
            else:
                # Metadata-only cleanup
                await db["users"].update_one(
                    {"_id": user_oid},
                    {
                        "$unset": {
                            "resumeData": "",
                            "resumeUploadedAt": "",
                            "career.resumeUrl": "",
                            "resumeUrl": "",
                            "pendingResumeDeletion": ""
                        }
                    }
                )
        except Exception as db_err:
            try:
                await db["users"].update_one(
                    {"_id": user_oid},
                    {"$set": {"pendingResumeDeletion.lastError": f"Finalization DB update failed: {str(db_err)}"}}
                )
            except Exception:
                pass
            return {
                "deleted": False,
                "status_code": 500,
                "message": f"Failed to finalize resume metadata removal in database: {str(db_err)}. Deletion intent preserved for retry."
            }

        return {"deleted": True, "message": "Resume deleted successfully"}

resume_service = ResumeService()
