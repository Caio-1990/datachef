import { createContext, useContext, useMemo, useState } from "react";
import type { ApiPeriod, ApiSource, DateRange } from "@/types/api";

type FilterContextValue = {
  period: ApiPeriod;
  source: ApiSource;
  customRange: DateRange | null;
  dateRange: DateRange;
  setPeriod: (period: ApiPeriod) => void;
  setSource: (source: ApiSource) => void;
  setCustomRange: (range: DateRange) => void;
};

const FilterContext = createContext<FilterContextValue | null>(null);

function formatDate(value: Date) {
  return value.toISOString().split("T")[0];
}

function getDateRange(period: ApiPeriod, customRange: DateRange | null): DateRange {
  const now = new Date();
  const endDate = formatDate(now);

  if (period === "custom" && customRange) {
    return customRange;
  }

  if (period === "today") {
    return { startDate: endDate, endDate };
  }

  const start = new Date(now);
  if (period === "7d") {
    start.setDate(now.getDate() - 6);
  } else {
    start.setDate(now.getDate() - 29);
  }

  return {
    startDate: formatDate(start),
    endDate,
  };
}

export function FilterProvider({ children }: { children: React.ReactNode }) {
  const [period, setPeriod] = useState<ApiPeriod>("30d");
  const [source, setSource] = useState<ApiSource>("all");
  const [customRange, setCustomRange] = useState<DateRange | null>(null);

  const value = useMemo<FilterContextValue>(() => {
    const dateRange = getDateRange(period, customRange);
    return {
      period,
      source,
      customRange,
      dateRange,
      setPeriod,
      setSource,
      setCustomRange,
    };
  }, [customRange, period, source]);

  return <FilterContext.Provider value={value}>{children}</FilterContext.Provider>;
}

export function useFilters() {
  const context = useContext(FilterContext);
  if (!context) {
    throw new Error("useFilters deve ser usado dentro de FilterProvider.");
  }
  return context;
}
