import { useCallback, useEffect, useMemo, useState } from "react";
import {
  BarChart3,
  CalendarDays,
  Download,
  FileSpreadsheet,
  Filter,
  RefreshCw,
  Search,
  Users,
  Building2,
  GraduationCap,
  Handshake,
  ClipboardList,
  Activity,
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  Printer,
} from "lucide-react";

import api from "../services/api";

type ReportSummary = {
  role: string;
  user_id: number;
  user_name: string;
  available_reports: string[];
  statistics: Record<string, Record<string, number | string>>;
};

type ReportRecord = Record<string, unknown>;

type ReportResponse = {
  report_type: string;
  total: number;
  skip: number;
  limit: number;
  records: ReportRecord[];
};

const REPORT_LABELS: Record<string, string> = {
  institutions: "Institutions",
  leads: "Leads",
  trainers: "Trainers",
  training: "Training Programs",
  batches: "Training Batches",
  sessions: "Training Sessions",
  assignments: "Trainer Assignments",
  collaborations: "Collaborations",
  follow_ups: "Follow-ups",
  activities: "User Activities",
  users: "Users",
};

const REPORT_ICONS: Record<string, typeof Building2> = {
  institutions: Building2,
  leads: ClipboardList,
  trainers: Users,
  training: GraduationCap,
  batches: GraduationCap,
  sessions: CalendarDays,
  assignments: ClipboardList,
  collaborations: Handshake,
  follow_ups: CalendarDays,
  activities: Activity,
  users: Users,
};

const PAGE_SIZE = 20;

function formatLabel(value: string) {
  return value
    .replaceAll("_", " ")
    .replace(/\b\w/g, (character) => character.toUpperCase());
}

function formatCell(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "object") {
    return JSON.stringify(value);
  }

  const textValue = String(value);

  if (
    /^\d{4}-\d{2}-\d{2}T/.test(textValue) ||
    /^\d{4}-\d{2}-\d{2}$/.test(textValue)
  ) {
    const parsed = new Date(textValue);
    if (!Number.isNaN(parsed.getTime())) {
      return parsed.toLocaleString();
    }
  }

  return textValue;
}

