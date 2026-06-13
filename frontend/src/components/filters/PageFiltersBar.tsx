import { useEffect, useRef } from "react";
import { useSearchParams } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { SALES_CHANNEL_FILTER_OPTIONS } from "@/constants/salesChannels";
import { type FilterPageKey, getMaxEndDateForPage, useFilters } from "@/contexts/FilterContext";
import type { ApiSource } from "@/types/api";
import { Calendar } from "lucide-react";

type PageFiltersBarProps = {
  pageKey: FilterPageKey;
  showChannelFilter?: boolean;
  children?: React.ReactNode;
};

export function PageFiltersBar({ pageKey, showChannelFilter = true, children }: PageFiltersBarProps) {
  const { period, source, dateRange, setCustomRange, setPeriod, setSource, hydrateFromSearchParams } =
    useFilters(pageKey);
  const [searchParams, setSearchParams] = useSearchParams();
  const urlReadyRef = useRef(false);

  useEffect(() => {
    urlReadyRef.current = false;
    hydrateFromSearchParams(searchParams);
    urlReadyRef.current = true;
    // eslint-disable-next-line react-hooks/exhaustive-deps -- hidratar apenas ao montar ou trocar pagina
  }, [pageKey]);

  useEffect(() => {
    if (!urlReadyRef.current) {
      return;
    }

    const next = new URLSearchParams();
    next.set("period", period);
    if (source !== "all") {
      next.set("source", source);
    }
    if (period === "custom") {
      next.set("startDate", dateRange.startDate);
      next.set("endDate", dateRange.endDate);
    }

    const serialized = next.toString();
    if (searchParams.toString() !== serialized) {
      setSearchParams(next, { replace: true });
    }
  }, [dateRange.endDate, dateRange.startDate, period, searchParams, setSearchParams, source]);

  const maxEndDate = getMaxEndDateForPage(pageKey);

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4">
      <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant={period === "today" ? "default" : "outline"}
            className={period === "today" ? "bg-orange-500 hover:bg-orange-600 text-white" : "bg-white border-slate-200"}
            onClick={() => setPeriod("today")}
          >
            Hoje
          </Button>
          <Button
            variant={period === "7d" ? "default" : "outline"}
            className={period === "7d" ? "bg-orange-500 hover:bg-orange-600 text-white" : "bg-white border-slate-200"}
            onClick={() => setPeriod("7d")}
          >
            7 dias
          </Button>
          <Button
            variant={period === "30d" ? "default" : "outline"}
            className={period === "30d" ? "bg-orange-500 hover:bg-orange-600 text-white" : "bg-white border-slate-200"}
            onClick={() => setPeriod("30d")}
          >
            30 dias
          </Button>
          <Button
            variant={period === "custom" ? "default" : "outline"}
            className={period === "custom" ? "bg-orange-500 hover:bg-orange-600 text-white" : "bg-white border-slate-200"}
            onClick={() => setPeriod("custom")}
          >
            Personalizado
          </Button>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          {showChannelFilter ? (
            <Select value={source} onValueChange={(value) => setSource(value as ApiSource)}>
              <SelectTrigger className="w-[220px] bg-white border-slate-200">
                <Calendar className="mr-2 h-4 w-4 text-slate-400" />
                <SelectValue placeholder="Canal" />
              </SelectTrigger>
              <SelectContent>
                {SALES_CHANNEL_FILTER_OPTIONS.map((option) => (
                  <SelectItem key={option.value} value={option.value}>
                    {option.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          ) : null}
          {children}
        </div>
      </div>
      <p className="mt-3 text-xs text-slate-500">
        Período: {dateRange.startDate.split("-").reverse().join("/")} —{" "}
        {dateRange.endDate.split("-").reverse().join("/")}
        {maxEndDate ? " (dados de pedidos até ontem)" : null}
      </p>
      {period === "custom" ? (
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          <Input
            type="date"
            value={dateRange.startDate}
            onChange={(event) => setCustomRange({ startDate: event.target.value, endDate: dateRange.endDate })}
            className="bg-white border-slate-200"
          />
          <Input
            type="date"
            value={dateRange.endDate}
            max={maxEndDate}
            onChange={(event) => setCustomRange({ startDate: dateRange.startDate, endDate: event.target.value })}
            className="bg-white border-slate-200"
          />
        </div>
      ) : null}
    </div>
  );
}
