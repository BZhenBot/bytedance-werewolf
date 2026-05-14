"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import {
  LayoutDashboard,
  Gamepad2,
  Users,
  Brain,
  BarChart3,
  FlaskConical,
  Swords,
} from "lucide-react";

const navItems = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/games", label: "Games", icon: Swords },
  { href: "/agents", label: "Agents", icon: Users },
  { href: "/memory", label: "Memory", icon: Brain },
  { href: "/reports", label: "Reports", icon: BarChart3 },
  { href: "/experiments", label: "Experiments", icon: FlaskConical },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="w-56 border-r bg-card flex flex-col">
      <div className="p-4 border-b">
        <h1 className="text-sm font-bold tracking-tight flex items-center gap-2">
          <Gamepad2 className="w-5 h-5 text-primary" />
          Werewolf Demo
        </h1>
        <p className="text-xs text-muted-foreground mt-1">多智能体记忆系统</p>
      </div>
      <nav className="flex-1 p-3 space-y-1">
        {navItems.map((item) => {
          const isActive =
            item.href === "/"
              ? pathname === "/"
              : pathname.startsWith(item.href);
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex items-center gap-3 px-3 py-2 rounded-md text-sm transition-colors",
                isActive
                  ? "bg-primary/10 text-primary font-medium"
                  : "text-muted-foreground hover:bg-accent hover:text-accent-foreground"
              )}
            >
              <Icon className="w-4 h-4" />
              {item.label}
            </Link>
          );
        })}
      </nav>
      <div className="p-4 border-t text-xs text-muted-foreground">
        v0.1.0 · MVP Demo
      </div>
    </aside>
  );
}
