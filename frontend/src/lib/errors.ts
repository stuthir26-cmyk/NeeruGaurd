import { ApiError } from "../api/client";
import type { Copy } from "../types";

export function errorText(error: unknown, copy: Copy): string {
  if (error instanceof ApiError) {
    if (error.isNetwork) return copy.errOffline;
    if (error.isAuth) return copy.errAuth;
    if (error.details.length > 0) {
      return error.details
        .map((d) => (d.row ? `${copy.row} ${d.row}: ${d.message}` : d.message))
        .slice(0, 3)
        .join(" · ");
    }
    return error.message;
  }
  return error instanceof Error ? error.message : String(error);
}
