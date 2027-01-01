import { useState } from "react";
import { Icon } from "./Icons";

export function LoginView({ onLogin, runtimeModel }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    if (!username.trim() || !password) return;
    setSubmitting(true);
    setError("");
    try {
      await onLogin({ username: username.trim(), password });
    } catch (err) {
      setError(err.message || "Không thể đăng nhập.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="nt-auth-screen">
      <div className="nt-card nt-auth-card">
        <div className="nt-auth-brand" translate="no">
          <span className="nt-wordmark-dark">trans</span>
          <span className="nt-wordmark-accent">weave.</span>
        </div>

        <h1 className="nt-serif-h2">Đăng nhập không gian dịch</h1>
        <p className="nt-muted-sub">
          Phiên làm việc đang được bảo vệ bằng tài khoản cục bộ trên máy này.
        </p>

        {error && (
          <div className="nt-alert nt-auth-alert" role="alert">
            <span>{error}</span>
          </div>
        )}

        <form className="nt-auth-form" onSubmit={handleSubmit}>
          <label className="nt-field">
            <span>Tên đăng nhập</span>
            <input
              autoComplete="username"
              autoFocus
              maxLength={40}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Nhập tên đăng nhập…"
              required
              value={username}
            />
          </label>

          <label className="nt-field">
            <span>Mật khẩu</span>
            <input
              autoComplete="current-password"
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Nhập mật khẩu…"
              required
              type="password"
              value={password}
            />
          </label>

          <button
            className="nt-btn nt-btn-primary nt-btn-block"
            disabled={submitting || !username.trim() || !password}
            type="submit"
          >
            <Icon name="lock" size={14} />{" "}
            {submitting ? "Đang đăng nhập…" : "Đăng nhập"}
          </button>
        </form>

        <div className="nt-auth-hint">
          <span>Quên mật khẩu? Chạy lệnh:</span>
          <code>python backend/scripts/reset_local_account.py</code>
        </div>

        {runtimeModel && (
          <div className="nt-auth-foot" translate="no">
            {runtimeModel}
          </div>
        )}
      </div>
    </div>
  );
}
