import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { stubApi } from "./testing";
import { useApi } from "./useApi";

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it("fetches the path again every refreshMs", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const routes: Record<string, unknown> = { "GET /api/x": { n: 1 } };
  stubApi(routes);
  const { result } = renderHook(() => useApi<{ n: number }>("/api/x", 1000));
  await waitFor(() => {
    expect(result.current.data).toEqual({ n: 1 });
  });
  routes["GET /api/x"] = { n: 2 };
  await act(() => vi.advanceTimersByTimeAsync(1000));
  await waitFor(() => {
    expect(result.current.data).toEqual({ n: 2 });
  });
});

it("keeps the last data when a fetch fails", async () => {
  const routes: Record<string, unknown> = { "GET /api/x": { n: 1 } };
  stubApi(routes);
  const { result } = renderHook(() => useApi<{ n: number }>("/api/x"));
  await waitFor(() => {
    expect(result.current.data).toEqual({ n: 1 });
  });
  delete routes["GET /api/x"];
  act(() => {
    result.current.reload();
  });
  await new Promise((resolve) => setTimeout(resolve, 20));
  expect(result.current.data).toEqual({ n: 1 });
});

it("reloads on demand and forgets data from another path", async () => {
  const fetchStub = stubApi({ "GET /api/a": "a", "GET /api/b": "b" });
  const { result, rerender } = renderHook(({ path }) => useApi<string>(path), {
    initialProps: { path: "/api/a" },
  });
  await waitFor(() => {
    expect(result.current.data).toBe("a");
  });
  act(() => {
    result.current.reload();
  });
  await waitFor(() => {
    expect(fetchStub).toHaveBeenCalledTimes(2);
  });
  rerender({ path: "/api/b" });
  expect(result.current.data).toBeUndefined();
  await waitFor(() => {
    expect(result.current.data).toBe("b");
  });
});
