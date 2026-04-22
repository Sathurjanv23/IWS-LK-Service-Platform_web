import { useMemo, useState } from "react";

export default function MyJobs() {
  const [activeTab, setActiveTab] = useState("posted");
  const user = JSON.parse(localStorage.getItem("user") || "null");

  const postedJobs = useMemo(
    () => [
      {
        id: 1,
        title: "Fix kitchen water leak",
        budget: "Rs. 5,000",
        description: "Need a plumber to repair leaking kitchen pipe.",
        status: "Open",
        location: "Panadura, Colombo",
        category: "Plumbing",
      },
      {
        id: 2,
        title: "Paint living room walls",
        budget: "Rs. 18,000",
        description: "Need house painting for a small living room area.",
        status: "Pending",
        location: "Kalutara, Sri Lanka",
        category: "House Painting",
      },
    ],
    []
  );

  const appliedJobs = useMemo(
    () => [
      {
        id: 3,
        title: "Garden cleaning work",
        budget: "Rs. 10,000",
        description: "Need assistance for garden cleaning and waste removal.",
        status: "Applied",
        location: "Gampaha, Sri Lanka",
        category: "Cleaning",
      },
      {
        id: 4,
        title: "Install ceiling fan",
        budget: "Rs. 4,500",
        description: "Need an electrician to install a new ceiling fan.",
        status: "Accepted",
        location: "Moratuwa, Colombo",
        category: "Electrical",
      },
    ],
    []
  );

  const completedJobs = useMemo(
    () => [
      {
        id: 5,
        title: "Bathroom tile fixing",
        budget: "Rs. 12,000",
        description: "Tile repair work completed successfully.",
        status: "Completed",
        location: "Kegalle, Sri Lanka",
        category: "Masonry",
      },
    ],
    []
  );

  const currentJobs =
    activeTab === "posted"
      ? postedJobs
      : activeTab === "applied"
      ? appliedJobs
      : completedJobs;

  return (
    <div style={styles.page}>
      <div style={styles.container}>
        <aside style={styles.sidebar}>
          <div style={styles.profileCard}>
            <div style={styles.avatar}></div>
            <h3 style={styles.userName}>
              {user ? `${user.first_name} ${user.last_name}` : "User"}
            </h3>
            <p style={styles.userRole}>{user?.role || "Member"}</p>
          </div>

          <h3 style={styles.sideTitle}>My Jobs</h3>

          <button
            style={activeTab === "posted" ? styles.activeBtn : styles.sideBtn}
            onClick={() => setActiveTab("posted")}
          >
            Posted by Me
          </button>

          <button
            style={activeTab === "applied" ? styles.activeBtn : styles.sideBtn}
            onClick={() => setActiveTab("applied")}
          >
            Applied by Me
          </button>

          <button
            style={activeTab === "completed" ? styles.activeBtn : styles.sideBtn}
            onClick={() => setActiveTab("completed")}
          >
            Completed
          </button>

          <div style={styles.summaryBox}>
            <p style={styles.summaryTitle}>Quick Summary</p>
            <div style={styles.summaryItem}>
              <span>Posted</span>
              <strong>{postedJobs.length}</strong>
            </div>
            <div style={styles.summaryItem}>
              <span>Applied</span>
              <strong>{appliedJobs.length}</strong>
            </div>
            <div style={styles.summaryItem}>
              <span>Completed</span>
              <strong>{completedJobs.length}</strong>
            </div>
          </div>
        </aside>

        <main style={styles.content}>
          <div style={styles.headerRow}>
            <div>
              <h2 style={styles.heading}>
                {activeTab === "posted"
                  ? "Posted by Me"
                  : activeTab === "applied"
                  ? "Applied by Me"
                  : "Completed Jobs"}
              </h2>
              <p style={styles.subText}>
                {currentJobs.length} job{currentJobs.length !== 1 ? "s" : ""} available
              </p>
            </div>

            <select style={styles.filterSelect}>
              <option>Newest First</option>
              <option>Oldest First</option>
              <option>Highest Budget</option>
            </select>
          </div>

          <div style={styles.list}>
            {currentJobs.map((job) => (
              <div key={job.id} style={styles.card}>
                <div style={styles.iconBox}></div>

                <div style={styles.cardBody}>
                  <div style={styles.topLine}>
                    <h3 style={styles.title}>{job.title}</h3>
                    <span
                      style={{
                        ...styles.statusBadge,
                        backgroundColor:
                          job.status === "Completed"
                            ? "#dcfce7"
                            : job.status === "Accepted"
                            ? "#dbeafe"
                            : job.status === "Applied"
                            ? "#fef3c7"
                            : job.status === "Pending"
                            ? "#fee2e2"
                            : "#e2e8f0",
                        color:
                          job.status === "Completed"
                            ? "#166534"
                            : job.status === "Accepted"
                            ? "#1d4ed8"
                            : job.status === "Applied"
                            ? "#b45309"
                            : job.status === "Pending"
                            ? "#b91c1c"
                            : "#334155",
                      }}
                    >
                      {job.status}
                    </span>
                  </div>

                  <p style={styles.budget}>{job.budget}</p>
                  <p style={styles.desc}>{job.description}</p>

                  <div style={styles.metaRow}>
                    <span style={styles.metaText}>{job.category}</span>
                    <span style={styles.metaDot}>•</span>
                    <span style={styles.metaText}>{job.location}</span>
                  </div>

                  <div style={styles.buttonRow}>
                    <button style={styles.viewBtn}>View Details</button>
                    <button style={styles.secondaryBtn}>More</button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </main>
      </div>
    </div>
  );
}

const styles = {
  page: {
    minHeight: "calc(100vh - 72px)",
    backgroundColor: "#f8fafc",
    padding: "30px",
  },
  container: {
    display: "grid",
    gridTemplateColumns: "280px 1fr",
    gap: "24px",
  },
  sidebar: {
    backgroundColor: "#ffffff",
    borderRadius: "18px",
    padding: "20px",
    boxShadow: "0 8px 24px rgba(0,0,0,0.06)",
  },
  profileCard: {
    textAlign: "center",
    paddingBottom: "18px",
    marginBottom: "18px",
    borderBottom: "1px solid #e2e8f0",
  },
  avatar: {
    width: "82px",
    height: "82px",
    borderRadius: "50%",
    backgroundColor: "#38bdf8",
    margin: "0 auto 12px auto",
  },
  userName: {
    margin: "0 0 6px 0",
    color: "#0f172a",
  },
  userRole: {
    margin: 0,
    fontSize: "14px",
    color: "#64748b",
  },
  sideTitle: {
    marginBottom: "14px",
    color: "#0f172a",
  },
  sideBtn: {
    width: "100%",
    padding: "11px",
    marginBottom: "10px",
    border: "none",
    borderRadius: "10px",
    backgroundColor: "#e2e8f0",
    cursor: "pointer",
    fontWeight: "600",
  },
  activeBtn: {
    width: "100%",
    padding: "11px",
    marginBottom: "10px",
    border: "none",
    borderRadius: "10px",
    backgroundColor: "#1F6E8C",
    color: "#fff",
    cursor: "pointer",
    fontWeight: "700",
  },
  summaryBox: {
    marginTop: "20px",
    backgroundColor: "#f8fafc",
    borderRadius: "14px",
    padding: "14px",
    border: "1px solid #e2e8f0",
  },
  summaryTitle: {
    margin: "0 0 10px 0",
    fontWeight: "700",
    color: "#1e293b",
  },
  summaryItem: {
    display: "flex",
    justifyContent: "space-between",
    marginBottom: "8px",
    fontSize: "14px",
    color: "#475569",
  },
  content: {
    backgroundColor: "#ffffff",
    borderRadius: "18px",
    padding: "24px",
    boxShadow: "0 8px 24px rgba(0,0,0,0.06)",
  },
  headerRow: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    gap: "16px",
    marginBottom: "22px",
  },
  heading: {
    margin: 0,
    color: "#0f172a",
    fontSize: "28px",
  },
  subText: {
    margin: "6px 0 0 0",
    fontSize: "14px",
    color: "#64748b",
  },
  filterSelect: {
    padding: "11px 14px",
    borderRadius: "10px",
    border: "1px solid #cbd5e1",
    backgroundColor: "#fff",
    fontSize: "14px",
  },
  list: {
    display: "flex",
    flexDirection: "column",
    gap: "18px",
  },
  card: {
    display: "flex",
    gap: "16px",
    alignItems: "flex-start",
    padding: "18px",
    borderRadius: "16px",
    backgroundColor: "#f8fbfd",
    border: "1px solid #e2e8f0",
    boxShadow: "0 4px 12px rgba(0,0,0,0.04)",
  },
  iconBox: {
    width: "58px",
    height: "58px",
    borderRadius: "12px",
    backgroundColor: "#bae6fd",
    flexShrink: 0,
  },
  cardBody: {
    flex: 1,
  },
  topLine: {
    display: "flex",
    justifyContent: "space-between",
    gap: "16px",
    alignItems: "center",
    marginBottom: "6px",
  },
  title: {
    margin: 0,
    fontSize: "19px",
    color: "#0f172a",
  },
  statusBadge: {
    padding: "6px 10px",
    borderRadius: "999px",
    fontSize: "12px",
    fontWeight: "700",
    whiteSpace: "nowrap",
  },
  budget: {
    margin: "0 0 8px 0",
    color: "#1F6E8C",
    fontWeight: "800",
    fontSize: "16px",
  },
  desc: {
    margin: "0 0 10px 0",
    color: "#475569",
    lineHeight: 1.6,
    fontSize: "14px",
  },
  metaRow: {
    display: "flex",
    alignItems: "center",
    gap: "8px",
    marginBottom: "14px",
    flexWrap: "wrap",
  },
  metaText: {
    fontSize: "13px",
    color: "#64748b",
  },
  metaDot: {
    color: "#94a3b8",
  },
  buttonRow: {
    display: "flex",
    gap: "10px",
  },
  viewBtn: {
    padding: "10px 14px",
    border: "none",
    borderRadius: "10px",
    background: "linear-gradient(135deg, #2E8A99 0%, #1F6E8C 100%)",
    color: "#fff",
    fontWeight: "700",
    cursor: "pointer",
  },
  secondaryBtn: {
    padding: "10px 14px",
    border: "1px solid #cbd5e1",
    borderRadius: "10px",
    backgroundColor: "#fff",
    color: "#334155",
    fontWeight: "600",
    cursor: "pointer",
  },
};