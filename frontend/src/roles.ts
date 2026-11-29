// Which screens each staff role can open. The backend must enforce the same rules on every route;
// hiding a link here is for usability, not security.
import type { Role } from "./api/types";
import type { LabelKey } from "./i18n";

export interface NavItem { to: string; label: LabelKey; roles: Role[] }

export const NAV: NavItem[] = [
  { to: "/inbox", label: "nav_inbox", roles: ["reception", "admin"] },
  { to: "/checkin", label: "nav_checkin", roles: ["reception", "nurse", "admin"] },
  { to: "/counter", label: "nav_counter", roles: ["counter", "nurse", "admin"] },
  { to: "/dashboard", label: "nav_dashboard", roles: ["admin"] },
  { to: "/audit", label: "nav_audit", roles: ["admin"] },
  // Stretch modules (scope gate passed)
  { to: "/results", label: "nav_results", roles: ["reception", "lab", "admin"] },
  { to: "/camps", label: "nav_camps", roles: ["nurse", "admin"] },
  { to: "/transfers", label: "nav_transfers", roles: ["reception", "admin"] },
];

/** Roles allowed on each protected route (detail pages included). */
export const ROUTE_ROLES: Record<string, Role[]> = {
  ...Object.fromEntries(NAV.map((n) => [n.to, n.roles])),
  "/requests/:id": ["reception", "admin"],
};

/** Staff who may open the waiting-room board link from the header. The board itself is public on the LAN. */
export const DISPLAY_LINK_ROLES: Role[] = ["reception", "admin"];

export const navFor = (role: Role) => NAV.filter((n) => n.roles.includes(role));

/** Admin lands on the dashboard; everyone else on their first screen. Lab has no core screens yet. */
export const homeFor = (role: Role) =>
  role === "admin" ? "/dashboard" : navFor(role)[0]?.to ?? "/no-screens";

/** Is `path` (a real URL like /requests/3) allowed for this role? Only exact known paths pass, so the
 * "return to where you were" after login can never be turned into a redirect (e.g. backslash tricks). */
export function canOpen(role: Role, path: string) {
  const pattern = /^\/requests\/\d+$/.test(path) ? "/requests/:id" : path;
  return ROUTE_ROLES[pattern]?.includes(role) ?? false;
}
