import { useEffect, useState } from "react";
import { getTasks } from "../services/api";

export default function TasksPage() {
  const [hoveredCard, setHoveredCard] = useState(null);
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);

  const categories = [
    "Technicians",
    "Vehicles",
    "IT",
    "Professional",
    "Personalised Services",
    "Printing",
    "House",
    "Beauty & Event",
    "Other",
  ];

  useEffect(() => {
    async function fetchTasks() {
      try {
        const data = await getTasks();
        setTasks(data);
      } catch (error) {
        alert("Failed to load tasks");
      } finally {
        setLoading(false);
      }
    }

    fetchTasks();
  }, []);

  return (
    <div style={styles.page}>
      <div style={styles.container}>
        <aside style={styles.sidebar}>
          <div style={styles.searchBox}>
            <input
              type="text"
              placeholder="Search for jobs..."
              style={styles.searchInput}
            />
            <button style={styles.searchBtn}>Search</button>
          </div>

          <div style={styles.filterList}>
            {categories.map((category, index) => (
              <button key={index} style={styles.filterBtn}>
                {category}
                <span>▾</span>
              </button>
            ))}
          </div>

          <button style={styles.resetBtn}>Reset All</button>

          <div style={styles.adBox}>
            <h4 style={styles.adTitle}>Advertise Here</h4>
            <p style={styles.adText}>Space available for your advertisements</p>
            <button style={styles.learnBtn}>Learn More</button>
          </div>
        </aside>

        <main style={styles.mainContent}>
          <div style={styles.topBar}>
            <div>
              <h2 style={styles.heading}>Available Tasks</h2>
              <p style={styles.subHeading}>
                {loading ? "Loading..." : `${tasks.length} jobs found`}
              </p>
            </div>

            <select style={styles.sortSelect}>
              <option>Newest</option>
              <option>Oldest</option>
            </select>
          </div>

          {loading ? (
            <p>Loading tasks...</p>
          ) : (
            <div style={styles.grid}>
              {tasks.map((task) => (
                <div
                  key={task._id}
                  style={{
                    ...styles.card,
                    ...(hoveredCard === task._id ? styles.cardHover : {}),
                  }}
                  onMouseEnter={() => setHoveredCard(task._id)}
                  onMouseLeave={() => setHoveredCard(null)}
                >
                  <img
                    src="https://images.unsplash.com/photo-1504307651254-35680f356dfd?auto=format&fit=crop&w=800&q=80"
                    alt={task.title}
                    style={styles.cardImage}
                  />

                  <div style={styles.cardBody}>
                    <div style={styles.badgeRow}>
                      <span
                        style={{
                          ...styles.urgencyBadge,
                          backgroundColor:
                            task.urgency === "High"
                              ? "#fee2e2"
                              : task.urgency === "Medium"
                              ? "#fef3c7"
                              : "#dcfce7",
                          color:
                            task.urgency === "High"
                              ? "#dc2626"
                              : task.urgency === "Medium"
                              ? "#d97706"
                              : "#15803d",
                        }}
                      >
                        {task.urgency}
                      </span>
                    </div>

                    <h3 style={styles.cardTitle}>{task.title}</h3>
                    <p style={styles.budget}>Rs. {task.budget}</p>
                    <p style={styles.meta}>{task.category}</p>
                    <p style={styles.meta}>
                      {task.town}, {task.district}
                    </p>

                    <button style={styles.applyBtn}>Apply Now</button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </main>
      </div>
    </div>
  );
}

const styles = {
  page: {
    minHeight: "calc(100vh - 72px)",
    backgroundColor: "#f8fafc",
    padding: "28px",
  },
  container: {
    display: "grid",
    gridTemplateColumns: "280px 1fr",
    gap: "24px",
    alignItems: "start",
  },
  sidebar: {
    backgroundColor: "#ffffff",
    borderRadius: "18px",
    padding: "18px",
    boxShadow: "0 8px 24px rgba(0,0,0,0.06)",
    position: "sticky",
    top: "90px",
  },
  searchBox: {
    display: "flex",
    flexDirection: "column",
    gap: "12px",
    marginBottom: "18px",
  },
  searchInput: {
    padding: "12px 14px",
    borderRadius: "10px",
    border: "1px solid #cbd5e1",
    fontSize: "14px",
    outline: "none",
  },
  searchBtn: {
    padding: "12px",
    borderRadius: "10px",
    border: "none",
    background: "linear-gradient(135deg, #2E8A99 0%, #1F6E8C 100%)",
    color: "#fff",
    fontWeight: "700",
    cursor: "pointer",
  },
  filterList: {
    display: "flex",
    flexDirection: "column",
    gap: "10px",
  },
  filterBtn: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    padding: "12px 14px",
    borderRadius: "10px",
    border: "1px solid #e2e8f0",
    backgroundColor: "#f8fafc",
    color: "#334155",
    fontSize: "14px",
    cursor: "pointer",
  },
  resetBtn: {
    marginTop: "16px",
    width: "100%",
    padding: "12px",
    borderRadius: "10px",
    border: "none",
    backgroundColor: "#16a34a",
    color: "#fff",
    fontWeight: "700",
    cursor: "pointer",
  },
  adBox: {
    marginTop: "20px",
    backgroundColor: "#f8fafc",
    borderRadius: "14px",
    padding: "18px",
    border: "1px dashed #cbd5e1",
    textAlign: "center",
  },
  adTitle: {
    margin: "0 0 8px 0",
    color: "#1e293b",
  },
  adText: {
    margin: "0 0 14px 0",
    fontSize: "14px",
    color: "#64748b",
    lineHeight: 1.5,
  },
  learnBtn: {
    padding: "10px 16px",
    borderRadius: "10px",
    border: "none",
    backgroundColor: "#1F6E8C",
    color: "#fff",
    cursor: "pointer",
    fontWeight: "600",
  },
  mainContent: {
    backgroundColor: "#ffffff",
    borderRadius: "18px",
    padding: "22px",
    boxShadow: "0 8px 24px rgba(0,0,0,0.06)",
  },
  topBar: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    marginBottom: "24px",
    gap: "16px",
  },
  heading: {
    margin: 0,
    color: "#1e293b",
    fontSize: "28px",
  },
  subHeading: {
    margin: "6px 0 0 0",
    color: "#64748b",
    fontSize: "14px",
  },
  sortSelect: {
    padding: "12px 14px",
    borderRadius: "10px",
    border: "1px solid #cbd5e1",
    outline: "none",
    fontSize: "14px",
    backgroundColor: "#fff",
  },
  grid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
    gap: "20px",
  },
  card: {
    backgroundColor: "#ffffff",
    borderRadius: "16px",
    overflow: "hidden",
    boxShadow: "0 6px 20px rgba(0,0,0,0.08)",
    border: "1px solid #e2e8f0",
    transition: "all 0.25s ease",
    cursor: "pointer",
  },
  cardHover: {
    transform: "translateY(-6px)",
    boxShadow: "0 12px 28px rgba(0,0,0,0.14)",
  },
  cardImage: {
    width: "100%",
    height: "160px",
    objectFit: "cover",
  },
  cardBody: {
    padding: "16px",
  },
  badgeRow: {
    display: "flex",
    justifyContent: "flex-end",
    marginBottom: "8px",
  },
  urgencyBadge: {
    padding: "5px 10px",
    borderRadius: "999px",
    fontSize: "12px",
    fontWeight: "700",
  },
  cardTitle: {
    margin: "0 0 8px 0",
    color: "#0f172a",
    fontSize: "18px",
    lineHeight: 1.35,
  },
  budget: {
    margin: "0 0 8px 0",
    fontWeight: "800",
    color: "#1F6E8C",
    fontSize: "17px",
  },
  meta: {
    margin: "0 0 6px 0",
    color: "#475569",
    fontSize: "14px",
  },
  applyBtn: {
    width: "100%",
    padding: "12px",
    borderRadius: "10px",
    border: "none",
    background: "linear-gradient(135deg, #2E8A99 0%, #1F6E8C 100%)",
    color: "#fff",
    fontWeight: "700",
    cursor: "pointer",
  },
};