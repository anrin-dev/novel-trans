import { useCallback, useEffect, useMemo, useRef, useState } from "react";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";
const CONTEXT_LIMIT = 20_000;

const CONTEXT_FIELDS = [
  {
    key: "characters",
    label: "Characters",
    title: "Nhân vật",
    placeholder: 'VD: Kael (nam, "hắn"); Lyra (nữ, "nàng")…',
  },
  {
    key: "relationships",
    label: "Relationships",
    title: "Quan hệ",
    placeholder: "VD: Kael là sư phụ của Lyra…",
  },
  {
    key: "gender",
    label: "Gender",
    title: "Thông tin giới tính",
    placeholder: "VD: Nhân vật ẩn danh dùng ngôi trung tính…",
  },
  {
    key: "address",
    label: "Pronouns",
    title: "Đại từ & cách xưng hô",
    placeholder: "VD: Kael>Lyra = ta/ngươi; Lyra>Kael = thần/bệ hạ…",
  },
  {
    key: "terminology",
    label: "Terminology",
    title: "Thuật ngữ",
    placeholder: "VD: Warden = Giám Ngục; watchtower = vọng lâu…",
  },
  {
    key: "other",
    label: "Other",
    title: "Chỉ dẫn khác",
    placeholder: "VD: Giữ giọng văn cổ điển, không bỏ sót đại từ…",
  },
];

const EXTRACTION_FIELDS = [
  { key: "characters", label: "Nhân vật" },
  { key: "relationships", label: "Quan hệ" },
  { key: "pronouns", label: "Đại từ & xưng hô" },
  { key: "glossary", label: "Thuật ngữ" },
];

const BOOK_GENRES = [
  { value: "classic_fantasy", label: "Kỳ ảo cổ điển" },
  { value: "modern_scifi", label: "Khoa huyễn hiện đại" },
  { value: "general", label: "Chung" },
  { value: "xianxia", label: "Tiên hiệp" },
  { value: "fantasy_scifi", label: "Fantasy / Sci-fi" },
  { value: "modern", label: "Hiện đại" },
];

function Icon({ name }) {
  const paths = {
    sidebarOpen: (
      <>
        <rect x="3" y="4" width="18" height="16" rx="2" />
        <line x1="9" y1="4" x2="9" y2="20" />
      </>
    ),
    sidebarClose: (
      <>
        <rect x="3" y="4" width="18" height="16" rx="2" />
        <line x1="9" y1="4" x2="9" y2="20" />
        <polyline points="15 10 13 12 15 14" />
      </>
    ),
    contextPanel: (
      <>
        <rect x="3" y="4" width="18" height="16" rx="2" />
        <line x1="15" y1="4" x2="15" y2="20" />
      </>
    ),
    book: (
      <>
        <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" />
        <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" />
      </>
    ),
    download: (
      <>
        <path d="M12 3v12" />
        <polyline points="7 11 12 16 17 11" />
        <path d="M4 20h16" />
      </>
    ),
    plus: (
      <>
        <line x1="12" y1="5" x2="12" y2="19" />
        <line x1="5" y1="12" x2="19" y2="12" />
      </>
    ),
    arrowLeft: (
      <>
        <line x1="19" y1="12" x2="5" y2="12" />
        <polyline points="12 19 5 12 12 5" />
      </>
    ),
    arrowRight: (
      <>
        <line x1="5" y1="12" x2="19" y2="12" />
        <polyline points="12 5 19 12 12 19" />
      </>
    ),
    close: (
      <>
        <line x1="18" y1="6" x2="6" y2="18" />
        <line x1="6" y1="6" x2="18" y2="18" />
      </>
    ),
  };
  return (
    <svg
      aria-hidden="true"
      className="ui-icon"
      fill="none"
      height="15"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth="1.75"
      viewBox="0 0 24 24"
      width="15"
    >
      {paths[name]}
    </svg>
  );
}

const emptyContext = () =>
  Object.fromEntries(CONTEXT_FIELDS.map(({ key }) => [key, ""]));

function exportUrl(bookId, fileFormat, chapterId) {
  const query = new URLSearchParams({ format: fileFormat });
  if (chapterId !== undefined && chapterId !== null) {
    query.set("chapter_id", chapterId);
  }
  return `${API_BASE}/books/${bookId}/export?${query.toString()}`;
}

async function api(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(body?.detail ?? `Request failed (${response.status})`);
  }
  return body;
}

function formatContextNotes(values) {
  return CONTEXT_FIELDS
    .filter(({ key }) => values[key]?.trim())
    .map(({ key, label }) => `${label}:\n${values[key].trim()}`)
    .join("\n\n");
}

function formatExtractedContext(values, selectedItems) {
  return EXTRACTION_FIELDS
    .map(({ key, label }) => {
      const entries = Array.isArray(values?.[key])
        ? values[key].filter((entry, index) => selectedItems?.[key]?.[index] && entry.trim())
          .map((entry) => entry.trim())
        : [];
      return entries.length ? `${label}:\n${entries.join("\n")}` : "";
    })
    .filter(Boolean)
    .join("\n\n");
}

function readMetrics(chapter) {
  if (!chapter) return null;
  const metrics = {
    prompt_eval_count: chapter.prompt_eval_count,
    prompt_eval_duration: chapter.prompt_eval_duration,
    eval_count: chapter.eval_count,
    eval_duration: chapter.eval_duration,
    total_duration: chapter.total_duration,
  };
  if (!Object.values(metrics).some(Number.isFinite)) return null;
  if (Number.isFinite(metrics.eval_count) && Number.isFinite(metrics.eval_duration) && metrics.eval_duration > 0) {
    metrics.tokens_per_second = metrics.eval_count * 1_000_000_000 / metrics.eval_duration;
  }
  return metrics;
}

function formatDuration(nanoseconds) {
  if (!Number.isFinite(nanoseconds) || nanoseconds < 0) return null;
  return `${(nanoseconds / 1_000_000_000).toFixed(1)} giây`;
}

