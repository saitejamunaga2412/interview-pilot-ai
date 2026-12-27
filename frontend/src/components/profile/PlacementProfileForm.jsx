import React from "react";
import TagInput from "./TagInput";

function PlacementProfileForm({ placementData, onChange, errors }) {
  const handleFieldChange = (field, val) => {
    onChange(field, val);
  };

  return (
    <div className="space-y-4">
      <h3 className="text-sm font-bold text-text-primary uppercase tracking-wider mb-4 border-b border-border pb-2">
        Placement Profile
      </h3>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Target Year input */}
        <div>
          <label className="block text-xs font-semibold text-text-secondary uppercase tracking-wider mb-1.5">
            Target Placement Year
          </label>
          <input
            type="number"
            value={placementData?.targetYear || ""}
            onChange={(e) => handleFieldChange("targetYear", e.target.value)}
            placeholder="e.g. 2025"
            className={`w-full border rounded-xl px-4 py-2.5 text-sm bg-surface text-text-primary placeholder:text-text-muted focus:outline-none transition ${
              errors.placementTargetYear
                ? "border-rose-500 focus:border-rose-500 bg-rose-500/5"
                : "border-border focus:border-primary-500"
            }`}
          />
          {errors.placementTargetYear && (
            <p className="text-xs text-rose-600 dark:text-rose-400 font-medium mt-1">{errors.placementTargetYear}</p>
          )}
        </div>

        {/* Current Semester input */}
        <div>
          <label className="block text-xs font-semibold text-text-secondary uppercase tracking-wider mb-1.5">
            Current Semester
          </label>
          <input
            type="number"
            value={placementData?.currentSemester || ""}
            onChange={(e) => handleFieldChange("currentSemester", e.target.value)}
            placeholder="e.g. 7"
            className={`w-full border rounded-xl px-4 py-2.5 text-sm bg-surface text-text-primary placeholder:text-text-muted focus:outline-none transition ${
              errors.currentSemester
                ? "border-rose-500 focus:border-rose-500 bg-rose-500/5"
                : "border-border focus:border-primary-500"
            }`}
          />
          {errors.currentSemester && (
            <p className="text-xs text-rose-600 dark:text-rose-400 font-medium mt-1">{errors.currentSemester}</p>
          )}
        </div>

        {/* Dream Companies */}
        <div className="md:col-span-2">
          <TagInput
            label="Dream Companies"
            tags={placementData?.dreamCompanies}
            onChange={(val) => handleFieldChange("dreamCompanies", val)}
            placeholder="Netflix, Amazon, Stripe, Coinbase"
            error={errors.dreamCompanies}
          />
        </div>

        {/* Interested Domains */}
        <div className="md:col-span-2">
          <TagInput
            label="Interested Domains"
            tags={placementData?.interestedDomains}
            onChange={(val) => handleFieldChange("interestedDomains", val)}
            placeholder="Frontend, Systems Engineering, Cybersecurity, AI/ML"
            error={errors.interestedDomains}
          />
        </div>
      </div>
    </div>
  );
}

export default PlacementProfileForm;