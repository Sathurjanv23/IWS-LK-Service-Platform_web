export default function Profile() {
  const user = JSON.parse(localStorage.getItem("user") || "null");

  return (
    <div style={styles.page}>
      <div style={styles.container}>
        <aside style={styles.sidebar}>
          <div style={styles.avatar}></div>

          <h3 style={styles.name}>
            {user ? `${user.first_name} ${user.last_name}` : "User"}
          </h3>

          <button style={styles.menuBtnActive}>Profile Information</button>
          <button style={styles.menuBtn}>My Jobs</button>

          <div style={styles.upgradeBox}>
            <p style={styles.upgradeText}>Upgrade to premium</p>

            <select style={styles.select}>
              <option>Basic package</option>
              <option>Pro package</option>
            </select>

            <button style={styles.upgradeBtn}>Upgrade</button>
          </div>
        </aside>

        <main style={styles.content}>
          <h2 style={styles.heading}>Profile Information</h2>

          <div style={styles.grid}>
            <div>
              <p style={styles.label}>First Name</p>
              <p style={styles.value}>{user?.first_name || "-"}</p>
            </div>

            <div>
              <p style={styles.label}>Last Name</p>
              <p style={styles.value}>{user?.last_name || "-"}</p>
            </div>

            <div>
              <p style={styles.label}>Phone Number</p>
              <p style={styles.value}>{user?.phone || "0712345678"}</p>
            </div>

            <div>
              <p style={styles.label}>Email Address</p>
              <p style={styles.value}>{user?.email || "-"}</p>
            </div>

            <div>
              <p style={styles.label}>Account Type</p>
              <p style={styles.value}>{user?.role || "-"}</p>
            </div>

            <div>
              <p style={styles.label}>Town</p>
              <p style={styles.value}>{user?.town || "Panadura"}</p>
            </div>
          </div>

          <div style={styles.btnRow}>
            <button style={styles.editBtn}>Edit</button>
            <button
              style={styles.logoutBtn}
              onClick={() => {
                localStorage.removeItem("token");
                localStorage.removeItem("user");
                window.location.href = "/login";
              }}
            >
              Logout
            </button>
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
    gridTemplateColumns: "260px 1fr",
    gap: "24px",
  },
  sidebar: {
    backgroundColor: "#ffffff",
    borderRadius: "18px",
    padding: "20px",
    boxShadow: "0 8px 24px rgba(0,0,0,0.06)",
    textAlign: "center",
  },
  avatar: {
    width: "100px",
    height: "100px",
    borderRadius: "50%",
    backgroundColor: "#38bdf8",
    margin: "0 auto 12px auto",
  },
  name: {
    marginBottom: "20px",
  },
  menuBtn: {
    width: "100%",
    padding: "10px",
    marginBottom: "8px",
    border: "none",
    borderRadius: "8px",
    backgroundColor: "#e2e8f0",
    cursor: "pointer",
  },
  menuBtnActive: {
    width: "100%",
    padding: "10px",
    marginBottom: "8px",
    border: "none",
    borderRadius: "8px",
    backgroundColor: "#1F6E8C",
    color: "#fff",
    cursor: "pointer",
  },
  upgradeBox: {
    marginTop: "20px",
  },
  upgradeText: {
    marginBottom: "8px",
  },
  select: {
    width: "100%",
    padding: "8px",
    marginBottom: "10px",
  },
  upgradeBtn: {
    width: "100%",
    padding: "10px",
    backgroundColor: "#1F6E8C",
    color: "#fff",
    border: "none",
    borderRadius: "8px",
  },
  content: {
    backgroundColor: "#ffffff",
    borderRadius: "18px",
    padding: "24px",
    boxShadow: "0 8px 24px rgba(0,0,0,0.06)",
  },
  heading: {
    marginBottom: "20px",
  },
  grid: {
    display: "grid",
    gridTemplateColumns: "1fr 1fr",
    gap: "20px",
  },
  label: {
    fontSize: "14px",
    color: "#64748b",
  },
  value: {
    fontSize: "16px",
    fontWeight: "600",
  },
  btnRow: {
    marginTop: "30px",
    display: "flex",
    gap: "10px",
  },
  editBtn: {
    padding: "10px 20px",
    backgroundColor: "#f59e0b",
    border: "none",
    borderRadius: "8px",
    color: "#fff",
  },
  logoutBtn: {
    padding: "10px 20px",
    backgroundColor: "#ef4444",
    border: "none",
    borderRadius: "8px",
    color: "#fff",
  },
};