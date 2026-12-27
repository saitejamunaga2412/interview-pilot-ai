import os
from pathlib import Path
from typing import Dict, Any, Optional
from core.database import get_database, to_object_id, serialize_doc
from core.config import settings
from core.storage import (
    storage_provider,
    collect_user_media_refs,
    verify_user_owns_media_ref,
)

USER_SCOPED_COLLECTIONS = [
    "interviewsessions",
    "results",
    "placementsimulations",
    "mistakes",
    "mistakenotebooks",
    "careermemories",
    "aiprofiles",
    "ailearningmemories",
    "assessmentattempts",
    "bookmarks",
    "codingprogresses",
    "companyprogresses",
    "learningprogresses",
    "revisionitems",
    "skillgraphs",
    "submissions",
    "topicprogresses",
    "usernotes",
    "usertargets",
    "notifications",
    "resumeanalyses",
    "projects"
]

def calculate_profile_completion(user: Dict[str, Any]) -> int:
    score = 0
    if user.get("name"): score += 10
    if user.get("email"): score += 10
    if user.get("phoneNumber"): score += 10
    academic = user.get("academic") or {}
    if academic.get("college"): score += 15
    if academic.get("branch") or academic.get("degree"): score += 10
    career = user.get("career") or {}
    if career.get("targetRole"): score += 15
    if career.get("targetCompanies"): score += 10
    skills = career.get("skills") or user.get("placementProfile", {}).get("skills") or user.get("skills") or (user.get("resumeData") or {}).get("skills")
    if skills: score += 10
    if career.get("resumeUrl") or user.get("resumeData") or user.get("resumeUrl"): score += 10
    return min(100, score)

class ProfileService:
    @classmethod
    async def get_profile(cls, user_id: str) -> Dict[str, Any]:
        db = get_database()
        user_oid = to_object_id(user_id)
        if not user_oid:
            raise ValueError("Invalid user ID")

        user = await db["users"].find_one({"_id": user_oid})
        if not user:
            raise ValueError("User not found")

        user_data = serialize_doc(user)
        user_data["completionPercentage"] = calculate_profile_completion(user)
        return user_data

    @classmethod
    async def update_profile(
        cls,
        user_id: str,
        payload: Dict[str, Any],
        *,
        allow_media_fields: bool = False,
    ) -> Dict[str, Any]:
        db = get_database()
        user_oid = to_object_id(user_id)
        if not user_oid:
            raise ValueError("Invalid user ID")

        if not allow_media_fields:
            career_payload = payload.get("career")
            if (
                "profilePhoto" in payload
                or "resumeUrl" in payload
                or "mediaAssets" in payload
                or (isinstance(career_payload, dict) and "resumeUrl" in career_payload)
            ):
                raise ValueError(
                    "Direct modification of profilePhoto, resumeUrl, or mediaAssets is forbidden. Use dedicated upload endpoints."
                )

        set_fields = {}
        if "email" in payload and payload["email"] is not None:
            new_email = str(payload["email"]).strip().lower()
            import re
            if not re.match(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$", new_email):
                raise ValueError("Invalid email format.")
            existing = await db["users"].find_one({"email": new_email, "_id": {"$ne": user_oid}})
            if existing:
                raise ValueError("Email address is already in use by another account.")
            set_fields["email"] = new_email

        top_level = ["name", "phoneNumber", "dateOfBirth", "gender", "onboardingCompleted"]
        if allow_media_fields:
            top_level.extend(["profilePhoto", "resumeUrl"])
        for f in top_level:
            if f in payload:
                set_fields[f] = payload[f]

        nested = ["academic", "career", "placementProfile", "learningPreferences", "settings"]
        for n in nested:
            if n in payload and isinstance(payload[n], dict):
                for sub_k, sub_v in payload[n].items():
                    if not allow_media_fields and n == "career" and sub_k == "resumeUrl":
                        continue
                    set_fields[f"{n}.{sub_k}"] = sub_v

        add_media_asset = payload.get("_mediaAssetRecord") if allow_media_fields else None

        # Ensure skills are synchronized across placementProfile and career
        if "skills" in payload:
            set_fields["career.skills"] = payload["skills"]
            set_fields["placementProfile.skills"] = payload["skills"]
        elif "placementProfile" in payload and "skills" in payload["placementProfile"]:
            set_fields["career.skills"] = payload["placementProfile"]["skills"]
        elif "career" in payload and "skills" in payload["career"]:
            set_fields["placementProfile.skills"] = payload["career"]["skills"]

        update_doc: Dict[str, Any] = {}
        if set_fields:
            update_doc["$set"] = set_fields
        if isinstance(add_media_asset, dict):
            update_doc["$push"] = {
                "mediaAssets": {
                    "$each": [add_media_asset],
                    "$slice": -20,
                }
            }
        if update_doc:
            await db["users"].update_one({"_id": user_oid}, update_doc)

        return await cls.get_profile(user_id)

    @classmethod
    async def delete_account(cls, user_id: str) -> Dict[str, Any]:
        db = get_database()
        user_oid = to_object_id(user_id)
        if not user_oid:
            raise ValueError("Invalid user ID")

        user = await db["users"].find_one({"_id": user_oid})
        if not user:
            # Idempotent: user and records already deleted
            return {"deleted": True, "deletedMediaCount": 0, "message": "Account already deleted or not found."}

        # 1. Capture and positively validate all owned media references before deleting records
        owned_refs = collect_user_media_refs(user)
        pending_entries = user.get("pendingAccountMediaDeletion")
        if isinstance(pending_entries, list):
            for entry in pending_entries:
                if isinstance(entry, dict):
                    cat = entry.get("category")
                    fname = entry.get("filename")
                    if isinstance(cat, str) and isinstance(fname, str) and verify_user_owns_media_ref(user, cat, fname):
                        owned_refs.add((cat, fname))

        sorted_refs = sorted(owned_refs)
        if sorted_refs:
            staged_records = [{"category": cat, "filename": fname, "status": "pending"} for cat, fname in sorted_refs]
            await db["users"].update_one(
                {"_id": user_oid},
                {"$set": {"pendingAccountMediaDeletion": staged_records}},
            )

        # 2. Delete only positively verified owned media via StorageProvider (idempotent if missing)
        deleted_count = 0
        remaining_records = []
        last_err = None
        for cat, fname in sorted_refs:
            if not verify_user_owns_media_ref(user, cat, fname):
                continue
            try:
                if storage_provider.delete_file(cat, fname):
                    deleted_count += 1
            except (OSError, ValueError) as exc:
                last_err = exc
                remaining_records.append({"category": cat, "filename": fname, "status": "failed", "error": str(exc)})

        if last_err is not None:
            await db["users"].update_one(
                {"_id": user_oid},
                {"$set": {"pendingAccountMediaDeletion": remaining_records}},
            )
            raise RuntimeError(f"Failed to delete all owned media files; retry tracking preserved: {last_err}")

        # 3. Cascade delete across all user-scoped collections
        for col_name in USER_SCOPED_COLLECTIONS:
            try:
                await db[col_name].delete_many({"$or": [{"userId": user_id}, {"user": user_oid}, {"userId": user_oid}]})
            except Exception:
                pass

        # 4. Delete user document itself
        await db["users"].delete_one({"_id": user_oid})

        return {
            "deleted": True,
            "deletedMediaCount": deleted_count,
            "message": "Account and all associated records deleted permanently.",
        }

profile_service = ProfileService()
