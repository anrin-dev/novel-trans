import { useRef, useState } from "react";
import { Icon } from "./Icons";
import { BOOK_GENRES, splitTextIntoChapters } from "../utils/contextParser";

const MAX_DISPLAY_CHARS = 50_000;

export function NewProjectView({
  books,
  initialTargetBookId = "",
  defaultGenre = "classic_fantasy",
  creating,
  onSubmitNewProject,
  onBackToLibrary,
}) {
  const [inputTab, setInputTab] = useState("paste"); // paste | upload
  const [targetMode, setTargetMode] = useState(
    initialTargetBookId ? "existing" : "new",
  ); // new | existing
  const [targetBookId, setTargetBookId] = useState(
    initialTargetBookId || (books[0] ? String(books[0].id) : ""),
  );
  const [bookTitle, setBookTitle] = useState("");
  const [author, setAuthor] = useState("");
  const [coverDataUrl, setCoverDataUrl] = useState("");
  const [coverError, setCoverError] = useState("");
  const [genre, setGenre] = useState(defaultGenre);
  const [chapterTitle, setChapterTitle] = useState("");
  const [sourceText, setSourceText] = useState("");
  const [scanBeforeTranslate, setScanBeforeTranslate] = useState(true);
  const [autoSplit, setAutoSplit] = useState(true);
  const [uploadedFileName, setUploadedFileName] = useState("");
  const [clipboardNotice, setClipboardNotice] = useState("");

  const fileInputRef = useRef(null);
  const coverInputRef = useRef(null);

  const detectedChapters = autoSplit
    ? splitTextIntoChapters(sourceText, chapterTitle.trim() || "Chapter 1")
    : sourceText.trim()
      ? [
          {
            title: chapterTitle.trim() || "Chapter 1",
            source_text: sourceText.trim(),
          },
        ]
      : [];

  async function handlePasteClipboard() {
    setClipboardNotice("");
    try {
      const text = await navigator.clipboard.readText();
      if (text) {
        setSourceText(text);
        setClipboardNotice("Đã dán văn bản từ clipboard.");
      } else {
        setClipboardNotice("Clipboard hiện đang trống.");
      }
    } catch {
      setClipboardNotice("Trình duyệt chặn đọc clipboard — hãy nhấn Ctrl+V trực tiếp vào ô.");
    }
  }

  function handleFileChange(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      const content = String(reader.result ?? "");
      setSourceText(content);
      setUploadedFileName(file.name);
      const baseName = file.name.replace(/\.[^.]+$/, "");
      if (targetMode === "new" && !bookTitle.trim()) {
        setBookTitle(baseName);
      }
      if (!chapterTitle.trim()) {
        setChapterTitle(baseName);
      }
      setInputTab("paste");
    };
    reader.readAsText(file, "utf-8");
    event.target.value = "";
  }

  function handleCoverChange(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setCoverError("");
    if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
      setCoverError("Chỉ hỗ trợ ảnh PNG, JPEG hoặc WEBP.");
      return;
    }
    if (file.size > 2 * 1024 * 1024) {
      setCoverError("Ảnh bìa vượt quá 2 MB.");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => setCoverDataUrl(String(reader.result ?? ""));
    reader.readAsDataURL(file);
  }

  function handleSubmit(e) {
    e.preventDefault();
    if (targetMode === "new" && !bookTitle.trim()) return;
    if (targetMode === "existing" && (!targetBookId || !detectedChapters.length)) {
      return;
    }
    onSubmitNewProject({
      mode: targetMode,
      existingBookId: targetBookId,
      bookTitle: bookTitle.trim(),
      author: author.trim(),
      coverDataUrl: targetMode === "new" ? coverDataUrl : "",
      genre,
      chaptersToCreate: detectedChapters,
      scanBeforeTranslate,
    });
  }

  return (
    <div className="nt-view-stack">
      <div className="nt-page-head-compact">
        <div className="nt-breadcrumb-caps">
          <button onClick={onBackToLibrary} type="button">
            TỦ SÁCH
          </button>
          <span>/</span>
          <span>{targetMode === "existing" ? "THÊM CHƯƠNG MỚI" : "DỰ ÁN MỚI"}</span>
        </div>
        <h1 className="nt-serif-h1">
          {targetMode === "existing"
            ? "Thêm chương cho dự án"
            : "Bắt đầu một câu chuyện mới"}
        </h1>
        <p className="nt-muted-sub">
          Chọn cách đưa bản gốc vào NovelTrans. Bạn có thể quét ngữ cảnh trước
          hoặc sau khi nhập.
        </p>
      </div>

      {/* Mode Switcher Bar */}
      <div className="nt-segment-bar" role="tablist">
        <button
          aria-selected={inputTab === "paste"}
          className={`nt-segment-btn ${inputTab === "paste" ? "active" : ""}`}
          onClick={() => setInputTab("paste")}
          role="tab"
          type="button"
        >
          <span className="nt-seg-aa">Aa</span> Dán văn bản
        </button>
        <button
          aria-selected={inputTab === "upload"}
          className={`nt-segment-btn ${inputTab === "upload" ? "active" : ""}`}
          onClick={() => {
            setInputTab("upload");
            fileInputRef.current?.click();
          }}
          role="tab"
          type="button"
        >
          <Icon name="upload" size={15} /> Tải tệp .txt
        </button>
      </div>

      <form className="nt-new-grid" onSubmit={handleSubmit}>
        {/* Left Main Card: Source Text */}
        <section className="nt-card nt-source-input-card">
          <div className="nt-source-card-top">
            <div>
              <span className="nt-col-kicker">VĂN BẢN GỐC</span>
              <h2 className="nt-card-heading">Dán nội dung chương cần dịch</h2>
            </div>
            <input
              aria-label="Tiêu đề chương"
              className="nt-chapter-title-input"
              maxLength={300}
              onChange={(e) => setChapterTitle(e.target.value)}
              placeholder="Tiêu đề chương (VD: Chapter 1)..."
              value={chapterTitle}
            />
          </div>

          <textarea
            aria-label="Nội dung văn bản gốc tiếng Anh"
            className="nt-source-textarea"
            onChange={(e) => setSourceText(e.target.value)}
            placeholder={
              "Paste your English chapter here...\n\nThe first light of morning slipped through the curtains. Amelia turned the page, unaware that the letter in her hands would change everything."
            }
            rows={12}
            value={sourceText}
          />

          <div className="nt-source-card-foot">
            <div className="nt-char-meta">
              <span>
                {sourceText.length.toLocaleString("vi-VN")} /{" "}
                {MAX_DISPLAY_CHARS.toLocaleString("vi-VN")} ký tự
              </span>
              {uploadedFileName && (
                <span className="nt-pill nt-pill-lavender">
                  {uploadedFileName}
                </span>
              )}
              {detectedChapters.length > 1 && (
                <label className="nt-inline-check">
                  <input
                    checked={autoSplit}
                    onChange={(e) => setAutoSplit(e.target.checked)}
                    type="checkbox"
                  />
                  <span>
                    Tự tách thành <strong>{detectedChapters.length} chương</strong>
                  </span>
                </label>
              )}
              {clipboardNotice && (
                <span className="nt-muted-inline">{clipboardNotice}</span>
              )}
            </div>

            <button
              className="nt-btn nt-btn-outline"
              onClick={handlePasteClipboard}
              type="button"
            >
              <Icon name="clipboard" size={14} /> Dán từ clipboard
            </button>
          </div>
        </section>

        {/* Right Card: Project Settings */}
        <aside className="nt-card nt-settings-side-card">
          <h2 className="nt-card-heading">Thiết lập dự án</h2>

          {books.length > 0 && (
            <div className="nt-mini-toggle">
              <button
                className={targetMode === "new" ? "active" : ""}
                onClick={() => setTargetMode("new")}
                type="button"
              >
                Truyện mới
              </button>
              <button
                className={targetMode === "existing" ? "active" : ""}
                onClick={() => {
                  setTargetMode("existing");
                  if (!targetBookId && books[0]) {
                    setTargetBookId(String(books[0].id));
                  }
                }}
                type="button"
              >
                Thêm vào truyện có sẵn
              </button>
            </div>
          )}

          {targetMode === "new" ? (
            <>
              <label className="nt-field">
                <span>Tên truyện</span>
                <input
                  maxLength={300}
                  onChange={(e) => setBookTitle(e.target.value)}
                  placeholder="VD: The Clockmaker's Secret"
                  required
                  value={bookTitle}
                />
              </label>

              <label className="nt-field">
                <span>Tác giả (tùy chọn)</span>
                <input
                  maxLength={200}
                  onChange={(e) => setAuthor(e.target.value)}
                  placeholder="VD: Ursula K. Le Guin"
                  value={author}
                />
              </label>

              <label className="nt-field">
                <span>Thể loại (Giọng văn)</span>
                <select
                  onChange={(e) => setGenre(e.target.value)}
                  value={genre}
                >
                  {BOOK_GENRES.map(({ value, label }) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              </label>

              <div className="nt-field">
                <span>Ảnh bìa tùy chỉnh (tùy chọn, PNG/JPEG/WEBP ≤ 2 MB)</span>
                <input
                  accept="image/png,image/jpeg,image/webp"
                  hidden
                  onChange={handleCoverChange}
                  ref={coverInputRef}
                  type="file"
                />
                <div className="nt-cover-picker">
                  {coverDataUrl ? (
                    <img
                      alt="Xem trước ảnh bìa"
                      className="nt-cover-picker-img"
                      src={coverDataUrl}
                    />
                  ) : (
                    <div className="nt-cover-picker-placeholder">
                      <Icon name="image" size={18} />
                    </div>
                  )}
                  <div className="nt-cover-picker-actions">
                    <button
                      className="nt-btn nt-btn-outline nt-btn-sm"
                      onClick={() => coverInputRef.current?.click()}
                      type="button"
                    >
                      {coverDataUrl ? "Đổi ảnh bìa" : "Chọn ảnh bìa"}
                    </button>
                    {coverDataUrl && (
                      <button
                        className="nt-text-btn"
                        onClick={() => setCoverDataUrl("")}
                        type="button"
                      >
                        Bỏ ảnh
                      </button>
                    )}
                    {coverError && (
                      <small className="nt-text-coral">{coverError}</small>
                    )}
                  </div>
                </div>
              </div>
            </>
          ) : (
            <label className="nt-field">
              <span>Chọn dự án hiện có</span>
              <select
                onChange={(e) => setTargetBookId(e.target.value)}
                required
                value={targetBookId}
              >
                {books.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.title} ({b.chapter_count || 0} chương)
                  </option>
                ))}
              </select>
            </label>
          )}

          <div className="nt-lang-pair">
            <div className="nt-field">
              <span>Ngôn ngữ nguồn</span>
              <div className="nt-readonly-input">English</div>
            </div>
            <div className="nt-field">
              <span>Ngôn ngữ đích</span>
              <div className="nt-readonly-input">Tiếng Việt</div>
            </div>
          </div>

          <div className="nt-field">
            <span>Ngữ cảnh AI</span>
            <button
              aria-pressed={scanBeforeTranslate}
              className={`nt-scan-toggle ${scanBeforeTranslate ? "active" : ""}`}
              onClick={() => setScanBeforeTranslate((v) => !v)}
              type="button"
            >
              <div className="nt-scan-toggle-head">
                <Icon name="sparkles" size={14} />
                <strong>Quét trước khi dịch</strong>
                <span className="nt-scan-check">
                  {scanBeforeTranslate ? "Bật" : "Tắt"}
                </span>
              </div>
              <p>Nhận diện tên riêng, thuật ngữ và xưng hô.</p>
            </button>
          </div>

          <button
            className="nt-btn nt-btn-primary nt-btn-block"
            disabled={
              creating ||
              (targetMode === "new" && !bookTitle.trim()) ||
              (targetMode === "existing" &&
                (!targetBookId || !detectedChapters.length))
            }
            type="submit"
          >
            {creating
              ? "Đang khởi tạo…"
              : targetMode === "existing"
                ? detectedChapters.length > 1
                  ? `Thêm ${detectedChapters.length} chương`
                  : "Thêm chương"
                : "Tạo dự án"}
          </button>
        </aside>
      </form>

      {/* Bottom Upload Banner */}
      <input
        accept=".txt,.md"
        hidden
        onChange={handleFileChange}
        ref={fileInputRef}
        type="file"
      />
      <section className="nt-upload-banner">
        <div>
          <strong>Hoặc tải lên tệp văn bản</strong>
          <p>
            Hỗ trợ .txt · UTF-8 · Tự nhận diện và tách nội dung thành nhiều
            chương nếu có tiêu đề Chapter / Chương.
          </p>
        </div>
        <button
          className="nt-btn nt-btn-white"
          onClick={() => fileInputRef.current?.click()}
          type="button"
        >
          Chọn tệp .txt
        </button>
      </section>
    </div>
  );
}
