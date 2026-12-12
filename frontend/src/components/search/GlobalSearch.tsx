import { useEffect, useMemo, useRef, useState } from "react";
import { LoaderCircle, Search } from "lucide-react";
import { useNavigate } from "react-router-dom";
import api from "../../services/api";
import { getApiErrorMessage } from "../../services/apiError";

interface SearchResult {
  entity_type: string;
  id: number;
  label: string;
  description: string | null;
  href: string;
}

interface SearchGroup {
  key: string;
  label: string;
  results: SearchResult[];
}

interface GlobalSearchResponse {
  query: string;
  groups: SearchGroup[];
  total: number;
}

const MIN_QUERY_LENGTH = 2;
const RESULT_LIMIT = 5;

function entityLabel(entityType: string): string {
  const labels: Record<string, string> = {
    institution: "Institution",
    contact: "Contact",
    lead: "Lead",
    trainer: "Trainer",
    training_program: "Training program",
    batch: "Batch",
    school_partnership: "School partnership",
    college_engagement: "College engagement",
  };
  return labels[entityType] ?? "CRM record";
}

export default function GlobalSearch() {
  const navigate = useNavigate();
  const rootRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState("");
  const [groups, setGroups] = useState<SearchGroup[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [isFocused, setIsFocused] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);
  const [retryKey, setRetryKey] = useState(0);

  const results = useMemo(
    () => groups.flatMap((group) => group.results),
    [groups],
  );
  const resultIndices = useMemo(
    () =>
      new Map(
        results.map((result, index) => [
          `${result.entity_type}-${result.id}`,
          index,
        ]),
      ),
    [results],
  );
  const trimmedQuery = query.trim();
  const hasValidQuery = trimmedQuery.length >= MIN_QUERY_LENGTH;
  const dropdownOpen = isFocused;

  useEffect(() => {
    if (!hasValidQuery) return;

    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => {
      setLoading(true);
      setError("");

      void api
        .get<GlobalSearchResponse>("/search/", {
          params: { q: trimmedQuery, limit: RESULT_LIMIT },
          signal: controller.signal,
        })
        .then((response) => {
          if (controller.signal.aborted) return;
          setGroups(response.data.groups ?? []);
          setActiveIndex(-1);
        })
        .catch((requestError: unknown) => {
          if (controller.signal.aborted) return;
          setGroups([]);
          setError(
            getApiErrorMessage(requestError, "Unable to search CRM records."),
          );
        })
        .finally(() => {
          if (!controller.signal.aborted) setLoading(false);
        });
    }, 300);

    return () => {
      window.clearTimeout(timeoutId);
      controller.abort();
    };
  }, [hasValidQuery, retryKey, trimmedQuery]);

  useEffect(() => {
    const handlePointerDown = (event: PointerEvent) => {
      if (
        event.target instanceof Node &&
        !rootRef.current?.contains(event.target)
      ) {
        setIsFocused(false);
      }
    };
    document.addEventListener("pointerdown", handlePointerDown);
    return () => document.removeEventListener("pointerdown", handlePointerDown);
  }, []);

  const selectResult = (result: SearchResult) => {
    setQuery("");
    setGroups([]);
    setError("");
    setActiveIndex(-1);
    setIsFocused(false);
    navigate(result.href);
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Escape") {
      event.preventDefault();
      setQuery("");
      setGroups([]);
      setError("");
      setActiveIndex(-1);
      setIsFocused(false);
      inputRef.current?.blur();
      return;
    }

    if (event.key === "ArrowDown" && results.length > 0) {
      event.preventDefault();
      setActiveIndex((current) => (current + 1) % results.length);
      return;
    }

    if (event.key === "ArrowUp" && results.length > 0) {
      event.preventDefault();
      setActiveIndex(
        (current) => (current <= 0 ? results.length - 1 : current - 1),
      );
      return;
    }

    if (event.key === "Enter" && results.length > 0) {
      event.preventDefault();
      selectResult(results[activeIndex >= 0 ? activeIndex : 0]);
    }
  };

  return (
    <div ref={rootRef} className="relative min-w-0 flex-1">
      <Search
        size={17}
        aria-hidden="true"
        className="pointer-events-none absolute left-3 top-1/2 z-10 -translate-y-1/2 text-slate-400"
      />
      <input
        ref={inputRef}
        type="search"
        value={query}
        onChange={(event) => {
          const nextQuery = event.target.value;
          setQuery(nextQuery);
          setGroups([]);
          setError("");
          setLoading(nextQuery.trim().length >= MIN_QUERY_LENGTH);
          setActiveIndex(-1);
        }}
        onFocus={() => setIsFocused(true)}
        onKeyDown={handleKeyDown}
        placeholder="Search CRM..."
        aria-label="Search CRM"
        aria-autocomplete="list"
        aria-controls="global-search-results"
        aria-expanded={dropdownOpen}
        aria-activedescendant={
          activeIndex >= 0 && results[activeIndex]
            ? `global-search-${results[activeIndex].entity_type}-${results[activeIndex].id}`
            : undefined
        }
        className="h-10 w-full rounded-lg border border-slate-200 bg-slate-50 pl-9 pr-3 text-sm text-slate-700 outline-none transition focus:border-blue-400 focus:bg-white focus:ring-2 focus:ring-blue-100"
      />

      {dropdownOpen && (
        <div
          id="global-search-results"
          role="listbox"
          aria-label="CRM search results"
          aria-busy={loading}
          className="absolute left-1/2 top-12 z-50 max-h-[min(70vh,32rem)] -translate-x-1/2 overflow-y-auto rounded-xl border border-slate-200 bg-white py-2 shadow-xl sm:left-0 sm:translate-x-0"
          style={{ width: "min(28rem, calc(100vw - 1rem))" }}
        >
          {!hasValidQuery ? (
            <p className="px-4 py-3 text-sm text-slate-500">
              Enter at least {MIN_QUERY_LENGTH} characters to search.
            </p>
          ) : loading ? (
            <div className="flex items-center gap-2 px-4 py-4 text-sm text-slate-500">
              <LoaderCircle size={16} className="animate-spin" />
              Searching CRM records...
            </div>
          ) : error ? (
            <div className="px-4 py-3" role="alert">
              <p className="text-sm text-red-700">{error}</p>
              <button
                type="button"
                onClick={() => setRetryKey((current) => current + 1)}
                className="mt-2 text-xs font-semibold text-blue-700 hover:text-blue-900"
              >
                Try again
              </button>
            </div>
          ) : results.length === 0 ? (
            <p className="px-4 py-3 text-sm text-slate-500">
              No matching CRM records found.
            </p>
          ) : (
            <>
              {groups.map((group) => (
                <section
                  key={group.key}
                  role="group"
                  aria-label={group.label}
                >
                  <h3 className="px-4 pb-1 pt-2 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                    {group.label}
                  </h3>
                  {group.results.map((result) => {
                    const index =
                      resultIndices.get(`${result.entity_type}-${result.id}`) ??
                      -1;
                    const selected = index === activeIndex;
                    return (
                      <button
                        key={`${result.entity_type}-${result.id}`}
                        id={`global-search-${result.entity_type}-${result.id}`}
                        type="button"
                        role="option"
                        aria-selected={selected}
                        onMouseDown={(event) => event.preventDefault()}
                        onMouseEnter={() => setActiveIndex(index)}
                        onClick={() => selectResult(result)}
                        className={`block w-full px-4 py-2.5 text-left transition ${
                          selected ? "bg-blue-50" : "hover:bg-slate-50"
                        }`}
                      >
                        <span className="flex items-center justify-between gap-3">
                          <span className="min-w-0 truncate text-sm font-medium text-slate-800">
                            {result.label}
                          </span>
                          <span className="shrink-0 text-[10px] font-medium text-slate-400">
                            {entityLabel(result.entity_type)}
                          </span>
                        </span>
                        {result.description && (
                          <span className="mt-0.5 block truncate text-xs text-slate-500">
                            {result.description}
                          </span>
                        )}
                      </button>
                    );
                  })}
                </section>
              ))}
              <p className="border-t border-slate-100 px-4 pt-2 text-[11px] text-slate-400">
                {results.length} result{results.length === 1 ? "" : "s"} · Use
                arrow keys and Enter to open
              </p>
            </>
          )}
        </div>
      )}
    </div>
  );
}
