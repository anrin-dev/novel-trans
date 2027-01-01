import { Icon } from "./Icons";
import { formatUpdatedAt } from "../utils/contextParser";

const SOURCE_LABELS = {
  ai: { label: "AI dịch", cls: "nt-pill-lavender" },
  manual: { label: "Thủ công", cls: "nt-pill-mint" },
  autosave: { label: "Tự lưu", cls: "nt-pill-neutral" },
  restore: { label: "Khôi phục", cls: "nt-pill-peach" },
  legacy: { label: "Bản cũ", cls: "nt-pill-neutral" },
};

export function VersionHistoryDrawer({
  open,
  chapter,
  versions,
  loading,
  selectedVersion,
  loadingDetail,
  restoring,
  translating,
  onClose,
  onSelectVersion,
  onRestoreVersion,
  onRefresh,
}) {
  if (!open) return null;

  return (
    <div
      className="nt-drawer-backdrop"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      role="presentation"
    >
      <aside
        aria-label="Lịch sử phiên bản bản dịch"
        className="nt-side-drawer"
        role="dialog"
      >
        <div className="nt-side-drawer-head">
          <div>
            <h2>Lịch sử phiên bản</h2>
            <p className="nt-muted-sub">
              Chương {chapter?.chapter_number} · {versions.length} bản lưu (tối đa 50)
            </p>
          </div>
          <div className="nt-side-drawer-actions">
            <button
              aria-label="Làm mới danh sách"
              className="nt-icon-btn-sm"
              disabled={loading}
              onClick={onRefresh}
              title="Làm mới"
              type="button"
            >
              <Icon name="refresh" size={14} />
            </button>
            <button
              aria-label="Đóng lịch sử"
              className="nt-icon-btn-sm"
              onClick={onClose}
              type="button"
            >
              <Icon name="close" size={15} />
            </button>
          </div>
        </div>

        <div className="nt-side-drawer-body">
          {loading && !versions.length ? (
            <p className="nt-muted-sub">Đang tải lịch sử…</p>
          ) : !versions.length ? (
            <p className="nt-muted-sub">Chưa có phiên bản nào được lưu.</p>
          ) : (
            <div className="nt-version-list">
              {versions.map((ver, idx) => {
                const meta = SOURCE_LABELS[ver.source] ?? {
                  label: ver.source,
                  cls: "nt-pill-neutral",
                };
                const isSelected = selectedVersion?.id === ver.id;
                return (
                  <button
                    className={`nt-version-item ${isSelected ? "active" : ""}`}
                    key={ver.id}
                    onClick={() => onSelectVersion(ver.id)}
                    type="button"
                  >
                    <div className="nt-version-item-top">
                      <span className={`nt-pill ${meta.cls}`}>{meta.label}</span>
                      {idx === 0 && (
                        <span className="nt-version-latest">Hiện tại</span>
                      )}
                      <span className="nt-version-time">
                        {formatUpdatedAt(ver.created_at)}
                      </span>
                    </div>
                    <div className="nt-version-meta">
                      <span>{ver.char_count.toLocaleString("vi-VN")} ký tự</span>
                      {ver.model_id && (
                        <span translate="no">{ver.model_id}</span>
                      )}
                    </div>
                    <p className="nt-version-preview">{ver.preview}</p>
                  </button>
                );
              })}
            </div>
          )}

          {selectedVersion && (
            <div className="nt-version-detail">
              <div className="nt-version-detail-head">
                <strong>Xem trước toàn bộ</strong>
                <button
                  className="nt-btn nt-btn-primary nt-btn-sm"
                  disabled={restoring || translating || loadingDetail}
                  onClick={() => onRestoreVersion(selectedVersion)}
                  type="button"
                >
                  <Icon name="history" size={13} />{" "}
                  {restoring ? "Đang khôi phục…" : "Khôi phục phiên bản này"}
                </button>
              </div>
              {loadingDetail ? (
                <p className="nt-muted-sub">Đang tải nội dung…</p>
              ) : (
                <div className="nt-version-full-text nt-serif-prose">
                  {selectedVersion.translated_text}
                </div>
              )}
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}
