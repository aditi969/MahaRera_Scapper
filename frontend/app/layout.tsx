import "./globals.css";
import React from "react";
import { Sidebar } from "@/shared/components/layout/Sidebar";

export const metadata = {
  title: "RERA INSIGHT - Multi-State Real Estate Data Intelligence",
  description: "Explore and monitor platform-specific RERA project records.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="flex min-h-screen bg-[#F7F8FA]">
        <Sidebar />
        <main className="flex-1 min-w-0 p-8 overflow-y-auto">
          {children}
        </main>
      </body>
    </html>
  );
}

