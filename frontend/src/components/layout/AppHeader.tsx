import { Button } from "@/components/ui/button";
import { getRoleLabel } from "@/contexts/AuthContext";
import type { UserRole } from "@/contexts/AuthContext";
import { LogOut } from "lucide-react";

type AppHeaderProps = {
  fullName: string;
  role: UserRole;
  onLogout: () => void;
};

export function AppHeader({ fullName, role, onLogout }: AppHeaderProps) {
  const initials = fullName
    .split(" ")
    .filter(Boolean)
    .map((part) => part[0]?.toUpperCase())
    .slice(0, 2)
    .join("");

  return (
    <header className="h-16 border-b border-slate-200 bg-white px-6 flex items-center justify-between sticky top-0 z-20">
      <div>
        <h2 className="text-sm font-semibold text-slate-900">{fullName}</h2>
        <p className="text-xs text-slate-500">{getRoleLabel(role)}</p>
      </div>
      <div className="flex items-center gap-3">
        <div className="h-9 w-9 rounded-full bg-orange-100 text-orange-700 text-sm font-semibold flex items-center justify-center">
          {initials || "DC"}
        </div>
        <Button variant="outline" onClick={onLogout} className="gap-2">
          <LogOut className="h-4 w-4" />
          Sair
        </Button>
      </div>
    </header>
  );
}