function formatUpdatedAt(timestamp) {
  if (!timestamp) return "Chưa cập nhật";
  const date = new Date(`${timestamp.replace(" ", "T")}Z`);
  if (Number.isNaN(date.getTime())) return timestamp;
  return new Intl.DateTimeFormat("vi-VN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

function bookTranslationStatus(chapterList) {
  if (!chapterList.length) return "empty";
  const completed = chapterList.filter(
    (chapter) => chapter.translation_status === "completed",
  ).length;
  if (completed === chapterList.length) return "completed";
  return completed ? "in_progress" : "untranslated";
}

function CharacterCounter({ value, label }) {
  const overLimit = value.length > CONTEXT_LIMIT;
  const nearLimit = !overLimit && value.length >= CONTEXT_LIMIT * 0.9;
  return (
    <div className={`character-counter ${overLimit ? "over-limit" : nearLimit ? "near-limit" : ""}`}>
      <span>{label}</span>
      <span aria-live="polite">
        {value.length.toLocaleString("vi-VN")} / {CONTEXT_LIMIT.toLocaleString("vi-VN")}
        {nearLimit && <span className="counter-warning"> · Gần giới hạn</span>}
      </span>
    </div>
  );
}

function ContextFields({ value, onChange, disabled = false, prefix }) {
  return (
    <div className="context-fields">
      {CONTEXT_FIELDS.map(({ key, title, placeholder }) => {
        const id = `${prefix}-${key}`;
        return (
          <label className="field-block" htmlFor={id} key={key}>
            <span>{title}</span>
            <textarea
              disabled={disabled}
              id={id}
              name={id}
              onChange={(event) => onChange(key, event.target.value)}
              placeholder={placeholder ?? "Thêm ghi chú nếu cần…"}
              rows={3}
              value={value[key]}
            />
          </label>
        );
      })}
    </div>
  );
}

function App() {
  const [books, setBooks] = useState([]);
  const [selectedBookId, setSelectedBookId] = useState("");
  const [chapters, setChapters] = useState([]);
  const [selectedChapterId, setSelectedChapterId] = useState("");
  const [bookTitle, setBookTitle] = useState("");
  const [chapterTitle, setChapterTitle] = useState("");
  const [sourceText, setSourceText] = useState("");
  const [newBookGenre, setNewBookGenre] = useState("classic_fantasy");
  const [chapterInsertPosition, setChapterInsertPosition] = useState("end");
  const [newContext, setNewContext] = useState(emptyContext);
  const [bookContextFields, setBookContextFields] = useState(emptyContext);
  const [savedBookContextNotes, setSavedBookContextNotes] = useState("");
  const [contextFields, setContextFields] = useState(emptyContext);
  const [savedBookContextEdit, setSavedBookContextEdit] = useState(null);
  const [savedChapterContextEdit, setSavedChapterContextEdit] = useState(null);
  const [contextExtraction, setContextExtraction] = useState(null);
  const [selectedExtractionItems, setSelectedExtractionItems] = useState({});
  const [loadingBooks, setLoadingBooks] = useState(false);
  const [loadingChapters, setLoadingChapters] = useState(false);
  const [loadingBookContext, setLoadingBookContext] = useState(false);
  const [runtimeModel, setRuntimeModel] = useState(
    "noveltrans-ft:q4_k_m",
  );
  const [runtimeProvider, setRuntimeProvider] = useState("ollama");
  const [savingContext, setSavingContext] = useState(false);
  const [savingBookContext, setSavingBookContext] = useState(false);
  const [savingTranslation, setSavingTranslation] = useState(false);
  const [extractingContext, setExtractingContext] = useState(false);
  const [translationDraft, setTranslationDraft] = useState("");
  const [translationNotice, setTranslationNotice] = useState("");
  const [creating, setCreating] = useState(false);
  const [deletingChapter, setDeletingChapter] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [contextOpen, setContextOpen] = useState(true);
  const [contextTab, setContextTab] = useState("book");
  const [translating, setTranslating] = useState(false);
  const [liveTranslation, setLiveTranslation] = useState("");
  const [streamStatus, setStreamStatus] = useState("");
  const [performance, setPerformance] = useState(null);
  const [contextNotice, setContextNotice] = useState("");
  const [bookContextNotice, setBookContextNotice] = useState("");
  const [error, setError] = useState("");
  const controllerRef = useRef(null);
  const chapterCreationRef = useRef(null);
  const chapterLoadRef = useRef(0);
  const bookContextSaveRef = useRef(0);
  const chapterContextSaveRef = useRef(0);
  const translationSaveRef = useRef(0);
  const selectedBookIdRef = useRef(selectedBookId);
  const selectedChapterIdRef = useRef(selectedChapterId);
  selectedBookIdRef.current = selectedBookId;
  selectedChapterIdRef.current = selectedChapterId;

  const selectedBook = useMemo(
    () => books.find((book) => String(book.id) === selectedBookId),
    [books, selectedBookId],
  );
  const selectedChapter = useMemo(
    () => chapters.find((chapter) => String(chapter.id) === selectedChapterId),
    [chapters, selectedChapterId],
  );
  const selectedChapterIndex = chapters.findIndex(
    (chapter) => String(chapter.id) === selectedChapterId,
  );
  const bookContextNotesDraft = formatContextNotes(bookContextFields);
  const chapterContextNotesDraft = formatContextNotes(contextFields);
  const newChapterNotesDraft = formatContextNotes(newContext);
  const bookContextNotesToSave = [
    savedBookContextNotes.trim(),
    bookContextNotesDraft.trim(),
  ].filter(Boolean).join("\n\n");
  const chapterContextNotesToSave = [
    selectedChapter?.context_notes?.trim(),
    chapterContextNotesDraft.trim(),
  ].filter(Boolean).join("\n\n");
  const insertionNumber = chapterInsertPosition === "before"
    ? selectedChapter?.chapter_number ?? 1
    : chapterInsertPosition === "after"
      ? (selectedChapter?.chapter_number ?? chapters.length) + 1
      : chapters.length + 1;
  const translationDirty =
    translationDraft !== (selectedChapter?.translated_text ?? "");
  const hasSavedTranslation = selectedChapter?.translated_text != null;
  const canEditTranslation =
    !translating && !liveTranslation && hasSavedTranslation;
  const exportableChapters = chapters.filter(
    (chapter) =>
      chapter.translation_status === "completed" &&
      chapter.translated_text != null,
  );
  const canExportCurrent =
    selectedChapter?.translation_status === "completed" &&
    hasSavedTranslation &&
    !translationDirty;
  const canExportBook = exportableChapters.length > 0 && !translationDirty;
  const hasSelectedExtractionItems = contextExtraction
    ? EXTRACTION_FIELDS.some(({ key }) =>
        (contextExtraction[key] ?? []).some(
          (entry, index) => selectedExtractionItems[key]?.[index] && entry.trim(),
        ),
      )
    : false;
  const effectiveContextPreview = [
    bookContextNotesToSave.trim() &&
      `[Book-level context — applies across the book]\n${bookContextNotesToSave.trim()}`,
    chapterContextNotesToSave.trim() &&
      `[Chapter-level context — overrides or specializes book-level context]\n${chapterContextNotesToSave.trim()}`,
  ].filter(Boolean).join("\n\n");

  function updateBookSummary(bookId, chapterList, updatedAt) {
    setBooks((current) =>
      current.map((book) =>
        book.id === bookId
          ? {
              ...book,
              chapter_count: chapterList.length,
              last_updated_at: updatedAt ?? book.last_updated_at,
              translation_status: bookTranslationStatus(chapterList),
            }
          : book,
      ),
    );
  }

  const loadBooks = useCallback(async () => {
    setLoadingBooks(true);
    try {
      const result = await api("/books");
      const runtime = await api("/health");
      setBooks(result);
      if (runtime.model) setRuntimeModel(runtime.model);
      if (runtime.provider) setRuntimeProvider(runtime.provider);
      setError("");
      if (result.length && !selectedBookIdRef.current) {
        setSelectedBookId(String(result[0].id));
      }
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoadingBooks(false);
    }
  }, []);

  const loadChapters = useCallback(async (bookId) => {
    const requestId = ++chapterLoadRef.current;
    if (!bookId) {
      setChapters([]);
      setSelectedChapterId("");
      setLoadingChapters(false);
      return;
    }
    const previousChapterId = selectedChapterIdRef.current;
    setLoadingChapters(true);
    try {
      const result = await api(`/books/${bookId}/chapters`);
      if (
        requestId !== chapterLoadRef.current ||
        selectedBookIdRef.current !== bookId
      ) return;
      setChapters(result);
      const preservedChapter = result.find(
        (chapter) => String(chapter.id) === previousChapterId,
      );
      setSelectedChapterId(
        String(preservedChapter?.id ?? result[0]?.id ?? ""),
      );
      return result;
    } catch (requestError) {
      if (
        requestId === chapterLoadRef.current &&
        selectedBookIdRef.current === bookId
      ) {
        setError(requestError.message);
      }
      return null;
    } finally {
      if (requestId === chapterLoadRef.current) setLoadingChapters(false);
    }
  }, []);

  useEffect(() => {
    loadBooks();
  }, [loadBooks]);

  useEffect(() => {
    setChapters([]);
    setSelectedChapterId("");
    loadChapters(selectedBookId);
  }, [loadChapters, selectedBookId]);

  useEffect(() => {
    const activeController = controllerRef.current;
    activeController?.abort();
    if (controllerRef.current === activeController) controllerRef.current = null;
    setTranslating(false);
    setLiveTranslation("");
    setStreamStatus("");
    setPerformance(readMetrics(selectedChapter));
    setContextNotice("");
    setTranslationDraft("");
    setTranslationNotice("");
    setSavingTranslation(false);
    setError("");
    setContextTab("book");
    setContextExtraction(null);
    setSelectedExtractionItems({});
    setExtractingContext(false);
    chapterContextSaveRef.current += 1;
    translationSaveRef.current += 1;
    setSavingContext(false);
  }, [selectedBookId, selectedChapterId]);

  useEffect(() => {
    bookContextSaveRef.current += 1;
    setSavingBookContext(false);
  }, [selectedBookId]);

  useEffect(() => {
    setContextFields(emptyContext());
    setBookContextFields(emptyContext());
    setSavedChapterContextEdit(null);
  }, [selectedChapter?.id]);

  useEffect(() => {
    setTranslationDraft(selectedChapter?.translated_text ?? "");
  }, [selectedChapter?.id, selectedChapter?.translated_text]);

  useEffect(() => {
    let active = true;
    if (!selectedBookId) {
      setBookContextFields(emptyContext());
      setSavedBookContextEdit(null);
      setSavedBookContextNotes("");
      setBookContextNotice("");
      setLoadingBookContext(false);
      return () => { active = false; };
    }

    setBookContextFields(emptyContext());
    setSavedBookContextEdit(null);
    setSavedBookContextNotes("");
    setBookContextNotice("");
    setLoadingBookContext(true);
    api(`/books/${selectedBookId}/context`)
      .then((context) => {
        if (active && selectedBookIdRef.current === selectedBookId) {
          setSavedBookContextNotes(context.context_notes ?? "");
        }
      })
      .catch((requestError) => {
        if (active && selectedBookIdRef.current === selectedBookId) {
          setError(requestError.message);
        }
      })
      .finally(() => {
        if (active && selectedBookIdRef.current === selectedBookId) {
          setLoadingBookContext(false);
        }
      });

    return () => { active = false; };
  }, [selectedBookId]);

  useEffect(() => () => controllerRef.current?.abort(), []);

  useEffect(() => {
    if (!translationDirty) return undefined;
    const handleBeforeUnload = (event) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", handleBeforeUnload);
    return () => window.removeEventListener("beforeunload", handleBeforeUnload);
  }, [translationDirty]);

  async function submitBook(event) {
    event.preventDefault();
    const title = bookTitle.trim();
    if (!title) return;
    if (translationDirty && !confirmDiscardTranslationEdit()) return;
    setCreating(true);
    setError("");
    try {
      const created = await api("/books", {
        method: "POST",
        body: JSON.stringify({ title, genre: newBookGenre }),
      });
      setBooks((current) => [created, ...current]);
      setSelectedBookId(String(created.id));
      setBookTitle("");
      setNewBookGenre("classic_fantasy");
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setCreating(false);
    }
  }

  async function submitChapter(event) {
    event.preventDefault();
    if (!selectedBookId) return;
    if (translationDirty && !confirmDiscardTranslationEdit()) return;
    if (newChapterNotesDraft.length > CONTEXT_LIMIT) {
      setError(`Ghi chú chương vượt giới hạn ${CONTEXT_LIMIT.toLocaleString("vi-VN")} ký tự.`);
      return;
    }
    const bookId = selectedBookId;
    setCreating(true);
    setError("");
    try {
      const created = await api(`/books/${bookId}/chapters`, {
        method: "POST",
        body: JSON.stringify({
          chapter_number: insertionNumber,
          insert_at: chapterInsertPosition === "end" ? null : insertionNumber,
          title: chapterTitle.trim(),
          source_text: sourceText,
          context_notes: newChapterNotesDraft,
        }),
      });
      if (selectedBookIdRef.current !== bookId) return;
      const refreshedChapters = await loadChapters(bookId);
      if (!refreshedChapters) return;
      setBooks((current) =>
        current.map((book) =>
          book.id === bookId
            ? {
                ...book,
                chapter_count: refreshedChapters.length,
                last_updated_at: created.updated_at,
                translation_status: bookTranslationStatus(refreshedChapters),
              }
            : book,
        ),
      );
      setSelectedChapterId(String(created.id));
      setChapterTitle("");
      setSourceText("");
      setNewContext(emptyContext());
      setChapterInsertPosition("end");
      if (chapterCreationRef.current) chapterCreationRef.current.open = false;
    } catch (requestError) {
      if (selectedBookIdRef.current === bookId) setError(requestError.message);
    } finally {
      setCreating(false);
    }
  }

  async function saveBookContext(event, notesOverride = null) {
    event?.preventDefault();
    if (!selectedBookId) return;
    const bookId = selectedBookId;
    const contextNotes = notesOverride ?? bookContextNotesToSave;
    if (!contextNotes.trim()) return false;
    if (contextNotes.length > CONTEXT_LIMIT) return false;
    const requestId = ++bookContextSaveRef.current;

    setSavingBookContext(true);
    setError("");
    setBookContextNotice("");
    try {
      const updated = await api(`/books/${bookId}/context`, {
        method: "PATCH",
        body: JSON.stringify({ context_notes: contextNotes }),
      });
      if (selectedBookIdRef.current === bookId) {
        setSavedBookContextNotes(updated.context_notes ?? "");
        setBookContextFields(emptyContext());
        setBookContextNotice("Ngữ cảnh tác phẩm đã được lưu.");
        return true;
      }
    } catch (requestError) {
      if (selectedBookIdRef.current === bookId) setError(requestError.message);
    } finally {
      if (bookContextSaveRef.current === requestId) setSavingBookContext(false);
    }
  }

  function changeExtractedContextItem(key, index, value) {
    setContextExtraction((current) => ({
      ...current,
      [key]: current[key].map((entry, itemIndex) =>
        itemIndex === index ? value : entry,
      ),
    }));
  }

  function toggleExtractedContextItem(key, index) {
    setSelectedExtractionItems((current) => ({
      ...current,
      [key]: current[key].map((selected, itemIndex) =>
        itemIndex === index ? !selected : selected,
      ),
    }));
  }

  function selectAllExtractedContextItems(selected) {
    if (!contextExtraction) return;
    setSelectedExtractionItems(Object.fromEntries(
      EXTRACTION_FIELDS.map(({ key }) => [
        key,
        (contextExtraction[key] ?? []).map(() => selected),
      ]),
    ));
  }

  function dismissContextExtraction() {
    setContextExtraction(null);
    setSelectedExtractionItems({});
  }

  async function extractChapterContext() {
    if (!selectedBookId || !selectedChapter || extractingContext || translating) return;
    const bookId = selectedBookId;
    const chapterId = selectedChapter.id;
    setExtractingContext(true);
    setError("");
    try {
      const result = await api(`/books/${bookId}/chapters/${chapterId}/extract-context`, {
        method: "POST",
        body: JSON.stringify({ source_text: selectedChapter.source_text }),
      });
      setContextExtraction(result);
      setSelectedExtractionItems(Object.fromEntries(
        EXTRACTION_FIELDS.map(({ key }) => [
          key,
          (result[key] ?? []).map(() => false),
        ]),
      ));
      setContextOpen(true);
    } catch (requestError) {
      if (selectedBookIdRef.current === bookId) setError(requestError.message);
    } finally {
      setExtractingContext(false);
    }
  }

  async function saveExtractedContext() {
    if (!contextExtraction || !hasSelectedExtractionItems) return;
    const contextNotes = [
      savedBookContextNotes.trim(),
      bookContextNotesDraft.trim(),
      formatExtractedContext(contextExtraction, selectedExtractionItems),
    ].filter(Boolean).join("\n\n");
    const saved = await saveBookContext(null, contextNotes);
    if (saved) dismissContextExtraction();
  }

  async function saveContext(event) {
    event.preventDefault();
    if (!selectedBookId || !selectedChapter) return;
    const bookId = selectedBookId;
    const chapterId = selectedChapter.id;
    if (!chapterContextNotesDraft.trim()) return;
    const contextNotes = chapterContextNotesToSave;
    if (contextNotes.length > CONTEXT_LIMIT) return;
    const requestId = ++chapterContextSaveRef.current;

    setSavingContext(true);
    setError("");
    setContextNotice("");
    try {
      const updated = await api(
        `/books/${bookId}/chapters/${chapterId}/context`,
        {
          method: "PATCH",
          body: JSON.stringify({ context_notes: contextNotes }),
        },
      );
      if (
        selectedBookIdRef.current !== bookId ||
        selectedChapterIdRef.current !== String(chapterId)
      ) return;
      setChapters((current) =>
        current.map((chapter) => chapter.id === updated.id ? updated : chapter),
      );
      setContextFields(emptyContext());
      updateBookSummary(
        bookId,
        chapters.map((chapter) => chapter.id === updated.id ? updated : chapter),
        updated.updated_at,
      );
      setContextNotice("Ghi chú chương đã được lưu.");
    } catch (requestError) {
      if (
        selectedBookIdRef.current === bookId &&
        selectedChapterIdRef.current === String(chapterId)
      ) setError(requestError.message);
    } finally {
      if (
        chapterContextSaveRef.current === requestId
      ) setSavingContext(false);
    }
  }

  async function saveSavedBookContext(event) {
    event.preventDefault();
    if (!selectedBookId || savedBookContextEdit === null) return;
    const bookId = selectedBookId;
    const requestId = ++bookContextSaveRef.current;
    if (savedBookContextEdit.length > CONTEXT_LIMIT) {
      setError(`Ghi chú sách vượt giới hạn ${CONTEXT_LIMIT.toLocaleString("vi-VN")} ký tự.`);
      return;
    }
    setSavingBookContext(true);
    setError("");
    try {
      const updated = await api(`/books/${bookId}/context`, {
        method: "PATCH",
        body: JSON.stringify({ context_notes: savedBookContextEdit }),
      });
      if (selectedBookIdRef.current === bookId) {
        setSavedBookContextNotes(updated.context_notes ?? "");
        setSavedBookContextEdit(null);
        setBookContextNotice("Ghi chú đã lưu được cập nhật.");
      }
    } catch (requestError) {
      if (selectedBookIdRef.current === bookId) setError(requestError.message);
    } finally {
      if (bookContextSaveRef.current === requestId) setSavingBookContext(false);
    }
  }

  async function deleteSavedBookContext() {
    if (!selectedBookId || !savedBookContextNotes.trim()) return;
    if (!window.confirm("Xóa toàn bộ ghi chú đã lưu cho sách này?")) return;
    const bookId = selectedBookId;
    const requestId = ++bookContextSaveRef.current;
    setSavingBookContext(true);
    setError("");
    try {
      const updated = await api(`/books/${bookId}/context`, {
        method: "PATCH",
        body: JSON.stringify({ context_notes: "" }),
      });
      if (selectedBookIdRef.current === bookId) {
        setSavedBookContextNotes(updated.context_notes ?? "");
        setSavedBookContextEdit(null);
        setBookContextNotice("Đã xóa ghi chú sách.");
      }
    } catch (requestError) {
      if (selectedBookIdRef.current === bookId) setError(requestError.message);
    } finally {
      if (bookContextSaveRef.current === requestId) setSavingBookContext(false);
    }
  }

  async function saveSavedChapterContext(event) {
    event.preventDefault();
    if (!selectedBookId || !selectedChapter || savedChapterContextEdit === null) return;
    const bookId = selectedBookId;
    const chapterId = selectedChapter.id;
    const requestId = ++chapterContextSaveRef.current;
    if (savedChapterContextEdit.length > CONTEXT_LIMIT) {
      setError(`Ghi chú chương vượt giới hạn ${CONTEXT_LIMIT.toLocaleString("vi-VN")} ký tự.`);
      return;
    }
    setSavingContext(true);
    setError("");
    try {
      const updated = await api(
        `/books/${bookId}/chapters/${chapterId}/context`,
        {
          method: "PATCH",
          body: JSON.stringify({ context_notes: savedChapterContextEdit }),
        },
      );
      if (
        selectedBookIdRef.current === bookId &&
        selectedChapterIdRef.current === String(chapterId)
      ) {
        const updatedChapters = chapters.map((chapter) =>
          chapter.id === updated.id ? updated : chapter,
        );
        setChapters((current) =>
          current.map((chapter) => chapter.id === updated.id ? updated : chapter),
        );
        updateBookSummary(bookId, updatedChapters, updated.updated_at);
        setSavedChapterContextEdit(null);
        setContextNotice("Ghi chú đã lưu được cập nhật.");
      }
    } catch (requestError) {
      if (
        selectedBookIdRef.current === bookId &&
        selectedChapterIdRef.current === String(chapterId)
      ) setError(requestError.message);
    } finally {
      if (chapterContextSaveRef.current === requestId) setSavingContext(false);
    }
  }

  async function deleteSavedChapterContext() {
    if (!selectedBookId || !selectedChapter?.context_notes?.trim()) return;
    if (!window.confirm("Xóa toàn bộ ghi chú đã lưu cho chương này?")) return;
    const bookId = selectedBookId;
    const chapterId = selectedChapter.id;
    const requestId = ++chapterContextSaveRef.current;
    setSavingContext(true);
    setError("");
    try {
      const updated = await api(
        `/books/${bookId}/chapters/${chapterId}/context`,
        {
          method: "PATCH",
          body: JSON.stringify({ context_notes: "" }),
        },
      );
      if (
        selectedBookIdRef.current === bookId &&
        selectedChapterIdRef.current === String(chapterId)
      ) {
        const updatedChapters = chapters.map((chapter) =>
          chapter.id === updated.id ? updated : chapter,
        );
        setChapters((current) =>
          current.map((chapter) => chapter.id === updated.id ? updated : chapter),
        );
        updateBookSummary(bookId, updatedChapters, updated.updated_at);
        setSavedChapterContextEdit(null);
        setContextNotice("Đã xóa ghi chú chương.");
      }
    } catch (requestError) {
      if (
        selectedBookIdRef.current === bookId &&
        selectedChapterIdRef.current === String(chapterId)
      ) setError(requestError.message);
    } finally {
      if (chapterContextSaveRef.current === requestId) setSavingContext(false);
    }
  }

  async function deleteSelectedChapter() {
    if (!selectedBookId || !selectedChapter || creating || deletingChapter || translating) return;
    if (!window.confirm(`Xóa chương “${selectedChapter.title}”? Không thể hoàn tác.`)) return;
    if (translationDirty && !confirmDiscardTranslationEdit()) return;
    const bookId = selectedBookId;
    const chapterId = selectedChapter.id;
    const priorIndex = selectedChapterIndex;
    setDeletingChapter(true);
    setError("");
    try {
      await api(`/books/${bookId}/chapters/${chapterId}`, { method: "DELETE" });
      if (selectedBookIdRef.current !== bookId) return;
      const remainingChapters = chapters.filter((chapter) => chapter.id !== chapterId);
      setChapters(remainingChapters);
      setSelectedChapterId(
        String(remainingChapters[Math.min(priorIndex, remainingChapters.length - 1)]?.id ?? ""),
      );
      setContextFields(emptyContext());
      setBookContextFields(emptyContext());
      updateBookSummary(bookId, remainingChapters);
    } catch (requestError) {
      if (selectedBookIdRef.current === bookId) setError(requestError.message);
    } finally {
      setDeletingChapter(false);
    }
  }

  async function saveTranslation() {
    if (!selectedBookId || !selectedChapter || !translationDirty || savingTranslation) {
      return;
    }
    const bookId = selectedBookId;
    const chapterId = selectedChapter.id;
    const requestId = ++translationSaveRef.current;
    setSavingTranslation(true);
    setTranslationNotice("");
    setError("");
    try {
      const updated = await api(
        `/books/${bookId}/chapters/${chapterId}/translation`,
        {
          method: "PATCH",
          body: JSON.stringify({ translated_text: translationDraft }),
        },
      );
      if (
        selectedBookIdRef.current !== bookId ||
        selectedChapterIdRef.current !== String(chapterId)
      ) return;
      setChapters((current) =>
        current.map((chapter) => chapter.id === updated.id ? updated : chapter),
      );
      updateBookSummary(
        bookId,
        chapters.map((chapter) => chapter.id === updated.id ? updated : chapter),
        updated.updated_at,
      );
      setTranslationDraft(updated.translated_text);
      setTranslationNotice("Bản chỉnh sửa đã được lưu.");
    } catch (requestError) {
      if (
        selectedBookIdRef.current === bookId &&
        selectedChapterIdRef.current === String(chapterId)
      ) setError(requestError.message);
    } finally {
      if (translationSaveRef.current === requestId) setSavingTranslation(false);
    }
  }

  async function translateChapter() {
    if (!selectedBookId || !selectedChapter || translating || controllerRef.current) return;
    const requestBookId = selectedBookId;
    const requestChapterId = String(selectedChapter.id);
    const controller = new AbortController();
    controllerRef.current = controller;
    setTranslating(true);
    setLiveTranslation("");
    setStreamStatus("Đang kết nối với Ollama…");
    setPerformance(null);
    setError("");

    try {
      const response = await fetch(
        `${API_BASE}/books/${requestBookId}/chapters/${requestChapterId}/translate/stream`,
        { method: "POST", signal: controller.signal },
      );
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        throw new Error(body?.detail ?? `Không thể bắt đầu dịch (${response.status}).`);
      }
      if (!response.body) throw new Error("Trình duyệt không hỗ trợ luồng phản hồi này.");

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let completed = false;
      let completedUpdatedAt = null;
      const handleEvent = (block) => {
        if (
          controller.signal.aborted ||
          selectedBookIdRef.current !== requestBookId ||
          selectedChapterIdRef.current !== requestChapterId
        ) return;
        let eventName = "message";
        const data = [];
        for (const line of block.split(/\r?\n/)) {
          if (line.startsWith("event:")) eventName = line.slice(6).trim();
          if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
        }
        if (!data.length) return;
        const payload = JSON.parse(data.join("\n"));
        if (eventName === "delta") {
          setLiveTranslation((current) => current + payload.text);
          setStreamStatus("Đang tạo bản dịch");
        } else if (eventName === "completed") {
          setChapters((current) =>
            current.map((chapter) =>
              chapter.id === payload.chapter.id
                ? {
                    ...chapter,
                    ...payload.chapter,
                    source_text: chapter.source_text,
                    context_notes: chapter.context_notes,
                  }
                : chapter,
            ),
          );
          setPerformance(payload.metrics);
          setTranslationDraft(payload.chapter.translated_text ?? "");
          setTranslationNotice("");
          setLiveTranslation("");
          setStreamStatus("Bản dịch đã được lưu");
          completedUpdatedAt = payload.chapter.updated_at;
          completed = true;
        } else if (eventName === "error") {
          throw new Error(payload.message ?? "Ollama không thể hoàn tất bản dịch.");
        }
      };

      while (true) {
        const { done, value } = await reader.read();
        buffer += decoder.decode(value, { stream: !done });
        let boundary = buffer.match(/\r?\n\r?\n/);
        while (boundary) {
          const boundaryIndex = boundary.index;
          handleEvent(buffer.slice(0, boundaryIndex));
          buffer = buffer.slice(boundaryIndex + boundary[0].length);
          boundary = buffer.match(/\r?\n\r?\n/);
        }
        if (done) break;
      }
      if (buffer.trim()) handleEvent(buffer);
      if (!completed && !controller.signal.aborted) {
        throw new Error("Luồng dịch đã kết thúc mà không có xác nhận hoàn tất.");
      }
      if (completed) {
        const refreshedChapters = await loadChapters(requestBookId);
        if (refreshedChapters) {
          updateBookSummary(
            requestBookId,
            refreshedChapters,
            completedUpdatedAt,
          );
        }
      }
    } catch (requestError) {
      const selectionStillMatches =
        selectedBookIdRef.current === requestBookId &&
        selectedChapterIdRef.current === requestChapterId;
      setLiveTranslation("");
      if (controller.signal.aborted && selectionStillMatches) {
        setStreamStatus("Đã hủy. Bản dịch dở dang chưa được lưu.");
      } else if (!controller.signal.aborted && selectionStillMatches) {
        setError(requestError.message);
        setStreamStatus("Bản dịch chưa hoàn tất; nội dung dở dang chưa được lưu.");
        await loadChapters(requestBookId);
      }
    } finally {
      if (controllerRef.current === controller) {
        controllerRef.current = null;
        setTranslating(false);
      }
    }
  }

  function cancelTranslation() {
    setLiveTranslation("");
    controllerRef.current?.abort();
  }

  function changeContext(key, value, isNewChapter = false) {
    const setFields = isNewChapter ? setNewContext : setContextFields;
    setFields((current) => ({ ...current, [key]: value }));
    if (!isNewChapter) setContextNotice("");
  }

  function changeBookContext(key, value) {
    setBookContextFields((current) => ({ ...current, [key]: value }));
    setBookContextNotice("");
  }

  function chooseChapter(index) {
    if (
      index >= 0 &&
      index < chapters.length &&
      String(chapters[index].id) !== selectedChapterId &&
      confirmDiscardTranslationEdit()
    ) {
      setSelectedChapterId(String(chapters[index].id));
    }
  }

  function confirmDiscardTranslationEdit() {
    return !translationDirty || window.confirm(
      "Bản dịch có chỉnh sửa chưa lưu. Rời chương sẽ bỏ các thay đổi này. Tiếp tục?",
    );
  }

  const displayTranslation = translating || liveTranslation
    ? liveTranslation
    : selectedChapter?.translated_text ?? "";
  const activeMetrics = performance ?? readMetrics(selectedChapter);
  const hasPerformance = !translating && !liveTranslation && activeMetrics && [
    activeMetrics.total_duration,
    activeMetrics.eval_count,
    activeMetrics.tokens_per_second,
  ].some(Number.isFinite);
  const bookContextOverLimit = bookContextNotesToSave.length > CONTEXT_LIMIT;
  const chapterContextOverLimit = chapterContextNotesToSave.length > CONTEXT_LIMIT;
  const newChapterContextOverLimit = newChapterNotesDraft.length > CONTEXT_LIMIT;

  return (
    <div className={`app-shell ${sidebarCollapsed ? "sidebar-collapsed" : ""} ${contextOpen ? "" : "context-closed"}`}>
      <a className="skip-link" href="#translation-workspace">Bỏ qua điều hướng</a>
      <header className="topbar">
        <div className="brand-group">
          <button
            aria-label={sidebarCollapsed ? "Mở thanh bên" : "Thu gọn thanh bên"}
            aria-expanded={!sidebarCollapsed}
            className="icon-button sidebar-toggle"
            onClick={() => setSidebarCollapsed((current) => !current)}
            type="button"
          >
            <Icon name={sidebarCollapsed ? "sidebarOpen" : "sidebarClose"} />
          </button>
          <a className="brand" href="/" aria-label="NovelTrans" translate="no">
            <span className="brand-mark" aria-hidden="true">N</span>
            <h1>Novel<span>Trans</span></h1>
          </a>
        </div>
        <button
          aria-label="Mở hoặc ẩn ngăn ngữ cảnh"
          aria-expanded={contextOpen}
          className="topbar-context-toggle"
          onClick={() => setContextOpen((current) => !current)}
          type="button"
        >
          <Icon name="contextPanel" /> Ngữ cảnh
        </button>
        <div className="runtime-state" aria-label="Trạng thái mô hình dịch">
          <span className="status-dot" />
          <span>{runtimeProvider === "openai_compat" ? "Cloud API" : "Ollama"}</span>
          <strong translate="no">{runtimeModel}</strong>
          <span className="runtime-separator" aria-hidden="true" />
          <span>{runtimeProvider === "openai_compat" ? "Cloud" : "Chạy tại máy"}</span>
        </div>
      </header>

      {error && (
        <div className="error-banner" role="alert">
          <strong>Không thể hoàn tất thao tác.</strong>
          <span>{error}</span>
          {runtimeProvider === "ollama" && error.includes("Ollama") && (
            <span className="error-hint">
              Kiểm tra Ollama đang chạy và đã tải model <code>{runtimeModel}</code>.
            </span>
          )}
          <button
            aria-label="Đóng thông báo lỗi"
            className="error-dismiss"
            onClick={() => setError("")}
            type="button"
          >Đóng</button>
        </div>
      )}

      <main className="studio-layout" id="translation-workspace">
        <aside className="library-panel" aria-label="Thư viện sách và chương">
          <section className="sidebar-section book-section">
            <div className="sidebar-heading">
              <div>
                <p className="eyebrow">THƯ VIỆN</p>
                <h2>Sách</h2>
              </div>
              <span className="count-pill">{books.length.toString().padStart(2, "0")}</span>
            </div>
            <form className="new-book-form" onSubmit={submitBook}>
              <label className="visually-hidden" htmlFor="book-title">Tên sách mới</label>
              <label className="visually-hidden" htmlFor="book-genre">Thể loại sách</label>
              <select
                id="book-genre"
                onChange={(event) => setNewBookGenre(event.target.value)}
                value={newBookGenre}
              >
                {BOOK_GENRES.map(({ value, label }) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
              <input
                autoComplete="off"
                id="book-title"
                maxLength={300}
                name="book-title"
                onChange={(event) => setBookTitle(event.target.value)}
                placeholder="Tên sách mới…"
                value={bookTitle}
              />
              <button
                aria-label="Tạo sách"
                className="icon-button create-book-button"
                disabled={creating || !bookTitle.trim()}
                type="submit"
              ><Icon name="plus" /></button>
            </form>

            <div className="book-list" aria-live="polite">
              {books.map((book) => (
                <button
                  aria-current={String(book.id) === selectedBookId ? "true" : undefined}
                  className={`book-item ${String(book.id) === selectedBookId ? "selected" : ""}`}
                  key={book.id}
                  onClick={() => {
                    if (
                      String(book.id) !== selectedBookId &&
                      confirmDiscardTranslationEdit()
                    ) {
                      setSelectedBookId(String(book.id));
                    }
                  }}
                  type="button"
                >
                  <span className="book-glyph" aria-hidden="true"><Icon name="book" /></span>
                  <span className="book-copy">
                    <strong>{book.title}</strong>
                    <small>
                      {book.chapter_count ?? 0} chương · {formatUpdatedAt(book.last_updated_at ?? book.created_at)}
                    </small>
                  </span>
                  <span className={`book-status ${book.translation_status ?? "empty"}`}>
                    {book.translation_status === "completed"
                      ? "Hoàn tất"
                      : book.translation_status === "in_progress"
                        ? "Đang dịch"
                        : book.translation_status === "untranslated"
                          ? "Chưa dịch"
                          : "Mới"}
                  </span>
                </button>
              ))}
              {!books.length && !loadingBooks && (
                <p className="empty-note">Chưa có sách. Tạo một cuốn để bắt đầu.</p>
              )}
              {loadingBooks && !books.length && <p className="empty-note">Đang tải thư viện…</p>}
            </div>
          </section>

          {selectedBook && (
            <section className="sidebar-section chapter-section">
              <div className="sidebar-heading">
                <div>
                  <p className="eyebrow">MỤC LỤC</p>
                  <h2>Chương</h2>
                </div>
                <span className="count-pill">{chapters.length.toString().padStart(2, "0")}</span>
              </div>
              <nav className="chapter-list" aria-label={`Chương trong ${selectedBook.title}`}>
                {chapters.map((chapter, index) => (
                  <button
                    aria-current={String(chapter.id) === selectedChapterId ? "true" : undefined}
                    className={`chapter-item ${String(chapter.id) === selectedChapterId ? "active" : ""}`}
                    key={chapter.id}
                    onClick={() => chooseChapter(index)}
                    type="button"
                  >
                    <span className="chapter-number">{String(chapter.chapter_number).padStart(2, "0")}</span>
                    <span className="chapter-meta">
                      <strong>{chapter.title}</strong>
                      <small className={`chapter-status ${chapter.translation_status}`}>
                        <span />
                        {chapter.translation_status === "completed"
                          ? "Đã dịch"
                          : chapter.translation_status === "failed"
                            ? "Lỗi lần dịch gần nhất"
                            : "Chưa dịch"}
                      </small>
                    </span>
                    <span className="visually-hidden">Chương {index + 1}</span>
                  </button>
                ))}
                {loadingChapters && <p className="empty-note">Đang tải chương…</p>}
                {!chapters.length && !loadingChapters && (
                  <p className="empty-note">Chưa có chương trong sách này.</p>
                )}
              </nav>
            </section>
          )}

          <div className="model-note">
            <span className="model-label">{runtimeProvider === "openai_compat" ? "CLOUD MODEL" : "LOCAL MODEL"}</span>
            <strong translate="no">{runtimeModel}</strong>
          </div>
        </aside>

        <section className="book-workspace" aria-label="Bàn dịch">
          {selectedBook ? (
            <>
              <div className="workspace-toolbar">
                <div className="workspace-title">
                  <p className="eyebrow">ĐANG MỞ</p>
                  <h2 title={selectedBook.title}>{selectedBook.title}</h2>
                </div>
                <div className="workspace-actions">
                  <details className="export-menu">
                    <summary className="secondary-button">
                      <Icon name="download" /> Xuất bản dịch
                    </summary>
                    <div className="export-options">
                      <div className="export-option-group">
                        <strong>Chương hiện tại</strong>
                        {canExportCurrent ? (
                          <div>
                            <a
                              download
                              href={exportUrl(selectedBook.id, "txt", selectedChapter.id)}
                            >Tải .txt</a>
                            <a
                              download
                              href={exportUrl(selectedBook.id, "md", selectedChapter.id)}
                            >Tải .md</a>
                          </div>
                        ) : translationDirty ? (
                          <span className="export-unavailable">Lưu chỉnh sửa trước khi tải</span>
                        ) : (
                          <span className="export-unavailable">Chưa có bản dịch hoàn tất</span>
                        )}
                      </div>
                      <div className="export-option-group">
                        <strong>Toàn bộ sách</strong>
                        {canExportBook ? (
                          <div>
                            <a download href={exportUrl(selectedBook.id, "txt")}>Tải .txt</a>
                            <a download href={exportUrl(selectedBook.id, "md")}>Tải .md</a>
                          </div>
                        ) : translationDirty ? (
                          <span className="export-unavailable">Lưu chỉnh sửa trước khi tải</span>
                        ) : (
                          <span className="export-unavailable">Chưa có chương đã dịch</span>
                        )}
                      </div>
                    </div>
                  </details>
                  <details className="chapter-creation" ref={chapterCreationRef}>
                    <summary className="secondary-button">
                      <Icon name="plus" /> Thêm chương
                    </summary>
                    <form onSubmit={submitChapter}>
                      <h3>Chương mới</h3>
                      <div className="form-row">
                        <label className="chapter-position-field" htmlFor="chapter-position">
                          <span>Vị trí chèn</span>
                          <select
                            id="chapter-position"
                            onChange={(event) => setChapterInsertPosition(event.target.value)}
                            value={chapterInsertPosition}
                          >
                            <option value="end">Cuối danh sách</option>
                            <option disabled={!selectedChapter} value="before">
                              Trước chương đang mở
                            </option>
                            <option disabled={!selectedChapter} value="after">
                              Sau chương đang mở
                            </option>
                          </select>
                          <small>Đánh số chương {insertionNumber}</small>
                        </label>
                        <label className="chapter-title-field" htmlFor="chapter-title">
                          <span>Tiêu đề chương</span>
                          <input
                            id="chapter-title"
                            maxLength={300}
                            onChange={(event) => setChapterTitle(event.target.value)}
                            required
                            value={chapterTitle}
                          />
                        </label>
                      </div>
                      <label className="field-block source-input-field" htmlFor="new-source-text">
                        <span>Văn bản nguồn · English</span>
                        <textarea
                          id="new-source-text"
                          onChange={(event) => setSourceText(event.target.value)}
                          required
                          rows={7}
                          value={sourceText}
                        />
                      </label>
                      <fieldset className="new-chapter-context">
                        <legend>Ghi chú riêng cho chương mới</legend>
                        <ContextFields
                          onChange={(key, value) => changeContext(key, value, true)}
                          prefix="new-chapter"
                          value={newContext}
                        />
                        <CharacterCounter label="Ghi chú chương" value={newChapterNotesDraft} />
                        {newChapterContextOverLimit && (
                          <p className="field-warning" role="alert">
                            Rút ngắn ghi chú để nằm trong giới hạn trước khi lưu.
                          </p>
                        )}
                      </fieldset>
                      <div className="form-actions">
                        <span>Bản gốc được giữ nguyên.</span>
                        <button
                          className="primary-button"
                          disabled={creating || !sourceText.trim() || newChapterContextOverLimit}
                          type="submit"
                        >{creating ? "Đang lưu…" : "Lưu chương"}</button>
                      </div>
                    </form>
                  </details>
                  <button
                    aria-expanded={contextOpen}
                    className="secondary-button context-toggle-button"
                    onClick={() => setContextOpen((current) => !current)}
                    type="button"
                  >
                    {contextOpen ? "Ẩn ngữ cảnh" : "Mở ngữ cảnh"}
                  </button>
                </div>
              </div>

              {selectedChapter ? (
                <div className="reader">
                  <div className="reader-toolbar">
                    <div className="chapter-title">
                      <p className="eyebrow">CHƯƠNG {String(selectedChapter.chapter_number).padStart(2, "0")}</p>
                      <h3>{selectedChapter.title}</h3>
                    </div>
                    <div className="reader-actions">
                    <button
                      className="cancel-button delete-chapter-button"
                       disabled={creating || deletingChapter || translating}
                      onClick={deleteSelectedChapter}
                      type="button"
                     >{deletingChapter ? "Đang xóa…" : "Xóa chương"}</button>
                      <div className="chapter-navigation" aria-label="Điều hướng chương">
                        <button
                          aria-label="Chương trước"
                          disabled={selectedChapterIndex <= 0}
                          onClick={() => chooseChapter(selectedChapterIndex - 1)}
                          type="button"
                        ><Icon name="arrowLeft" /></button>
                        <button
                          aria-label="Chương tiếp theo"
                          disabled={selectedChapterIndex < 0 || selectedChapterIndex >= chapters.length - 1}
                          onClick={() => chooseChapter(selectedChapterIndex + 1)}
                          type="button"
                        ><Icon name="arrowRight" /></button>
                      </div>
                      <button
                        className="secondary-button"
                        disabled={extractingContext || translating || !selectedChapter.source_text?.trim()}
                        onClick={extractChapterContext}
                        type="button"
                      >{extractingContext ? "Đang quét…" : "Quét ngữ cảnh"}</button>
                      {translating ? (
                        <button className="cancel-button" onClick={cancelTranslation} type="button">
                          Hủy dịch
                        </button>
                      ) : (
                        <button
                          className="primary-button"
                          disabled={translationDirty || savingTranslation}
                          onClick={translateChapter}
                          type="button"
                        >
                          {translationDirty
                            ? "Lưu chỉnh sửa trước"
                            : selectedChapter.translated_text
                              ? "Dịch lại chương"
                              : "Dịch chương"}
                        </button>
                      )}
                    </div>
                  </div>

                  {selectedChapter.last_error && !translating && (
                    <p className="chapter-error" role="status">{selectedChapter.last_error}</p>
                  )}

                  <div className={`translation-progress ${translating ? "active" : ""}`} aria-live="polite">
                    <span>{streamStatus || "Văn bản nguồn được giữ nguyên trong mọi lần dịch."}</span>
                    {translating && <span className="progress-track"><span /></span>}
                    {!translating && selectedChapter.translation_status === "completed" && (
                      <span className="completion-label">Bản dịch đã lưu</span>
                    )}
                  </div>

                  <div className="translation-columns">
                    <article className="text-panel source-panel" aria-label="Văn bản nguồn tiếng Anh">
                      <div className="column-heading">
                        <span>VĂN BẢN NGUỒN</span>
                        <span className="language-tag">EN</span>
                      </div>
                      <div className="reading-copy source-copy">
                        {selectedChapter.source_text}
                      </div>
                    </article>
                    <article className="text-panel translated-panel" aria-label="Bản dịch tiếng Việt">
                      <div className="column-heading">
                        <span>BẢN DỊCH</span>
                        <span className="language-tag">VI</span>
                      </div>
                      {canEditTranslation ? (
                        <textarea
                          aria-label="Biên tập bản dịch tiếng Việt"
                          className="reading-copy translated-copy translation-editor"
                          disabled={savingTranslation}
                          onChange={(event) => {
                            setTranslationDraft(event.target.value);
                            setTranslationNotice("");
                          }}
                          onKeyDown={(event) => {
                            if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
                              event.preventDefault();
                              saveTranslation();
                            }
                          }}
                          spellCheck
                          value={translationDraft}
                        />
                      ) : displayTranslation ? (
                        <div className="reading-copy translated-copy">
                          {displayTranslation}
                          {translating && <span className="stream-caret" aria-hidden="true" />}
                        </div>
                      ) : (
                        <p className="translation-placeholder">
                          {translating
                            ? "Đang chờ những dòng đầu tiên…"
                            : "Bản dịch sẽ xuất hiện tại đây khi bạn bắt đầu."}
                        </p>
                      )}
                      {canEditTranslation && (
                        <div className="translation-edit-footer">
                          <span className="save-notice" role="status">
                            {translationNotice ||
                              (translationDirty ? "Có chỉnh sửa chưa lưu." : "Bản dịch đã lưu.")}
                          </span>
                          <button
                            className="primary-button"
                            disabled={!translationDirty || savingTranslation}
                            onClick={saveTranslation}
                            type="button"
                          >{savingTranslation ? "Đang lưu…" : "Lưu bản dịch"}</button>
                        </div>
                      )}
                      {liveTranslation && !translating && (
                        <p className="draft-warning">Bản xem trước chưa hoàn tất — chưa được lưu.</p>
                      )}
                    </article>
                  </div>

                  {hasPerformance && (
                    <div className="performance-strip" aria-label="Hiệu năng dịch">
                      <span className="performance-label">HIỆU NĂNG</span>
                      {formatDuration(activeMetrics.total_duration) && (
                        <span><strong>{formatDuration(activeMetrics.total_duration)}</strong> thời gian dịch</span>
                      )}
                      {Number.isFinite(activeMetrics.eval_count) && (
                        <span><strong>{activeMetrics.eval_count.toLocaleString("vi-VN")}</strong> token đầu ra</span>
                      )}
                      {Number.isFinite(activeMetrics.tokens_per_second) && (
                        <span><strong>{activeMetrics.tokens_per_second.toFixed(1)}</strong> token/giây</span>
                      )}
                    </div>
                  )}
                  <div className="translation-meta">
                    {selectedChapter.model_id && <span>MODEL · {selectedChapter.model_id}</span>}
                    {selectedChapter.prompt_version && <span>PROMPT · {selectedChapter.prompt_version}</span>}
                    {selectedChapter.translated_at && <span>{selectedChapter.translated_at}</span>}
                  </div>
                </div>
              ) : (
                <div className="reader-empty">
                  <span className="empty-monogram" aria-hidden="true">01</span>
                  <h3>{loadingChapters ? "Đang tải chương" : "Chưa có chương được chọn"}</h3>
                  <p>{loadingChapters
                    ? "Danh sách chương của sách đang được tải."
                    : "Thêm chương để mở hai cột văn bản đối chiếu."}</p>
                </div>
              )}
            </>
          ) : (
            <div className="workspace-empty">
              <span className="empty-monogram" aria-hidden="true">N</span>
              <p className="eyebrow">BÀN DỊCH ANH–VIỆT</p>
              <h2>{loadingBooks ? "Đang mở thư viện" : "Chọn một cuốn sách"}</h2>
              <p>Tạo sách mới hoặc chọn một cuốn trong thư viện để bắt đầu dịch theo chương.</p>
            </div>
          )}
        </section>

        {selectedBook && (
          <aside className={`context-inspector ${contextOpen ? "" : "is-closed"}`} aria-label="Ngữ cảnh dịch">
            <div className="inspector-heading">
              <div>
                <p className="eyebrow">GHI CHÚ THỦ CÔNG</p>
                <h2>Ngữ cảnh</h2>
              </div>
              <button
                aria-label="Đóng ngăn ngữ cảnh"
                className="icon-button inspector-close"
                onClick={() => setContextOpen(false)}
                type="button"
              ><Icon name="close" /></button>
            </div>
            <div className="context-tabs" role="tablist" aria-label="Phạm vi ngữ cảnh">
              {[
                ["book", "Toàn sách"],
                ["chapter", "Chương này"],
                ["preview", "Xem trước"],
                ["saved", "Đã lưu"],
              ].map(([tab, label]) => (
                <button
                  aria-controls="context-panel"
                  aria-selected={contextTab === tab}
                  className={`context-tab ${contextTab === tab ? "active" : ""}`}
                  id={`context-tab-${tab}`}
                  key={tab}
                  onClick={() => setContextTab(tab)}
                  role="tab"
                  type="button"
                >{label}</button>
              ))}
            </div>

            <div
              aria-labelledby={`context-tab-${contextTab}`}
              className="inspector-content"
              id="context-panel"
              role="tabpanel"
              tabIndex={0}
            >
              {contextExtraction && (
                <section className="preview-scope context-extraction-preview">
                  <div className="saved-context-actions">
                    <div>
                      <p className="eyebrow">AI CONTEXT SCAN</p>
                      <h3>Xem trước ngữ cảnh</h3>
                    </div>
                    <span className="save-notice">Chờ duyệt trước khi áp dụng</span>
                  </div>
                  <p className="extraction-pending-note">
                    Các gợi ý chưa được lưu. Xem và chọn riêng từng mục muốn đưa vào ngữ cảnh sách.
                  </p>
                  <div className="extraction-controls">
                    <button className="secondary-button" onClick={() => selectAllExtractedContextItems(true)} type="button">
                      Chọn tất cả
                    </button>
                    <button className="secondary-button" onClick={() => selectAllExtractedContextItems(false)} type="button">
                      Bỏ chọn tất cả
                    </button>
                  </div>
                  <div className="extraction-groups">
                    {!EXTRACTION_FIELDS.some(({ key }) => (contextExtraction[key] ?? []).length > 0) && (
                      <p className="empty-note">AI không đề xuất mục ngữ cảnh nào cho chương này.</p>
                    )}
                    {EXTRACTION_FIELDS.map(({ key, label }) => {
                      const entries = contextExtraction[key] ?? [];
                      if (!entries.length) return null;
                      return (
                        <section className="extraction-group" key={key}>
                          <h4>{label}</h4>
                          <div className="extraction-items">
                            {entries.map((entry, index) => {
                              const checkboxId = `extraction-${key}-${index}`;
                              return (
                                <div className="extraction-item" key={checkboxId}>
                                  <input
                                    checked={Boolean(selectedExtractionItems[key]?.[index])}
                                    id={checkboxId}
                                    onChange={() => toggleExtractedContextItem(key, index)}
                                    type="checkbox"
                                  />
                                  <label htmlFor={checkboxId}>
                                    Áp dụng mục {index + 1}
                                  </label>
                                  <textarea
                                    aria-label={`${label}, mục ${index + 1}`}
                                    onChange={(event) => changeExtractedContextItem(key, index, event.target.value)}
                                    rows={2}
                                    value={entry}
                                  />
                                </div>
                              );
                            })}
                          </div>
                        </section>
                      );
                    })}
                  </div>
                  <div className="saved-context-actions">
                    <button className="primary-button" disabled={!hasSelectedExtractionItems || savingBookContext} onClick={saveExtractedContext} type="button">
                      Áp dụng mục đã chọn vào ngữ cảnh sách
                    </button>
                    <button className="secondary-button" onClick={dismissContextExtraction} type="button">
                      Bỏ qua
                    </button>
                  </div>
                </section>
              )}
              {contextTab === "book" && (
                <form className="context-form" onSubmit={saveBookContext}>
                  <p className="scope-description">
                    Ghi chú áp dụng cho mọi chương trong <strong>{selectedBook.title}</strong>.
                  </p>
                  <fieldset disabled={loadingBookContext}>
                    <ContextFields
                      onChange={changeBookContext}
                      prefix="book-context"
                      value={bookContextFields}
                    />
                  </fieldset>
                  <CharacterCounter label="Ngữ cảnh sách" value={bookContextNotesToSave} />
                  {bookContextOverLimit && (
                    <p className="field-warning" role="alert">
                      Rút ngắn ghi chú để nằm trong giới hạn. Nội dung sẽ không bị cắt tự động.
                    </p>
                  )}
                  {loadingBookContext && <p className="inline-status">Đang tải ghi chú sách…</p>}
                  <div className="form-actions">
                    <span className="save-notice" role="status">{bookContextNotice}</span>
                    <button
                      className="primary-button"
                      disabled={
                        savingBookContext ||
                        loadingBookContext ||
                        bookContextOverLimit ||
                        !bookContextNotesDraft.trim()
                      }
                      type="submit"
                    >{savingBookContext ? "Đang lưu…" : "Lưu ghi chú sách"}</button>
                  </div>
                </form>
              )}

              {contextTab === "chapter" && (
                selectedChapter ? (
                  <form className="context-form" onSubmit={saveContext}>
                    <p className="scope-description">
                      Ghi chú riêng cho <strong>{selectedChapter.title}</strong>. Ghi chú này được ưu tiên khi xung đột rõ ràng với ghi chú sách.
                    </p>
                    <ContextFields
                      onChange={(key, value) => changeContext(key, value)}
                      prefix={`chapter-${selectedChapter.id}`}
                      value={contextFields}
                    />
                    <CharacterCounter label="Ngữ cảnh chương" value={chapterContextNotesToSave} />
                    {chapterContextOverLimit && (
                      <p className="field-warning" role="alert">
                        Rút ngắn ghi chú để nằm trong giới hạn. Nội dung sẽ không bị cắt tự động.
                      </p>
                    )}
                    <div className="form-actions">
                      <span className="save-notice" role="status">{contextNotice}</span>
                      <button
                        className="primary-button"
                        disabled={
                          savingContext ||
                          chapterContextOverLimit ||
                          !chapterContextNotesDraft.trim()
                        }
                        type="submit"
                      >{savingContext ? "Đang lưu…" : "Lưu ghi chú chương"}</button>
                    </div>
                  </form>
                ) : (
                  <p className="empty-note">Chọn một chương để chỉnh sửa ghi chú riêng.</p>
                )
              )}

              {contextTab === "preview" && (
                <div className="effective-context">
                  <p className="scope-description">
                    Hai phạm vi được gửi cùng yêu cầu dịch. Ghi chú chương ưu tiên khi có mâu thuẫn rõ ràng.
                  </p>
                  <section className="preview-scope">
                    <h3>Ngữ cảnh tổng hợp gửi đi</h3>
                    <pre>{effectiveContextPreview || "Chưa có ghi chú ngữ cảnh."}</pre>
                  </section>
                  <CharacterCounter label="Toàn sách" value={bookContextNotesToSave} />
                  <CharacterCounter
                    label={selectedChapter ? `Chương ${selectedChapter.chapter_number}` : "Chương"}
                    value={chapterContextNotesToSave}
                  />
                  <p className="preview-note">
                    Bản xem trước phản ánh nội dung đang soạn; hãy lưu ghi chú trước khi dịch để dùng chúng trong yêu cầu.
                  </p>
                </div>
              )}

              {contextTab === "saved" && (
                <div className="saved-context">
                  <p className="scope-description">
                    Ghi chú hiện được lưu trong cơ sở dữ liệu. Chỉnh sửa thay thế nội dung đã lưu; ghi chú mới ở các tab khác sẽ được nối thêm.
                  </p>
                  <section className="saved-context-scope">
                    <h3>Toàn sách · {selectedBook.title}</h3>
                    {savedBookContextEdit === null ? (
                      <>
                        <pre>{savedBookContextNotes || "Chưa có ghi chú sách đã lưu."}</pre>
                        <div className="saved-context-actions">
                          <button
                            className="secondary-button"
                            disabled={!savedBookContextNotes.trim()}
                            onClick={() => setSavedBookContextEdit(savedBookContextNotes)}
                            type="button"
                          >Chỉnh sửa</button>
                          <button
                            className="cancel-button"
                            disabled={!savedBookContextNotes.trim() || savingBookContext}
                            onClick={deleteSavedBookContext}
                            type="button"
                          >Xóa ghi chú</button>
                        </div>
                      </>
                    ) : (
                      <form onSubmit={saveSavedBookContext}>
                        <label className="field-block" htmlFor="saved-book-context-edit">
                          <span>Chỉnh sửa ghi chú toàn sách</span>
                          <textarea
                            id="saved-book-context-edit"
                            onChange={(event) => setSavedBookContextEdit(event.target.value)}
                            rows={8}
                            value={savedBookContextEdit}
                          />
                        </label>
                        <CharacterCounter label="Ghi chú sách" value={savedBookContextEdit} />
                        <div className="saved-context-actions">
                          <button
                            className="primary-button"
                            disabled={savingBookContext || savedBookContextEdit.length > CONTEXT_LIMIT}
                            type="submit"
                          >Lưu thay đổi</button>
                          <button
                            className="secondary-button"
                            onClick={() => setSavedBookContextEdit(null)}
                            type="button"
                          >Hủy</button>
                        </div>
                      </form>
                    )}
                    {bookContextNotice && <p className="save-notice" role="status">{bookContextNotice}</p>}
                  </section>

                  <section className="saved-context-scope">
                    <h3>Chương này · {selectedChapter?.title ?? "Chưa chọn chương"}</h3>
                    {!selectedChapter ? (
                      <p className="empty-note">Chọn chương để xem ghi chú đã lưu.</p>
                    ) : savedChapterContextEdit === null ? (
                      <>
                        <pre>{selectedChapter.context_notes || "Chưa có ghi chú chương đã lưu."}</pre>
                        <div className="saved-context-actions">
                          <button
                            className="secondary-button"
                            disabled={!selectedChapter.context_notes?.trim()}
                            onClick={() => setSavedChapterContextEdit(selectedChapter.context_notes)}
                            type="button"
                          >Chỉnh sửa</button>
                          <button
                            className="cancel-button"
                            disabled={!selectedChapter.context_notes?.trim() || savingContext}
                            onClick={deleteSavedChapterContext}
                            type="button"
                          >Xóa ghi chú</button>
                        </div>
                      </>
                    ) : (
                      <form onSubmit={saveSavedChapterContext}>
                        <label className="field-block" htmlFor="saved-chapter-context-edit">
                          <span>Chỉnh sửa ghi chú chương</span>
                          <textarea
                            id="saved-chapter-context-edit"
                            onChange={(event) => setSavedChapterContextEdit(event.target.value)}
                            rows={8}
                            value={savedChapterContextEdit}
                          />
                        </label>
                        <CharacterCounter label="Ghi chú chương" value={savedChapterContextEdit} />
                        <div className="saved-context-actions">
                          <button
                            className="primary-button"
                            disabled={savingContext || savedChapterContextEdit.length > CONTEXT_LIMIT}
                            type="submit"
                          >Lưu thay đổi</button>
                          <button
                            className="secondary-button"
                            onClick={() => setSavedChapterContextEdit(null)}
                            type="button"
                          >Hủy</button>
                        </div>
                      </form>
                    )}
                    {contextNotice && <p className="save-notice" role="status">{contextNotice}</p>}
                  </section>
                </div>
              )}
            </div>
          </aside>
        )}
      </main>

      <footer className="app-footer">
        <span>NovelTrans · Dịch tại máy</span>
        <span>Bạn biên tập · Ollama hỗ trợ dịch</span>
      </footer>
    </div>
  );
}

export default App;
