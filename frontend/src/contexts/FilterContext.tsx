import { createContext, useCallback, useContext, useMemo, useState } from "react";
import type { ApiPeriod, ApiSource, DateRange } from "@/types/api";
import { addBrtCalendarDays, todayYmdInBrt, yesterdayYmdInBrt } from "@/utils/reportingDates";

export const FILTER_PAGE_KEYS = [
  "dashboard",
  "pedidos",
  "analise-vendas",
  "cancelamentos",
  "performance",
  "logistica",
] as const;

export type FilterPageKey = (typeof FILTER_PAGE_KEYS)[number];

/** Pedidos/vendas: end_date até ontem (Saipos/Accon sincronizam 1x/dia ~05:30). */
const ORDERS_PAGE_KEYS: ReadonlySet<FilterPageKey> = new Set([
  "dashboard",
  "pedidos",
  "analise-vendas",
  "cancelamentos",
  "performance",
]);

type PageFilterState = {
  period: ApiPeriod;
  source: ApiSource;
  customRange: DateRange | null;
};

type FilterContextValue = {
  getPageFilters: (pageKey: FilterPageKey) => PageFilterState & { dateRange: DateRange };
  setPeriod: (pageKey: FilterPageKey, period: ApiPeriod) => void;
  setSource: (pageKey: FilterPageKey, source: ApiSource) => void;
  setCustomRange: (pageKey: FilterPageKey, range: DateRange) => void;
  hydratePageFromSearchParams: (pageKey: FilterPageKey, params: URLSearchParams) => void;
};

const FilterContext = createContext<FilterContextValue | null>(null);

function isOrdersPage(pageKey: FilterPageKey): boolean {
  return ORDERS_PAGE_KEYS.has(pageKey);
}

function getDefaultEndDateYmd(pageKey: FilterPageKey): string {
  return isOrdersPage(pageKey) ? yesterdayYmdInBrt() : todayYmdInBrt();
}

function clampRangeForPage(pageKey: FilterPageKey, range: DateRange): DateRange {
  if (!isOrdersPage(pageKey)) {
    return range;
  }
  const maxEnd = yesterdayYmdInBrt();
  const endDate = range.endDate > maxEnd ? maxEnd : range.endDate;
  const startDate = range.startDate > endDate ? endDate : range.startDate;
  return { startDate, endDate };
}

function getDateRange(pageKey: FilterPageKey, period: ApiPeriod, customRange: DateRange | null): DateRange {
  const endDate = getDefaultEndDateYmd(pageKey);

  if (period === "custom" && customRange) {
    return clampRangeForPage(pageKey, customRange);
  }

  if (period === "today") {
    return { startDate: endDate, endDate };
  }

  if (period === "7d") {
    return { startDate: addBrtCalendarDays(endDate, -6), endDate };
  }

  return { startDate: addBrtCalendarDays(endDate, -29), endDate };
}

function createDefaultPageFilters(): PageFilterState {
  return { period: "30d", source: "all", customRange: null };
}

function createInitialFiltersByPage(): Record<FilterPageKey, PageFilterState> {
  return FILTER_PAGE_KEYS.reduce(
    (acc, key) => {
      acc[key] = createDefaultPageFilters();
      return acc;
    },
    {} as Record<FilterPageKey, PageFilterState>,
  );
}

const VALID_PERIODS = new Set<ApiPeriod>(["today", "7d", "30d", "custom"]);

export function FilterProvider({ children }: { children: React.ReactNode }) {
  const [filtersByPage, setFiltersByPage] = useState<Record<FilterPageKey, PageFilterState>>(createInitialFiltersByPage);

  const patchPage = useCallback((pageKey: FilterPageKey, patch: Partial<PageFilterState>) => {
    setFiltersByPage((prev) => ({
      ...prev,
      [pageKey]: { ...prev[pageKey], ...patch },
    }));
  }, []);

  const getPageFilters = useCallback(
    (pageKey: FilterPageKey) => {
      const state = filtersByPage[pageKey];
      return {
        ...state,
        dateRange: getDateRange(pageKey, state.period, state.customRange),
      };
    },
    [filtersByPage],
  );

  const setPeriod = useCallback(
    (pageKey: FilterPageKey, period: ApiPeriod) => {
      patchPage(pageKey, { period });
    },
    [patchPage],
  );

  const setSource = useCallback(
    (pageKey: FilterPageKey, source: ApiSource) => {
      patchPage(pageKey, { source });
    },
    [patchPage],
  );

  const setCustomRange = useCallback(
    (pageKey: FilterPageKey, range: DateRange) => {
      patchPage(pageKey, { customRange: clampRangeForPage(pageKey, range), period: "custom" });
    },
    [patchPage],
  );

  const hydratePageFromSearchParams = useCallback(
    (pageKey: FilterPageKey, params: URLSearchParams) => {
      const periodParam = params.get("period");
      const sourceParam = params.get("source");
      const startDate = params.get("startDate");
      const endDate = params.get("endDate");

      const patch: Partial<PageFilterState> = {};
      if (periodParam && VALID_PERIODS.has(periodParam as ApiPeriod)) {
        patch.period = periodParam as ApiPeriod;
      }
      if (sourceParam === "all" || sourceParam === "ifood" || sourceParam === "goomer" || sourceParam === "accon" || sourceParam === "saipos") {
        patch.source = sourceParam;
      }
      if (patch.period === "custom" && startDate && endDate) {
        patch.customRange = clampRangeForPage(pageKey, { startDate, endDate });
      } else if (startDate && endDate && !periodParam) {
        patch.period = "custom";
        patch.customRange = clampRangeForPage(pageKey, { startDate, endDate });
      }

      if (Object.keys(patch).length > 0) {
        patchPage(pageKey, patch);
      }
    },
    [patchPage],
  );

  const value = useMemo<FilterContextValue>(
    () => ({
      getPageFilters,
      setPeriod,
      setSource,
      setCustomRange,
      hydratePageFromSearchParams,
    }),
    [getPageFilters, hydratePageFromSearchParams, setCustomRange, setPeriod, setSource],
  );

  return <FilterContext.Provider value={value}>{children}</FilterContext.Provider>;
}

export function useFilters(pageKey: FilterPageKey) {
  const context = useContext(FilterContext);
  if (!context) {
    throw new Error("useFilters deve ser usado dentro de FilterProvider.");
  }

  const pageFilters = context.getPageFilters(pageKey);

  return {
    period: pageFilters.period,
    source: pageFilters.source,
    customRange: pageFilters.customRange,
    dateRange: pageFilters.dateRange,
    setPeriod: (period: ApiPeriod) => context.setPeriod(pageKey, period),
    setSource: (source: ApiSource) => context.setSource(pageKey, source),
    setCustomRange: (range: DateRange) => context.setCustomRange(pageKey, range),
    hydrateFromSearchParams: (params: URLSearchParams) => context.hydratePageFromSearchParams(pageKey, params),
  };
}

export function getMaxEndDateForPage(pageKey: FilterPageKey): string | undefined {
  return isOrdersPage(pageKey) ? yesterdayYmdInBrt() : undefined;
}
