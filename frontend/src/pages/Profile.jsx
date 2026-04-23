import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { getProfile, updateProfile } from "../services/api";

export default function Profile() {
  const navigate = useNavigate();

  const [user, setUser] = useState(null);
  const [editMode, setEditMode] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const [formData, setFormData] = useState({
    first_name: "",
    last_name: "",
    phone: "",
    district: "",
    town: "",
  });

  useEffect(() => {
    fetchProfile();
  }, []);

  async function fetchProfile() {
    try {
      setLoading(true);
      const res = await getProfile();

      setUser(res);
      setFormData({
        first_name: res.first_name || "",
        last_name: res.last_name || "",
        phone: res.phone || "",
        district: res.district || "",
        town: res.town || "",
      });

      localStorage.setItem("user", JSON.stringify(res));
    } catch (error) {
      console.error("Profile fetch error:", error);
      alert(error.message || "Failed to load profile");
    } finally {
      setLoading(false);
    }
  }

  const handleChange = (e) => {
    setFormData((prev) => ({
      ...prev,
      [e.target.name]: e.target.value,
    }));
  };

  const handleSave = async () => {
    try {
      setSaving(true);

      const payload = {
        first_name: formData.first_name.trim(),
        last_name: formData.last_name.trim(),
        phone: formData.phone.trim(),
        district: formData.district.trim(),
        town: formData.town.trim(),
      };

      const res = await updateProfile(payload);

      const updatedUser = res.user || {
        ...user,
        ...payload,
      };

      setUser(updatedUser);
      localStorage.setItem("user", JSON.stringify(updatedUser));

      alert(res.message || "Profile updated successfully");
      setEditMode(false);
    } catch (error) {
      console.error("Profile update error:", error);
      alert(error.message || "Failed to update profile");
    } finally {
      setSaving(false);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    navigate("/login", { replace: true });
  };

  if (loading) {
    return (
      <div className="flex min-h-[calc(100vh-72px)] items-center justify-center bg-slate-50">
        <p className="text-lg font-semibold text-slate-600">Loading profile...</p>
      </div>
    );
  }

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 p-4 md:p-8">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[280px_1fr]">
        {/* Sidebar */}
        <aside className="rounded-3xl bg-white p-6 text-center shadow-lg">
          <div className="mx-auto mb-4 flex h-24 w-24 items-center justify-center rounded-full bg-sky-400 text-2xl font-bold text-white">
            {user?.first_name?.[0] || "U"}
          </div>

          <h3 className="text-xl font-bold text-slate-900">
            {user ? `${user.first_name || ""} ${user.last_name || ""}`.trim() : "User"}
          </h3>

          <p className="mt-1 text-sm text-slate-500">
            {user?.role || "Member"}
          </p>

          <div className="mt-6 space-y-3">
            <button className="w-full rounded-xl bg-[#1F6E8C] px-4 py-3 font-semibold text-white">
              Profile Information
            </button>

            <button
              onClick={() => navigate("/my-jobs")}
              className="w-full rounded-xl bg-slate-200 px-4 py-3 font-semibold text-slate-700"
            >
              My Jobs
            </button>
          </div>
        </aside>

        {/* Main Content */}
        <main className="rounded-3xl bg-white p-6 shadow-lg md:p-8">
          <h2 className="mb-6 text-3xl font-extrabold text-slate-900">
            Profile Information
          </h2>

          {!editMode ? (
            <>
              <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
                <InfoCard label="First Name" value={user?.first_name} />
                <InfoCard label="Last Name" value={user?.last_name} />
                <InfoCard label="Phone Number" value={user?.phone} />
                <InfoCard label="Email Address" value={user?.email} />
                <InfoCard label="Account Type" value={user?.role} />
                <InfoCard label="District" value={user?.district} />
                <InfoCard label="Town" value={user?.town} />
              </div>

              <div className="mt-8 flex flex-wrap gap-3">
                <button
                  onClick={() => setEditMode(true)}
                  className="rounded-xl bg-amber-500 px-5 py-3 font-semibold text-white"
                >
                  Edit
                </button>

                <button
                  onClick={handleLogout}
                  className="rounded-xl bg-red-500 px-5 py-3 font-semibold text-white"
                >
                  Logout
                </button>
              </div>
            </>
          ) : (
            <>
              <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
                <InputField
                  label="First Name"
                  name="first_name"
                  value={formData.first_name}
                  onChange={handleChange}
                />
                <InputField
                  label="Last Name"
                  name="last_name"
                  value={formData.last_name}
                  onChange={handleChange}
                />
                <InputField
                  label="Phone Number"
                  name="phone"
                  value={formData.phone}
                  onChange={handleChange}
                />
                <InputField
                  label="District"
                  name="district"
                  value={formData.district}
                  onChange={handleChange}
                />
                <InputField
                  label="Town"
                  name="town"
                  value={formData.town}
                  onChange={handleChange}
                />

                <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                  <p className="text-sm text-slate-500">Email Address</p>
                  <p className="mt-1 text-base font-semibold text-slate-900">
                    {user?.email || "-"}
                  </p>
                </div>
              </div>

              <div className="mt-8 flex flex-wrap gap-3">
                <button
                  onClick={handleSave}
                  disabled={saving}
                  className="rounded-xl bg-green-600 px-5 py-3 font-semibold text-white disabled:opacity-70"
                >
                  {saving ? "Saving..." : "Save Changes"}
                </button>

                <button
                  onClick={() => {
                    setEditMode(false);
                    setFormData({
                      first_name: user?.first_name || "",
                      last_name: user?.last_name || "",
                      phone: user?.phone || "",
                      district: user?.district || "",
                      town: user?.town || "",
                    });
                  }}
                  className="rounded-xl bg-slate-300 px-5 py-3 font-semibold text-slate-800"
                >
                  Cancel
                </button>
              </div>
            </>
          )}
        </main>
      </div>
    </div>
  );
}

function InfoCard({ label, value }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-1 text-base font-semibold text-slate-900">
        {value || "-"}
      </p>
    </div>
  );
}

function InputField({ label, name, value, onChange }) {
  return (
    <div>
      <label className="mb-2 block text-sm font-bold text-slate-700">
        {label}
      </label>
      <input
        type="text"
        name={name}
        value={value}
        onChange={onChange}
        className="w-full rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none focus:border-sky-600"
      />
    </div>
  );
}