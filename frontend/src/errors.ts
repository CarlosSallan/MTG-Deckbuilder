import { ApiError } from "./api";
import { t } from "./settings";
import type { TextKey } from "./texts";

const TEXTS: Record<number, TextKey> = {
  0: "errorNoServer",
  400: "errorBadData",
  403: "errorForbidden",
  404: "errorNotFound",
  409: "errorConflict",
  503: "errorNoDatabase",
};

// What the user reads when a call fails. Each screen can give its own texts by status code.
export function getErrorText(error: unknown, texts: Record<number, string> = {}) {
  if (!(error instanceof ApiError)) {
    return t("errorPage");
  }
  if (texts[error.status]) {
    return texts[error.status];
  }
  if (TEXTS[error.status]) {
    return t(TEXTS[error.status]);
  }
  // The same code is in the logs of the API
  return t("errorServer", { code: error.requestId });
}
