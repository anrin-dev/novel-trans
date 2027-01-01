import { useEffect, useRef, useState } from "react";
import { Icon } from "./Icons";
import { BOOK_GENRES } from "../utils/contextParser";

export function SettingsView({
  preferences,
  onUpdatePreferences,
  runtimeModel,
  runtimeProvider,
  apiBase,
  healthStatus,
  onRecheckHealth,
  authState,
  onSetupAccount,
  onUpdateDisplayName,
  onChangePassword,
  onUploadAvatar,
  onDeleteAvatar,
  onLogout,
}) {
  const isAuthenticated = Boolean(authState?.hasAccount && authState?.authenticated);
  const currentUser = authState?.user ?? null;

  const [nameDraft, setNameDraft] = useState(
    currentUser?.display_name || preferences.displayName,
  );
  const [savedNotice, setSavedNotice] = useState(false);
  const [savingName, setSavingName] = useState(false);

  // Account setup state
  const [setupUsername, setSetupUsername] = useState("");
  const [setupDisplayName, setSetupDisplayName] = useState("");
  const [setupPassword, setSetupPassword] = useState("");
  const [setupConfirm, setSetupConfirm] = useState("");
  const [authError, setAuthError] = useState("");
  const [authNotice, setAuthNotice] = useState("");
  const [authBusy, setAuthBusy] = useState(false);

  // Change password state
  const [currPw, setCurrPw] = useState("");
  const [newPw, setNewPw] = useState("");
  const [newPwConfirm, setNewPwConfirm] = useState("");

  const avatarInputRef = useRef(null);

  useEffect(() => {
    setNameDraft(currentUser?.display_name || preferences.displayName);
  }, [currentUser?.display_name, preferences.displayName]);

  async function saveProfile(e) {
    e.preventDefault();
    const cleanName = nameDraft.trim() || "Dịch giả";
    setSavingName(true);
    setAuthError("");
    try {
      if (isAuthenticated && onUpdateDisplayName) {
        await onUpdateDisplayName(cleanName);
      } else {
        onUpdatePreferences({ displayName: cleanName });
      }
      setSavedNotice(true);
      window.setTimeout(() => setSavedNotice(false), 2200);
    } catch (err) {
      setAuthError(err.message);
    } finally {
      setSavingName(false);
    }
  }

  async function handleSetup(e) {
    e.preventDefault();
    setAuthError("");
    setAuthNotice("");
    if (setupPassword.length < 8) {
      setAuthError("Mật khẩu phải có ít nhất 8 ký tự.");
      return;
    }
    if (setupPassword !== setupConfirm) {
      setAuthError("Mật khẩu xác nhận không khớp.");
      return;
    }
    setAuthBusy(true);
    try {
      await onSetupAccount({
        username: setupUsername.trim(),
        display_name: setupDisplayName.trim() || setupUsername.trim(),
        password: setupPassword,
      });
      setSetupPassword("");
      setSetupConfirm("");
      setAuthNotice("Đã bật tài khoản cục bộ và khóa không gian làm việc.");
    } catch (err) {
      setAuthError(err.message);
    } finally {
      setAuthBusy(false);
    }
  }

  async function handlePasswordChange(e) {
    e.preventDefault();
    setAuthError("");
    setAuthNotice("");
    if (newPw.length < 8) {
      setAuthError("Mật khẩu mới phải có ít nhất 8 ký tự.");
      return;
    }
    if (newPw !== newPwConfirm) {
      setAuthError("Mật khẩu mới xác nhận không khớp.");
      return;
    }
    setAuthBusy(true);
    try {
      await onChangePassword({
        current_password: currPw,
        new_password: newPw,
      });
      setCurrPw("");
      setNewPw("");
      setNewPwConfirm("");
      setAuthNotice("Đã đổi mật khẩu. Các phiên đăng nhập khác đã bị đăng xuất.");
    } catch (err) {
      setAuthError(err.message);
    } finally {
      setAuthBusy(false);
    }
  }

  function handleAvatarFile(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setAuthError("");
    if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
      setAuthError("Chỉ hỗ trợ ảnh đại diện PNG, JPEG hoặc WEBP.");
      return;
    }
    if (file.size > 1024 * 1024) {
      setAuthError("Ảnh đại diện vượt quá 1 MB.");
      return;
    }
    const reader = new FileReader();
    reader.onload = async () => {
      setAuthBusy(true);
      try {
        await onUploadAvatar(String(reader.result ?? ""));
        setAuthNotice("Đã cập nhật ảnh đại diện.");
      } catch (err) {
        setAuthError(err.message);
      } finally {
        setAuthBusy(false);
      }
    };
    reader.readAsDataURL(file);
  }

  const autoSaveEnabled = preferences.autoSave !== false;

  return (
    <div className="nt-view-stack">
      <div className="nt-page-head-compact">
        <div className="nt-breadcrumb-caps">
          <span>WORKSPACE</span>
          <span>/</span>
          <span>CÀI ĐẶT</span>
        </div>
        <h1 className="nt-serif-h1">Cài đặt không gian làm việc</h1>
        <p className="nt-muted-sub">
          Tùy chỉnh hiển thị cá nhân, tự động lưu, bảo mật tài khoản cục bộ và
          kiểm tra mô hình dịch.
        </p>
      </div>

      <div className="nt-settings-grid">
        <form className="nt-card nt-settings-card" onSubmit={saveProfile}>
          <h2 className="nt-card-heading">Hồ sơ &amp; mặc định dự án</h2>

          <label className="nt-field">
            <span>Tên hiển thị trên Tủ sách</span>
            <input
              maxLength={80}
              onChange={(e) => setNameDraft(e.target.value)}
              placeholder="VD: Hoàng Anh"
              value={nameDraft}
            />
          </label>

          <label className="nt-field">
            <span>Thể loại mặc định khi tạo truyện mới</span>
            <select
              onChange={(e) =>
                onUpdatePreferences({ defaultGenre: e.target.value })
              }
              value={preferences.defaultGenre}
            >
              {BOOK_GENRES.map(({ value, label }) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>

          <div className="nt-field">
            <span>Biên tập bản dịch</span>
            <button
              aria-pressed={autoSaveEnabled}
              className={`nt-scan-toggle ${autoSaveEnabled ? "active" : ""}`}
              onClick={() =>
                onUpdatePreferences({ autoSave: !autoSaveEnabled })
              }
              type="button"
            >
              <div className="nt-scan-toggle-head">
                <Icon name="check" size={14} />
                <strong>Tự động lưu bản biên tập</strong>
                <span className="nt-scan-check">
                  {autoSaveEnabled ? "Bật" : "Tắt"}
                </span>
              </div>
              <p>Tự lưu sau 2,5 giây ngừng gõ, có kiểm tra xung đột phiên bản.</p>
            </button>
          </div>

          <div className="nt-settings-actions">
            <button
              className="nt-btn nt-btn-primary"
              disabled={savingName}
              type="submit"
            >
              {savingName ? "Đang lưu…" : "Lưu thiết lập"}
            </button>
            {savedNotice && (
              <span className="nt-pill nt-pill-mint">
                <Icon name="check" size={13} /> Đã lưu
              </span>
            )}
          </div>
        </form>

        <section className="nt-card nt-settings-card">
          <h2 className="nt-card-heading">Trình đọc mặc định</h2>

          <div className="nt-field">
            <span>Kiểu chữ</span>
            <div className="nt-chip-group">
              {[
                ["Literata", "Literata"],
                ["Georgia", "Georgia"],
                ["Inter", "Inter"],
              ].map(([val, label]) => (
                <button
                  className={`nt-choice-chip ${
                    preferences.readerFont === val ? "active" : ""
                  }`}
                  key={val}
                  onClick={() => onUpdatePreferences({ readerFont: val })}
                  type="button"
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          <div className="nt-field">
            <span>Cỡ chữ ({preferences.readerFontSize}px)</span>
            <div className="nt-size-stepper">
              <button
                onClick={() =>
                  onUpdatePreferences({
                    readerFontSize: Math.max(15, preferences.readerFontSize - 1),
                  })
                }
                type="button"
              >
                A-
              </button>
              <strong>{preferences.readerFontSize}</strong>
              <button
                onClick={() =>
                  onUpdatePreferences({
                    readerFontSize: Math.min(24, preferences.readerFontSize + 1),
                  })
                }
                type="button"
              >
                A+
              </button>
            </div>
          </div>

          <div className="nt-field">
            <span>Giao diện đọc</span>
            <div className="nt-swatch-row">
              {[
                ["light", "Kem sáng", "#FAF8F3"],
                ["sepia", "Giấy ấm", "#F4ECD8"],
                ["dark", "Đêm tối", "#1F2235"],
              ].map(([id, title, color]) => (
                <button
                  aria-label={title}
                  className={`nt-swatch ${
                    preferences.readerTheme === id ? "active" : ""
                  }`}
                  key={id}
                  onClick={() => onUpdatePreferences({ readerTheme: id })}
                  style={{ background: color }}
                  title={title}
                  type="button"
                />
              ))}
            </div>
          </div>
        </section>

        {/* Security & Local Account Card */}
        <section className="nt-card nt-settings-card nt-settings-wide">
          <div className="nt-settings-head-row">
            <div>
              <h2 className="nt-card-heading">Bảo mật &amp; tài khoản</h2>
              <p className="nt-muted-sub">
                {authState?.hasAccount
                  ? `Đang khóa không gian làm việc bằng tài khoản cục bộ “${currentUser?.username ?? ""}”.`
                  : "Tùy chọn: thiết lập 1 tài khoản cục bộ (scrypt + session cookie HttpOnly) để khóa không gian làm việc trên máy."}
              </p>
            </div>
            {isAuthenticated && (
              <button
                className="nt-btn nt-btn-outline"
                onClick={onLogout}
                type="button"
              >
                <Icon name="logout" size={14} /> Đăng xuất
              </button>
            )}
          </div>

          {authError && (
            <div className="nt-alert nt-auth-alert" role="alert">
              <span>{authError}</span>
            </div>
          )}
          {authNotice && (
            <div className="nt-info-banner">
              <span>{authNotice}</span>
            </div>
          )}

          {!authState?.hasAccount ? (
            <form className="nt-auth-grid-form" onSubmit={handleSetup}>
              <label className="nt-field">
                <span>Tên đăng nhập (3–40 ký tự)</span>
                <input
                  maxLength={40}
                  onChange={(e) => setSetupUsername(e.target.value)}
                  placeholder="VD: hoanganh"
                  required
                  value={setupUsername}
                />
              </label>
              <label className="nt-field">
                <span>Tên hiển thị</span>
                <input
                  maxLength={80}
                  onChange={(e) => setSetupDisplayName(e.target.value)}
                  placeholder="VD: Hoàng Anh"
                  value={setupDisplayName}
                />
              </label>
              <label className="nt-field">
                <span>Mật khẩu (tối thiểu 8 ký tự)</span>
                <input
                  minLength={8}
                  onChange={(e) => setSetupPassword(e.target.value)}
                  required
                  type="password"
                  value={setupPassword}
                />
              </label>
              <label className="nt-field">
                <span>Nhập lại mật khẩu</span>
                <input
                  minLength={8}
                  onChange={(e) => setSetupConfirm(e.target.value)}
                  required
                  type="password"
                  value={setupConfirm}
                />
              </label>
              <div className="nt-settings-actions nt-auth-grid-full">
                <button
                  className="nt-btn nt-btn-primary"
                  disabled={authBusy}
                  type="submit"
                >
                  <Icon name="lock" size={14} />{" "}
                  {authBusy ? "Đang thiết lập…" : "Tạo tài khoản & khóa máy"}
                </button>
              </div>
            </form>
          ) : (
            <div className="nt-account-body">
              <div className="nt-avatar-editor">
                <input
                  accept="image/png,image/jpeg,image/webp"
                  hidden
                  onChange={handleAvatarFile}
                  ref={avatarInputRef}
                  type="file"
                />
                {currentUser?.avatar_url ? (
                  <img
                    alt="Ảnh đại diện"
                    className="nt-avatar-preview"
                    src={`${apiBase}${currentUser.avatar_url}`}
                  />
                ) : (
                  <div className="nt-avatar-preview placeholder">
                    <Icon name="image" size={18} />
                  </div>
                )}
                <div className="nt-avatar-editor-actions">
                  <strong>@{currentUser?.username}</strong>
                  <div className="nt-inline-btns">
                    <button
                      className="nt-btn nt-btn-outline nt-btn-sm"
                      disabled={authBusy}
                      onClick={() => avatarInputRef.current?.click()}
                      type="button"
                    >
                      {currentUser?.avatar_url ? "Đổi ảnh đại diện" : "Tải ảnh đại diện"}
                    </button>
                    {currentUser?.avatar_url && (
                      <button
                        className="nt-text-btn"
                        disabled={authBusy}
                        onClick={async () => {
                          setAuthBusy(true);
                          try {
                            await onDeleteAvatar();
                            setAuthNotice("Đã xóa ảnh đại diện.");
                          } catch (err) {
                            setAuthError(err.message);
                          } finally {
                            setAuthBusy(false);
                          }
                        }}
                        type="button"
                      >
                        Xóa ảnh
                      </button>
                    )}
                  </div>
                </div>
              </div>

              <form className="nt-auth-grid-form" onSubmit={handlePasswordChange}>
                <label className="nt-field">
                  <span>Mật khẩu hiện tại</span>
                  <input
                    onChange={(e) => setCurrPw(e.target.value)}
                    required
                    type="password"
                    value={currPw}
                  />
                </label>
                <label className="nt-field">
                  <span>Mật khẩu mới (≥ 8 ký tự)</span>
                  <input
                    minLength={8}
                    onChange={(e) => setNewPw(e.target.value)}
                    required
                    type="password"
                    value={newPw}
                  />
                </label>
                <label className="nt-field">
                  <span>Nhập lại mật khẩu mới</span>
                  <input
                    minLength={8}
                    onChange={(e) => setNewPwConfirm(e.target.value)}
                    required
                    type="password"
                    value={newPwConfirm}
                  />
                </label>
                <div className="nt-settings-actions nt-auth-grid-full">
                  <button
                    className="nt-btn nt-btn-outline"
                    disabled={authBusy}
                    type="submit"
                  >
                    Đổi mật khẩu
                  </button>
                  <span className="nt-muted-inline">
                    Quên mật khẩu? Chạy <code>python backend/scripts/reset_local_account.py</code>
                  </span>
                </div>
              </form>
            </div>
          )}
        </section>

        <section className="nt-card nt-settings-card nt-settings-wide">
          <div className="nt-settings-head-row">
            <div>
              <h2 className="nt-card-heading">Kết nối Backend &amp; Mô hình AI</h2>
              <p className="nt-muted-sub">
                Cấu hình mô hình hiện đọc từ tệp <code>.env</code> của backend.
              </p>
            </div>
            <button
              className="nt-btn nt-btn-outline"
              onClick={onRecheckHealth}
              type="button"
            >
              <Icon name="refresh" size={14} /> Kiểm tra kết nối
            </button>
          </div>

          <div className="nt-health-grid">
            <div className="nt-health-item">
              <span>Trạng thái API</span>
              <strong
                className={
                  healthStatus === "ok" ? "nt-text-green" : "nt-text-coral"
                }
              >
                {healthStatus === "ok" ? "Đang hoạt động" : "Chưa kết nối"}
              </strong>
            </div>
            <div className="nt-health-item">
              <span>Nhà cung cấp suy luận</span>
              <strong translate="no">{runtimeProvider}</strong>
            </div>
            <div className="nt-health-item">
              <span>Mô hình đang dùng</span>
              <strong translate="no">{runtimeModel}</strong>
            </div>
            <div className="nt-health-item">
              <span>Địa chỉ máy chủ</span>
              <strong translate="no">{apiBase}</strong>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
