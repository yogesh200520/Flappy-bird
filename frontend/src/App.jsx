import React, { useCallback, useEffect, useState } from "react";
import GameCanvas from "./components/GameCanvas.jsx";
import AuthPanel from "./components/AuthPanel.jsx";
import ScorePanel from "./components/ScorePanel.jsx";
import { api } from "./api.js";

const TOKEN_KEY = "flappy_token";
const HIGH_KEY = "flappy_high_score";

function readStorage(key, fallback) {
  try {
    return localStorage.getItem(key) ?? fallback;
  } catch {
    return fallback;
  }
}

function writeStorage(key, value) {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, String(value));
  } catch {
    /* storage unavailable (private mode) – ignore */
  }
}

export default function App() {
  const [token, setToken] = useState(() => readStorage(TOKEN_KEY, null));
  const [user, setUser] = useState(null);
  const [highScore, setHighScore] = useState(() => Number(readStorage(HIGH_KEY, 0)) || 0);
  const [refreshKey, setRefreshKey] = useState(0);
  const [saveMessage, setSaveMessage] = useState("");

  const logout = useCallback(() => {
    writeStorage(TOKEN_KEY, null);
    setToken(null);
    setUser(null);
  }, []);

  // Restore session and pull the server-side high score.
  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    (async () => {
      try {
        const me = await api.me(token);
        const scores = await api.myScores(token);
        if (cancelled) return;
        setUser(me.user);
        setHighScore((prev) => Math.max(prev, scores.highest_score));
      } catch (err) {
        if (!cancelled && err.status === 401) logout();
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [token, logout]);

  const handleLoggedIn = (newToken, newUser) => {
    writeStorage(TOKEN_KEY, newToken);
    setToken(newToken);
    setUser(newUser);
  };

  const handleGameOver = useCallback(
    async (score) => {
      setHighScore((prev) => {
        const best = Math.max(prev, score);
        writeStorage(HIGH_KEY, best);
        return best;
      });
      if (!token || score === 0) {
        setSaveMessage(token ? "" : "Log in to save your scores to the leaderboard.");
        return;
      }
      try {
        const saved = await api.saveScore(token, score);
        setSaveMessage(`Score saved. Your best: ${saved.highest_score}`);
        setRefreshKey((k) => k + 1);
      } catch (err) {
        if (err.status === 401) logout();
        setSaveMessage(`Could not save score: ${err.message}`);
      }
    },
    [token, logout]
  );

  return (
    <div className="app">
      <header className="topbar">
        <h1>🐦 Flappy Bird</h1>
        <div className="userbox">
          {user ? (
            <>
              <span>
                Hi, <strong>{user.username}</strong>
              </span>
              <button className="btn btn-small" onClick={logout}>
                Log out
              </button>
            </>
          ) : (
            <span>Playing as guest</span>
          )}
        </div>
      </header>

      <main className="layout">
        <section className="game-col">
          <GameCanvas highScore={highScore} onGameOver={handleGameOver} />
          <p className="status" aria-live="polite">
            {saveMessage}
          </p>
        </section>
        <aside className="side-col">
          {!token && <AuthPanel onLoggedIn={handleLoggedIn} />}
          <ScorePanel token={token} username={user?.username} refreshKey={refreshKey} />
        </aside>
      </main>
    </div>
  );
}
