"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const tabs = [
  { href: "/", label: "Pipeline" },
  { href: "/themes", label: "Themes & opportunities" },
  { href: "/validation", label: "Validation" },
];

export function TabNav() {
  const pathname = usePathname();

  return (
    <nav className="tab-bar" aria-label="Main sections">
      <div className="container tab-list" role="list">
        {tabs.map((tab) => {
          const active =
            tab.href === "/" ? pathname === "/" : pathname.startsWith(tab.href);
          return (
            <Link
              key={tab.href}
              href={tab.href}
              role="listitem"
              aria-current={active ? "page" : undefined}
              className={`tab-link${active ? " active" : ""}`}
            >
              {tab.label}
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
