"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  GraduationCap,
  Sun,
  Moon,
  Menu,
  X,
  User as UserIcon,
  LogOut,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";

const BASE_NAV_ITEMS = [
  { href: "/triage", label: "Triage Queue" },
  { href: "/student", label: "Risk Assessment" },
  { href: "/", label: "Cohort Overview" },
  { href: "/what-if", label: "What-If Lab" },
  { href: "/batch", label: "Batch Triage" },
  { href: "/knowledge", label: "Knowledge Base" },
  { href: "/analytics", label: "Analytics" },
  { href: "/governance", label: "Governance" },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const [darkMode, setDarkMode] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const isAdmin = user?.role === "super_admin" || user?.role === "admin";
  const navItems = [
    ...BASE_NAV_ITEMS,
    ...(isAdmin
      ? [
          { href: "/import", label: "SIS Import" },
          { href: "/admin", label: "Admin" },
        ]
      : []),
  ];

  const toggleTheme = () => {
    const next = !darkMode;
    setDarkMode(next);
    if (typeof document !== "undefined") {
      document.documentElement.classList.toggle("dark", next);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground">
      {/* Sticky Top Navigation Shell */}
      <header className="sticky top-0 z-30 border-b border-border bg-card/95 backdrop-blur">
        <div className="max-w-[1440px] mx-auto px-4 sm:px-8 h-16 flex items-center justify-between gap-4">
          {/* Left: Brand */}
          <Link href="/triage" className="flex items-center gap-2.5 shrink-0">
            <div className="w-8 h-8 rounded-xl bg-blue-600 flex items-center justify-center text-white shadow-sm shadow-blue-500/20">
              <GraduationCap className="w-4 h-4" />
            </div>
            <div className="leading-tight">
              <span className="font-semibold text-sm tracking-tight block">
                Retention Intelligence
              </span>
              <span className="text-[11px] text-muted-foreground block">
                Student Success & Advisor Workflow
              </span>
            </div>
          </Link>

          {/* Center: Horizontal Navigation */}
          <nav className="hidden md:flex items-center gap-6 h-full" aria-label="Main navigation">
            {navItems.map((item) => {
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`h-full inline-flex items-center text-[13px] font-medium border-b-2 transition-colors ${
                    active
                      ? "border-blue-600 text-foreground"
                      : "border-transparent text-muted-foreground hover:text-foreground"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>

          {/* Right: Staff User Status & Theme Toggle */}
          <div className="flex items-center gap-3 shrink-0">
            {user ? (
              <div className="flex items-center gap-2.5 pl-2 border-l border-border">
                <div className="hidden lg:block text-right text-xs leading-tight">
                  <span className="font-semibold text-foreground block">{user.username}</span>
                  <span className="text-[10px] text-muted-foreground uppercase tracking-wider block">
                    {user.role.replace("_", " ")}
                  </span>
                </div>
                <button
                  onClick={logout}
                  className="p-1.5 rounded-md border border-border bg-background hover:bg-muted text-muted-foreground hover:text-foreground transition-colors"
                  title="Sign Out"
                  aria-label="Sign out of institutional session"
                >
                  <LogOut className="w-4 h-4" />
                </button>
              </div>
            ) : (
              <Link
                href="/login"
                className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium transition-colors shadow-sm"
              >
                Sign In
              </Link>
            )}

            <button
              onClick={toggleTheme}
              className="p-2 rounded-md border border-border bg-background hover:bg-muted text-muted-foreground hover:text-foreground transition-colors"
              aria-label="Toggle light or dark theme"
              title="Toggle light or dark theme"
            >
              {darkMode ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>

            <button
              onClick={() => setMobileOpen(!mobileOpen)}
              className="md:hidden p-2 rounded-md border border-border text-muted-foreground hover:text-foreground"
              aria-label="Toggle navigation menu"
            >
              {mobileOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
            </button>
          </div>
        </div>

        {/* Mobile Top Dropdown Menu */}
        {mobileOpen && (
          <nav className="md:hidden border-t border-border bg-card px-4 py-3 space-y-1" aria-label="Mobile navigation">
            {navItems.map((item) => {
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setMobileOpen(false)}
                  className={`block px-3 py-2 rounded-md text-sm font-medium ${
                    active ? "bg-blue-600 text-white" : "text-muted-foreground hover:bg-muted hover:text-foreground"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>
        )}
      </header>

      {/* Main Page Body */}
      <main className="flex-1 w-full max-w-[1440px] mx-auto px-4 sm:px-8 py-8">
        {children}
      </main>
    </div>
  );
}
