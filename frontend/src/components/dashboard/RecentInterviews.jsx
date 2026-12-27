import { Link } from "react-router-dom";

function RecentInterviews({ interviews = [] }) {
  if (!interviews.length) {
    return (
      <div className="bg-surface border border-border rounded-xl shadow-sm p-6 text-center text-text-primary">
        <h2 className="text-xl font-semibold mb-2">Recent Interviews</h2>
        <p className="text-text-muted">No interviews found.</p>

        <Link
          to="/interview"
          className="inline-block mt-4 px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 font-medium text-sm"
        >
          Start Interview
        </Link>
      </div>
    );
  }

  return (
    <div className="bg-surface border border-border rounded-xl shadow-sm p-6 text-text-primary">
      <div className="flex justify-between items-center mb-5">
        <h2 className="text-xl font-semibold">Recent Interviews</h2>

        <Link
          to="/history"
          className="text-primary-600 dark:text-primary-400 hover:underline text-sm font-medium"
        >
          View All
        </Link>
      </div>

      <div className="space-y-4">
        {(interviews ?? []).slice(0, 5).map((item, index) => (
          <div
            key={item?._id || index}
            className="flex justify-between items-center border border-border bg-surface-2 rounded-lg p-4"
          >
            <div>
              <h3 className="font-semibold text-text-primary">
                {item?.role || "Interview"}
              </h3>

              <p className="text-sm text-text-secondary">
                {item?.level || "N/A"}
              </p>
            </div>

            <div className="text-right">
              <p className="font-semibold text-text-primary">
                {item?.score ?? 0}%
              </p>

              <p className="text-xs text-text-muted">
                {item?.createdAt
                  ? new Date(item.createdAt).toLocaleDateString()
                  : "-"}
              </p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export default RecentInterviews;