import { useMemo, useState } from "react";
import { Icon } from "./Icons";
import { PronounGraph } from "./PronounGraph";
import {
  CONTEXT_LIMIT,
  EXTRACTION_FIELDS,
  TERM_CATEGORIES,
  TERM_CATEGORY_MAP,
  formatExtractorBadge,
  parseTermLine,
} from "../utils/contextParser";

const AVATAR_TONES = [
  { bg: "#FDECE7", color: "#D95B43", pillBg: "#FDECE7", pillColor: "#D95B43" },
  { bg: "#EFEAFE", color: "#5B4CE6", pillBg: "#EFEAFE", pillColor: "#5B4CE6" },
  { bg: "#EBF1FD", color: "#3B65C4", pillBg: "#EBF1FD", pillColor: "#3B65C4" },
];

export function ContextVaultView({
  books,
  book,
  chapters,
  parsedGlossary,
  savedBookContextNotes,
  extraNotesDraft,
  savingGlossary,
  extractingContext,
  scanProgress,
  contextExtraction,
  extractionMeta,
  extractionScopeChapterId,
  extractionApplyScope,
  extractionDuplicates,
  selectedExtractionItems,
  onSelectBook,
  onAddTerm,
  onUpdateTerm,
  onUpdateTermCategory,
  onAddCharacter,
  onUpdateCharacter,
  onAddPronoun,
  onUpdatePronoun,
  onUpsertBookPronoun,
  onUpsertChapterPronoun,
  onRemoveRow,
  onExtraNotesChange,
  onSaveExtraNotes,
  onScanFullBook,
  onCancelScan,
  onToggleExtractionItem,
  onSetExtractionSectionAll,
  onUpdateExtractionTerm,
  onUpdateExtractionTermCategory,
  onAddExtractionTerm,
  onExtractionApplyScopeChange,
  onApplyExtracted,
  onDismissExtracted,
  onSaveChapterContextById,
  onGoToNewProject,
}) {
  const [activeTab, setActiveTab] = useState("all"); // all | graph | chapter | characters | terms | extra
  const [graphChapterId, setGraphChapterId] = useState("all");
  const [termSearch, setTermSearch] = useState("");
  const [termCategoryFilter, setTermCategoryFilter] = useState("all");
  const [addForm, setAddForm] = useState(null); // null | "term" | "character" | "pronoun"

  const [newTerm, setNewTerm] = useState({
    raw: "",
    translated: "",
    category: "dia_danh",
  });
  const [newChar, setNewChar] = useState({
    name: "",
    gender: "nữ",
    detail: "",
  });
  const [newPronoun, setNewPronoun] = useState({
    speaker: "",
    listener: "",
    forms: "",
  });
  const [reviewTermDraft, setReviewTermDraft] = useState({
    raw: "",
    translated: "",
    category: "dia_danh",
  });

  // Inline edit state for saved glossary items
  const [editingTermId, setEditingTermId] = useState(null);
  const [editTermDraft, setEditTermDraft] = useState({
    raw: "",
    translated: "",
    category: "khac",
  });
  const [editingCharId, setEditingCharId] = useState(null);
  const [editCharDraft, setEditCharDraft] = useState({
    name: "",
    gender: "nam",
    detail: "",
  });
  const [editingPronounId, setEditingPronounId] = useState(null);
  const [editPronounDraft, setEditPronounDraft] = useState({
    speaker: "",
    listener: "",
    forms: "",
  });

  // Chapter-scoped context editor state
  const [editingChapterId, setEditingChapterId] = useState("");
  const [chapterNoteText, setChapterNoteText] = useState("");
  const [savingChapterNote, setSavingChapterNote] = useState(false);

  const termCategoryCounts = useMemo(() => {
    const counts = { all: parsedGlossary.terminology.length };
    for (const cat of TERM_CATEGORIES) counts[cat.value] = 0;
    for (const t of parsedGlossary.terminology) {
      const cat = t.category && counts[t.category] !== undefined ? t.category : "khac";
      counts[cat] += 1;
    }
    return counts;
  }, [parsedGlossary.terminology]);

  const filteredTerms = useMemo(() => {
    const q = termSearch.trim().toLowerCase();
    return parsedGlossary.terminology.filter((t) => {
      const cat = t.category || "khac";
      if (termCategoryFilter !== "all" && cat !== termCategoryFilter) {
        return false;
      }
      if (!q) return true;
      return (
        t.raw.toLowerCase().includes(q) ||
        t.translated.toLowerCase().includes(q)
      );
    });
  }, [parsedGlossary.terminology, termSearch, termCategoryFilter]);

  const characterCards = useMemo(() => {
    return parsedGlossary.characters.map((c, idx) => {
      const relatedPronouns = parsedGlossary.pronouns.filter(
        (p) =>
          p.speaker.toLowerCase() === c.name.toLowerCase() ||
          p.listener.toLowerCase() === c.name.toLowerCase(),
      );
      const tone = AVATAR_TONES[idx % AVATAR_TONES.length];
      return { ...c, relatedPronouns, tone };
    });
  }, [parsedGlossary.characters, parsedGlossary.pronouns]);

  const scopedChapter = useMemo(
    () =>
      extractionScopeChapterId
        ? chapters.find((c) => String(c.id) === String(extractionScopeChapterId)) ??
          null
        : null,
    [chapters, extractionScopeChapterId],
  );

  if (!book) {
    return (
      <div className="nt-empty-panel">
        <p>Chưa có dự án nào để quản lý tủ ngữ cảnh.</p>
        <button
          className="nt-btn nt-btn-primary"
          onClick={onGoToNewProject}
          type="button"
        >
          <Icon name="plus" size={15} /> Tạo dự án đầu tiên
        </button>
      </div>
    );
  }

  async function handleTermSubmit(e) {
    e.preventDefault();
    if (!newTerm.raw.trim() || !newTerm.translated.trim()) return;
    await onAddTerm(newTerm);
    setNewTerm({ raw: "", translated: "", category: "dia_danh" });
    setAddForm(null);
  }

  async function handleCharSubmit(e) {
    e.preventDefault();
    if (!newChar.name.trim()) return;
    await onAddCharacter(newChar);
    setNewChar({ name: "", gender: "nữ", detail: "" });
    setAddForm(null);
  }

  async function handlePronounSubmit(e) {
    e.preventDefault();
    if (
      !newPronoun.speaker.trim() ||
      !newPronoun.listener.trim() ||
      !newPronoun.forms.trim()
    ) {
      return;
    }
    await onAddPronoun(newPronoun);
    setNewPronoun({ speaker: "", listener: "", forms: "" });
    setAddForm(null);
  }

  function startEditChapterNote(ch) {
    setEditingChapterId(String(ch.id));
    setChapterNoteText(ch.context_notes ?? "");
  }

  async function submitChapterNote(e) {
    e.preventDefault();
    if (!editingChapterId) return;
    setSavingChapterNote(true);
    try {
      await onSaveChapterContextById(editingChapterId, chapterNoteText);
      setEditingChapterId("");
    } finally {
      setSavingChapterNote(false);
    }
  }

  function openGraphForChapter(chapterId) {
    setGraphChapterId(String(chapterId));
    setActiveTab("graph");
  }

  const showTermsCard = activeTab === "all" || activeTab === "terms";
  const showCharsCard = activeTab === "all" || activeTab === "characters";
  const extractorBadge = formatExtractorBadge(
    extractionMeta?.extractor,
    extractionMeta?.elapsedMs,
  );

  return (
    <div className="nt-view-stack">
      {/* Header */}
      <div className="nt-page-head">
        <div>
          <div className="nt-breadcrumb-caps">
            <span>{book.title.toUpperCase()}</span>
            <span>/</span>
            <span>NGỮ CẢNH</span>
          </div>
          <div className="nt-context-title-row">
            <h1 className="nt-serif-h1">Tủ ngữ cảnh</h1>
            {books.length > 1 && (
              <select
                aria-label="Chuyển truyện"
                className="nt-book-switcher"
                onChange={(e) => onSelectBook(e.target.value)}
                value={String(book.id)}
              >
                {books.map((b) => (
                  <option key={b.id} value={String(b.id)}>
                    {b.title}
                  </option>
                ))}
              </select>
            )}
          </div>
          <p className="nt-muted-sub">
            Quản lý thuật ngữ phân loại, nhân vật và đồ thị xưng hô theo từng
            chương để AI dịch nhất quán.
          </p>
        </div>

        <div className="nt-editor-head-actions">
          <span className="nt-pill nt-pill-mint">
            {chapters.length > 0
              ? `Đã có ${chapters.length} chương`
              : "Chưa có chương"}
          </span>
          {extractingContext ? (
            <>
              <span className="nt-pill nt-pill-lavender">
                {scanProgress || "Đang quét…"}
              </span>
              <button
                className="nt-btn nt-btn-danger"
                onClick={onCancelScan}
                type="button"
              >
                Hủy quét
              </button>
            </>
          ) : (
            <button
              className="nt-btn nt-btn-primary"
              disabled={!chapters.length}
              onClick={onScanFullBook}
              type="button"
            >
              <Icon name="sparkles" size={14} /> Quét lại toàn truyện
            </button>
          )}
        </div>
      </div>

      {/* Filter Bar */}
      <div className="nt-filter-bar-card" role="tablist">
        {[
          ["all", "Toàn truyện"],
          ["graph", "Đồ thị xưng hô"],
          ["chapter", "Theo chương"],
          ["characters", "Nhân vật & xưng hô"],
          ["terms", "Thuật ngữ"],
          ["extra", "Ghi chú khác"],
        ].map(([id, label]) => (
          <button
            aria-selected={activeTab === id}
            className={`nt-filter-pill ${activeTab === id ? "active" : ""}`}
            key={id}
            onClick={() => setActiveTab(id)}
            role="tab"
            type="button"
          >
            {id === "graph" && <Icon name="graph" size={13} />} {label}
          </button>
        ))}
      </div>

      {/* 3 KPI Stat Cards */}
      <section className="nt-kpi-grid nt-kpi-compact">
        <div className="nt-kpi-card">
          <strong className="nt-kpi-val nt-kpi-purple">
            {parsedGlossary.terminology.length}
          </strong>
          <span className="nt-kpi-label">Thuật ngữ</span>
        </div>
        <div className="nt-kpi-card">
          <strong className="nt-kpi-val nt-kpi-purple">
            {parsedGlossary.characters.length}
          </strong>
          <span className="nt-kpi-label">Nhân vật</span>
        </div>
        <div className="nt-kpi-card">
          <strong className="nt-kpi-val nt-kpi-purple">
            {parsedGlossary.pronouns.length}
          </strong>
          <span className="nt-kpi-label">Quan hệ xưng hô</span>
        </div>
      </section>

      {/* Upgraded AI Extraction Human-Approval Panel */}
      {contextExtraction && (
        <section className="nt-card nt-extract-review">
          <div className="nt-extract-head">
            <div>
              <div className="nt-extract-title-row">
                <strong>Gợi ý ngữ cảnh từ AI — duyệt trước khi lưu</strong>
                {extractorBadge && (
                  <span className="nt-pill nt-pill-lavender">
                    {extractorBadge}
                  </span>
                )}
              </div>
              <p className="nt-muted-sub">
                Các mục trùng với tủ ngữ cảnh hiện có được gắn nhãn “Đã có” và
                tự bỏ chọn.
              </p>
            </div>

            <div className="nt-extract-actions">
              {scopedChapter && (
                <div className="nt-mini-toggle nt-scope-toggle">
                  <button
                    className={extractionApplyScope === "book" ? "active" : ""}
                    onClick={() => onExtractionApplyScopeChange("book")}
                    type="button"
                  >
                    Toàn truyện
                  </button>
                  <button
                    className={extractionApplyScope === "chapter" ? "active" : ""}
                    onClick={() => onExtractionApplyScopeChange("chapter")}
                    type="button"
                  >
                    Riêng Ch. {scopedChapter.chapter_number}
                  </button>
                </div>
              )}
              <button
                className="nt-btn nt-btn-primary nt-btn-sm"
                disabled={savingGlossary}
                onClick={onApplyExtracted}
                type="button"
              >
                Áp dụng mục đã chọn
              </button>
              <button
                className="nt-btn nt-btn-outline nt-btn-sm"
                onClick={onDismissExtracted}
                type="button"
              >
                Bỏ qua
              </button>
            </div>
          </div>

          <div className="nt-extract-grid-v2">
            {EXTRACTION_FIELDS.map(({ key, label }) => {
              const items = contextExtraction[key] ?? [];
              if (!items.length && key !== "glossary") return null;
              const selectedArr = selectedExtractionItems[key] ?? [];
              const dupArr = extractionDuplicates?.[key] ?? [];
              const selectedCount = selectedArr.filter(Boolean).length;
              const allSelected = items.length > 0 && selectedCount === items.length;
              return (
                <div className="nt-extract-col" key={key}>
                  <div className="nt-extract-col-head">
                    <h4>
                      {label} ({selectedCount}/{items.length})
                    </h4>
                    {items.length > 0 && (
                      <button
                        className="nt-text-btn"
                        onClick={() =>
                          onSetExtractionSectionAll(key, !allSelected)
                        }
                        type="button"
                      >
                        {allSelected ? "Bỏ chọn" : "Chọn hết"}
                      </button>
                    )}
                  </div>

                  <div className="nt-extract-items">
                    {items.map((item, idx) => {
                      const isDup = Boolean(dupArr[idx]);
                      const checked = Boolean(selectedArr[idx]);

                      if (key === "glossary") {
                        const parsed = parseTermLine(item);
                        const catMeta =
                          TERM_CATEGORY_MAP[parsed.category] ??
                          TERM_CATEGORY_MAP.khac;
                        return (
                          <div
                            className={`nt-extract-row nt-extract-term-row ${isDup ? "is-dup" : ""}`}
                            key={`${key}-${idx}`}
                          >
                            <div className="nt-extract-term-edit">
                              <input
                                aria-label={`Chọn ${parsed.raw}`}
                                checked={checked}
                                onChange={() => onToggleExtractionItem(key, idx)}
                                type="checkbox"
                              />
                              <div className="nt-extract-term-inputs">
                                <input
                                  aria-label="Từ gốc tiếng Anh"
                                  onChange={(e) =>
                                    onUpdateExtractionTerm
                                      ? onUpdateExtractionTerm(idx, {
                                          raw: e.target.value,
                                        })
                                      : null
                                  }
                                  placeholder="English"
                                  value={parsed.raw}
                                />
                                <span className="nt-arrow-sep">→</span>
                                <input
                                  aria-label="Bản dịch tiếng Việt"
                                  onChange={(e) =>
                                    onUpdateExtractionTerm
                                      ? onUpdateExtractionTerm(idx, {
                                          translated: e.target.value,
                                        })
                                      : null
                                  }
                                  placeholder="Tiếng Việt"
                                  value={parsed.translated}
                                />
                              </div>
                            </div>
                            <div className="nt-extract-row-meta">
                              <select
                                aria-label={`Phân loại ${parsed.raw}`}
                                className={`nt-cat-select ${catMeta.cls}`}
                                onChange={(e) =>
                                  onUpdateExtractionTerm
                                    ? onUpdateExtractionTerm(idx, {
                                        category: e.target.value,
                                      })
                                    : onUpdateExtractionTermCategory(
                                        idx,
                                        e.target.value,
                                      )
                                }
                                value={parsed.category}
                              >
                                {TERM_CATEGORIES.map((cat) => (
                                  <option key={cat.value} value={cat.value}>
                                    {cat.label}
                                  </option>
                                ))}
                              </select>
                              {isDup && (
                                <span className="nt-dup-badge">Đã có</span>
                              )}
                            </div>
                          </div>
                        );
                      }

                      if (key === "pronouns") {
                        const m = item.match(/^([^>=]+?)>([^=]+?)\s*=\s*(.+)$/);
                        return (
                          <label
                            className={`nt-extract-row ${isDup ? "is-dup" : ""}`}
                            key={`${key}-${idx}`}
                          >
                            <span className="nt-extract-check">
                              <input
                                checked={checked}
                                onChange={() => onToggleExtractionItem(key, idx)}
                                type="checkbox"
                              />
                              {m ? (
                                <span className="nt-extract-term-text">
                                  <strong>
                                    {m[1].trim()} → {m[2].trim()}
                                  </strong>
                                  <span className="nt-pill nt-pill-lavender">
                                    {m[3].trim()}
                                  </span>
                                </span>
                              ) : (
                                <span>{item}</span>
                              )}
                            </span>
                            {isDup && (
                              <span className="nt-dup-badge">Đã có</span>
                            )}
                          </label>
                        );
                      }

                      return (
                        <label
                          className={`nt-extract-row ${isDup ? "is-dup" : ""}`}
                          key={`${key}-${idx}`}
                        >
                          <span className="nt-extract-check">
                            <input
                              checked={checked}
                              onChange={() => onToggleExtractionItem(key, idx)}
                              type="checkbox"
                            />
                            <span>{item}</span>
                          </span>
                          {isDup && <span className="nt-dup-badge">Đã có</span>}
                        </label>
                      );
                    })}
                  </div>
                  {key === "glossary" && onAddExtractionTerm && (
                    <form
                      className="nt-extract-add-term"
                      onSubmit={(e) => {
                        e.preventDefault();
                        if (
                          !reviewTermDraft.raw.trim() ||
                          !reviewTermDraft.translated.trim()
                        ) {
                          return;
                        }
                        onAddExtractionTerm(reviewTermDraft);
                        setReviewTermDraft((prev) => ({
                          ...prev,
                          raw: "",
                          translated: "",
                        }));
                      }}
                    >
                      <select
                        aria-label="Phân loại thuật ngữ mới"
                        onChange={(e) =>
                          setReviewTermDraft((prev) => ({
                            ...prev,
                            category: e.target.value,
                          }))
                        }
                        value={reviewTermDraft.category}
                      >
                        {TERM_CATEGORIES.map((cat) => (
                          <option key={cat.value} value={cat.value}>
                            {cat.label}
                          </option>
                        ))}
                      </select>
                      <input
                        aria-label="Thêm từ tiếng Anh"
                        onChange={(e) =>
                          setReviewTermDraft((prev) => ({
                            ...prev,
                            raw: e.target.value,
                          }))
                        }
                        placeholder="English…"
                        value={reviewTermDraft.raw}
                      />
                      <input
                        aria-label="Thêm nghĩa tiếng Việt"
                        onChange={(e) =>
                          setReviewTermDraft((prev) => ({
                            ...prev,
                            translated: e.target.value,
                          }))
                        }
                        placeholder="Tiếng Việt…"
                        value={reviewTermDraft.translated}
                      />
                      <button
                        className="nt-btn nt-btn-outline nt-btn-sm"
                        disabled={
                          !reviewTermDraft.raw.trim() ||
                          !reviewTermDraft.translated.trim()
                        }
                        type="submit"
                      >
                        <Icon name="plus" size={13} /> Thêm
                      </button>
                    </form>
                  )}
                </div>
              );
            })}
          </div>
        </section>
      )}

      {/* Inline Add Forms triggered from bottom bar */}
      {addForm === "term" && (
        <form className="nt-card nt-inline-add-card" onSubmit={handleTermSubmit}>
          <strong>Thêm thuật ngữ mới</strong>
          <div className="nt-add-inputs nt-add-inputs-term">
            <select
              aria-label="Loại thuật ngữ"
              onChange={(e) =>
                setNewTerm((t) => ({ ...t, category: e.target.value }))
              }
              value={newTerm.category}
            >
              {TERM_CATEGORIES.map((cat) => (
                <option key={cat.value} value={cat.value}>
                  {cat.label}
                </option>
              ))}
            </select>
            <input
              autoFocus
              onChange={(e) =>
                setNewTerm((t) => ({ ...t, raw: e.target.value }))
              }
              placeholder="Tiếng Anh (VD: Ash Spire)"
              value={newTerm.raw}
            />
            <input
              onChange={(e) =>
                setNewTerm((t) => ({ ...t, translated: e.target.value }))
              }
              placeholder="Tiếng Việt (VD: Tháp Tro)"
              value={newTerm.translated}
            />
            <button
              className="nt-btn nt-btn-primary"
              disabled={
                savingGlossary ||
                !newTerm.raw.trim() ||
                !newTerm.translated.trim()
              }
              type="submit"
            >
              Thêm
            </button>
            <button
              className="nt-btn nt-btn-outline"
              onClick={() => setAddForm(null)}
              type="button"
            >
              Hủy
            </button>
          </div>
        </form>
      )}

      {addForm === "character" && (
        <form className="nt-card nt-inline-add-card" onSubmit={handleCharSubmit}>
          <strong>Thêm nhân vật mới</strong>
          <div className="nt-add-inputs nt-add-inputs-3">
            <input
              autoFocus
              onChange={(e) =>
                setNewChar((c) => ({ ...c, name: e.target.value }))
              }
              placeholder="Tên nhân vật (VD: Evelyn)"
              value={newChar.name}
            />
            <select
              aria-label="Giới tính"
              onChange={(e) =>
                setNewChar((c) => ({ ...c, gender: e.target.value }))
              }
              value={newChar.gender}
            >
              <option value="nữ">nữ</option>
              <option value="nam">nam</option>
              <option value="khác">khác</option>
            </select>
            <input
              onChange={(e) =>
                setNewChar((c) => ({ ...c, detail: e.target.value }))
              }
              placeholder={
                book.genre === "classic_fantasy" || book.genre === "xianxia"
                  ? "Ngôi 3 (gợi ý: hắn, nàng, y, lão)"
                  : "Ngôi 3 (gợi ý: anh, cô, ông, bà)"
              }
              value={newChar.detail}
            />
            <button
              className="nt-btn nt-btn-primary"
              disabled={savingGlossary || !newChar.name.trim()}
              type="submit"
            >
              Thêm
            </button>
            <button
              className="nt-btn nt-btn-outline"
              onClick={() => setAddForm(null)}
              type="button"
            >
              Hủy
            </button>
          </div>
        </form>
      )}

      {addForm === "pronoun" && (
        <form
          className="nt-card nt-inline-add-card"
          onSubmit={handlePronounSubmit}
        >
          <strong>Thêm quan hệ xưng hô (Người nói → Người nghe)</strong>
          <div className="nt-add-inputs nt-add-inputs-3">
            <input
              autoFocus
              onChange={(e) =>
                setNewPronoun((p) => ({ ...p, speaker: e.target.value }))
              }
              placeholder="Người nói (VD: Kael)"
              value={newPronoun.speaker}
            />
            <input
              onChange={(e) =>
                setNewPronoun((p) => ({ ...p, listener: e.target.value }))
              }
              placeholder="Người nghe (VD: Lyra)"
              value={newPronoun.listener}
            />
            <input
              onChange={(e) =>
                setNewPronoun((p) => ({ ...p, forms: e.target.value }))
              }
              placeholder="Xưng / gọi (VD: ta/ngươi)"
              value={newPronoun.forms}
            />
            <button
              className="nt-btn nt-btn-primary"
              disabled={
                savingGlossary ||
                !newPronoun.speaker.trim() ||
                !newPronoun.listener.trim() ||
                !newPronoun.forms.trim()
              }
              type="submit"
            >
              Thêm
            </button>
            <button
              className="nt-btn nt-btn-outline"
              onClick={() => setAddForm(null)}
              type="button"
            >
              Hủy
            </button>
          </div>
        </form>
      )}

      {/* Tab: Đồ thị xưng hô */}
      {activeTab === "graph" && (
        <PronounGraph
          bookGlossary={parsedGlossary}
          chapters={chapters}
          initialChapterId={graphChapterId}
          key={graphChapterId}
          onRequestAddPronoun={() => setAddForm("pronoun")}
          onUpsertBookPronoun={onUpsertBookPronoun}
          onUpsertChapterPronoun={onUpsertChapterPronoun}
          savingGlossary={savingGlossary}
        />
      )}

      {/* Main Content Area by Active Tab */}
      {(showTermsCard || showCharsCard) && (
        <div
          className={`nt-context-split ${
            showTermsCard && showCharsCard ? "" : "single"
          }`}
        >
          {showTermsCard && (
            <section className="nt-card nt-glossary-card">
              <div className="nt-glossary-head">
                <h2 className="nt-card-heading">Sổ thuật ngữ</h2>
                <div className="nt-inline-search">
                  <Icon name="search" size={14} />
                  <input
                    aria-label="Tìm thuật ngữ"
                    onChange={(e) => setTermSearch(e.target.value)}
                    placeholder="Tìm thuật ngữ..."
                    value={termSearch}
                  />
                </div>
              </div>

              <div className="nt-cat-filter-row" role="tablist">
                <button
                  className={`nt-cat-chip ${termCategoryFilter === "all" ? "active" : ""}`}
                  onClick={() => setTermCategoryFilter("all")}
                  type="button"
                >
                  Tất cả ({termCategoryCounts.all})
                </button>
                {TERM_CATEGORIES.map((cat) => (
                  <button
                    className={`nt-cat-chip ${cat.cls} ${
                      termCategoryFilter === cat.value ? "active" : ""
                    }`}
                    key={cat.value}
                    onClick={() => setTermCategoryFilter(cat.value)}
                    type="button"
                  >
                    {cat.label} ({termCategoryCounts[cat.value] || 0})
                  </button>
                ))}
              </div>

              <div className="nt-term-table">
                <div className="nt-term-thead nt-term-thead-cat">
                  <span>PHÂN LOẠI</span>
                  <span>ENGLISH</span>
                  <span>TIẾNG VIỆT</span>
                  <span />
                </div>

                {filteredTerms.length ? (
                  filteredTerms.map((term, idx) => {
                    const cat = term.category || "khac";
                    const catMeta =
                      TERM_CATEGORY_MAP[cat] ?? TERM_CATEGORY_MAP.khac;
                    const isEditing = editingTermId === term.id;
                    if (isEditing) {
                      return (
                        <form
                          className="nt-term-row nt-term-row-cat nt-term-row-editing"
                          key={term.id}
                          onKeyDown={(e) => {
                            if (e.key === "Escape") setEditingTermId(null);
                          }}
                          onSubmit={async (e) => {
                            e.preventDefault();
                            if (
                              !editTermDraft.raw.trim() ||
                              !editTermDraft.translated.trim()
                            ) {
                              return;
                            }
                            await onUpdateTerm(term.id, editTermDraft);
                            setEditingTermId(null);
                          }}
                        >
                          <select
                            aria-label="Phân loại"
                            className={`nt-cat-select ${
                              (TERM_CATEGORY_MAP[editTermDraft.category] ??
                                TERM_CATEGORY_MAP.khac).cls
                            }`}
                            onChange={(e) =>
                              setEditTermDraft((d) => ({
                                ...d,
                                category: e.target.value,
                              }))
                            }
                            value={editTermDraft.category}
                          >
                            {TERM_CATEGORIES.map((opt) => (
                              <option key={opt.value} value={opt.value}>
                                {opt.label}
                              </option>
                            ))}
                          </select>
                          <input
                            aria-label="Từ gốc tiếng Anh"
                            autoFocus
                            className="nt-term-edit-input"
                            onChange={(e) =>
                              setEditTermDraft((d) => ({
                                ...d,
                                raw: e.target.value,
                              }))
                            }
                            value={editTermDraft.raw}
                          />
                          <input
                            aria-label="Bản dịch tiếng Việt"
                            className="nt-term-edit-input"
                            onChange={(e) =>
                              setEditTermDraft((d) => ({
                                ...d,
                                translated: e.target.value,
                              }))
                            }
                            value={editTermDraft.translated}
                          />
                          <div className="nt-row-actions">
                            <button
                              aria-label="Lưu thuật ngữ"
                              className="nt-row-save"
                              disabled={
                                savingGlossary ||
                                !editTermDraft.raw.trim() ||
                                !editTermDraft.translated.trim()
                              }
                              title="Lưu"
                              type="submit"
                            >
                              <Icon name="check" size={14} />
                            </button>
                            <button
                              aria-label="Hủy sửa"
                              className="nt-row-trash"
                              onClick={() => setEditingTermId(null)}
                              title="Hủy"
                              type="button"
                            >
                              <Icon name="close" size={14} />
                            </button>
                          </div>
                        </form>
                      );
                    }
                    return (
                      <div
                        className={`nt-term-row nt-term-row-cat ${
                          idx % 2 === 0 ? "striped" : ""
                        }`}
                        key={term.id}
                      >
                        <select
                          aria-label={`Phân loại ${term.raw}`}
                          className={`nt-cat-select ${catMeta.cls}`}
                          disabled={savingGlossary}
                          onChange={(e) =>
                            onUpdateTermCategory(term.id, e.target.value)
                          }
                          value={cat}
                        >
                          {TERM_CATEGORIES.map((opt) => (
                            <option key={opt.value} value={opt.value}>
                              {opt.label}
                            </option>
                          ))}
                        </select>
                        <span className="nt-term-en">{term.raw}</span>
                        <span className="nt-term-vi">
                          {term.translated || "—"}
                        </span>
                        <div className="nt-row-actions">
                          <button
                            aria-label={`Sửa ${term.raw}`}
                            className="nt-row-edit"
                            onClick={() => {
                              setEditingTermId(term.id);
                              setEditTermDraft({
                                raw: term.raw,
                                translated: term.translated,
                                category: cat,
                              });
                            }}
                            title="Sửa thuật ngữ"
                            type="button"
                          >
                            <Icon name="edit" size={13} />
                          </button>
                          <button
                            aria-label={`Xóa ${term.raw}`}
                            className="nt-row-trash"
                            onClick={() => onRemoveRow("terminology", term.id)}
                            title="Xóa thuật ngữ"
                            type="button"
                          >
                            <Icon name="trash" size={14} />
                          </button>
                        </div>
                      </div>
                    );
                  })
                ) : (
                  <p className="nt-table-empty">
                    {parsedGlossary.terminology.length
                      ? "Không có thuật ngữ nào khớp bộ lọc hiện tại."
                      : "Chưa có thuật ngữ nào. Nhấn “+ Thêm thuật ngữ” hoặc “Quét lại toàn truyện”."}
                  </p>
                )}
              </div>
            </section>
          )}

          {showCharsCard && (
            <aside className="nt-card nt-char-card">
              <div className="nt-glossary-head">
                <h2 className="nt-card-heading">Nhân vật &amp; xưng hô</h2>
                <button
                  className="nt-text-btn"
                  onClick={() => {
                    setGraphChapterId("all");
                    setActiveTab("graph");
                  }}
                  type="button"
                >
                  <Icon name="graph" size={13} /> Xem đồ thị
                </button>
              </div>

              <div className="nt-char-list">
                {characterCards.length ? (
                  characterCards.map((c) => (
                    <div className="nt-char-item" key={c.id}>
                      <div
                        className="nt-char-avatar"
                        style={{
                          background: c.tone.bg,
                          color: c.tone.color,
                        }}
                      >
                        {c.name.slice(0, 1).toUpperCase()}
                      </div>
                      <div className="nt-char-body">
                        {editingCharId === c.id ? (
                          <form
                            className="nt-inline-edit-box"
                            onKeyDown={(e) => {
                              if (e.key === "Escape") setEditingCharId(null);
                            }}
                            onSubmit={async (e) => {
                              e.preventDefault();
                              if (!editCharDraft.name.trim()) return;
                              await onUpdateCharacter(c.id, editCharDraft);
                              setEditingCharId(null);
                            }}
                          >
                            <input
                              aria-label="Tên nhân vật"
                              autoFocus
                              onChange={(e) =>
                                setEditCharDraft((d) => ({
                                  ...d,
                                  name: e.target.value,
                                }))
                              }
                              value={editCharDraft.name}
                            />
                            <div className="nt-inline-edit-pair">
                              <select
                                aria-label="Giới tính"
                                onChange={(e) =>
                                  setEditCharDraft((d) => ({
                                    ...d,
                                    gender: e.target.value,
                                  }))
                                }
                                value={editCharDraft.gender || "nam"}
                              >
                                <option value="nam">nam</option>
                                <option value="nữ">nữ</option>
                                <option value="khác">khác</option>
                              </select>
                              <input
                                aria-label="Đại từ ngôi thứ 3"
                                onChange={(e) =>
                                  setEditCharDraft((d) => ({
                                    ...d,
                                    detail: e.target.value,
                                  }))
                                }
                                placeholder={
                                  book.genre === "classic_fantasy" ||
                                  book.genre === "xianxia"
                                    ? "hắn / nàng / y…"
                                    : "anh / cô / ông…"
                                }
                                value={editCharDraft.detail}
                              />
                            </div>
                            <div className="nt-inline-btns">
                              <button
                                className="nt-btn nt-btn-primary nt-btn-sm"
                                disabled={
                                  savingGlossary || !editCharDraft.name.trim()
                                }
                                type="submit"
                              >
                                Lưu
                              </button>
                              <button
                                className="nt-btn nt-btn-outline nt-btn-sm"
                                onClick={() => setEditingCharId(null)}
                                type="button"
                              >
                                Hủy
                              </button>
                            </div>
                          </form>
                        ) : (
                          <>
                            <div className="nt-char-top">
                              <strong>{c.name}</strong>
                              <div className="nt-row-actions">
                                <button
                                  aria-label={`Sửa ${c.name}`}
                                  className="nt-row-edit"
                                  onClick={() => {
                                    setEditingCharId(c.id);
                                    setEditCharDraft({
                                      name: c.name,
                                      gender: c.gender || "nam",
                                      detail: String(c.detail ?? "").replace(
                                        /^["“]|["”]$/g,
                                        "",
                                      ),
                                    });
                                  }}
                                  title="Sửa nhân vật"
                                  type="button"
                                >
                                  <Icon name="edit" size={13} />
                                </button>
                                <button
                                  aria-label={`Xóa ${c.name}`}
                                  className="nt-row-trash"
                                  onClick={() => onRemoveRow("characters", c.id)}
                                  title="Xóa nhân vật"
                                  type="button"
                                >
                                  <Icon name="trash" size={13} />
                                </button>
                              </div>
                            </div>
                            <span className="nt-char-sub">
                              {[c.gender, c.detail].filter(Boolean).join(" · ") ||
                                "Chưa xác định"}
                            </span>
                            <div className="nt-char-pills">
                              {c.detail && (
                                <span
                                  className="nt-char-pill"
                                  style={{
                                    background: c.tone.pillBg,
                                    color: c.tone.pillColor,
                                  }}
                                >
                                  Ngôi 3: {c.detail}
                                </span>
                              )}
                              {c.relatedPronouns.map((p) => (
                                <span
                                  className="nt-char-pill"
                                  key={p.id}
                                  style={{
                                    background: c.tone.pillBg,
                                    color: c.tone.pillColor,
                                  }}
                                >
                                  {p.speaker}→{p.listener}: {p.forms}
                                </span>
                              ))}
                            </div>
                          </>
                        )}
                      </div>
                    </div>
                  ))
                ) : (
                  <p className="nt-table-empty">Chưa có nhân vật nào.</p>
                )}

                {parsedGlossary.pronouns.length > 0 && (
                  <div className="nt-pronoun-subsection">
                    <span className="nt-col-kicker">
                      QUY TẮC XƯNG HÔ ({parsedGlossary.pronouns.length})
                    </span>
                    {parsedGlossary.pronouns.map((p) =>
                      editingPronounId === p.id ? (
                        <form
                          className="nt-inline-edit-box"
                          key={p.id}
                          onKeyDown={(e) => {
                            if (e.key === "Escape") setEditingPronounId(null);
                          }}
                          onSubmit={async (e) => {
                            e.preventDefault();
                            if (!editPronounDraft.forms.trim()) return;
                            await onUpdatePronoun(p.id, editPronounDraft);
                            setEditingPronounId(null);
                          }}
                        >
                          <div className="nt-inline-edit-pair">
                            <input
                              aria-label="Người nói"
                              autoFocus
                              onChange={(e) =>
                                setEditPronounDraft((d) => ({
                                  ...d,
                                  speaker: e.target.value,
                                }))
                              }
                              placeholder="Người nói"
                              value={editPronounDraft.speaker}
                            />
                            <input
                              aria-label="Người nghe"
                              onChange={(e) =>
                                setEditPronounDraft((d) => ({
                                  ...d,
                                  listener: e.target.value,
                                }))
                              }
                              placeholder="Người nghe"
                              value={editPronounDraft.listener}
                            />
                          </div>
                          <input
                            aria-label="Cặp xưng hô"
                            onChange={(e) =>
                              setEditPronounDraft((d) => ({
                                ...d,
                                forms: e.target.value,
                              }))
                            }
                            placeholder="xưng/gọi (VD: tôi/anh)"
                            value={editPronounDraft.forms}
                          />
                          <div className="nt-inline-btns">
                            <button
                              className="nt-btn nt-btn-primary nt-btn-sm"
                              disabled={
                                savingGlossary || !editPronounDraft.forms.trim()
                              }
                              type="submit"
                            >
                              Lưu
                            </button>
                            <button
                              className="nt-btn nt-btn-outline nt-btn-sm"
                              onClick={() => setEditingPronounId(null)}
                              type="button"
                            >
                              Hủy
                            </button>
                          </div>
                        </form>
                      ) : (
                        <div className="nt-pronoun-row" key={p.id}>
                          <div>
                            <strong>
                              {p.speaker && p.listener
                                ? `${p.speaker} → ${p.listener}`
                                : "Quy tắc chung"}
                            </strong>
                            <span className="nt-pill nt-pill-lavender">
                              {p.forms}
                            </span>
                          </div>
                          <div className="nt-row-actions">
                            <button
                              aria-label="Sửa quy tắc xưng hô"
                              className="nt-row-edit"
                              onClick={() => {
                                setEditingPronounId(p.id);
                                setEditPronounDraft({
                                  speaker: p.speaker,
                                  listener: p.listener,
                                  forms: p.forms,
                                });
                              }}
                              title="Sửa xưng hô"
                              type="button"
                            >
                              <Icon name="edit" size={13} />
                            </button>
                            <button
                              aria-label="Xóa quy tắc xưng hô"
                              className="nt-row-trash"
                              onClick={() => onRemoveRow("pronouns", p.id)}
                              title="Xóa xưng hô"
                              type="button"
                            >
                              <Icon name="trash" size={13} />
                            </button>
                          </div>
                        </div>
                      ),
                    )}
                  </div>
                )}
              </div>
            </aside>
          )}
        </div>
      )}

      {/* Tab: Theo chương */}
      {activeTab === "chapter" && (
        <section className="nt-card nt-chapter-ctx-panel">
          <h2 className="nt-card-heading">Ghi chú ngữ cảnh theo từng chương</h2>
          <p className="nt-muted-sub">
            Ghi chú riêng của chương sẽ ghi đè ngữ cảnh toàn truyện khi dịch
            chương đó.
          </p>

          {chapters.length ? (
            <div className="nt-chapter-ctx-list">
              {chapters.map((ch) => {
                const isEditing = editingChapterId === String(ch.id);
                return (
                  <div className="nt-chapter-ctx-item" key={ch.id}>
                    <div className="nt-chapter-ctx-head">
                      <strong>
                        Chương {ch.chapter_number}: {ch.title}
                      </strong>
                      {!isEditing && (
                        <div className="nt-inline-btns">
                          <button
                            className="nt-btn nt-btn-soft-purple nt-btn-sm"
                            onClick={() => openGraphForChapter(ch.id)}
                            type="button"
                          >
                            <Icon name="graph" size={13} /> Đồ thị xưng hô
                          </button>
                          <button
                            className="nt-btn nt-btn-outline nt-btn-sm"
                            onClick={() => startEditChapterNote(ch)}
                            type="button"
                          >
                            <Icon name="edit" size={13} /> Chỉnh sửa
                          </button>
                        </div>
                      )}
                    </div>

                    {isEditing ? (
                      <form
                        className="nt-chapter-ctx-form"
                        onSubmit={submitChapterNote}
                      >
                        <textarea
                          onChange={(e) => setChapterNoteText(e.target.value)}
                          placeholder="Nhập ghi chú riêng (VD: Pronouns:\nKael>Lyra = ta/ngươi)..."
                          rows={4}
                          value={chapterNoteText}
                        />
                        <div className="nt-chapter-ctx-btns">
                          <button
                            className="nt-btn nt-btn-primary nt-btn-sm"
                            disabled={savingChapterNote}
                            type="submit"
                          >
                            {savingChapterNote ? "Đang lưu…" : "Lưu chương"}
                          </button>
                          <button
                            className="nt-btn nt-btn-outline nt-btn-sm"
                            onClick={() => setEditingChapterId("")}
                            type="button"
                          >
                            Hủy
                          </button>
                        </div>
                      </form>
                    ) : (
                      <p className="nt-chapter-ctx-preview">
                        {ch.context_notes?.trim()
                          ? ch.context_notes
                          : "Chưa có ghi chú riêng (dùng ngữ cảnh toàn truyện)."}
                      </p>
                    )}
                  </div>
                );
              })}
            </div>
          ) : (
            <p className="nt-table-empty">Truyện này chưa có chương nào.</p>
          )}
        </section>
      )}

      {/* Tab: Ghi chú khác */}
      {activeTab === "extra" && (
        <form className="nt-card nt-extra-card" onSubmit={onSaveExtraNotes}>
          <h2 className="nt-card-heading">Ghi chú giọng văn &amp; bổ sung</h2>
          <p className="nt-muted-sub">
            Mọi chỉ dẫn bổ sung (bối cảnh, văn phong, quan hệ phụ) được gửi kèm
            vào thẻ ngữ cảnh.
          </p>
          <textarea
            className="nt-extra-textarea"
            onChange={(e) => onExtraNotesChange(e.target.value)}
            placeholder="Nhập chỉ dẫn giọng văn hoặc ghi chú tự do khác..."
            rows={7}
            value={extraNotesDraft}
          />
          <div className="nt-extra-foot">
            <span className="nt-muted-inline">
              Tổng dung lượng ngữ cảnh:{" "}
              {savedBookContextNotes.length.toLocaleString("vi-VN")} /{" "}
              {CONTEXT_LIMIT.toLocaleString("vi-VN")} ký tự
            </span>
            <button
              className="nt-btn nt-btn-primary"
              disabled={savingGlossary}
              type="submit"
            >
              {savingGlossary ? "Đang lưu…" : "Lưu ghi chú"}
            </button>
          </div>
        </form>
      )}

      {/* Bottom Action Bar */}
      <footer className="nt-context-footer">
        <div className="nt-context-add-btns">
          <button
            className="nt-btn nt-btn-dark"
            onClick={() =>
              setAddForm((curr) => (curr === "term" ? null : "term"))
            }
            type="button"
          >
            + Thêm thuật ngữ
          </button>
          <button
            className="nt-btn nt-btn-dark"
            onClick={() =>
              setAddForm((curr) => (curr === "character" ? null : "character"))
            }
            type="button"
          >
            + Thêm nhân vật
          </button>
          <button
            className="nt-btn nt-btn-outline"
            onClick={() =>
              setAddForm((curr) => (curr === "pronoun" ? null : "pronoun"))
            }
            type="button"
          >
            + Thêm xưng hô
          </button>
        </div>

        <button
          className="nt-btn nt-btn-primary"
          disabled={savingGlossary}
          onClick={onSaveExtraNotes}
          type="button"
        >
          {savingGlossary ? "Đang lưu…" : "Lưu thay đổi"}
        </button>
      </footer>
    </div>
  );
}
