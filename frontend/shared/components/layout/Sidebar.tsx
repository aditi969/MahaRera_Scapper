"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  Building2,
  Download,
  LayoutDashboard,
  Layers,
  MapPin,
  ScanEye,
  ShieldCheck,
  Terminal,
} from "lucide-react";

const NAV_ITEMS = [
  { label: "Overview", path: "" , icon: LayoutDashboard },
  { label: "Project Explorer", path: "/projects", icon: Building2 },
  { label: "Analytics", path: "/analytics", icon: BarChart3 },
  { label: "Interactive Map", path: "/map", icon: MapPin },
  { label: "Scraper Control", path: "/scraper", icon: Terminal },
  { label: "Download Data", path: "/downloads", icon: Download },
  { label: "CAPTCHA Health", path: "/captcha", icon: ScanEye },
  { label: "Data Quality", path: "/data-quality", icon: ShieldCheck },
];

const PLATFORMS = [
  { label: "MahaRERA (MahaRERA)", prefix: "", href: "" },
  { label: "Telangana (TS RERA)", prefix: "/telangana", href: "/telangana" },
];

export const Sidebar: React.FC = () => {
  const pathname = usePathname();
  const isTelangana = pathname === "/telangana" || pathname.startsWith("/telangana/");
  const activePlatform = isTelangana ? PLATFORMS[1] : PLATFORMS[0];

  return (
    <aside className="sticky top-0 flex h-screen w-64 shrink-0 flex-col border-r border-gray-200 bg-white">
      <div className="flex h-16 items-center gap-3 border-b border-gray-100 px-5">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-600 text-white shadow-sm">
          <Layers size={20} />
        </div>
        <div>
          <h1 className="text-sm font-bold leading-none tracking-tight text-gray-900">
            RERA INSIGHT
          </h1>
          <p className="mt-1 text-[10px] font-medium uppercase tracking-wide text-gray-400">
            Multi-State Intelligence
          </p>
        </div>
      </div>

      <nav aria-label="RERA platform navigation" className="flex-1 space-y-3 overflow-y-auto px-3 py-4">
        <div className="px-3 text-[11px] font-semibold uppercase tracking-wider text-gray-400">
          Platforms
        </div>
        {PLATFORMS.map((platform, index) => {
          const isActivePlatform = index === 1 ? isTelangana : !isTelangana;
          const baseHref = platform.href;

          return (
            <details key={platform.prefix} open={isActivePlatform} className="group">
              <summary
                className={`flex cursor-pointer list-none items-center justify-between rounded-md px-2 py-2 text-[11px] font-semibold ${
                  isActivePlatform ? "text-gray-900" : "text-gray-500 hover:bg-gray-50"
                }`}
              >
                <span>{platform.label}</span>
                <span aria-hidden="true" className="text-gray-400 transition group-open:rotate-180">
                  ▾
                </span>
              </summary>
              <div className="mt-1 space-y-0.5">
                {(index === 1
                  ? NAV_ITEMS.filter(
                      (item) =>
                        !["/map", "/captcha", "/data-quality"].includes(item.path),
                    )
                  : NAV_ITEMS.filter(
                      (item) => !["/downloads", "/data-quality"].includes(item.path),
                    )
                ).map((item) => {
                  const href = `${baseHref}${item.path}` || "/";
                  const isActive = href === "/" ? pathname === "/" : pathname === href;
                  const Icon = item.icon;
                  return (
                    <Link
                      key={item.path}
                      href={href}
                      aria-current={isActive ? "page" : undefined}
                      className={`flex items-center gap-3 rounded-lg px-3 py-2 text-xs font-medium transition ${
                        isActive
                          ? "bg-blue-50 font-semibold text-blue-700"
                          : "text-gray-600 hover:bg-gray-50 hover:text-gray-900"
                      }`}
                    >
                      <Icon size={16} className={isActive ? "text-blue-600" : "text-gray-400"} />
                      <span>{item.label}</span>
                    </Link>
                  );
                })}
              </div>
            </details>
          );
        })}
      </nav>

      <div className="border-t border-gray-100 p-3">
        <div className="rounded-lg border border-gray-200 bg-gray-50 p-3">
          <div className="flex items-center gap-2">
            <span className="h-2 w-2 rounded-full bg-blue-500" />
            <span className="text-xs font-semibold text-gray-700">
              {activePlatform.label}
            </span>
          </div>
          <p className="mt-1 text-[11px] leading-tight text-gray-500">
            Current platform. Data and controls are scoped to this RERA.
          </p>
        </div>
      </div>
    </aside>
  );
};
