import { useCallback, useEffect, useState } from "react";
import { getJson } from "./api";

export interface ApiData<T> {
  data: T | undefined;
  reload: () => void;
}

/** Fetch a path from the API, again every refreshMs if it's above 0. */
export function useApi<T>(path: string, refreshMs = 0): ApiData<T> {
  const [loaded, setLoaded] = useState<{ path: string; data: T }>();
  const [version, setVersion] = useState(0);

  useEffect(() => {
    let current = true;
    const load = () => {
      getJson<T>(path)
        .then((data) => {
          if (current) setLoaded({ path, data });
        })
        // A failed poll keeps the last data; the next one tries again.
        .catch(() => undefined);
    };
    load();
    const timer = refreshMs > 0 ? setInterval(load, refreshMs) : undefined;
    return () => {
      current = false;
      clearInterval(timer);
    };
  }, [path, refreshMs, version]);

  const reload = useCallback(() => {
    setVersion((v) => v + 1);
  }, []);

  return { data: loaded?.path === path ? loaded.data : undefined, reload };
}
