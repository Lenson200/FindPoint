import { Boxes, CalendarDays, ChartNoAxesCombined, Coffee, Sprout } from "lucide-react";

export function ServiceIcon({ name, size = 28 }: { name: string; size?: number }) {
  const icons = { Boxes, Coffee, Sprout, CalendarDays, ChartNoAxesCombined };
  const Icon = icons[name as keyof typeof icons] || Boxes;
  return <Icon size={size} strokeWidth={1.6} />;
}
