import { Check, X } from "lucide-react";
import { getPasswordRequirements } from "@/utils/passwordPolicy";
import { cn } from "@/lib/utils";

const RULES = [
  { key: "minLength" as const, label: "Minimo 8 caracteres" },
  { key: "uppercase" as const, label: "Uma letra maiuscula" },
  { key: "lowercase" as const, label: "Uma letra minuscula" },
  { key: "digit" as const, label: "Um numero" },
  { key: "special" as const, label: "Um caractere especial" },
];

type PasswordRequirementsListProps = {
  password: string;
  className?: string;
};

export function PasswordRequirementsList({ password, className }: PasswordRequirementsListProps) {
  const requirements = getPasswordRequirements(password);

  return (
    <ul className={cn("space-y-1.5 text-sm", className)}>
      {RULES.map((rule) => {
        const met = requirements[rule.key];
        const Icon = met ? Check : X;
        return (
          <li
            key={rule.key}
            className={cn("flex items-center gap-2", met ? "text-emerald-600" : "text-slate-400")}
          >
            <Icon className="h-4 w-4 shrink-0" aria-hidden />
            <span>{rule.label}</span>
          </li>
        );
      })}
    </ul>
  );
}
