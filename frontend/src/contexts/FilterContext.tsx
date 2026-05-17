import { createContext, useContext, useMemo, useState } from "react";
import type { ApiPeriod, ApiSource, DateRange } from "@/types/api";
import { addBrtCalendarDays, formatYmdInBrt } from "@/utils/reportingDates";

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

function getDateRange(period: ApiPeriod, customRange: DateRange | null): DateRange {
  const now = new Date();
  const endDate = formatYmdInBrt(now);

  if (period === "custom" && customRange) {
    return customRange;
  }

  if (period === "today") {
    return { startDate: endDate, endDate };
  }

  if (period === "7d") {
    return { startDate: addBrtCalendarDays(endDate, -6), endDate };
  }

  return { startDate: addBrtCalendarDays(endDate, -29), endDate };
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
