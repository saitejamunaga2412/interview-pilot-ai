import { Link } from "react-router-dom";

function ProfileSummary({ profile = {} }) {
  const completion = profile.completion || 0;

  return (
    <div className="bg-surface border border-border rounded-xl shadow-sm p-6 text-text-primary">
      <div className="flex justify-between items-center mb-4">
        <h2 className="text-xl font-semibold text-text-primary">Profile Summary</h2>

        <Link
          to="/profile"
          className="text-primary-600 dark:text-primary-400 hover:underline text-sm font-medium"
        >
          Edit Profile
        </Link>
      </div>

      <div className="mb-5">
        <div className="flex justify-between mb-2 text-sm text-text-secondary">
          <span>Profile Completion</span>
          <span className="font-semibold text-text-primary">{completion}%</span>
        </div>

        <div className="w-full bg-surface-2 rounded-full h-3 border border-border overflow-hidden">
          <div
            className="bg-emerald-600 dark:bg-emerald-500 h-3 rounded-full"
            style={{ width: `${completion}%` }}
          />
        </div>
      </div>

      <div className="space-y-3 text-sm text-text-secondary">
        <div>
          <span className="font-semibold text-text-primary">Career Goal:</span>{" "}
          {profile.careerGoal || "Not specified"}
        </div>

        <div>
          <span className="font-semibold text-text-primary">Skills:</span>{" "}
          {profile.skills?.length || 0}
        </div>

        <div>
          <span className="font-semibold text-text-primary">Resume:</span>{" "}
          {profile.resumeUploaded ? "Uploaded" : "Not Uploaded"}
        </div>

        <div>
          <span className="font-semibold text-text-primary">LinkedIn:</span>{" "}
          {profile.linkedinUrl ? "Added" : "Not Added"}
        </div>
      </div>
    </div>
  );
}

export default ProfileSummary;