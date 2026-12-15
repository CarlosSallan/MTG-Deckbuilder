import { useEffect, useState } from "react";
import { api, getUser } from "../api";
import { getErrorText } from "../errors";
import { t } from "../settings";
import Dialog from "./Dialog";
import Notice from "./Notice";

const PAGE_SIZE = 20;

interface User {
  id: string;
  username: string;
  email: string;
  role: string;
}

interface UserResult {
  total: number;
  users: User[];
}

export default function UserList() {
  const [result, setResult] = useState<UserResult | null>(null);
  const [role, setRole] = useState("");
  const [page, setPage] = useState(1);
  const [attempt, setAttempt] = useState(0);
  const [toDelete, setToDelete] = useState<User | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let ignore = false; // a slow answer must not replace a newer one
    const params = new URLSearchParams({ page: String(page), limit: String(PAGE_SIZE) });
    if (role) {
      params.set("role", role);
    }
    api<UserResult>("GET", `/users?${params}`)
      .then((data) => {
        if (ignore) {
          return;
        }
        setResult(data);
        if (data.users.length === 0 && page > 1) {
          setPage(page - 1);
        }
      })
      .catch((e) => {
        if (!ignore) {
          setError(getErrorText(e));
        }
      });
    return () => {
      ignore = true;
    };
  }, [role, page, attempt]);

  function reload() {
    setError("");
    setAttempt(attempt + 1);
  }

  async function changeRole(user: User, newRole: string) {
    setError("");
    try {
      await api("PUT", `/users/${user.id}/role`, { role: newRole });
      setAttempt(attempt + 1);
    } catch (e) {
      setError(getErrorText(e));
    }
  }

  async function deleteUser(user: User) {
    setError("");
    setToDelete(null);
    try {
      await api("DELETE", `/users/${user.id}`);
      setAttempt(attempt + 1);
    } catch (e) {
      setError(getErrorText(e));
    }
  }

  // An admin can't change or delete their own account here, so there is always one left
  function isMe(user: User) {
    return user.username === getUser()?.toLowerCase();
  }

  return (
    <section>
      <div className="admin-title">
        <h2>{t("users")}</h2>
        <label>
          {t("role")}{" "}
          <select
            value={role}
            onChange={(e) => {
              setRole(e.target.value);
              setPage(1);
            }}
          >
            <option value="">{t("allRoles")}</option>
            <option value="user">{t("roleUser")}</option>
            <option value="admin">{t("roleAdmin")}</option>
          </select>
        </label>
      </div>
      {error && (
        <Notice isError onRetry={reload}>
          {error}
        </Notice>
      )}
      {!result && !error && <p className="muted" role="status">{t("loadingData")}</p>}
      {result && (
        <div className="table-box">
          <table className="admin-table">
            <thead>
              <tr>
                <th scope="col">{t("userName")}</th>
                <th scope="col">{t("email")}</th>
                <th scope="col">{t("role")}</th>
                <td />
              </tr>
            </thead>
            <tbody>
              {result.users.map((user) => (
                <tr key={user.id}>
                  <td>
                    {user.username} {isMe(user) && <span className="muted">{t("you")}</span>}
                  </td>
                  <td>{user.email}</td>
                  <td>
                    <select
                      aria-label={t("roleOf", { name: user.username })}
                      value={user.role}
                      disabled={isMe(user)}
                      onChange={(e) => changeRole(user, e.target.value)}
                    >
                      <option value="user">{t("roleUser")}</option>
                      <option value="admin">{t("roleAdmin")}</option>
                    </select>
                  </td>
                  <td>
                    {!isMe(user) && (
                      <button type="button" className="quiet" onClick={() => setToDelete(user)}>{t("delete")}</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {result && result.total > PAGE_SIZE && (
        <div className="pages">
          <button type="button" className="quiet" disabled={page === 1} onClick={() => setPage(page - 1)}>
            {t("previous")}
          </button>
          <button type="button" className="quiet" disabled={page * PAGE_SIZE >= result.total} onClick={() => setPage(page + 1)}>
            {t("next")}
          </button>
        </div>
      )}
      {toDelete && (
        <Dialog label={t("deleteUser")} onClose={() => setToDelete(null)}>
          <h2>{t("deleteQuestion", { name: toDelete.username })}</h2>
          <p className="muted">{t("deleteUserWarning")}</p>
          <div className="actions">
            <button type="button" className="danger" onClick={() => deleteUser(toDelete)}>{t("deleteUser")}</button>
            <button type="button" className="quiet" onClick={() => setToDelete(null)}>{t("keepIt")}</button>
          </div>
        </Dialog>
      )}
    </section>
  );
}
