import type { LucideIcon } from "lucide-react";

export interface NavItem {
  id: string;
  label: string;
  href: string;
  icon: LucideIcon;
  badge?: string;
}

export interface NavGroup {
  id: string;
  label: string;
  collapsible?: boolean;
  items: NavItem[];
}
