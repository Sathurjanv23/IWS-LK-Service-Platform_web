export default function Profile() {
  const user = JSON.parse(localStorage.getItem("user") || "null");

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 p-4 md:p-8">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[280px_1fr]">
        {/* Sidebar */}
        <aside className="rounded-3xl bg-white p-6 text-center shadow-lg">
          <div className="mx-auto mb-4 flex h-24 w-24 items-center justify-center rounded-full bg-sky-400 text-2xl font-bold text-white">
            {user?.first_name?.[0] || "U"}
          </div>

          <h3 className="text-xl font-bold text-slate-900">
            {user ? `${user.first_name} ${user.last_name}` : "User"}
          </h3>

          <p className="mt-1 text-sm text-slate-500">
            {user?.role || "Member"}
          </p>

          <div className="mt-6 space-y-3">
            <button className="w-full rounded-xl bg-[#1F6E8C] px-4 py-3 font-semibold text-white">
              Profile Information
            </button>

            <button className="w-full rounded-xl bg-slate-200 px-4 py-3 font-semibold text-slate-700">
              My Jobs
            </button>
          </div>

          <div className="mt-8 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-left">
            <p className="mb-3 text-sm font-bold text-slate-800">
              Upgrade to premium
            </p>

            <select className="mb-3 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm">
              <option>Basic package</option>
              <option>Pro package</option>
            </select>

            <button className="w-full rounded-xl bg-[#1F6E8C] px-4 py-3 font-semibold text-white">
              Upgrade
            </button>
          </div>
        </aside>

        {/* Main Content */}
        <main className="rounded-3xl bg-white p-6 shadow-lg md:p-8">
          <h2 className="mb-6 text-3xl font-extrabold text-slate-900">
            Profile Information
          </h2>

          <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
              <p className="text-sm text-slate-500">First Name</p>
              <p className="mt-1 text-base font-semibold text-slate-900">
                {user?.first_name || "-"}
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
              <p className="text-sm text-slate-500">Last Name</p>
              <p className="mt-1 text-base font-semibold text-slate-900">
                {user?.last_name || "-"}
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
              <p className="text-sm text-slate-500">Phone Number</p>
              <p className="mt-1 text-base font-semibold text-slate-900">
                {user?.phone || "-"}
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
              <p className="text-sm text-slate-500">Email Address</p>
              <p className="mt-1 text-base font-semibold text-slate-900">
                {user?.email || "-"}
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
              <p className="text-sm text-slate-500">Account Type</p>
              <p className="mt-1 text-base font-semibold text-slate-900">
                {user?.role || "-"}
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
              <p className="text-sm text-slate-500">Town</p>
              <p className="mt-1 text-base font-semibold text-slate-900">
                {user?.town || "-"}
              </p>
            </div>
          </div>

          <div className="mt-8 flex flex-wrap gap-3">
            <button className="rounded-xl bg-amber-500 px-5 py-3 font-semibold text-white">
              Edit
            </button>

            <button
              onClick={() => {
                localStorage.removeItem("token");
                localStorage.removeItem("user");
                window.location.href = "/login";
              }}
              className="rounded-xl bg-red-500 px-5 py-3 font-semibold text-white"
            >
              Logout
            </button>
          </div>
        </main>
      </div>
    </div>
  );
}