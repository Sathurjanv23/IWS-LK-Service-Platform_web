import { useAuth } from "../../context/useAuth";
import { evaluatePermissionGate } from "../../utils/permissionHelpers";

export default function PermissionGate({
  permission = null,
  anyPermissions = null,
  allPermissions = null,
  allowedRoles = null,
  fallback = null,
  children,
}) {
  const { permissionSnapshot, permissionsLoaded, user } = useAuth();
  const verdict = evaluatePermissionGate({
    permissionSnapshot,
    permissionsLoaded,
    user,
    permission,
    anyPermissions,
    allPermissions,
    allowedRoles,
  });

  if (!verdict.allowed) {
    return fallback;
  }

  return children;
}
