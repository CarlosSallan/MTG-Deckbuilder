import { useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { api, login } from "../api";
import { IdentityStrip } from "../components/Mana";
import Notice from "../components/Notice";
import SettingsMenu from "../components/SettingsMenu";
import { COLORS } from "../data";
import { getErrorText } from "../errors";
import { t } from "../settings";

interface FieldErrors {
  username?: string;
  email?: string;
  password?: string;
}

// Same rules as the API, to say what is wrong next to each field
function checkNewAccount(username: string, email: string, password: string) {
  const errors: FieldErrors = {};
  if (!/^[A-Za-z0-9_]{3,30}$/.test(username)) {
    errors.username = t("badUserName");
  }
  if (!/^\S+@\S+\.\S+$/.test(email)) {
    errors.email = t("badEmail");
  }
  if (password.length < 8) {
    errors.password = t("badPassword");
  }
  return errors;
}

function checkLogin(username: string, password: string) {
  const errors: FieldErrors = {};
  if (!username) {
    errors.username = t("noUserName");
  }
  if (!password) {
    errors.password = t("noPassword");
  }
  return errors;
}

interface FieldProps {
  label: string;
  name: string;
  type?: string;
  autoComplete: string;
  hint?: string;
  error?: string;
  value: string;
  onChange: (value: string) => void;
}

function Field({ label, name, type = "text", autoComplete, hint, error, value, onChange }: FieldProps) {
  return (
    <div className="field">
      <label htmlFor={name}>{label}</label>
      <input
        id={name}
        name={name}
        type={type}
        autoComplete={autoComplete}
        aria-invalid={Boolean(error)}
        aria-describedby={`${name}-help`}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
      <small id={`${name}-help`}>
        {error && <span className="field-error">{error}</span>}
        {!error && hint}
      </small>
    </div>
  );
}

export default function Login({ onSettings }: { onSettings: () => void }) {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [isNew, setIsNew] = useState(false);
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [error, setError] = useState("");
  const [isSending, setIsSending] = useState(false);

  let action = t("logIn");
  let passwordType = "current-password"; // for the password manager of the browser
  let passwordHint;
  if (isNew) {
    action = t("createAccount");
    passwordType = "new-password";
    passwordHint = t("passwordHint");
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    let errors = checkLogin(username.trim(), password);
    if (isNew) {
      errors = checkNewAccount(username.trim(), email.trim(), password);
    }
    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) {
      return;
    }

    setIsSending(true);
    try {
      if (isNew) {
        await api("POST", "/auth/register", { username: username.trim(), email: email.trim(), password });
      }
      await login(username.trim(), password);
      navigate("/decks");
    } catch (e) {
      setError(
        getErrorText(e, {
          400: t("emailRejected"),
          401: t("wrongLogin"),
          409: t("accountExists"),
        }),
      );
      setIsSending(false);
    }
  }

  function changeMode(newMode: boolean) {
    setIsNew(newMode);
    setFieldErrors({});
    setError("");
  }

  return (
    <div className="login">
      <form className="panel" onSubmit={handleSubmit} noValidate>
        <IdentityStrip colors={COLORS} />
        <h1>DeckForge</h1>
        <p className="muted">{t("slogan")}</p>
        <div className="segmented">
          <button type="button" aria-pressed={!isNew} onClick={() => changeMode(false)}>{t("logIn")}</button>
          <button type="button" aria-pressed={isNew} onClick={() => changeMode(true)}>{t("createAccount")}</button>
        </div>
        {params.has("expired") && !error && <Notice>{t("sessionExpired")}</Notice>}
        {error && <Notice isError>{error}</Notice>}
        <Field label={t("userName")} name="username" autoComplete="username" error={fieldErrors.username} value={username} onChange={setUsername} />
        {isNew && <Field label={t("email")} name="email" type="email" autoComplete="email" error={fieldErrors.email} value={email} onChange={setEmail} />}
        <Field
          label={t("password")}
          name="password"
          type="password"
          autoComplete={passwordType}
          hint={passwordHint}
          error={fieldErrors.password}
          value={password}
          onChange={setPassword}
        />
        <button type="submit" disabled={isSending}>{action}</button>
        <SettingsMenu onChange={onSettings} />
      </form>
    </div>
  );
}
