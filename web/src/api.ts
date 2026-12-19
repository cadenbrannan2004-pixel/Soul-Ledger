import { useState, useEffect, useCallback } from "react";
import type { Draft, Hero, Prediction } from "./model";

const offline =
  "Can’t reach SoulLedger. Start the local API on port 8000, then retry.";

async function request<T>(
  path: string,
  signal: AbortSignal,
  body?: Draft,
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

function useRequest<T>(load: (signal: AbortSignal) => Promise<T>) {
  const [state, setState] = useState<Load<T>>({});
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    load(signal).then(
      (data) => {
        if (!signal.aborted) setState({ data });
      },
      (error) => {
        if (!signal.aborted)
          setState({
            error: error instanceof TypeError ? offline : error.message,
          });
      },
    );
    return () => controller.abort();
  }, [load, attempt]);
  return {
    ...state,
    retry() {
      setState({});
      setAttempt((n) => n + 1);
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
