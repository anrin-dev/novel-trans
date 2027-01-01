import { Icon } from "./Icons";
import { estimateReadMinutes } from "../utils/contextParser";

const FONT_FAMILIES = {
  Literata: "'Literata', Georgia, serif",
  Georgia: "Georgia, 'Times New Roman', serif",
  Inter: "'Inter', system-ui, sans-serif",
};

const FONT_ORDER = ["Literata", "Georgia", "Inter"];

export function ReaderView({
  book,
  chapters,
  chapter,
  chapterIndex,
  preferences,
  onUpdatePreferences,
  onSelectChapter,
  onExitReader,
  onOpenEditor,
  exportUrl,
}) {
  if (!book) {
    return (
      <div className="nt-reader-shell theme-light">
        <div className="nt-empty-panel" style={{ margin: "48px auto", maxWidth: 520 }}>
          <p>Chưa có truyện nào để mở trong trình đọc.</p>
          <button
            className="nt-btn nt-btn-primary"
            onClick={onExitReader}
            type="button"
          >
            Về tủ sách
          </button>
        </div>
      </div>
    );
  }

  const theme = preferences.readerTheme || "light";
  const fontName = preferences.readerFont || "Literata";
  const fontSize = preferences.readerFontSize || 18;
  const textToRead = chapter?.translated_text ?? "";
  const paragraphs = textToRead
    ? textToRead
        .split(/\n\s*\n/)
        .map((p) => p.trim())
        .filter(Boolean)
    : [];
  const readMins = estimateReadMinutes(textToRead);

  function cycleFont() {
    const idx = FONT_ORDER.indexOf(fontName);
    const next = FONT_ORDER[(idx + 1) % FONT_ORDER.length];
    onUpdatePreferences({ readerFont: next });
  }

  return (
    <div className={`nt-reader-shell theme-${theme}`}>
      <header className="nt-reader-topbar">
        <button
          className="nt-wordmark"
          onClick={onExitReader}
          translate="no"
          type="button"
        >
          <span className="nt-wordmark-dark">trans</span>
          <span className="nt-wordmark-accent">weave.</span>
        </button>

        <div className="nt-reader-crumb">
          <button onClick={onExitReader} type="button">
            Tủ sách
          </button>
          <span>/</span>
          <span>{book.title}</span>
        </div>

        <button
          className="nt-reader-exit"
          onClick={onExitReader}
          type="button"
        >
          <Icon name="back" size={14} /> Thoát trình đọc
        </button>
      </header>

      <div className="nt-reader-layout">
        {/* Left TOC */}
        <aside className="nt-reader-toc" aria-label="Mục lục chương">
          <h2 className="nt-reader-book-title">{book.title}</h2>
          <div className="nt-reader-toc-divider" />
          <span className="nt-reader-toc-kicker">MỤC LỤC</span>

          <nav className="nt-reader-toc-list">
            {chapters.map((ch) => {
              const active = chapter && ch.id === chapter.id;
              return (
                <button
                  className={`nt-reader-toc-item ${active ? "active" : ""}`}
                  key={ch.id}
                  onClick={() => onSelectChapter(ch.id)}
                  type="button"
                >
                  <span className="nt-toc-num">
                    {String(ch.chapter_number).padStart(2, "0")}
                  </span>
                  <span className="nt-toc-title">{ch.title}</span>
                </button>
              );
            })}
          </nav>
        </aside>

        {/* Center Reading Column */}
        <main className="nt-reader-article">
          {chapter ? (
            <>
              <div className="nt-reader-chapter-badge-wrap">
                <span className="nt-pill nt-pill-peach">
                  CHƯƠNG {chapter.chapter_number}
                </span>
              </div>

              <h1 className="nt-reader-ch-title">{chapter.title}</h1>

              <div className="nt-reader-meta-row">
                <span>
                  Bản dịch tiếng Việt · {readMins} phút đọc
                </span>
                {chapter.translation_status === "completed" && textToRead && (
                  <div className="nt-reader-meta-links">
                    <a download href={exportUrl(book.id, "txt", chapter.id)}>
                      Tải .txt
                    </a>
                    <span>·</span>
                    <button onClick={onOpenEditor} type="button">
                      Biên tập
                    </button>
                  </div>
                )}
              </div>

              <div className="nt-reader-rule" />

              {paragraphs.length > 0 ? (
                <div
                  className="nt-reader-prose"
                  style={{
                    fontFamily:
                      FONT_FAMILIES[fontName] ?? FONT_FAMILIES.Literata,
                    fontSize: `${fontSize}px`,
                  }}
                >
                  {paragraphs.map((p, idx) => (
                    <p key={idx}>{p}</p>
                  ))}
                </div>
              ) : (
                <div className="nt-reader-untranslated">
                  <p>Chương này chưa có bản dịch tiếng Việt.</p>
                  <button
                    className="nt-btn nt-btn-primary"
                    onClick={onOpenEditor}
                    type="button"
                  >
                    Mở không gian dịch
                  </button>
                </div>
              )}

              <div className="nt-reader-rule" />

              <footer className="nt-reader-end">
                <span>Hết chương {chapter.chapter_number}</span>
                <div className="nt-reader-nav-btns">
                  <button
                    className="nt-text-btn"
                    disabled={chapterIndex <= 0}
                    onClick={() =>
                      onSelectChapter(chapters[chapterIndex - 1].id)
                    }
                    type="button"
                  >
                    <Icon name="back" size={14} /> Chương trước
                  </button>
                  <button
                    className="nt-text-btn"
                    disabled={
                      chapterIndex < 0 || chapterIndex >= chapters.length - 1
                    }
                    onClick={() =>
                      onSelectChapter(chapters[chapterIndex + 1].id)
                    }
                    type="button"
                  >
                    Chương tiếp <Icon name="next" size={14} />
                  </button>
                </div>
              </footer>
            </>
          ) : (
            <div className="nt-reader-untranslated">
              <p>Truyện này chưa có chương nào.</p>
              <button
                className="nt-btn nt-btn-primary"
                onClick={onExitReader}
                type="button"
              >
                Quay lại
              </button>
            </div>
          )}
        </main>

        {/* Right Floating Reading Settings Card */}
        <aside className="nt-reader-controls-col">
          <div className="nt-reader-card">
            <h3>Tùy chỉnh đọc</h3>

            <div className="nt-reader-ctrl-group">
              <span className="nt-reader-ctrl-label">Kiểu chữ</span>
              <button
                className="nt-reader-font-pill"
                onClick={cycleFont}
                title="Bấm để đổi kiểu chữ"
                type="button"
              >
                {fontName}
              </button>
            </div>

            <div className="nt-reader-ctrl-group">
              <span className="nt-reader-ctrl-label">Cỡ chữ</span>
              <div className="nt-reader-size-row">
                <button
                  aria-label="Giảm cỡ chữ"
                  onClick={() =>
                    onUpdatePreferences({
                      readerFontSize: Math.max(15, fontSize - 1),
                    })
                  }
                  type="button"
                >
                  A-
                </button>
                <strong>{fontSize}</strong>
                <button
                  aria-label="Tăng cỡ chữ"
                  onClick={() =>
                    onUpdatePreferences({
                      readerFontSize: Math.min(24, fontSize + 1),
                    })
                  }
                  type="button"
                >
                  A+
                </button>
              </div>
            </div>

            <div className="nt-reader-ctrl-group">
              <span className="nt-reader-ctrl-label">Giao diện</span>
              <div className="nt-swatch-row">
                {[
                  ["light", "Kem sáng", "#FAF8F3"],
                  ["sepia", "Giấy ấm", "#F4ECD8"],
                  ["dark", "Đêm tối", "#1F2235"],
                ].map(([id, title, color]) => (
                  <button
                    aria-label={title}
                    className={`nt-swatch ${theme === id ? "active" : ""}`}
                    key={id}
                    onClick={() => onUpdatePreferences({ readerTheme: id })}
                    style={{ background: color }}
                    title={title}
                    type="button"
                  />
                ))}
              </div>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
