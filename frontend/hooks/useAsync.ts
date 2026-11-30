"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiRequestError } from "@/lib/api";

export interface AsyncState<T> { data: T | null; error: ApiRequestError | Error | null; loading: boolean; reload: () => void }

/** Load data on mount / when deps change; cancels the previous request; exposes reload(). */
export function useAsync<T>(fn: (signal: AbortSignal) => Promise<T>, deps: ReadonlyArray<unknown> = []): AsyncState<T> {
  const [state, setState] = useState<{ data: T | null; error: Error | null; loading: boolean }>({ data: null, error: null, loading: true });
  const [tick, setTick] = useState(0);
  const fnRef = useRef(fn);
  fnRef.current = fn;
  useEffect(() => {
    const ctrl = new AbortController();
    setState((s) => ({ ...s, loading: true, error: null }));
    fnRef.current(ctrl.signal).then(
      (data) => { if (!ctrl.signal.aborted) setState({ data, error: null, loading: false }); },
      (error: unknown) => { if (!ctrl.signal.aborted) setState({ data: null, error: error instanceof Error ? error : new Error(String(error)), loading: false }); },
    );
    return () => ctrl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);
  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { ...state, reload };
}

export interface RunState<A extends unknown[], T> { run: (...args: A) => Promise<T | null>; data: T | null; error: Error | null; loading: boolean; reset: () => void }

/** Imperative request (button press). Starting a new run aborts the previous one; stale results are ignored. */
export function useRun<A extends unknown[], T>(fn: (signal: AbortSignal, ...args: A) => Promise<T>): RunState<A, T> {
  const [state, setState] = useState<{ data: T | null; error: Error | null; loading: boolean }>({ data: null, error: null, loading: false });
  const ctrlRef = useRef<AbortController | null>(null);
  const fnRef = useRef(fn);
  fnRef.current = fn;
  useEffect(() => () => ctrlRef.current?.abort(), []);
  const run = useCallback(async (...args: A) => {
    ctrlRef.current?.abort();
    const ctrl = new AbortController();
    ctrlRef.current = ctrl;
    setState((s) => ({ ...s, loading: true, error: null }));
    try {
      const data = await fnRef.current(ctrl.signal, ...args);
      if (ctrl.signal.aborted) return null;
      setState({ data, error: null, loading: false });
      return data;
    } catch (e) {
      if (ctrl.signal.aborted) return null;
      setState((s) => ({ data: s.data, error: e instanceof Error ? e : new Error(String(e)), loading: false }));
      return null;
    }
  }, []);
  const reset = useCallback(() => { ctrlRef.current?.abort(); setState({ data: null, error: null, loading: false }); }, []);
  return { ...state, run, reset };
}