export default function Reports() {
  const [availableReports, setAvailableReports] = useState<string[]>([]);
  const [summary, setSummary] = useState<ReportSummary | null>(null);
  const [selectedReport, setSelectedReport] = useState("");
  const [reportData, setReportData] = useState<ReportResponse | null>(null);

  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [status, setStatus] = useState("");

  const [loadingOverview, setLoadingOverview] = useState(true);
  const [loadingReport, setLoadingReport] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState("");
  const [page, setPage] = useState(0);

  const loadOverview = useCallback(async () => {
    try {
      const [availableResponse, summaryResponse] = await Promise.all([
        api.get("/reports/available"),
        api.get("/reports/summary"),
      ]);

      const reports: string[] =
        availableResponse.data.available_reports ?? [];

      setError("");
      setLoadingReport(reports.length > 0);
      setAvailableReports(reports);
      setSummary(summaryResponse.data);

      setSelectedReport((current) =>
        current && reports.includes(current) ? current : reports[0] ?? "",
      );
    } catch (requestError: unknown) {
      const message =
        (requestError as { response?: { data?: { detail?: string } } })
          .response?.data?.detail ??
        "Unable to load reports. Please check your access and backend connection.";
      setError(message);
    } finally {
      setLoadingOverview(false);
    }
  }, []);

  const loadReport = useCallback(async () => {
    if (!selectedReport) {
      setReportData(null);
      return;
    }

    try {
      const response = await api.get<ReportResponse>(
        `/reports/${selectedReport}`,
        {
          params: {
            start_date: startDate || undefined,
            end_date: endDate || undefined,
            status: status || undefined,
            skip: page * PAGE_SIZE,
            limit: PAGE_SIZE,
          },
        },
      );

      setError("");
      setReportData(response.data);
    } catch (requestError: unknown) {
      const message =
        (requestError as { response?: { data?: { detail?: string } } })
          .response?.data?.detail ??
        "Unable to load this report.";
      setError(message);
      setReportData(null);
    } finally {
      setLoadingReport(false);
    }
  }, [selectedReport, startDate, endDate, status, page]);

  useEffect(() => {
    void Promise.resolve().then(loadOverview);
  }, [loadOverview]);

  useEffect(() => {
    void Promise.resolve().then(loadReport);
  }, [loadReport]);

  const records = useMemo(() => reportData?.records ?? [], [reportData]);

  const columns = useMemo(() => {
    if (!records.length) return [];
    return Array.from(
      records.reduce((keys, record) => {
        Object.keys(record).forEach((key) => keys.add(key));
        return keys;
      }, new Set<string>()),
    );
  }, [records]);

  const totalPages = Math.max(
    1,
    Math.ceil((reportData?.total ?? 0) / PAGE_SIZE),
  );

  const handleReportChange = (report: string) => {
    setLoadingReport(true);
    setSelectedReport(report);
    setPage(0);
    setStatus("");
  };

  const handleApplyFilters = () => {
    if (startDate && endDate && startDate > endDate) {
      setError("Start date cannot be later than end date.");
      return;
    }
    setLoadingReport(true);
    setPage(0);
    void loadReport();
  };

  const handleExport = async (
    exportFormat: "csv" | "xlsx" | "pdf",
    scope: "all" | "page",
  ) => {
    if (!selectedReport || !reportData?.total) return;
    if (startDate && endDate && startDate > endDate) {
      setError("Start date cannot be later than end date.");
      return;
    }

    setExporting(true);
    setError("");
    try {
      const response = await api.get<Blob>(
        `/reports/${selectedReport}/export`,
        {
          params: {
            start_date: startDate || undefined,
            end_date: endDate || undefined,
            status: status || undefined,
            format: exportFormat,
            scope,
            skip: scope === "page" ? page * PAGE_SIZE : 0,
            limit: scope === "page" ? PAGE_SIZE : undefined,
          },
          responseType: "blob",
        },
      );

      const contentDisposition = response.headers["content-disposition"] as
        | string
        | undefined;
      const filenameMatch = contentDisposition?.match(/filename="?([^";]+)"?/i);
      const filename = filenameMatch?.[1] ??
        `${selectedReport}-${new Date().toISOString().slice(0, 10)}.${exportFormat}`;
      const objectUrl = URL.createObjectURL(response.data);
      const anchor = document.createElement("a");
      anchor.href = objectUrl;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(objectUrl);
    } catch (requestError: unknown) {
      const responseData = (requestError as {
        response?: { data?: Blob | { detail?: string } };
      }).response?.data;
      let message = "Unable to export this report.";
      if (responseData instanceof Blob) {
        try {
          const parsed = JSON.parse(await responseData.text()) as { detail?: string };
          message = parsed.detail ?? message;
        } catch {
          // Keep the fallback message for non-JSON server responses.
        }
      } else if (responseData && typeof responseData === "object" && "detail" in responseData) {
        message = responseData.detail ?? message;
      }
      setError(message);
    } finally {
      setExporting(false);
    }
  };

  if (loadingOverview) {
    return (
      <div className="flex min-h-64 items-center justify-center">
        <div className="flex items-center gap-3 text-sm text-slate-500">
          <RefreshCw className="h-5 w-5 animate-spin" />
          Loading reports...
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <div className="flex items-center gap-2">
            <BarChart3 className="h-6 w-6 text-blue-600" />
            <h1 className="text-2xl font-bold text-slate-900">
              Reports & Analytics
            </h1>
          </div>
          <p className="mt-1 text-sm text-slate-500">
            Review CRM records and operational statistics available to your role.
          </p>
          {summary && (
            <p className="mt-1 text-xs font-medium text-slate-400">
              Access level: {formatLabel(summary.role)}
            </p>
          )}
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => {
              setLoadingOverview(true);
              void loadOverview();
            }}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            <Printer className="h-4 w-4" />
            Print
          </button>
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-base font-semibold text-slate-800">
            Report Overview
          </h2>
          <span className="text-xs text-slate-400">
            {availableReports.length} reports available
          </span>
        </div>

        {summary && Object.keys(summary.statistics ?? {}).length > 0 ? (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {Object.entries(summary.statistics).flatMap(
              ([category, metrics]) =>
                Object.entries(metrics).map(([metric, value]) => {
                  const Icon = REPORT_ICONS[category] ?? BarChart3;
                  return (
                    <div
                      key={`${category}-${metric}`}
                      className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <p className="text-xs font-medium uppercase tracking-wide text-slate-400">
                            {REPORT_LABELS[category] ?? formatLabel(category)}
                          </p>
                          <p className="mt-2 text-sm text-slate-600">
                            {formatLabel(metric)}
                          </p>
                          <p className="mt-1 text-2xl font-bold text-slate-900">
                            {formatCell(value)}
                          </p>
                        </div>
                        <span className="rounded-lg bg-blue-50 p-2.5 text-blue-600">
                          <Icon className="h-5 w-5" />
                        </span>
                      </div>
                    </div>
                  );
                }),
            )}
          </div>
        ) : (
          <div className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-500">
            No summary statistics are currently available for your role.
          </div>
        )}
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="border-b border-slate-200 p-5">
          <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Detailed Reports
              </h2>
              <p className="mt-1 text-sm text-slate-500">
                Select a report category to view its database records.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={!records.length || exporting || loadingReport}
                onClick={() => void handleExport("csv", "page")}
                className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Download className="h-4 w-4" />
                Export page CSV
              </button>
              <button
                type="button"
                disabled={!reportData?.total || exporting || loadingReport}
                onClick={() => void handleExport("csv", "all")}
                className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Download className="h-4 w-4" />
                Export full CSV
              </button>
              <button
                type="button"
                disabled={!records.length || exporting || loadingReport}
                onClick={() => void handleExport("xlsx", "page")}
                className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <FileSpreadsheet className="h-4 w-4" />
                Export page Excel
              </button>
              <button
                type="button"
                disabled={!records.length || exporting || loadingReport}
                onClick={() => void handleExport("pdf", "page")}
                className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Download className="h-4 w-4" />
                Export page PDF
              </button>
              <button
                type="button"
                disabled={!reportData?.total || exporting || loadingReport}
                onClick={() => void handleExport("xlsx", "all")}
                className="inline-flex items-center justify-center gap-2 rounded-lg bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {exporting ? (
                  <RefreshCw className="h-4 w-4 animate-spin" />
                ) : (
                  <FileSpreadsheet className="h-4 w-4" />
                )}
                {exporting ? "Exporting..." : "Export Excel"}
              </button>
              <button
                type="button"
                disabled={!reportData?.total || exporting || loadingReport}
                onClick={() => void handleExport("pdf", "all")}
                className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Download className="h-4 w-4" />
                {exporting ? "Exporting..." : "Export PDF"}
              </button>
            </div>
          </div>

          <div className="mt-5 flex flex-wrap gap-2">
            {availableReports.map((report) => {
              const Icon = REPORT_ICONS[report] ?? FileSpreadsheet;
              const active = selectedReport === report;

              return (
                <button
                  key={report}
                  type="button"
                  onClick={() => handleReportChange(report)}
                  className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-sm font-medium transition ${
                    active
                      ? "border-blue-600 bg-blue-50 text-blue-700"
                      : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {REPORT_LABELS[report] ?? formatLabel(report)}
                </button>
              );
            })}
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 border-b border-slate-200 bg-slate-50 p-4 md:grid-cols-4">
          <label className="text-xs font-medium text-slate-600">
            Start date
            <input
              type="date"
              value={startDate}
              onChange={(event) => {
                setLoadingReport(true);
                setStartDate(event.target.value);
              }}
              className="mt-1 block w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            />
          </label>

          <label className="text-xs font-medium text-slate-600">
            End date
            <input
              type="date"
              value={endDate}
              onChange={(event) => {
                setLoadingReport(true);
                setEndDate(event.target.value);
              }}
              className="mt-1 block w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            />
          </label>

          <label className="text-xs font-medium text-slate-600">
            Status / type
            <input
              type="text"
              value={status}
              onChange={(event) => {
                setLoadingReport(true);
                setStatus(event.target.value);
              }}
              onKeyDown={(event) => {
                if (event.key === "Enter") handleApplyFilters();
              }}
              placeholder="e.g. ACTIVE"
              className="mt-1 block w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            />
          </label>

          <div className="flex items-end">
            <button
              type="button"
              onClick={handleApplyFilters}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-slate-900 px-3 py-2 text-sm font-medium text-white hover:bg-slate-800"
            >
              <Filter className="h-4 w-4" />
              Apply filters
            </button>
          </div>
        </div>

        <div className="flex flex-col justify-between gap-2 px-5 py-3 sm:flex-row sm:items-center">
          <p className="text-sm font-medium text-slate-700">
            {REPORT_LABELS[selectedReport] ?? "Select a report"}
          </p>
          <p className="text-xs text-slate-500">
            {reportData
              ? `${reportData.total} total records`
              : "No report loaded"}
          </p>
        </div>

        {loadingReport ? (
          <div className="flex min-h-48 items-center justify-center gap-2 text-sm text-slate-500">
            <RefreshCw className="h-4 w-4 animate-spin" />
            Loading records...
          </div>
        ) : records.length > 0 ? (
          <>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                <thead className="bg-slate-50">
                  <tr>
                    {columns.map((column) => (
                      <th
                        key={column}
                        className="whitespace-nowrap px-4 py-3 text-xs font-semibold uppercase tracking-wide text-slate-500"
                      >
                        {formatLabel(column)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {records.map((record, index) => (
                    <tr
                      key={`${selectedReport}-${String(record.id ?? index)}`}
                      className="hover:bg-slate-50"
                    >
                      {columns.map((column) => (
                        <td
                          key={column}
                          className="max-w-xs whitespace-nowrap px-4 py-3 text-slate-600"
                          title={formatCell(record[column])}
                        >
                          <span className="block max-w-xs truncate">
                            {formatCell(record[column])}
                          </span>
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="flex flex-col justify-between gap-3 border-t border-slate-200 px-5 py-4 sm:flex-row sm:items-center">
              <p className="text-xs text-slate-500">
                Showing {page * PAGE_SIZE + 1}–
                {Math.min((page + 1) * PAGE_SIZE, reportData?.total ?? 0)} of{" "}
                {reportData?.total ?? 0}
              </p>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={page === 0}
                  onClick={() => {
                    setLoadingReport(true);
                    setPage((current) => Math.max(0, current - 1));
                  }}
                  className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50 disabled:opacity-40"
                  aria-label="Previous page"
                >
                  <ChevronLeft className="h-4 w-4" />
                </button>
                <span className="text-xs text-slate-500">
                  Page {page + 1} of {totalPages}
                </span>
                <button
                  type="button"
                  disabled={page + 1 >= totalPages}
                  onClick={() => {
                    setLoadingReport(true);
                    setPage((current) =>
                      Math.min(totalPages - 1, current + 1),
                    );
                  }}
                  className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50 disabled:opacity-40"
                  aria-label="Next page"
                >
                  <ChevronRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          </>
        ) : (
          <div className="flex min-h-48 flex-col items-center justify-center px-6 text-center">
            <Search className="h-8 w-8 text-slate-300" />
            <p className="mt-3 text-sm font-medium text-slate-700">
              No records found
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Try changing the date range or status filter.
            </p>
          </div>
        )}
      </section>
    </div>
  );
}
