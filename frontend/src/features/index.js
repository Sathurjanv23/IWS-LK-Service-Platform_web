/**
 * Feature-module boundary manifest mapping bounded frontend capabilities
 * to existing pages/components while preserving route compatibility.
 */
export const FRONTEND_FEATURES = {
  auth: ["Login", "Register", "VerifyOtp", "ForgotPassword", "ResetPassword", "MagicLogin"],
  profile: ["Profile"],
  workers: ["WorkerDashboard"],
  tasks: ["TasksPage", "PostTask", "MyJobs", "ClientDashboard", "EmergencyHelp"],
  admin: ["AdminLogin", "AdminAcceptInvite", "AdminDashboard"],
};
