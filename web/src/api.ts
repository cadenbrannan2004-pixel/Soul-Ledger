import { useState, useEffect, useRef, useCallback } from "react";
import type { Draft, Hero, Prediction } from "./model";

import type { components } from "./schema";

const offline =
  "Can’t reach SoulLedger. Start the local API on port 8000, then retry.";

async function request<T>(
  path: string,
  signal: AbortSignal,
  body?: Draft | components["schemas"]["BuildsRequest"],
): Promise<T> {
  const response = await fetch(path, {
    signal,
    ...(body && {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  });
  // Vite returns a non-JSON 500 when the local service is stopped.
  const data = await response.json().catch(() => null);
  if (response.status === 503 && typeof data?.detail === "string") {
    throw new Error(data.detail);
  }
  if (response.status === 400 || response.status === 422) {
    throw new Error(
      "Invalid roster. Edit the teams and check your hero, then try again.",
    );
  }
  if (!response.ok || !data) throw new Error(offline);
  return data;
}

type Load<T> = { data: T; error?: never } | { data?: never; error?: string };

function useRequest<T>(
  load: (signal: AbortSignal) => Promise<T>,
  enabled = true,
) {
  const [state, setState] = useState<Load<T> & { load: typeof load }>();
  const current = state?.load === load ? state : undefined;
  useEffect(() => {
    if (!enabled || current) return;
    const controller = new AbortController();
    const { signal } = controller;
    // The service can wait up to 14 seconds for community builds.
    const timer = setTimeout(() => {
      controller.abort();
      setState({
        load,
        error: "SoulLedger took too long to respond. Please retry.",
      });
    }, 15_000);
    load(signal).then(
      (data) => {
        if (!signal.aborted) setState({ load, data });
      },
      (error) => {
        if (!signal.aborted)
          setState({
            load,
            error: error instanceof TypeError ? offline : error.message,
          });
      },
    );
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [load, current, enabled]);
  const heading = useRef<HTMLHeadingElement>(null);
  const retried = useRef<typeof load | null>(null);
  useEffect(() => {
    if (current && retried.current === load) {
      retried.current = null;
      if (current.data && document.activeElement === document.body) {
        heading.current?.focus();
      }
    }
  }, [load, current]);
  return {
    heading,
    data: current?.data,
    error: current?.error,
    retry: () => {
      retried.current = load;
      setState(undefined);
    },
  };
}

async function loadHeroes(signal: AbortSignal) {
  const heroes = await request<Hero[]>("/api/heroes", signal);
  const choices = heroes.filter((hero) => hero.selectable);
  if (choices.length < 12)
    throw new Error(
      "Not enough selectable heroes. Refresh the service’s game assets and retry.",
    );
  return choices;
}

export function useHeroes() {
  return useRequest(loadHeroes);
}

export function useMatchup(draft: Draft) {
  const load = useCallback(
    (signal: AbortSignal) => request<Prediction>("/api/matchup", signal, draft),
    [draft],
  );
  return useRequest(load);
}

export function useBuyPlan(draft: Draft) {
  return useRequest(
    useCallback(
      (signal: AbortSignal) =>
        request<components["schemas"]["BuyPlan"]>(
          "/api/buy-plan",
          signal,
          draft,
        ),
      [draft],
    ),
  );
}

export function useBuilds(hero_id: number, enemies?: number[], enabled = true) {
  // Recreating an equivalent roster must not invalidate completed fit notes.
  const roster = enemies?.join(",") || undefined;
  const load = useCallback(
    (signal: AbortSignal) =>
      request<components["schemas"]["BuildRanking"]>("/api/builds", signal, {
        hero_id,
        enemy_team: roster?.split(",").map(Number),
      }),
    [hero_id, roster],
  );
  return useRequest(load, enabled);
}
