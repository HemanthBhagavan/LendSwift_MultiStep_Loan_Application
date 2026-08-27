import { useEffect, useRef, useState } from "react";
import axios from "axios";
import { LogIn, LogOut } from "lucide-react";

// REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
axios.defaults.withCredentials = true;

export function GoogleSignIn({ user, onUser, onLogout }) {
  const login = () => {
    // REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
    const redirectUrl = window.location.origin + "/";
    window.location.href = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(redirectUrl)}`;
  };
  const logout = async () => {
    try { await axios.post(`${API}/auth/logout`); } catch { /* ignore */ }
    onLogout();
  };

  if (user) {
    return (
      <div className="google-signin-chip" data-testid="signed-in-chip">
        {user.picture ? <img src={user.picture} alt="" referrerPolicy="no-referrer" /> : <span className="avatar-fallback">{(user.name || user.email || "?").slice(0, 1).toUpperCase()}</span>}
        <span className="google-signin-name">{user.name || user.email}</span>
        <button type="button" className="text-btn" onClick={logout} data-testid="sign-out-button" aria-label="Sign out"><LogOut size={13} /></button>
      </div>
    );
  }
  return (
    <button type="button" className="google-signin-btn" onClick={login} data-testid="sign-in-with-google-button">
      <svg width="15" height="15" viewBox="0 0 24 24" aria-hidden="true">
        <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" />
        <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
        <path fill="#FBBC05" d="M5.84 14.09A6.9 6.9 0 0 1 5.47 12c0-.72.13-1.43.36-2.09V7.07H2.18A11 11 0 0 0 1 12c0 1.77.43 3.45 1.18 4.93l3.66-2.84z" />
        <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.2 1.65l3.15-3.15C17.45 2.13 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84C6.71 7.31 9.14 5.38 12 5.38z" />
      </svg>
      <LogIn size={0} aria-hidden="true" />
      Sign in with Google
    </button>
  );
}

export function useAuthBootstrap(onUser) {
  const processed = useRef(false);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    if (processed.current) return;
    processed.current = true;

    const fragment = window.location.hash || "";
    const match = fragment.match(/session_id=([^&]+)/);
    if (match) {
      const sessionId = decodeURIComponent(match[1]);
      // Clear hash immediately so a reload doesn't re-exchange
      window.history.replaceState(null, "", window.location.pathname + window.location.search);
      axios.post(`${API}/auth/session`, { session_id: sessionId })
        .then((response) => { onUser(response.data.user); })
        .catch(() => { /* silently ignore — demo remains usable as guest */ })
        .finally(() => setChecking(false));
      return;
    }

    axios.get(`${API}/auth/me`)
      .then((response) => onUser(response.data.user))
      .catch(() => { /* not signed in — fine for demo */ })
      .finally(() => setChecking(false));
  }, [onUser]);

  return checking;
}
