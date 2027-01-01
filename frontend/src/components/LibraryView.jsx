import { useMemo, useRef, useState } from "react";
import { Icon } from "./Icons";
import {
  BOOK_GENRES,
  GENRE_LABELS,
  bookProgress,
  coverTheme,
  formatRelativeTime,
  greetingByHour,
} from "../utils/contextParser";

export function LibraryView({
  books,
  loadingBooks,
  displayName,
  apiBase,
  libraryConsistency,
  onCreateNew,
  onOpenProject,
  onOpenContext,
  onOpenReader,
  onAddChapterToBook,
  onDeleteBook,
  onUpdateBook,
  onUploadBookCover,
  onDeleteBookCover,
  exportUrl,
}) {
  const [filter, setFilter] = useState("all"); // all | active | completed
  const [query, setQuery] = useState("");
  const [editingBook, setEditingBook] = useState(null);
  const [editTitle, setEditTitle] = useState("");
  const [editAuthor, setEditAuthor] = useState("");
  const [editGenre, setEditGenre] = useState("classic_fantasy");
  const [editCoverError, setEditCoverError] = useState("");
  const [savingBook, setSavingBook] = useState(false);
  const editCoverInputRef = useRef(null);

  const consistencyByBookId = useMemo(() => {
    const map = {};
    for (const item of libraryConsistency?.books ?? []) {
      map[item.book_id] = item;
    }
    return map;
  }, [libraryConsistency]);

  function openEditModal(book) {
    setEditingBook(book);
    setEditTitle(book.title || "");
    setEditAuthor(book.author || "");
    setEditGenre(book.genre || "classic_fantasy");
    setEditCoverError("");
  }

  async function handleSaveBookEdit(e) {
    e.preventDefault();
    if (!editingBook || !editTitle.trim()) return;
    setSavingBook(true);
    try {
      const updated = await onUpdateBook(editingBook.id, {
        title: editTitle.trim(),
        author: editAuthor.trim(),
        genre: editGenre,
      });
      setEditingBook(updated ?? null);
      setEditingBook(null);
    } catch (err) {
      setEditCoverError(err.message);
    } finally {
      setSavingBook(false);
    }
  }

  function handleEditCoverFile(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file || !editingBook) return;
    setEditCoverError("");
    if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
      setEditCoverError("Chỉ hỗ trợ ảnh PNG, JPEG hoặc WEBP.");
      return;
    }
    if (file.size > 2 * 1024 * 1024) {
      setEditCoverError("Ảnh bìa vượt quá 2 MB.");
      return;
    }
    const reader = new FileReader();
    reader.onload = async () => {
      setSavingBook(true);
      try {
        const updated = await onUploadBookCover(
          editingBook.id,
          String(reader.result ?? ""),
        );
        if (updated) setEditingBook(updated);
      } catch (err) {
        setEditCoverError(err.message);
      } finally {
        setSavingBook(false);
      }
    };
    reader.readAsDataURL(file);
  }

  const stats = useMemo(() => {
    const activeBooks = books.filter((b) => b.translation_status !== "completed");
    const completedBooks = books.filter((b) => b.translation_status === "completed");
    const totalChapters = books.reduce((s, b) => s + (b.chapter_count || 0), 0);
    const completedChapters = books.reduce(
      (s, b) => s + (b.completed_chapter_count || 0),
      0,
    );
    const overallPct = totalChapters
      ? Math.round((completedChapters / totalChapters) * 100)
      : 0;
    return {
      activeCount: activeBooks.length,
      completedBookCount: completedBooks.length,
      completedChapters,
      totalChapters,
      overallPct,
    };
  }, [books]);

  const featuredBook = books[0] ?? null;

  const filteredBooks = useMemo(() => {
    const q = query.trim().toLowerCase();
    return books.filter((b) => {
      if (filter === "active" && b.translation_status === "completed") {
        return false;
      }
      if (filter === "completed" && b.translation_status !== "completed") {
        return false;
      }
      if (q && !b.title.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [books, filter, query]);

  const recentActivities = useMemo(() => {
    return books.slice(0, 3).map((book) => {
      const done = book.completed_chapter_count || 0;
      const total = book.chapter_count || 0;
      if (book.translation_status === "completed" && total > 0) {
        return {
          id: book.id,
          icon: "check",
          label: `Hoàn thành ${total} chương`,
          bookTitle: book.title,
        };
      }
      if (done > 0) {
        return {
          id: book.id,
          icon: "sparkles",
          label: `Đã dịch ${done}/${total} chương`,
          bookTitle: book.title,
        };
      }
      return {
        id: book.id,
        icon: "book",
        label: total > 0 ? `Đã thêm ${total} chương gốc` : "Vừa khởi tạo dự án",
        bookTitle: book.title,
      };
    });
  }, [books]);

  function pad2(n) {
    return String(n).padStart(2, "0");
  }

  return (
    <div className="nt-view-stack">
      <div className="nt-page-head">
        <div>
          <h1 className="nt-serif-h1">
            {greetingByHour()}, {displayName || "Dịch giả"}
          </h1>
          <p className="nt-muted-sub">
            Tiếp tục hành trình đưa những câu chuyện yêu thích sang tiếng Việt.
          </p>
        </div>
        <button
          className="nt-btn nt-btn-primary"
          onClick={onCreateNew}
          type="button"
        >
          <Icon name="plus" size={15} /> Tạo dự án mới
        </button>
      </div>

      {/* 3 KPI Stat Cards */}
      <section className="nt-kpi-grid" aria-label="Tổng quan tiến độ">
        <div className="nt-kpi-card">
          <strong className="nt-kpi-val nt-kpi-purple">
            {pad2(stats.activeCount)}
          </strong>
          <span className="nt-kpi-label">Dự án đang dịch</span>
        </div>
        <div className="nt-kpi-card">
          <strong className="nt-kpi-val nt-kpi-green">
            {pad2(stats.completedChapters)}
          </strong>
          <span className="nt-kpi-label">Chương đã hoàn thành</span>
        </div>
        <div className="nt-kpi-card">
          <strong className="nt-kpi-val nt-kpi-coral">
            {libraryConsistency?.score != null
              ? `${Math.round(libraryConsistency.score)}%`
              : "—"}
          </strong>
          <span className="nt-kpi-label">
            {libraryConsistency?.score != null
              ? `Ngữ cảnh nhất quán (${libraryConsistency.passed}/${libraryConsistency.checked} mục)`
              : "Chưa có chương đã dịch để chấm"}
          </span>
        </div>
      </section>

      {/* Featured Continue Banner + Recent Activity */}
      {featuredBook && (
        <section className="nt-continue-banner">
          <div
            className="nt-continue-main"
            onClick={() => onOpenProject(featuredBook.id)}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                onOpenProject(featuredBook.id);
              }
            }}
          >
            <span className="nt-pill nt-pill-lavender-solid">TIẾP TỤC</span>
            <h2 className="nt-continue-title">{featuredBook.title}</h2>
            <p className="nt-continue-meta">
              {GENRE_LABELS[featuredBook.genre] ?? "Tiểu thuyết"} ·{" "}
              {featuredBook.chapter_count || 0} chương ·{" "}
              {formatRelativeTime(
                featuredBook.last_updated_at ?? featuredBook.created_at,
              )}
            </p>
            <div className="nt-continue-bar-row">
              <div className="nt-dark-track">
                <div
                  className="nt-dark-fill"
                  style={{ width: `${bookProgress(featuredBook)}%` }}
                />
              </div>
              <span className="nt-continue-pct">
                {bookProgress(featuredBook)}%
              </span>
            </div>
          </div>

          <aside className="nt-activity-card">
            <h3>Hoạt động gần đây</h3>
            <ul className="nt-activity-list">
              {recentActivities.map((item) => (
                <li key={item.id}>
                  <button
                    className="nt-activity-btn"
                    onClick={() => onOpenProject(item.id)}
                    type="button"
                  >
                    <span className="nt-activity-head">
                      <Icon name={item.icon} size={13} />
                      <strong>{item.label}</strong>
                    </span>
                    <span className="nt-activity-sub">{item.bookTitle}</span>
                  </button>
                </li>
              ))}
            </ul>
          </aside>
        </section>
      )}

      {/* Library Books Grid */}
      <section className="nt-library-section">
        <div className="nt-library-bar">
          <div>
            <h2 className="nt-serif-h2">Tủ sách của bạn</h2>
            <p className="nt-muted-sub">
              Mỗi dự án có tiến độ, bản dịch và tủ ngữ cảnh riêng.
            </p>
          </div>

          <div className="nt-library-controls">
            <div className="nt-inline-search">
              <Icon name="search" size={14} />
              <input
                aria-label="Tìm truyện"
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Tìm truyện..."
                value={query}
              />
            </div>

            <div className="nt-filter-links" role="tablist">
              <button
                className={filter === "all" ? "active" : ""}
                onClick={() => setFilter("all")}
                role="tab"
                type="button"
              >
                Tất cả {pad2(books.length)}
              </button>
              <button
                className={filter === "active" ? "active" : ""}
                onClick={() => setFilter("active")}
                role="tab"
                type="button"
              >
                Đang dịch {pad2(stats.activeCount)}
              </button>
              <button
                className={filter === "completed" ? "active" : ""}
                onClick={() => setFilter("completed")}
                role="tab"
                type="button"
              >
                Đã hoàn thành {pad2(stats.completedBookCount)}
              </button>
            </div>
          </div>
        </div>

        {loadingBooks && !books.length ? (
          <div className="nt-empty-panel">Đang tải tủ sách…</div>
        ) : filteredBooks.length ? (
          <div className="nt-book-grid">
            {filteredBooks.map((book) => {
              const pct = bookProgress(book);
              const theme = coverTheme(book.id);
              const isCompleted = book.translation_status === "completed";
              const canExport = (book.completed_chapter_count || 0) > 0;
              const bookAudit = consistencyByBookId[book.id];
              return (
                <article className="nt-book-card" key={book.id}>
                  <div className="nt-book-card-top">
                    <button
                      className={`nt-book-cover ${book.cover_url ? "has-image" : ""}`}
                      onClick={() => onOpenProject(book.id)}
                      style={book.cover_url ? undefined : { background: theme.bg }}
                      type="button"
                    >
                      {book.cover_url ? (
                        <img
                          alt={`Bìa ${book.title}`}
                          className="nt-cover-img"
                          src={`${apiBase}${book.cover_url}`}
                        />
                      ) : (
                        <>
                          <span
                            className="nt-cover-orb"
                            style={{ background: theme.orb }}
                            aria-hidden="true"
                          />
                          <span className="nt-cover-brand" translate="no">
                            NOVELTRANS
                          </span>
                          <strong className="nt-cover-name">{book.title}</strong>
                        </>
                      )}
                    </button>

                    <div className="nt-book-info">
                      <div className="nt-book-badges">
                        <span
                          className={`nt-pill ${
                            isCompleted
                              ? "nt-pill-mint"
                              : book.chapter_count > 0
                                ? "nt-pill-lavender"
                                : "nt-pill-neutral"
                          }`}
                        >
                          {isCompleted
                            ? "Hoàn thành"
                            : book.chapter_count > 0
                              ? "Đang dịch"
                              : "Chưa có chương"}
                        </span>
                        {bookAudit?.score != null && (
                          <span className="nt-pill nt-pill-peach">
                            Nhất quán {Math.round(bookAudit.score)}%
                          </span>
                        )}
                      </div>
                      <h3 className="nt-book-title">{book.title}</h3>
                      <p className="nt-book-author">
                        {book.author || GENRE_LABELS[book.genre] || "Tiểu thuyết"}
                      </p>
                    </div>
                  </div>

                  <div className="nt-book-progress">
                    <div className="nt-book-meta-row">
                      <span>
                        {GENRE_LABELS[book.genre] ?? "Tiểu thuyết"} ·{" "}
                        {book.chapter_count || 0} chương
                      </span>
                    </div>
                    <div className="nt-light-track">
                      <div
                        className="nt-light-fill"
                        style={{ width: `${pct}%`, background: theme.progress }}
                      />
                    </div>
                    <span className="nt-progress-caption">
                      {pct}% hoàn thành ({book.completed_chapter_count || 0}/
                      {book.chapter_count || 0})
                    </span>
                  </div>

                  <div className="nt-book-card-foot">
                    <button
                      className="nt-text-action"
                      onClick={() => onOpenProject(book.id)}
                      type="button"
                    >
                      Mở dự án
                    </button>

                    <details className="nt-menu-wrap">
                      <summary
                        aria-label={`Tùy chọn cho ${book.title}`}
                        className="nt-icon-dots"
                      >
                        <Icon name="more" size={16} />
                      </summary>
                      <div className="nt-dropdown">
                        <button
                          onClick={(e) => {
                            const det = e.currentTarget.closest("details");
                            if (det) det.open = false;
                            openEditModal(book);
                          }}
                          type="button"
                        >
                          <Icon name="edit" size={14} /> Sửa thông tin
                        </button>
                        <button
                          onClick={() => onOpenContext(book.id)}
                          type="button"
                        >
                          <Icon name="sparkles" size={14} /> Mở tủ ngữ cảnh
                        </button>
                        <button
                          onClick={() => onOpenReader(book.id)}
                          type="button"
                        >
                          <Icon name="eye" size={14} /> Trình đọc
                        </button>
                        <button
                          onClick={() => onAddChapterToBook(book.id)}
                          type="button"
                        >
                          <Icon name="plus" size={14} /> Thêm chương mới
                        </button>
                        {canExport && (
                          <>
                            <div className="nt-dropdown-sep" />
                            <a download href={exportUrl(book.id, "txt")}>
                              <Icon name="download" size={14} /> Xuất toàn bộ .txt
                            </a>
                            <a download href={exportUrl(book.id, "md")}>
                              <Icon name="download" size={14} /> Xuất toàn bộ .md
                            </a>
                          </>
                        )}
                        <div className="nt-dropdown-sep" />
                        <button
                          className="danger"
                          onClick={() => onDeleteBook(book)}
                          type="button"
                        >
                          <Icon name="trash" size={14} /> Xóa dự án
                        </button>
                      </div>
                    </details>
                  </div>
                </article>
              );
            })}
          </div>
        ) : (
          <div className="nt-empty-panel">
            <p>
              {books.length
                ? "Không có dự án nào khớp bộ lọc hiện tại."
                : "Tủ sách chưa có dự án nào. Hãy tạo câu chuyện đầu tiên của bạn."}
            </p>
            {!books.length && (
              <button
                className="nt-btn nt-btn-primary"
                onClick={onCreateNew}
                type="button"
              >
                <Icon name="plus" size={15} /> Tạo dự án đầu tiên
              </button>
            )}
          </div>
        )}
      </section>

      {editingBook && (
        <div
          className="nt-modal-backdrop"
          onClick={(e) => {
            if (e.target === e.currentTarget) setEditingBook(null);
          }}
          role="presentation"
        >
          <div aria-modal="true" className="nt-card nt-modal-card" role="dialog">
            <div className="nt-drawer-head">
              <h2>Sửa thông tin truyện</h2>
              <button
                aria-label="Đóng"
                className="nt-icon-btn-sm"
                onClick={() => setEditingBook(null)}
                type="button"
              >
                <Icon name="close" size={15} />
              </button>
            </div>

            <form className="nt-auth-form" onSubmit={handleSaveBookEdit}>
              <label className="nt-field">
                <span>Tên truyện</span>
                <input
                  maxLength={300}
                  onChange={(e) => setEditTitle(e.target.value)}
                  required
                  value={editTitle}
                />
              </label>

              <label className="nt-field">
                <span>Tác giả</span>
                <input
                  maxLength={200}
                  onChange={(e) => setEditAuthor(e.target.value)}
                  placeholder="VD: Ursula K. Le Guin"
                  value={editAuthor}
                />
              </label>

              <label className="nt-field">
                <span>Thể loại</span>
                <select
                  onChange={(e) => setEditGenre(e.target.value)}
                  value={editGenre}
                >
                  {BOOK_GENRES.map(({ value, label }) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              </label>

              <div className="nt-field">
                <span>Ảnh bìa (PNG/JPEG/WEBP ≤ 2 MB)</span>
                <input
                  accept="image/png,image/jpeg,image/webp"
                  hidden
                  onChange={handleEditCoverFile}
                  ref={editCoverInputRef}
                  type="file"
                />
                <div className="nt-cover-picker">
                  {editingBook.cover_url ? (
                    <img
                      alt={`Bìa ${editingBook.title}`}
                      className="nt-cover-picker-img"
                      src={`${apiBase}${editingBook.cover_url}`}
                    />
                  ) : (
                    <div className="nt-cover-picker-placeholder">
                      <Icon name="image" size={18} />
                    </div>
                  )}
                  <div className="nt-cover-picker-actions">
                    <button
                      className="nt-btn nt-btn-outline nt-btn-sm"
                      disabled={savingBook}
                      onClick={() => editCoverInputRef.current?.click()}
                      type="button"
                    >
                      {editingBook.cover_url ? "Đổi ảnh bìa" : "Tải ảnh bìa"}
                    </button>
                    {editingBook.cover_url && (
                      <button
                        className="nt-text-btn"
                        disabled={savingBook}
                        onClick={async () => {
                          setSavingBook(true);
                          try {
                            await onDeleteBookCover(editingBook.id);
                            setEditingBook((prev) =>
                              prev ? { ...prev, cover_url: null } : prev,
                            );
                          } catch (err) {
                            setEditCoverError(err.message);
                          } finally {
                            setSavingBook(false);
                          }
                        }}
                        type="button"
                      >
                        Xóa ảnh bìa
                      </button>
                    )}
                    {editCoverError && (
                      <small className="nt-text-coral">{editCoverError}</small>
                    )}
                  </div>
                </div>
              </div>

              <div className="nt-modal-foot">
                <button
                  className="nt-btn nt-btn-outline"
                  onClick={() => setEditingBook(null)}
                  type="button"
                >
                  Hủy
                </button>
                <button
                  className="nt-btn nt-btn-primary"
                  disabled={savingBook || !editTitle.trim()}
                  type="submit"
                >
                  {savingBook ? "Đang lưu…" : "Lưu thay đổi"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
