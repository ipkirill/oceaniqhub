import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  fetchAuthMe,
  lockSession,
  setForbiddenHandler,
  unlockWithPassword,
  type AuthRole,
  type AuthStatus,
} from "../api";
import { useLocale } from "./useLocale";

type AuthContextValue = {
  role: AuthRole;
  ready: boolean;
  canAdmin: boolean;
  canDeveloper: boolean;
  openUnlock: (hint?: "admin" | "developer") => void;
  lock: () => Promise<void>;
  refresh: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

const RANK: Record<AuthRole, number> = { guest: 0, admin: 1, developer: 2 };

export function AuthProvider({ children }: { children: ReactNode }) {
  const { t } = useLocale();
  const [status, setStatus] = useState<AuthStatus | null>(null);
  const [ready, setReady] = useState(false);
  const [unlockOpen, setUnlockOpen] = useState(false);
  const [unlockHint, setUnlockHint] = useState<"admin" | "developer">("admin");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const me = await fetchAuthMe();
      setStatus(me);
    } catch {
      setStatus({
        role: "guest",
        expires_at: 0,
        admin_configured: true,
        developer_configured: true,
      });
    } finally {
      setReady(true);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const openUnlock = useCallback((hint: "admin" | "developer" = "admin") => {
    setUnlockHint(hint);
    setPassword("");
    setError(null);
    setUnlockOpen(true);
  }, []);

  useEffect(() => {
    setForbiddenHandler(() => openUnlock("admin"));
    return () => setForbiddenHandler(null);
  }, [openUnlock]);

  useEffect(() => {
    const role = status?.role ?? "guest";
    document.documentElement.dataset.role = role;
  }, [status?.role]);

  const lock = useCallback(async () => {
    const me = await lockSession();
    setStatus(me);
  }, []);

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!password.trim() || busy) return;
    setBusy(true);
    setError(null);
    try {
      const session = await unlockWithPassword(password);
      setStatus({
        role: session.role,
        expires_at: session.expires_at,
        admin_configured: status?.admin_configured ?? true,
        developer_configured: status?.developer_configured ?? true,
      });
      setUnlockOpen(false);
      setPassword("");
      await refresh();
    } catch {
      setError(t("auth.wrong_password"));
    } finally {
      setBusy(false);
    }
  };

  const role: AuthRole = status?.role ?? "guest";
  const canAdmin = RANK[role] >= RANK.admin;
  const canDeveloper = RANK[role] >= RANK.developer;

  const value = useMemo(
    () => ({ role, ready, canAdmin, canDeveloper, openUnlock, lock, refresh }),
    [role, ready, canAdmin, canDeveloper, openUnlock, lock, refresh],
  );

  return (
    <AuthContext.Provider value={value}>
      {children}
      <AnimatePresence>
        {unlockOpen ? (
          <motion.div
            className="auth-modal-backdrop"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.28 }}
            onClick={() => !busy && setUnlockOpen(false)}
          >
            <motion.form
              className="auth-modal"
              initial={{ opacity: 0, y: 28, scale: 0.96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 16, scale: 0.97 }}
              transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
              onClick={(ev) => ev.stopPropagation()}
              onSubmit={(ev) => void onSubmit(ev)}
            >
              <p className="auth-modal-brand">OceaniqHub</p>
              <h2 className="auth-modal-title">{t("auth.unlock_title")}</h2>
              <p className="auth-modal-lead">
                {unlockHint === "developer" ? t("auth.unlock_lead_dev") : t("auth.unlock_lead")}
              </p>
              <label className="auth-modal-label" htmlFor="oceaniq-unlock">
                {t("auth.password")}
              </label>
              <input
                id="oceaniq-unlock"
                className="auth-modal-input"
                type="password"
                autoFocus
                autoComplete="current-password"
                value={password}
                disabled={busy}
                onChange={(ev) => setPassword(ev.target.value)}
                placeholder={t("auth.password_placeholder")}
              />
              {error ? <p className="auth-modal-error">{error}</p> : null}
              <div className="auth-modal-actions">
                <button
                  type="button"
                  className="btn"
                  disabled={busy}
                  onClick={() => setUnlockOpen(false)}
                >
                  {t("auth.cancel")}
                </button>
                <button type="submit" className="btn auth-modal-submit" disabled={busy || !password.trim()}>
                  {busy ? t("auth.unlocking") : t("auth.unlock")}
                </button>
              </div>
              <p className="auth-modal-foot">{t("auth.session_note")}</p>
            </motion.form>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
