import { test, expect } from "vitest";
import { countRequests, timestamp } from "./format";
test("request counts", () => {
  expect([0, 1, 10000].map(countRequests)).toEqual([
    "0 requests",
    "1 request",
    "10,000 requests",
  ]);
});
test("timestamp switches to a date at seven days", () => {
  const now = Date.UTC(2026, 1, 10);
  expect(timestamp(now, now)).toBe("Just now");
  expect(timestamp(now - 60000, now)).toBe("1 minute ago");
  expect(timestamp(now - 6 * 86400000, now)).not.toContain("2026");
  expect(timestamp(now - 7 * 86400000, now)).toContain("2026");
});
