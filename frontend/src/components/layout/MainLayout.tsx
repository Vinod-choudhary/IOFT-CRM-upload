import { useState } from "react";
import { NavLink } from "react-router-dom";
import { LayoutDashboard, ClipboardList, Bell, UserRound, Menu } from "lucide-react";
import { Outlet } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";

import Sidebar from "./Sidebar";
import Topbar from "./Topbar";

export default function MainLayout() {
  const { user } = useAuth();
  const role = (user?.role ?? "").trim().toUpperCase().replace(/[\s-]+/g, "_");
  const canSeeAssignments = ["ADMIN", "MANAGEMENT", "EMPLOYEE", "TRAINER_COORDINATOR", "TRAINER"].includes(role);
  const [isMobileOpen, setIsMobileOpen] = useState(false);
  const [isCollapsed, setIsCollapsed] = useState(false);

  const handleMobileClose = () => {
    setIsMobileOpen(false);
  };

  const handleCollapseChange = (collapsed: boolean) => {
    setIsCollapsed(collapsed);
  };

  return (
    <div className="min-h-screen bg-slate-50">
      {/* Sidebar */}
      <Sidebar
        isMobileOpen={isMobileOpen}
        onMobileClose={handleMobileClose}
        onCollapseChange={handleCollapseChange}
      />

      {/* Main application area */}
      <div
        className={`min-h-screen transition-all duration-300 ${
          isCollapsed ? "lg:pl-[88px]" : "lg:pl-[260px]"
        }`}
      >
        {/* Top navigation */}
        <Topbar
          onMenuClick={() => setIsMobileOpen(true)}
        />

        {/* Page content */}
        <main className="crm-main min-h-[calc(100vh-76px)] px-3 pb-24 pt-4 sm:p-6 lg:p-8">
          <div className="mx-auto w-full max-w-[1600px]">
            <Outlet />
          </div>
        </main>
        <nav className="mobile-bottom-nav lg:hidden" aria-label="Mobile navigation">
          <NavLink to="/dashboard" className={({isActive}) => isActive ? "mobile-nav-item active" : "mobile-nav-item"}>
            <LayoutDashboard size={19} /><span>Home</span>
          </NavLink>
          {canSeeAssignments && <NavLink to="/assignments" className={({isActive}) => isActive ? "mobile-nav-item active" : "mobile-nav-item"}>
            <ClipboardList size={19} /><span>Tasks</span>
          </NavLink>}
          <button type="button" className="mobile-nav-item" onClick={() => window.dispatchEvent(new CustomEvent("ioft:open-notifications"))}>
            <Bell size={19} /><span>Alerts</span>
          </button>
          <NavLink to="/profile" className={({isActive}) => isActive ? "mobile-nav-item active" : "mobile-nav-item"}>
            <UserRound size={19} /><span>Profile</span>
          </NavLink>
          <button type="button" className="mobile-nav-item" onClick={() => setIsMobileOpen(true)}>
            <Menu size={19} /><span>More</span>
          </button>
        </nav>
      </div>
    </div>
  );
}