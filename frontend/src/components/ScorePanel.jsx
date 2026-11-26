import React, { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";

function formatDate(iso) {
  if (!iso) return "";
  return new Date(iso).toLocaleString([], { dateStyle: "short", timeStyle: "short" });
}

export default function ScorePanel({ token, username, refreshKey }) {
  const [tab, setTab] = useState("leaderboard");
  const [board, setBoard] = useState([]);
  const [history, setHistory] = useState([]);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setError("");
      setBoard((await api.leaderboard(10)).leaderboard);
      if (token) setHistory((await api.history(token, 10)).history);
      else setHistory([]);
    } catch (err) {
      setError(err.message);
    }
  }, [token]);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  return (
    <div className="card">
      <div className="tabs" role="tablist">
        <button
          role="tab"
          aria-selected={tab === "leaderboard"}
          className={tab === "leaderboard" ? "tab active" : "tab"}
          onClick={() => setTab("leaderboard")}
        >
          🏆 Leaderboard
        </button>
        <button
          role="tab"
          aria-selected={tab === "history"}
          className={tab === "history" ? "tab active" : "tab"}
          onClick={() => setTab("history")}
        >
          🕒 My games
        </button>
      </div>
      {error && <p className="error">{error}</p>}

      {tab === "leaderboard" && (
        <ol className="rows">
          {board.length === 0 && <li className="empty">No scores yet — be the first!</li>}
          {board.map((r) => (
            <li key={r.rank} className={r.username === username ? "me" : ""}>
              <span className="rank">{r.rank}</span>
              <span className="name">{r.username}</span>
              <strong>{r.highest_score}</strong>
            </li>
          ))}
        </ol>
      )}

      {tab === "history" &&
        (token ? (
          <ol className="rows">
            {history.length === 0 && <li className="empty">Play a game to see it here.</li>}
            {history.map((g) => (
              <li key={g.id}>
                <span className="name">{formatDate(g.played_at)}</span>
                <strong>{g.score}</strong>
              </li>
            ))}
          </ol>
        ) : (
          <p className="hint">Log in to keep a history of your games.</p>
        ))}
    </div>
  );
}
