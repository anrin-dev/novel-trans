import { useEffect, useMemo, useRef, useState } from "react";
import { Icon } from "./Icons";
import {
  countWords,
  findContextMatches,
  formatDuration,
  formatTimeOnly,
} from "../utils/contextParser";

export function EditorView({
  book,
  chapters,
  chapter,
  chapterIndex,
  parsedGlossary,
  translating,
  liveTranslation,
  streamStatus,
  translationDraft,
  translationDirty,
  savingTranslation,
  autoSaving = false,
  lastAutoSavedAt = null,
  versionConflict = null,
  chapterConsistency = null,
  activeMetrics,
  extractingContext,
  glossaryChangedSinceTranslate,
  chapterContextDraft,
  savingChapterContext,
  onSelectChapter,
  onTranslationDraftChange,
  onSaveTranslation,
  onReloadLatestChapter,
  onOverwriteConflict,
  onOpenHistory,
  onTranslateChapter,
  onCancelTranslate,
  onExtractContext,
  onChapterContextDraftChange,
  onSaveChapterNotes,
  onOpenReader,
  onOpenContextVault,
  onAddChapter,
  onDeleteChapter,
  onBackToLibrary,
  exportUrl,
}) {
  const [selectedParagraphIdx, setSelectedParagraphIdx] = useState(null);
  const [chapterNotesOpen, setChapterNotesOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    setSelectedParagraphIdx(null);
  }, [chapter?.id]);

  const sourceParagraphs = useMemo(() => {
    if (!chapter?.source_text) return [];
    return chapter.source_text
      .split(/\n\s*\n/)
      .map((p) => p.trim())
      .filter(Boolean);
  }, [chapter?.source_text]);

  const chapterMatches = useMemo(
    () => findContextMatches(chapter?.source_text ?? "", parsedGlossary),
    [chapter?.source_text, parsedGlossary],
  );

  const selectedParaMatches = useMemo(() => {
    if (
      selectedParagraphIdx === null ||
      !sourceParagraphs[selectedParagraphIdx]
    ) {
      return null;
    }
    return findContextMatches(
      sourceParagraphs[selectedParagraphIdx],
      parsedGlossary,
    );
  }, [selectedParagraphIdx, sourceParagraphs, parsedGlossary]);

  if (!book) {
    return (
      <div className="nt-empty-panel">
        <p>Chọn một dự án trong Tủ sách để mở không gian dịch song ngữ.</p>
        <button
          className="nt-btn nt-btn-primary"
          onClick={onBackToLibrary}
          type="button"
        >
          Về tủ sách
        </button>
      </div>
    );
  }

  if (!chapter) {
    return (
      <div className="nt-view-stack">
        <div className="nt-page-head">
          <div>
            <div className="nt-breadcrumb-caps">
              <button onClick={onBackToLibrary} type="button">
                TỦ SÁCH
              </button>
              <span>/</span>
              <span>{book.title.toUpperCase()}</span>
            </div>
            <h1 className="nt-serif-h1">{book.title}</h1>
            <p className="nt-muted-sub">Dự án này chưa có chương nào.</p>
          </div>
          <button
            className="nt-btn nt-btn-primary"
            onClick={onAddChapter}
            type="button"
          >
            <Icon name="plus" size={15} /> Thêm chương đầu tiên
          </button>
        </div>
        <div className="nt-empty-panel">
          <p>Thêm chương tiếng Anh đầu tiên để bắt đầu dịch song ngữ.</p>
          <button
            className="nt-btn nt-btn-primary"
            onClick={onAddChapter}
            type="button"
          >
            <Icon name="plus" size={15} /> Thêm chương 1
          </button>
        </div>
      </div>
    );
  }

  const hasSavedTranslation = chapter.translated_text != null;
  const canEditTranslation =
    !translating && !liveTranslation && hasSavedTranslation;
  const displayTranslation =
    translating || liveTranslation
      ? liveTranslation
      : chapter.translated_text ?? "";
  const canExportCurrent =
    chapter.translation_status === "completed" &&
    hasSavedTranslation &&
    !translationDirty;

  const sourceWordCount = countWords(chapter.source_text);
  const targetWordCount = countWords(
    canEditTranslation ? translationDraft : displayTranslation,
  );
  const savedTime = formatTimeOnly(chapter.updated_at ?? chapter.translated_at);
  const autoSavedTime = lastAutoSavedAt ? formatTimeOnly(lastAutoSavedAt) : "";

  // Build concise inline context callout text for selected paragraph (or first matched term)
  const calloutNotes = [];
  const activeMatchSource = selectedParaMatches ?? chapterMatches;
  for (const t of activeMatchSource.terms.slice(0, 2)) {
    if (t.translated) calloutNotes.push(`"${t.raw}" → "${t.translated}"`);
  }
  for (const p of activeMatchSource.pronouns.slice(0, 2)) {
    if (p.speaker && p.listener) {
      calloutNotes.push(`${p.speaker} → ${p.listener}: ${p.forms}`);
    }
  }

  const statusPill = translating
    ? { cls: "nt-pill-lavender", text: "Đang dịch…" }
    : versionConflict
      ? { cls: "nt-pill-peach", text: "Xung đột phiên bản" }
      : savingTranslation || autoSaving
        ? { cls: "nt-pill-lavender", text: "Đang lưu…" }
        : translationDirty
          ? { cls: "nt-pill-peach", text: "Chưa lưu thay đổi" }
          : chapter.translation_status === "completed"
            ? autoSavedTime
              ? { cls: "nt-pill-mint", text: `Đã tự lưu lúc ${autoSavedTime}` }
              : { cls: "nt-pill-mint", text: savedTime ? `Đã lưu lúc ${savedTime}` : "Đã lưu" }
            : chapter.translation_status === "failed"
              ? { cls: "nt-pill-peach", text: "Dịch lỗi" }
              : { cls: "nt-pill-neutral", text: "Chưa dịch" };

  return (
    <div className="nt-view-stack">
      {/* Header Row */}
      <div className="nt-page-head">
        <div>
          <div className="nt-breadcrumb-caps">
            <button onClick={onBackToLibrary} type="button">
              {book.title.toUpperCase()}
            </button>
            <span>/</span>
            <span>CHƯƠNG {chapter.chapter_number}</span>
          </div>
          <h1 className="nt-serif-h1">{book.title}</h1>
          <p className="nt-muted-sub">
            Chương {chapter.chapter_number} · {chapter.title}
          </p>
        </div>

        <div className="nt-editor-head-actions">
          <span className={`nt-pill ${statusPill.cls}`}>{statusPill.text}</span>

          <button
            className="nt-btn nt-btn-outline"
            disabled={!hasSavedTranslation}
            onClick={onOpenHistory}
            type="button"
          >
            <Icon name="history" size={14} /> Lịch sử
          </button>

          <button
            className="nt-btn nt-btn-outline"
            onClick={onOpenReader}
            type="button"
          >
            <Icon name="eye" size={14} /> Trình đọc
          </button>

          <button
            className="nt-btn nt-btn-soft-purple"
            disabled={extractingContext || translating}
            onClick={() => onExtractContext(chapter)}
            type="button"
          >
            <Icon name="sparkles" size={14} />{" "}
            {extractingContext ? "Đang quét…" : "Quét ngữ cảnh"}
          </button>

          {translating ? (
            <button
              className="nt-btn nt-btn-danger"
              onClick={onCancelTranslate}
              type="button"
            >
              Hủy dịch
            </button>
          ) : (
            <button
              className="nt-btn nt-btn-primary"
              disabled={translationDirty || savingTranslation}
              onClick={onTranslateChapter}
              type="button"
            >
              {translationDirty
                ? "Lưu sửa trước"
                : hasSavedTranslation
                  ? "Dịch lại"
                  : "Dịch chương"}
            </button>
          )}
        </div>
      </div>

      {/* Chapter Navigation Bar */}
      <div className="nt-chapter-bar">
        <div className="nt-chapter-bar-left">
          <button
            aria-label="Chương trước"
            className="nt-icon-btn-sm"
            disabled={chapterIndex <= 0}
            onClick={() => onSelectChapter(chapters[chapterIndex - 1].id)}
            type="button"
          >
            <Icon name="chevronLeft" size={16} />
          </button>

          <select
            aria-label="Chọn chương"
            className="nt-chapter-select"
            onChange={(e) => onSelectChapter(e.target.value)}
            value={String(chapter.id)}
          >
            {chapters.map((c) => (
              <option key={c.id} value={String(c.id)}>
                Chương {c.chapter_number} / {chapters.length} — {c.title}
              </option>
            ))}
          </select>

          <span className="nt-chapter-state-link">
            {translating
              ? "Đang dịch AI"
              : chapter.translation_status === "completed"
                ? "Đang biên tập"
                : "Chờ dịch"}
          </span>
        </div>

        <div className="nt-chapter-bar-right">
          <button
            className="nt-text-btn"
            onClick={() => setChapterNotesOpen((v) => !v)}
            type="button"
          >
            <Icon name="edit" size={13} /> Ghi chú chương
          </button>

          <button
            className="nt-text-btn"
            disabled={
              chapterIndex < 0 || chapterIndex >= chapters.length - 1
            }
            onClick={() => onSelectChapter(chapters[chapterIndex + 1].id)}
            type="button"
          >
            Chương tiếp theo <Icon name="next" size={14} />
          </button>

          <details className="nt-menu-wrap" ref={menuRef}>
            <summary aria-label="Thêm tùy chọn chương" className="nt-icon-dots">
              <Icon name="more" size={16} />
            </summary>
            <div className="nt-dropdown">
              <button
                onClick={() => {
                  if (menuRef.current) menuRef.current.open = false;
                  onAddChapter();
                }}
                type="button"
              >
                <Icon name="plus" size={14} /> Thêm chương mới
              </button>
              <button
                onClick={() => {
                  if (menuRef.current) menuRef.current.open = false;
                  onOpenContextVault();
                }}
                type="button"
              >
                <Icon name="sparkles" size={14} /> Mở tủ ngữ cảnh
              </button>
              <div className="nt-dropdown-sep" />
              {canExportCurrent ? (
                <>
                  <a
                    download
                    href={exportUrl(book.id, "txt", chapter.id)}
                  >
                    <Icon name="download" size={14} /> Xuất chương (.txt)
                  </a>
                  <a
                    download
                    href={exportUrl(book.id, "md", chapter.id)}
                  >
                    <Icon name="download" size={14} /> Xuất chương (.md)
                  </a>
                </>
              ) : (
                <span className="nt-dropdown-muted">
                  Hoàn tất &amp; lưu dịch để xuất file
                </span>
              )}
              <div className="nt-dropdown-sep" />
              <button
                className="danger"
                onClick={() => {
                  if (menuRef.current) menuRef.current.open = false;
                  onDeleteChapter(chapter);
                }}
                type="button"
              >
                <Icon name="trash" size={14} /> Xóa chương này
              </button>
            </div>
          </details>
        </div>
      </div>

      {/* Notices & Optional Chapter Notes Drawer */}
      {versionConflict && (
        <div className="nt-conflict-banner" role="alert">
          <div className="nt-conflict-text">
            <Icon name="alert" size={16} />
            <span>{versionConflict}</span>
          </div>
          <div className="nt-inline-btns">
            <button
              className="nt-btn nt-btn-outline nt-btn-sm"
              onClick={onReloadLatestChapter}
              type="button"
            >
              Tải lại bản mới nhất
            </button>
            <button
              className="nt-btn nt-btn-danger nt-btn-sm"
              onClick={onOverwriteConflict}
              type="button"
            >
              Ghi đè bằng bản của tôi
            </button>
          </div>
        </div>
      )}

      {glossaryChangedSinceTranslate && !translating && (
        <div className="nt-info-banner">
          <span>
            Bạn vừa cập nhật tủ ngữ cảnh. Bấm <strong>Dịch lại</strong> để áp
            dụng cho chương này.
          </span>
          <button
            className="nt-btn nt-btn-soft-purple nt-btn-sm"
            disabled={translationDirty}
            onClick={onTranslateChapter}
            type="button"
          >
            Dịch lại ngay
          </button>
        </div>
      )}

      {chapterNotesOpen && (
        <form className="nt-card nt-chapter-note-drawer" onSubmit={onSaveChapterNotes}>
          <div className="nt-drawer-head">
            <strong>
              Ghi chú ngữ cảnh riêng cho Chương {chapter.chapter_number}
            </strong>
            <button
              aria-label="Đóng"
              className="nt-icon-btn-sm"
              onClick={() => setChapterNotesOpen(false)}
              type="button"
            >
              <Icon name="close" size={14} />
            </button>
          </div>
          <textarea
            onChange={(e) => onChapterContextDraftChange(e.target.value)}
            placeholder={"VD:\nPronouns:\nEvelyn>Thomas = em/anh"}
            rows={4}
            value={chapterContextDraft}
          />
          <div className="nt-drawer-foot">
            <span className="nt-muted-inline">
              Ghi đè ngữ cảnh chung chỉ trong phạm vi chương này.
            </span>
            <button
              className="nt-btn nt-btn-primary nt-btn-sm"
              disabled={savingChapterContext}
              type="submit"
            >
              {savingChapterContext ? "Đang lưu…" : "Lưu ghi chú chương"}
            </button>
          </div>
        </form>
      )}

      {(translating || streamStatus) && (
        <div className="nt-stream-strip" aria-live="polite">
          <span>{streamStatus}</span>
          {translating && (
            <span className="nt-stream-track">
              <span />
            </span>
          )}
        </div>
      )}

      {/* Split Bilingual Cards */}
      <div className="nt-bilingual-grid">
        {/* Left: ENGLISH / SOURCE */}
        <article className="nt-card nt-pane-card" aria-label="Bản gốc tiếng Anh">
          <div className="nt-pane-header">
            <span className="nt-col-kicker">ENGLISH / SOURCE</span>
            {selectedParagraphIdx !== null && (
              <button
                className="nt-clear-sel"
                onClick={() => setSelectedParagraphIdx(null)}
                type="button"
              >
                Bỏ chọn đoạn
              </button>
            )}
          </div>

          <div className="nt-pane-body nt-serif-prose">
            {sourceParagraphs.map((para, idx) => (
              <p
                className={`nt-source-para ${
                  selectedParagraphIdx === idx ? "selected" : ""
                }`}
                key={idx}
                onClick={() =>
                  setSelectedParagraphIdx((curr) => (curr === idx ? null : idx))
                }
              >
                {para}
              </p>
            ))}
          </div>

          <div className="nt-pane-footer">
            <div className="nt-match-pills">
              <button
                className="nt-pill nt-pill-lavender"
                onClick={onOpenContextVault}
                type="button"
              >
                {chapterMatches.terms.length} thuật ngữ
              </button>
              <button
                className="nt-pill nt-pill-peach"
                onClick={onOpenContextVault}
                type="button"
              >
                {chapterMatches.characters.length} nhân vật
              </button>
            </div>
            <p className="nt-pane-hint">
              Chọn một đoạn để xem ghi chú ngữ cảnh liên quan.
            </p>
          </div>
        </article>

        {/* Right: TIẾNG VIỆT / BẢN DỊCH */}
        <article className="nt-card nt-pane-card" aria-label="Bản dịch tiếng Việt">
          <div className="nt-pane-header">
            <span className="nt-col-kicker nt-kicker-accent">
              TIẾNG VIỆT / BẢN DỊCH
            </span>
            {activeMetrics && (
              <span className="nt-metrics-inline">
                {formatDuration(activeMetrics.total_duration) && (
                  <span>{formatDuration(activeMetrics.total_duration)}</span>
                )}
                {Number.isFinite(activeMetrics.tokens_per_second) && (
                  <span>{activeMetrics.tokens_per_second.toFixed(1)} tok/s</span>
                )}
              </span>
            )}
          </div>

          {calloutNotes.length > 0 && (
            <div className="nt-inline-note-pill">
              <Icon name="sparkles" size={13} />
              <span>{calloutNotes.join("  ·  ")}</span>
            </div>
          )}

          <div className="nt-pane-body">
            {canEditTranslation ? (
              <textarea
                aria-label="Biên tập bản dịch tiếng Việt"
                className="nt-vi-editor nt-serif-prose"
                disabled={savingTranslation}
                onChange={(e) => onTranslationDraftChange(e.target.value)}
                onKeyDown={(e) => {
                  if (
                    (e.ctrlKey || e.metaKey) &&
                    e.key.toLowerCase() === "s"
                  ) {
                    e.preventDefault();
                    onSaveTranslation();
                  }
                }}
                spellCheck
                value={translationDraft}
              />
            ) : displayTranslation ? (
              <div className="nt-serif-prose nt-vi-stream">
                {displayTranslation}
                {translating && <span className="nt-caret" aria-hidden="true" />}
              </div>
            ) : (
              <div className="nt-pane-empty">
                <p>
                  {translating
                    ? "Đang chờ những câu dịch đầu tiên từ mô hình…"
                    : "Chương này chưa có bản dịch tiếng Việt."}
                </p>
                {!translating && (
                  <button
                    className="nt-btn nt-btn-primary"
                    onClick={onTranslateChapter}
                    type="button"
                  >
                    Dịch chương ngay
                  </button>
                )}
              </div>
            )}
          </div>

          <div className="nt-pane-footer nt-pane-footer-row">
            <span className="nt-save-stamp">
              {versionConflict
                ? "Tự động lưu đã tạm dừng do xung đột phiên bản."
                : savingTranslation || autoSaving
                  ? "Đang lưu bản biên tập…"
                  : translationDirty
                    ? "Có thay đổi chưa lưu · Nhấn Ctrl+S để lưu"
                    : autoSavedTime
                      ? `Đã tự lưu lúc ${autoSavedTime}`
                      : hasSavedTranslation && savedTime
                        ? `Đã lưu thay đổi · ${savedTime}`
                        : chapter.model_id
                          ? `Mô hình: ${chapter.model_id}`
                          : "Sẵn sàng dịch"}
            </span>
          </div>
        </article>
      </div>

      {/* Chapter Consistency Audit Panel */}
      {hasSavedTranslation && chapterConsistency && (
        <section className="nt-card nt-consistency-panel" aria-label="Kiểm tra nhất quán">
          <div className="nt-consistency-head">
            <div>
              <strong>Kiểm tra nhất quán ngữ cảnh</strong>
              <span className="nt-muted-inline">
                {chapterConsistency.checked > 0
                  ? `${chapterConsistency.passed}/${chapterConsistency.checked} mục đạt`
                  : "Chưa có thuật ngữ/xưng hô áp dụng cho chương này"}
              </span>
            </div>
            {chapterConsistency.score != null && (
              <span
                className={`nt-pill ${
                  chapterConsistency.score >= 90
                    ? "nt-pill-mint"
                    : chapterConsistency.score >= 70
                      ? "nt-pill-lavender"
                      : "nt-pill-peach"
                }`}
              >
                {chapterConsistency.score}%
              </span>
            )}
          </div>
          {chapterConsistency.issues?.length > 0 ? (
            <ul className="nt-consistency-issues">
              {chapterConsistency.issues.map((issue, idx) => (
                <li className={`nt-issue-${issue.type}`} key={idx}>
                  <span className="nt-issue-tag">
                    {issue.type === "term"
                      ? "Thuật ngữ"
                      : issue.type === "address"
                        ? "Xưng hô"
                        : issue.type === "pronoun_drift"
                          ? "Ngôi thứ 3"
                          : issue.type === "cjk"
                            ? "CJK"
                            : "Tiếng Anh"}
                  </span>
                  <span>{issue.message}</span>
                </li>
              ))}
            </ul>
          ) : chapterConsistency.checked > 0 ? (
            <p className="nt-muted-sub">
              Tất cả thuật ngữ và xưng hô trong chương đều khớp với tủ ngữ cảnh.
            </p>
          ) : null}
        </section>
      )}

      {/* Bottom Sticky Action Footer */}
      <footer className="nt-editor-footer">
        <span className="nt-word-counts">
          {sourceWordCount.toLocaleString("vi-VN")} từ nguồn ·{" "}
          {targetWordCount.toLocaleString("vi-VN")} từ bản dịch
        </span>
        <button
          className="nt-btn nt-btn-primary"
          disabled={!translationDirty || savingTranslation || !hasSavedTranslation}
          onClick={onSaveTranslation}
          type="button"
        >
          {savingTranslation ? "Đang lưu…" : "Lưu bản dịch"}
        </button>
      </footer>
    </div>
  );
}
