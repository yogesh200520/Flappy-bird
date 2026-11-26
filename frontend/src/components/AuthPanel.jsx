import React, { useState } from "react";
import { api } from "../api.js";

export default function AuthPanel({ onLoggedIn }) {
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ username: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const set = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      if (mode === "register") {
        await api.register(form.username, form.email, form.password);
      }
      const data = await api.login(form.username, form.password);
      onLoggedIn(data.token, data.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="card auth" onSubmit={submit}>
      <h3>{mode === "login" ? "Log in to save scores" : "Create an account"}</h3>
      <input
        placeholder="Username"
        value={form.username}
        onChange={set("username")}
        autoComplete="username"
        required
      />
      {mode === "register" && (
        <input
          type="email"
          placeholder="Email"
          value={form.email}
          onChange={set("email")}
          autoComplete="email"
          required
        />
      )}
      <input
        type="password"
        placeholder="Password (min 8 characters)"
        value={form.password}
        onChange={set("password")}
        autoComplete={mode === "login" ? "current-password" : "new-password"}
        minLength={mode === "register" ? 8 : undefined}
        required
      />
      {error && <p className="error" role="alert">{error}</p>}
      <button className="btn" type="submit" disabled={busy}>
        {busy ? "Please wait…" : mode === "login" ? "Log in" : "Register"}
      </button>
      <button
        type="button"
        className="link"
        onClick={() => {
          setMode(mode === "login" ? "register" : "login");
          setError("");
        }}
      >
        {mode === "login" ? "New here? Create an account" : "Already registered? Log in"}
      </button>
      <p className="hint">You can also play as a guest — your best score is kept in this browser.</p>
    </form>
  );
}
