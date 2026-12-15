import { useState } from "react";
import { Navigate, NavLink, Outlet, Route, Routes, useNavigate } from "react-router";
import { getRole, getUser, logout } from "./api";
import SettingsMenu from "./components/SettingsMenu";
import Admin from "./pages/Admin";
import Login from "./pages/Login";
import Decks from "./pages/Decks";
import DeckBuilder from "./pages/DeckBuilder";
import Explorer from "./pages/Explorer";
import Library from "./pages/Library";
import { t } from "./settings";

function Layout({ onSettings }: { onSettings: () => void }) {
  const navigate = useNavigate();
  const user = getUser();
  if (!user) {
    return <Navigate to="/login" replace />;
  }

  async function handleLogout() {
    try {
      await logout();
    } finally {
      navigate("/login");
    }
  }

  return (
    <>
      <header className="topbar">
        <span className="brand">DeckForge</span>
        <nav>
          <NavLink to="/decks">{t("decks")}</NavLink>
          <NavLink to="/explorer">{t("commanders")}</NavLink>
          <NavLink to="/library">{t("cards")}</NavLink>
          {getRole() === "admin" && <NavLink to="/admin">{t("admin")}</NavLink>}
        </nav>
        <SettingsMenu onChange={onSettings} />
        <span className="user">
          {user}
          <button className="link" onClick={handleLogout}>{t("logOut")}</button>
        </span>
      </header>
      <main>
        <Outlet />
      </main>
      <footer>{t("legal")}</footer>
    </>
  );
}

export default function App() {
  // Changing this number draws everything again with the new language or currency
  const [version, setVersion] = useState(0);

  function handleSettings() {
    setVersion(version + 1);
  }

  return (
    <Routes>
      <Route path="/login" element={<Login onSettings={handleSettings} />} />
      <Route element={<Layout onSettings={handleSettings} />}>
        <Route path="/decks" element={<Decks />} />
        <Route path="/decks/:id" element={<DeckBuilder />} />
        <Route path="/explorer" element={<Explorer />} />
        <Route path="/library" element={<Library />} />
        <Route path="/admin" element={<Admin />} />
      </Route>
      <Route path="*" element={<Navigate to="/decks" replace />} />
    </Routes>
  );
}
