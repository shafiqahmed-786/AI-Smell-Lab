"use client";
import { useEffect, useState } from "react";

/** false on first render, true one frame later: lets CSS transitions animate from the initial state. */
export function useMountedFrame(key: unknown = 0): boolean {
  const [on, setOn] = useState(false);
  useEffect(() => {
    setOn(false);
    let a = 0, b = 0;
    a = requestAnimationFrame(() => { b = requestAnimationFrame(() => setOn(true)); });
    return () => { cancelAnimationFrame(a); cancelAnimationFrame(b); };
  }, [key]);
  return on;
}
