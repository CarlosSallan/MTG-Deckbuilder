import type { ReactNode } from "react";
import { t } from "../settings";

interface Props {
  children: ReactNode;
  isError?: boolean;
  onRetry?: () => void;
}

export default function Notice({ children, isError, onRetry }: Props) {
  let className = "notice";
  let role = "status";
  if (isError) {
    className = "notice notice-error";
    role = "alert";
  }
  return (
    <div className={className} role={role}>
      <p>{children}</p>
      {onRetry && (
        <button type="button" className="quiet" onClick={onRetry}>
          {t("tryAgain")}
        </button>
      )}
    </div>
  );
}
