import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Icon } from "./components/Icons";
import { LandingView } from "./components/LandingView";
import { LibraryView } from "./components/LibraryView";
import { NewProjectView } from "./components/NewProjectView";
import { EditorView } from "./components/EditorView";
import { ContextVaultView } from "./components/ContextVaultView";
import { ReaderView } from "./components/ReaderView";
import { SettingsView } from "./components/SettingsView";
import { LoginView } from "./components/LoginView";
import { VersionHistoryDrawer } from "./components/VersionHistoryDrawer";
import {
  CONTEXT_LIMIT,
  EXTRACTION_FIELDS,
  bookProgress,
  bookTranslationStatus,
  parseStructuredContext,
  parseTermLine,
  pushCharacter,
  pushPronoun,
  pushTerm,
  readMetrics,
  serializeStructuredContext,
  upsertPronounInNotes,
  userInitials,
} from "./utils/contextParser";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";
const PREFS_KEY = "noveltrans_prefs_v1";

const DEFAULT_PREFS = {
  displayName: "Dịch giả",
  defaultGenre: "classic_fantasy",
  readerFont: "Literata",
  readerFontSize: 18,
  readerTheme: "light",
  autoSave: true,
};

const VALID_VIEWS = new Set([
  "landing",
  "library",
  "new",
  "editor",
  "context",
  "reader",
  "settings",
]);

function readInitialView() {
  const raw = window.location.hash.replace(/^#\/?/, "").split("?")[0].trim();
  if (raw && VALID_VIEWS.has(raw)) return raw;
  return "library";
}

function loadPreferences() {
  try {
    const raw = window.localStorage.getItem(PREFS_KEY);
    if (!raw) return DEFAULT_PREFS;
    return { ...DEFAULT_PREFS, ...JSON.parse(raw) };
  } catch {
    return DEFAULT_PREFS;
  }
}

function exportUrl(bookId, fileFormat, chapterId) {
  const query = new URLSearchParams({ format: fileFormat });
  if (chapterId !== undefined && chapterId !== null) {
    query.set("chapter_id", chapterId);
  }
  return `${API_BASE}/books/${bookId}/export?${query.toString()}`;
}

let unauthorizedHandler = null;

function setUnauthorizedHandler(fn) {
  unauthorizedHandler = fn;
}

async function api(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });
  if (response.status === 204) return null;
  const body = await response.json().catch(() => null);
  if (response.status === 401 && unauthorizedHandler && !path.startsWith("/auth/")) {
    unauthorizedHandler();
  }
  if (!response.ok) {
    const err = new Error(body?.detail ?? `Yêu cầu thất bại (${response.status})`);
    err.status = response.status;
    throw err;
  }
  return body;
}

function dedupeStrings(items) {
  const seen = new Set();
  const out = [];
  for (const item of items) {
    const clean = String(item ?? "").trim();
    if (!clean) continue;
    const key = clean.toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(clean);
  }
  return out;
}

function App() {
  const [view, setViewState] = useState(readInitialView);
  const [preferences, setPreferences] = useState(loadPreferences);
  const [books, setBooks] = useState([]);
  const [selectedBookId, setSelectedBookId] = useState("");
  const [chapters, setChapters] = useState([]);
  const [selectedChapterId, setSelectedChapterId] = useState("");
  const [newProjectTargetBookId, setNewProjectTargetBookId] = useState("");
  const [readerReturnView, setReaderReturnView] = useState("editor");

  // Local auth state
  const [authState, setAuthState] = useState({
    loading: true,
    hasAccount: false,
    authenticated: false,
    user: null,
  });

  // Consistency audit state
  const [libraryConsistency, setLibraryConsistency] = useState(null);
  const [bookConsistency, setBookConsistency] = useState(null);

  // Auto-save & conflict state
  const [autoSaving, setAutoSaving] = useState(false);
  const [lastAutoSavedAt, setLastAutoSavedAt] = useState(null);
  const [versionConflict, setVersionConflict] = useState(null);

  // Version history drawer state
  const [historyOpen, setHistoryOpen] = useState(false);
  const [versionsList, setVersionsList] = useState([]);
  const [loadingVersions, setLoadingVersions] = useState(false);
  const [selectedVersion, setSelectedVersion] = useState(null);
  const [loadingVersionDetail, setLoadingVersionDetail] = useState(false);
  const [restoringVersion, setRestoringVersion] = useState(false);

  // Runtime & feedback
  const [runtimeModel, setRuntimeModel] = useState("transweave-sailor2-8b-v2:q5_k_m");
  const [runtimeProvider, setRuntimeProvider] = useState("ollama");
  const [healthStatus, setHealthStatus] = useState("checking");
  const [loadingBooks, setLoadingBooks] = useState(false);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");

  // Book context / glossary state
  const [savedBookContextNotes, setSavedBookContextNotes] = useState("");
  const [extraNotesDraft, setExtraNotesDraft] = useState("");
  const [savingGlossary, setSavingGlossary] = useState(false);

  // Chapter context & AI extraction
  const [chapterContextDraft, setChapterContextDraft] = useState("");
  const [savingChapterContext, setSavingChapterContext] = useState(false);
  const [extractingContext, setExtractingContext] = useState(false);
  const [scanProgress, setScanProgress] = useState("");
  const [contextExtraction, setContextExtraction] = useState(null);
  const [extractionMeta, setExtractionMeta] = useState(null);
  const [extractionScopeChapterId, setExtractionScopeChapterId] = useState("");
  const [extractionApplyScope, setExtractionApplyScope] = useState("book");
  const [extractionDuplicates, setExtractionDuplicates] = useState({});
  const [selectedExtractionItems, setSelectedExtractionItems] = useState({});

  // Translation & editor state
  const [translating, setTranslating] = useState(false);
  const [liveTranslation, setLiveTranslation] = useState("");
  const [streamStatus, setStreamStatus] = useState("");
  const [performance, setPerformance] = useState(null);
  const [translationDraft, setTranslationDraft] = useState("");
  const [savingTranslation, setSavingTranslation] = useState(false);
  const [glossaryChangedSinceTranslate, setGlossaryChangedSinceTranslate] =
    useState(false);

  const controllerRef = useRef(null);
  const scanAbortRef = useRef(null);
  const chapterLoadRef = useRef(0);
  const autoSaveTimerRef = useRef(null);
  const historyOpenRef = useRef(false);
  const selectedBookIdRef = useRef(selectedBookId);
  const selectedChapterIdRef = useRef(selectedChapterId);
  selectedBookIdRef.current = selectedBookId;
  selectedChapterIdRef.current = selectedChapterId;
  historyOpenRef.current = historyOpen;

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setAuthState((prev) => ({
        ...prev,
        loading: false,
        hasAccount: true,
        authenticated: false,
        user: null,
      }));
    });
    return () => setUnauthorizedHandler(null);
  }, []);

  const setView = useCallback((nextView) => {
    setViewState(nextView);
    const targetHash = `#/${nextView}`;
    if (window.location.hash !== targetHash) {
      window.history.replaceState(null, "", targetHash);
    }
  }, []);

  useEffect(() => {
    const onHash = () => {
      const next = readInitialView();
      setViewState(next);
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const updatePreferences = useCallback((patch) => {
    setPreferences((prev) => {
      const next = { ...prev, ...patch };
      try {
        window.localStorage.setItem(PREFS_KEY, JSON.stringify(next));
      } catch {
        // Ignore storage quota errors
      }
      return next;
    });
  }, []);

  const selectedBook = useMemo(
    () => books.find((b) => String(b.id) === selectedBookId) ?? null,
    [books, selectedBookId],
  );

  const selectedChapter = useMemo(
    () => chapters.find((c) => String(c.id) === selectedChapterId) ?? null,
    [chapters, selectedChapterId],
  );

  const selectedChapterIndex = chapters.findIndex(
    (c) => String(c.id) === selectedChapterId,
  );

  const parsedGlossary = useMemo(
    () => parseStructuredContext(savedBookContextNotes),
    [savedBookContextNotes],
  );

  const translationDirty =
    translationDraft !== (selectedChapter?.translated_text ?? "");

  function showToast(msg) {
    setToast(msg);
    window.clearTimeout(window.__ntToastTimer);
    window.__ntToastTimer = window.setTimeout(() => setToast(""), 3200);
  }

  function confirmLeaveDirty() {
    return (
      !translationDirty ||
      window.confirm("Bản dịch có chỉnh sửa chưa lưu. Bỏ thay đổi và rời đi?")
    );
  }

  const loadLibraryConsistency = useCallback(async () => {
    try {
      const data = await api("/library/consistency");
      setLibraryConsistency(data);
    } catch {
      // Ignore if unauthenticated or offline
    }
  }, []);

  const loadBookConsistency = useCallback(async (bookId) => {
    if (!bookId) {
      setBookConsistency(null);
      return;
    }
    try {
      const data = await api(`/books/${bookId}/consistency`);
      if (selectedBookIdRef.current === String(bookId)) {
        setBookConsistency(data);
      }
    } catch {
      // Non-blocking audit call
    }
  }, []);

  const checkHealthAndBooks = useCallback(async () => {
    setLoadingBooks(true);
    try {
      const runtime = await api("/health");
      setHealthStatus(runtime.status === "ok" ? "ok" : "error");
      if (runtime.model) setRuntimeModel(runtime.model);
      if (runtime.provider) setRuntimeProvider(runtime.provider);

      const auth = await api("/auth/status");
      const nextAuth = {
        loading: false,
        hasAccount: Boolean(auth.has_account),
        authenticated: Boolean(auth.authenticated),
        user: auth.user ?? null,
      };
      setAuthState(nextAuth);

      if (nextAuth.hasAccount && !nextAuth.authenticated) {
        setBooks([]);
        setLibraryConsistency(null);
        setError("");
        return;
      }

      const [bookList, consistency] = await Promise.all([
        api("/books"),
        api("/library/consistency").catch(() => null),
      ]);
      setBooks(bookList);
      setLibraryConsistency(consistency);
      setError("");
      setSelectedBookId((curr) => {
        if (curr && bookList.some((b) => String(b.id) === curr)) return curr;
        return bookList[0] ? String(bookList[0].id) : "";
      });
    } catch (err) {
      setHealthStatus("error");
      setAuthState((prev) => ({ ...prev, loading: false }));
      setError(err.message);
    } finally {
      setLoadingBooks(false);
    }
  }, []);

  const loadChapters = useCallback(async (bookId, preferredChapterId = null) => {
    const requestId = ++chapterLoadRef.current;
    if (!bookId) {
      setChapters([]);
      setSelectedChapterId("");
      return null;
    }
    try {
      const result = await api(`/books/${bookId}/chapters`);
      if (
        requestId !== chapterLoadRef.current ||
        selectedBookIdRef.current !== String(bookId)
      ) {
        return null;
      }
      setChapters(result);
      setSelectedChapterId((curr) => {
        if (
          preferredChapterId &&
          result.some((c) => String(c.id) === String(preferredChapterId))
        ) {
          return String(preferredChapterId);
        }
        if (curr && result.some((c) => String(c.id) === curr)) return curr;
        return result[0] ? String(result[0].id) : "";
      });
      return result;
    } catch (err) {
      if (
        requestId === chapterLoadRef.current &&
        selectedBookIdRef.current === String(bookId)
      ) {
        setError(err.message);
      }
      return null;
    }
  }, []);

  useEffect(() => {
    checkHealthAndBooks();
  }, [checkHealthAndBooks]);

  useEffect(() => {
    if (!selectedBookId || (authState.hasAccount && !authState.authenticated)) {
      setChapters([]);
      setSelectedChapterId("");
      setSavedBookContextNotes("");
      setExtraNotesDraft("");
      setBookConsistency(null);
      return;
    }
    loadChapters(selectedBookId);
    loadBookConsistency(selectedBookId);
    let active = true;
    api(`/books/${selectedBookId}/context`)
      .then((ctx) => {
        if (active && selectedBookIdRef.current === selectedBookId) {
          const notes = ctx.context_notes ?? "";
          setSavedBookContextNotes(notes);
          setExtraNotesDraft(parseStructuredContext(notes).extra.join("\n"));
        }
      })
      .catch((err) => {
        if (active && err.status !== 401) setError(err.message);
      });
    return () => {
      active = false;
    };
  }, [
    loadChapters,
    loadBookConsistency,
    selectedBookId,
    authState.hasAccount,
    authState.authenticated,
  ]);

  useEffect(() => {
    if (view === "library" && (!authState.hasAccount || authState.authenticated)) {
      loadLibraryConsistency();
    }
  }, [view, authState.hasAccount, authState.authenticated, loadLibraryConsistency]);

  useEffect(() => {
    controllerRef.current?.abort();
    controllerRef.current = null;
    window.clearTimeout(autoSaveTimerRef.current);
    setTranslating(false);
    setLiveTranslation("");
    setStreamStatus("");
    setPerformance(readMetrics(selectedChapter));
    setTranslationDraft(selectedChapter?.translated_text ?? "");
    setChapterContextDraft(selectedChapter?.context_notes ?? "");
    setGlossaryChangedSinceTranslate(false);
    setAutoSaving(false);
    setLastAutoSavedAt(null);
    setVersionConflict(null);
    setHistoryOpen(false);
    setVersionsList([]);
    setSelectedVersion(null);
  }, [selectedChapter?.id]);

  useEffect(() => {
    if (!translationDirty) return undefined;
    const onBeforeUnload = (e) => {
      e.preventDefault();
      e.returnValue = "";
    };
    window.addEventListener("beforeunload", onBeforeUnload);
    return () => window.removeEventListener("beforeunload", onBeforeUnload);
  }, [translationDirty]);

  function syncBookSummaryFromChapters(bookId, chapterList, latestUpdatedAt) {
    const completedCount = chapterList.filter(
      (c) => c.translation_status === "completed",
    ).length;
    setBooks((prev) =>
      prev.map((b) =>
        String(b.id) === String(bookId)
          ? {
              ...b,
              chapter_count: chapterList.length,
              completed_chapter_count: completedCount,
              last_updated_at: latestUpdatedAt ?? b.last_updated_at,
              translation_status: bookTranslationStatus(chapterList),
            }
          : b,
      ),
    );
  }

  function navigateTo(nextView) {
    if (!confirmLeaveDirty()) return;
    if (nextView === "new") setNewProjectTargetBookId("");
    setView(nextView);
  }

  function openProjectInEditor(bookId) {
    if (!confirmLeaveDirty()) return;
    const strId = String(bookId);
    if (strId !== selectedBookId) {
      setSelectedBookId(strId);
      setSelectedChapterId("");
    }
    setView("editor");
  }

  function openProjectInContext(bookId) {
    if (!confirmLeaveDirty()) return;
    const strId = String(bookId);
    if (strId !== selectedBookId) {
      setSelectedBookId(strId);
      setSelectedChapterId("");
    }
    setView("context");
  }

  function openProjectInReader(bookId, returnTo = "library") {
    if (!confirmLeaveDirty()) return;
    const strId = String(bookId);
    if (strId && strId !== selectedBookId) {
      setSelectedBookId(strId);
      setSelectedChapterId("");
    }
    setReaderReturnView(returnTo);
    setView("reader");
  }

  function openAddChapterForBook(bookId) {
    if (!confirmLeaveDirty()) return;
    setNewProjectTargetBookId(String(bookId));
    setView("new");
  }

  async function handleDeleteBook(bookObj) {
    if (!bookObj || translating) return;
    if (
      !window.confirm(
        `Xóa toàn bộ dự án “${bookObj.title}” cùng tất cả các chương? Không thể hoàn tác.`,
      )
    ) {
      return;
    }
    setError("");
    try {
      await api(`/books/${bookObj.id}`, { method: "DELETE" });
      const remaining = books.filter((b) => b.id !== bookObj.id);
      setBooks(remaining);
      if (String(bookObj.id) === selectedBookId) {
        setSelectedBookId(remaining[0] ? String(remaining[0].id) : "");
        setSelectedChapterId("");
      }
      showToast(`Đã xóa dự án “${bookObj.title}”.`);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSubmitNewProject({
    mode,
    existingBookId,
    bookTitle,
    author = "",
    coverDataUrl = "",
    genre,
    chaptersToCreate,
    scanBeforeTranslate,
  }) {
    setCreating(true);
    setError("");
    try {
      let targetBookId = existingBookId;
      let startNumber = 1;

      if (mode === "new") {
        let createdBook = await api("/books", {
          method: "POST",
          body: JSON.stringify({ title: bookTitle, author, genre }),
        });
        targetBookId = String(createdBook.id);
        if (coverDataUrl) {
          try {
            createdBook = await api(`/books/${targetBookId}/cover`, {
              method: "PUT",
              body: JSON.stringify({ data_url: coverDataUrl }),
            });
          } catch (coverErr) {
            showToast(`Đã tạo truyện nhưng chưa tải được ảnh bìa: ${coverErr.message}`);
          }
        }
        setBooks((prev) => [
          { ...createdBook, completed_chapter_count: 0 },
          ...prev,
        ]);
        setSelectedBookId(targetBookId);
        selectedBookIdRef.current = targetBookId;
      } else {
        const existingChapters = await api(`/books/${targetBookId}/chapters`);
        startNumber = existingChapters.length + 1;
        setSelectedBookId(String(targetBookId));
        selectedBookIdRef.current = String(targetBookId);
      }

      let firstCreatedChapter = null;
      for (let i = 0; i < chaptersToCreate.length; i++) {
        const item = chaptersToCreate[i];
        const created = await api(`/books/${targetBookId}/chapters`, {
          method: "POST",
          body: JSON.stringify({
            chapter_number: startNumber + i,
            insert_at: null,
            title: item.title || `Chapter ${startNumber + i}`,
            source_text: item.source_text,
            context_notes: "",
          }),
        });
        if (!firstCreatedChapter) firstCreatedChapter = created;
      }

      const refreshed = await loadChapters(
        targetBookId,
        firstCreatedChapter?.id ?? null,
      );
      if (refreshed) {
        syncBookSummaryFromChapters(
          targetBookId,
          refreshed,
          firstCreatedChapter?.updated_at,
        );
      }

      setNewProjectTargetBookId("");

      if (scanBeforeTranslate && firstCreatedChapter) {
        showToast("Đã tạo dự án — đang quét ngữ cảnh AI…");
        setView("context");
        await extractSingleChapterContext(targetBookId, firstCreatedChapter);
      } else if (firstCreatedChapter) {
        setView("editor");
        showToast(
          chaptersToCreate.length > 1
            ? `Đã nhập ${chaptersToCreate.length} chương.`
            : "Đã tạo và mở không gian dịch.",
        );
      } else {
        setView("library");
        showToast("Đã tạo dự án mới.");
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setCreating(false);
    }
  }

  async function persistBookGlossary(
    nextStructured,
    notice = "Đã lưu tủ ngữ cảnh.",
  ) {
    if (!selectedBookId) return;
    const serialized = serializeStructuredContext(nextStructured);
    if (serialized.length > CONTEXT_LIMIT) {
      setError(
        `Ngữ cảnh sách vượt giới hạn ${CONTEXT_LIMIT.toLocaleString("vi-VN")} ký tự.`,
      );
      return;
    }
    setSavingGlossary(true);
    setError("");
    try {
      const updated = await api(`/books/${selectedBookId}/context`, {
        method: "PATCH",
        body: JSON.stringify({ context_notes: serialized }),
      });
      setSavedBookContextNotes(updated.context_notes ?? "");
      setExtraNotesDraft(
        parseStructuredContext(updated.context_notes ?? "").extra.join("\n"),
      );
      setGlossaryChangedSinceTranslate(true);
      loadBookConsistency(selectedBookId);
      loadLibraryConsistency();
      showToast(notice);
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingGlossary(false);
    }
  }

  async function handleAddCharacter(newChar) {
    const next = {
      ...parsedGlossary,
      characters: [
        ...parsedGlossary.characters,
        {
          id: `${Date.now()}`,
          name: newChar.name.trim(),
          gender: newChar.gender.trim(),
          detail: newChar.detail.trim(),
        },
      ],
    };
    await persistBookGlossary(next, "Đã thêm nhân vật.");
  }

  async function handleAddPronoun(newPronoun) {
    const next = {
      ...parsedGlossary,
      pronouns: [
        ...parsedGlossary.pronouns,
        {
          id: `${Date.now()}`,
          speaker: newPronoun.speaker.trim(),
          listener: newPronoun.listener.trim(),
          forms: newPronoun.forms.trim(),
        },
      ],
    };
    await persistBookGlossary(next, "Đã thêm quan hệ xưng hô.");
  }

  async function handleAddTerm(newTerm) {
    const next = {
      ...parsedGlossary,
      terminology: [
        ...parsedGlossary.terminology,
        {
          id: `${Date.now()}`,
          raw: newTerm.raw.trim(),
          translated: newTerm.translated.trim(),
          category: newTerm.category || "khac",
        },
      ],
    };
    await persistBookGlossary(next, "Đã thêm thuật ngữ.");
  }

  async function handleUpdateTermCategory(termId, category) {
    const next = {
      ...parsedGlossary,
      terminology: parsedGlossary.terminology.map((t) =>
        t.id === termId ? { ...t, category } : t,
      ),
    };
    await persistBookGlossary(next, "Đã cập nhật phân loại thuật ngữ.");
  }

  async function handleUpdateTerm(termId, { raw, translated, category }) {
    const cleanRaw = String(raw ?? "").trim();
    const cleanTranslated = String(translated ?? "").trim();
    if (!cleanRaw || !cleanTranslated) return;
    const next = {
      ...parsedGlossary,
      terminology: parsedGlossary.terminology.map((t) =>
        t.id === termId
          ? {
              ...t,
              raw: cleanRaw,
              translated: cleanTranslated,
              category: category || t.category || "khac",
            }
          : t,
      ),
    };
    await persistBookGlossary(next, "Đã cập nhật thuật ngữ.");
  }

  async function handleUpdateCharacter(charId, { name, gender, detail }) {
    const cleanName = String(name ?? "").trim();
    if (!cleanName) return;
    const next = {
      ...parsedGlossary,
      characters: parsedGlossary.characters.map((c) =>
        c.id === charId
          ? {
              ...c,
              name: cleanName,
              gender: String(gender ?? "").trim(),
              detail: String(detail ?? "").replace(/^["“]|["”]$/g, "").trim(),
            }
          : c,
      ),
    };
    await persistBookGlossary(next, "Đã cập nhật nhân vật.");
  }

  async function handleUpdatePronoun(pronounId, { speaker, listener, forms }) {
    const cleanSpeaker = String(speaker ?? "").trim();
    const cleanListener = String(listener ?? "").trim();
    const cleanForms = String(forms ?? "").trim();
    if (!cleanForms) return;
    const next = {
      ...parsedGlossary,
      pronouns: parsedGlossary.pronouns.map((p) =>
        p.id === pronounId
          ? {
              ...p,
              speaker: cleanSpeaker,
              listener: cleanListener,
              forms: cleanForms,
            }
          : p,
      ),
    };
    await persistBookGlossary(next, "Đã cập nhật quy tắc xưng hô.");
  }

  async function handleUpsertBookPronoun(speaker, listener, forms) {
    const spKey = speaker.trim().toLowerCase();
    const liKey = listener.trim().toLowerCase();
    let found = false;
    const nextPronouns = parsedGlossary.pronouns.map((p) => {
      if (
        p.speaker.trim().toLowerCase() === spKey &&
        p.listener.trim().toLowerCase() === liKey
      ) {
        found = true;
        return { ...p, forms: forms.trim() };
      }
      return p;
    });
    if (!found) {
      nextPronouns.push({
        id: `${Date.now()}`,
        speaker: speaker.trim(),
        listener: listener.trim(),
        forms: forms.trim(),
      });
    }
    await persistBookGlossary(
      { ...parsedGlossary, pronouns: nextPronouns },
      found ? "Đã cập nhật xưng hô toàn truyện." : "Đã thêm xưng hô toàn truyện.",
    );
  }

  async function handleUpsertChapterPronoun(chapterId, speaker, listener, forms) {
    const ch = chapters.find((c) => String(c.id) === String(chapterId));
    if (!ch || !selectedBookId) return;
    const nextNotes = upsertPronounInNotes(
      ch.context_notes ?? "",
      speaker,
      listener,
      forms,
    );
    await handleSaveChapterContextById(ch.id, nextNotes);
    loadBookConsistency(selectedBookId);
  }

  async function handleRemoveGlossaryRow(section, id) {
    const next = {
      ...parsedGlossary,
      [section]: parsedGlossary[section].filter((item) => item.id !== id),
    };
    await persistBookGlossary(next, "Đã xóa mục khỏi tủ ngữ cảnh.");
  }

  async function handleSaveExtraNotes(e) {
    if (e?.preventDefault) e.preventDefault();
    const next = {
      ...parsedGlossary,
      extra: extraNotesDraft
        .split(/\r?\n/)
        .map((s) => s.trim())
        .filter(Boolean),
    };
    await persistBookGlossary(next, "Đã lưu thay đổi tủ ngữ cảnh.");
  }

  async function handleSaveChapterNotes(e) {
    e.preventDefault();
    if (!selectedBookId || !selectedChapter) return;
    setSavingChapterContext(true);
    setError("");
    try {
      const updated = await api(
        `/books/${selectedBookId}/chapters/${selectedChapter.id}/context`,
        {
          method: "PATCH",
          body: JSON.stringify({ context_notes: chapterContextDraft }),
        },
      );
      setChapters((prev) =>
        prev.map((c) => (c.id === updated.id ? updated : c)),
      );
      setGlossaryChangedSinceTranslate(true);
      showToast("Đã lưu ghi chú riêng cho chương.");
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingChapterContext(false);
    }
  }

  async function handleSaveChapterContextById(chapterId, notes) {
    if (!selectedBookId) return;
    setError("");
    try {
      const updated = await api(
        `/books/${selectedBookId}/chapters/${chapterId}/context`,
        {
          method: "PATCH",
          body: JSON.stringify({ context_notes: notes }),
        },
      );
      setChapters((prev) =>
        prev.map((c) => (c.id === updated.id ? updated : c)),
      );
      if (String(updated.id) === selectedChapterId) {
        setChapterContextDraft(updated.context_notes ?? "");
      }
      showToast(`Đã lưu ghi chú chương ${updated.chapter_number}.`);
    } catch (err) {
      setError(err.message);
    }
  }

  function computeExtractionDuplicates(result, existingGlossary) {
    const existingTerms = new Set(
      existingGlossary.terminology.map((t) => t.raw.trim().toLowerCase()),
    );
    const existingChars = new Set(
      existingGlossary.characters.map((c) => c.name.trim().toLowerCase()),
    );
    const existingPronouns = new Set(
      existingGlossary.pronouns
        .filter((p) => p.speaker && p.listener)
        .map(
          (p) =>
            `${p.speaker.trim().toLowerCase()}>${p.listener.trim().toLowerCase()}`,
        ),
    );
    const dups = {};
    const selected = {};
    for (const { key } of EXTRACTION_FIELDS) {
      const items = result[key] ?? [];
      const keyDups = items.map((item) => {
        if (key === "glossary") {
          return existingTerms.has(parseTermLine(item).raw.trim().toLowerCase());
        }
        if (key === "characters") {
          const name = item.replace(/^[-*•]\s*/, "").split("(")[0].trim().toLowerCase();
          return existingChars.has(name);
        }
        if (key === "pronouns") {
          const m = item.match(/^([^>=]+?)>([^=]+?)\s*=/);
          if (!m) return false;
          return existingPronouns.has(
            `${m[1].trim().toLowerCase()}>${m[2].trim().toLowerCase()}`,
          );
        }
        return false;
      });
      dups[key] = keyDups;
      selected[key] = keyDups.map((isDup) => !isDup);
    }
    return { dups, selected };
  }

  function handleCancelScan() {
    scanAbortRef.current?.abort();
    scanAbortRef.current = null;
    setExtractingContext(false);
    setScanProgress("");
    showToast("Đã hủy quét ngữ cảnh.");
  }

  async function extractSingleChapterContext(bookId, chapterObj) {
    if (!bookId || !chapterObj || extractingContext) return;
    const controller = new AbortController();
    scanAbortRef.current = controller;
    setExtractingContext(true);
    setScanProgress(`Đang quét chương ${chapterObj.chapter_number}…`);
    setError("");
    try {
      const result = await api(
        `/books/${bookId}/chapters/${chapterObj.id}/extract-context`,
        {
          method: "POST",
          signal: controller.signal,
          body: JSON.stringify({ source_text: chapterObj.source_text }),
        },
      );
      const { dups, selected } = computeExtractionDuplicates(
        result,
        parsedGlossary,
      );
      setContextExtraction(result);
      setExtractionMeta({
        extractor: result.extractor ?? null,
        elapsedMs: result.elapsed_ms ?? null,
      });
      setExtractionScopeChapterId(String(chapterObj.id));
      setExtractionApplyScope("book");
      setExtractionDuplicates(dups);
      setSelectedExtractionItems(selected);
      setView("context");
    } catch (err) {
      if (err.name !== "AbortError") setError(err.message);
    } finally {
      if (scanAbortRef.current === controller) scanAbortRef.current = null;
      setExtractingContext(false);
      setScanProgress("");
    }
  }

  async function handleScanFullBook() {
    if (!selectedBookId || !chapters.length || extractingContext) return;
    const controller = new AbortController();
    scanAbortRef.current = controller;
    setExtractingContext(true);
    setError("");
    const merged = {
      characters: [],
      relationships: [],
      pronouns: [],
      glossary: [],
    };
    let lastExtractor = null;
    let totalElapsedMs = 0;
    try {
      for (let i = 0; i < chapters.length; i++) {
        if (controller.signal.aborted) break;
        const ch = chapters[i];
        setScanProgress(`Đang quét ${i + 1}/${chapters.length}…`);
        const res = await api(
          `/books/${selectedBookId}/chapters/${ch.id}/extract-context`,
          {
            method: "POST",
            signal: controller.signal,
            body: JSON.stringify({ source_text: ch.source_text }),
          },
        );
        if (res.extractor) lastExtractor = res.extractor;
        if (Number.isFinite(res.elapsed_ms)) totalElapsedMs += res.elapsed_ms;
        for (const { key } of EXTRACTION_FIELDS) {
          merged[key].push(...(res[key] ?? []));
        }
      }
      if (controller.signal.aborted) return;
      const deduped = Object.fromEntries(
        EXTRACTION_FIELDS.map(({ key }) => [key, dedupeStrings(merged[key])]),
      );
      const { dups, selected } = computeExtractionDuplicates(
        deduped,
        parsedGlossary,
      );
      setContextExtraction(deduped);
      setExtractionMeta({
        extractor: lastExtractor,
        elapsedMs: totalElapsedMs || null,
      });
      setExtractionScopeChapterId("");
      setExtractionApplyScope("book");
      setExtractionDuplicates(dups);
      setSelectedExtractionItems(selected);
      showToast(
        `Đã quét xong ${chapters.length} chương${
          totalElapsedMs ? ` (${(totalElapsedMs / 1000).toFixed(1)}s)` : ""
        }.`,
      );
    } catch (err) {
      if (err.name !== "AbortError") setError(err.message);
    } finally {
      if (scanAbortRef.current === controller) scanAbortRef.current = null;
      setExtractingContext(false);
      setScanProgress("");
    }
  }

  function formatExtractionTermLine({ raw, translated, category }) {
    const cleanRaw = String(raw ?? "").trim();
    const cleanTranslated = String(translated ?? "").trim();
    const prefix = category && category !== "khac" ? `[${category}] ` : "";
    return cleanTranslated
      ? `${prefix}${cleanRaw} = ${cleanTranslated}`
      : `${prefix}${cleanRaw}`;
  }

  function handleUpdateExtractionTerm(idx, patch) {
    let nextRaw = "";
    setContextExtraction((prev) => {
      if (!prev?.glossary || idx < 0 || idx >= prev.glossary.length) return prev;
      const parsed = parseTermLine(prev.glossary[idx]);
      const updated = {
        raw: patch.raw !== undefined ? patch.raw : parsed.raw,
        translated:
          patch.translated !== undefined ? patch.translated : parsed.translated,
        category: patch.category !== undefined ? patch.category : parsed.category,
      };
      nextRaw = updated.raw.trim().toLowerCase();
      const nextGlossary = prev.glossary.map((line, i) =>
        i === idx ? formatExtractionTermLine(updated) : line,
      );
      return { ...prev, glossary: nextGlossary };
    });
    if (patch.raw !== undefined) {
      const existingTerms = new Set(
        parsedGlossary.terminology.map((t) => t.raw.trim().toLowerCase()),
      );
      setExtractionDuplicates((prev) => {
        const list = [...(prev.glossary ?? [])];
        if (idx < list.length) {
          list[idx] = Boolean(nextRaw) && existingTerms.has(nextRaw);
        }
        return { ...prev, glossary: list };
      });
    }
  }

  function handleAddExtractionTerm({ raw, translated, category }) {
    const cleanRaw = String(raw ?? "").trim();
    if (!cleanRaw) return;
    const formatted = formatExtractionTermLine({
      raw: cleanRaw,
      translated,
      category: category || "dia_danh",
    });
    const isDup = parsedGlossary.terminology.some(
      (t) => t.raw.trim().toLowerCase() === cleanRaw.toLowerCase(),
    );
    setContextExtraction((prev) =>
      prev
        ? { ...prev, glossary: [...(prev.glossary ?? []), formatted] }
        : prev,
    );
    setSelectedExtractionItems((prev) => ({
      ...prev,
      glossary: [...(prev.glossary ?? []), true],
    }));
    setExtractionDuplicates((prev) => ({
      ...prev,
      glossary: [...(prev.glossary ?? []), isDup],
    }));
  }

  function handleUpdateExtractionTermCategory(idx, newCategory) {
    handleUpdateExtractionTerm(idx, { category: newCategory });
  }

  function handleSetExtractionSectionAll(key, selectAll) {
    setSelectedExtractionItems((prev) => ({
      ...prev,
      [key]: (contextExtraction?.[key] ?? []).map(() => selectAll),
    }));
  }

  async function handleApplyExtracted() {
    if (!contextExtraction) return;
    if (extractionApplyScope === "chapter" && extractionScopeChapterId) {
      const ch = chapters.find(
        (c) => String(c.id) === String(extractionScopeChapterId),
      );
      if (ch) {
        const chParsed = parseStructuredContext(ch.context_notes ?? "");
        const nextCh = {
          characters: [...chParsed.characters],
          pronouns: [...chParsed.pronouns],
          terminology: [...chParsed.terminology],
          extra: [...chParsed.extra],
        };
        for (const { key, targetSection } of EXTRACTION_FIELDS) {
          (contextExtraction[key] ?? []).forEach((entry, idx) => {
            if (!selectedExtractionItems[key]?.[idx] || !entry.trim()) return;
            if (targetSection === "characters") pushCharacter(nextCh.characters, entry);
            else if (targetSection === "pronouns") pushPronoun(nextCh.pronouns, entry);
            else if (targetSection === "terminology") pushTerm(nextCh.terminology, entry);
            else nextCh.extra.push(entry.trim());
          });
        }
        await handleSaveChapterContextById(
          ch.id,
          serializeStructuredContext(nextCh),
        );
        loadBookConsistency(selectedBookId);
        setContextExtraction(null);
        setExtractionMeta(null);
        setSelectedExtractionItems({});
        setExtractionDuplicates({});
        return;
      }
    }

    const next = {
      characters: [...parsedGlossary.characters],
      pronouns: [...parsedGlossary.pronouns],
      terminology: [...parsedGlossary.terminology],
      extra: [...parsedGlossary.extra],
    };
    for (const { key, targetSection } of EXTRACTION_FIELDS) {
      const entries = contextExtraction[key] ?? [];
      entries.forEach((entry, idx) => {
        if (!selectedExtractionItems[key]?.[idx] || !entry.trim()) return;
        if (targetSection === "characters") pushCharacter(next.characters, entry);
        else if (targetSection === "pronouns") pushPronoun(next.pronouns, entry);
        else if (targetSection === "terminology") pushTerm(next.terminology, entry);
        else next.extra.push(entry.trim());
      });
    }
    await persistBookGlossary(next, "Đã áp dụng gợi ý AI vào tủ ngữ cảnh.");
    setContextExtraction(null);
    setExtractionMeta(null);
    setSelectedExtractionItems({});
    setExtractionDuplicates({});
  }

  async function handleDeleteChapter(chapterObj) {
    if (!selectedBookId || !chapterObj || translating) return;
    if (!window.confirm(`Xóa chương “${chapterObj.title}”? Không thể hoàn tác.`)) {
      return;
    }
    setError("");
    try {
      await api(`/books/${selectedBookId}/chapters/${chapterObj.id}`, {
        method: "DELETE",
      });
      const refreshed = await loadChapters(selectedBookId);
      if (refreshed) {
        syncBookSummaryFromChapters(selectedBookId, refreshed);
      }
      showToast("Đã xóa chương.");
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleUpdateBook(bookId, patch) {
    const updated = await api(`/books/${bookId}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    });
    setBooks((prev) =>
      prev.map((b) => (String(b.id) === String(bookId) ? updated : b)),
    );
    showToast("Đã cập nhật thông tin truyện.");
    return updated;
  }

  async function handleUploadBookCover(bookId, dataUrl) {
    const updated = await api(`/books/${bookId}/cover`, {
      method: "PUT",
      body: JSON.stringify({ data_url: dataUrl }),
    });
    setBooks((prev) =>
      prev.map((b) => (String(b.id) === String(bookId) ? updated : b)),
    );
    showToast("Đã cập nhật ảnh bìa.");
    return updated;
  }

  async function handleDeleteBookCover(bookId) {
    await api(`/books/${bookId}/cover`, { method: "DELETE" });
    setBooks((prev) =>
      prev.map((b) =>
        String(b.id) === String(bookId) ? { ...b, cover_url: null } : b,
      ),
    );
    showToast("Đã xóa ảnh bìa.");
  }

  async function handleLogin(credentials) {
    const res = await api("/auth/login", {
      method: "POST",
      body: JSON.stringify(credentials),
    });
    setAuthState({
      loading: false,
      hasAccount: true,
      authenticated: true,
      user: res.user,
    });
    await checkHealthAndBooks();
    setView("library");
  }

  async function handleSetupAccount(payload) {
    const res = await api("/auth/setup", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setAuthState({
      loading: false,
      hasAccount: true,
      authenticated: true,
      user: res.user,
    });
    showToast("Đã tạo tài khoản cục bộ.");
  }

  async function handleLogout() {
    if (!confirmLeaveDirty()) return;
    try {
      await api("/auth/logout", { method: "POST" });
    } catch {
      // Clear local auth state regardless
    }
    setAuthState((prev) => ({
      ...prev,
      authenticated: false,
      user: null,
    }));
    setBooks([]);
    setChapters([]);
    setSelectedBookId("");
    setSelectedChapterId("");
  }

  async function handleUpdateDisplayName(displayName) {
    const user = await api("/auth/me", {
      method: "PATCH",
      body: JSON.stringify({ display_name: displayName }),
    });
    setAuthState((prev) => ({ ...prev, user }));
    updatePreferences({ displayName: user.display_name });
  }

  async function handleChangePassword(payload) {
    await api("/auth/password", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async function handleUploadAvatar(dataUrl) {
    const user = await api("/auth/avatar", {
      method: "PUT",
      body: JSON.stringify({ data_url: dataUrl }),
    });
    const bust = `t=${Date.now()}`;
    setAuthState((prev) => ({
      ...prev,
      user: {
        ...user,
        avatar_url: user.avatar_url ? `${user.avatar_url}?${bust}` : null,
      },
    }));
  }

  async function handleDeleteAvatar() {
    await api("/auth/avatar", { method: "DELETE" });
    setAuthState((prev) => ({
      ...prev,
      user: prev.user
        ? { ...prev.user, has_avatar: false, avatar_url: null }
        : null,
    }));
  }

  const loadVersionList = useCallback(async (bookId, chapterId) => {
    if (!bookId || !chapterId) return;
    setLoadingVersions(true);
    try {
      const list = await api(
        `/books/${bookId}/chapters/${chapterId}/versions`,
      );
      if (
        selectedBookIdRef.current === String(bookId) &&
        selectedChapterIdRef.current === String(chapterId)
      ) {
        setVersionsList(list);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingVersions(false);
    }
  }, []);

  function handleOpenHistory() {
    if (!selectedBookId || !selectedChapter) return;
    setHistoryOpen(true);
    setSelectedVersion(null);
    loadVersionList(selectedBookId, selectedChapter.id);
  }

  async function handleSelectVersion(versionId) {
    if (!selectedBookId || !selectedChapter) return;
    setLoadingVersionDetail(true);
    try {
      const detail = await api(
        `/books/${selectedBookId}/chapters/${selectedChapter.id}/versions/${versionId}`,
      );
      setSelectedVersion(detail);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingVersionDetail(false);
    }
  }

  async function handleRestoreVersion(versionObj) {
    if (!selectedBookId || !selectedChapter || !versionObj || translating) return;
    const msg = translationDirty
      ? "Bản nháp hiện tại có thay đổi chưa lưu. Khôi phục phiên bản cũ sẽ thay thế toàn bộ nội dung hiện tại. Tiếp tục?"
      : "Khôi phục phiên bản này làm bản dịch hiện tại?";
    if (!window.confirm(msg)) return;
    setRestoringVersion(true);
    setError("");
    try {
      const updated = await api(
        `/books/${selectedBookId}/chapters/${selectedChapter.id}/versions/${versionObj.id}/restore`,
        {
          method: "POST",
          body: JSON.stringify({
            expected_text_version: selectedChapter.text_version ?? 0,
          }),
        },
      );
      const nextChapters = chapters.map((c) =>
        c.id === updated.id ? updated : c,
      );
      setChapters(nextChapters);
      setTranslationDraft(updated.translated_text ?? "");
      setVersionConflict(null);
      setLastAutoSavedAt(null);
      syncBookSummaryFromChapters(selectedBookId, nextChapters, updated.updated_at);
      loadBookConsistency(selectedBookId);
      loadLibraryConsistency();
      loadVersionList(selectedBookId, selectedChapter.id);
      setSelectedVersion(null);
      showToast("Đã khôi phục phiên bản bản dịch.");
    } catch (err) {
      if (err.status === 409) {
        setVersionConflict(err.message);
      } else {
        setError(err.message);
      }
    } finally {
      setRestoringVersion(false);
    }
  }

  async function handleReloadLatestChapter() {
    if (!selectedBookId || !selectedChapter) return;
    const refreshed = await loadChapters(selectedBookId, selectedChapter.id);
    if (refreshed) {
      const latest = refreshed.find((c) => c.id === selectedChapter.id);
      if (latest) {
        setTranslationDraft(latest.translated_text ?? "");
      }
    }
    setVersionConflict(null);
    setLastAutoSavedAt(null);
    loadBookConsistency(selectedBookId);
    showToast("Đã tải lại bản dịch mới nhất.");
  }

  async function handleSaveTranslation({ forceOverwrite = false } = {}) {
    if (
      !selectedBookId ||
      !selectedChapter ||
      (!translationDirty && !forceOverwrite) ||
      savingTranslation
    ) {
      return;
    }
    window.clearTimeout(autoSaveTimerRef.current);
    setSavingTranslation(true);
    setError("");
    const reqBookId = selectedBookId;
    const reqChapterId = selectedChapter.id;
    try {
      const bodyPayload = {
        translated_text: translationDraft,
        autosave: false,
      };
      if (!forceOverwrite) {
        bodyPayload.expected_text_version = selectedChapter.text_version ?? 0;
      }
      const updated = await api(
        `/books/${reqBookId}/chapters/${reqChapterId}/translation`,
        {
          method: "PATCH",
          body: JSON.stringify(bodyPayload),
        },
      );
      const nextChapters = chapters.map((c) =>
        c.id === updated.id ? updated : c,
      );
      setChapters(nextChapters);
      syncBookSummaryFromChapters(reqBookId, nextChapters, updated.updated_at);
      setTranslationDraft(updated.translated_text);
      setVersionConflict(null);
      setLastAutoSavedAt(null);
      loadBookConsistency(reqBookId);
      loadLibraryConsistency();
      if (historyOpenRef.current) {
        loadVersionList(reqBookId, reqChapterId);
      }
      showToast(forceOverwrite ? "Đã ghi đè bằng bản của bạn." : "Đã lưu bản dịch.");
    } catch (err) {
      if (err.status === 409) {
        setVersionConflict(err.message);
      } else {
        setError(err.message);
      }
    } finally {
      setSavingTranslation(false);
    }
  }

  // Debounced auto-save (2500ms) with optimistic concurrency check
  useEffect(() => {
    window.clearTimeout(autoSaveTimerRef.current);
    if (
      preferences.autoSave === false ||
      !selectedBookId ||
      !selectedChapter ||
      selectedChapter.translated_text == null ||
      !translationDirty ||
      translating ||
      liveTranslation ||
      savingTranslation ||
      versionConflict ||
      view !== "editor"
    ) {
      return undefined;
    }

    const reqBookId = selectedBookId;
    const reqChapterId = selectedChapter.id;
    const reqText = translationDraft;
    const reqVersion = selectedChapter.text_version ?? 0;

    autoSaveTimerRef.current = window.setTimeout(async () => {
      if (
        selectedBookIdRef.current !== reqBookId ||
        selectedChapterIdRef.current !== String(reqChapterId)
      ) {
        return;
      }
      setAutoSaving(true);
      try {
        const updated = await api(
          `/books/${reqBookId}/chapters/${reqChapterId}/translation`,
          {
            method: "PATCH",
            body: JSON.stringify({
              translated_text: reqText,
              autosave: true,
              expected_text_version: reqVersion,
            }),
          },
        );
        if (
          selectedBookIdRef.current !== reqBookId ||
          selectedChapterIdRef.current !== String(reqChapterId)
        ) {
          return;
        }
        // Update chapter row metadata/baseline WITHOUT resetting user's live draft
        setChapters((prev) =>
          prev.map((c) => (c.id === updated.id ? updated : c)),
        );
        setLastAutoSavedAt(updated.updated_at || new Date().toISOString().replace("T", " ").slice(0, 19));
        loadBookConsistency(reqBookId);
        if (historyOpenRef.current) {
          loadVersionList(reqBookId, reqChapterId);
        }
      } catch (err) {
        if (
          selectedBookIdRef.current === reqBookId &&
          selectedChapterIdRef.current === String(reqChapterId)
        ) {
          if (err.status === 409) {
            setVersionConflict(err.message);
          }
        }
      } finally {
        setAutoSaving(false);
      }
    }, 2500);

    return () => window.clearTimeout(autoSaveTimerRef.current);
  }, [
    preferences.autoSave,
    selectedBookId,
    selectedChapter?.id,
    selectedChapter?.text_version,
    selectedChapter?.translated_text,
    translationDraft,
    translationDirty,
    translating,
    liveTranslation,
    savingTranslation,
    versionConflict,
    view,
    loadBookConsistency,
    loadVersionList,
  ]);

  async function handleTranslateChapter() {
    if (
      !selectedBookId ||
      !selectedChapter ||
      translating ||
      controllerRef.current
    ) {
      return;
    }
    const reqBookId = selectedBookId;
    const reqChapterId = String(selectedChapter.id);
    const controller = new AbortController();
    controllerRef.current = controller;
    setTranslating(true);
    setLiveTranslation("");
    setStreamStatus("Đang kết nối mô hình dịch…");
    setPerformance(null);
    setGlossaryChangedSinceTranslate(false);
    setError("");

    try {
      const response = await fetch(
        `${API_BASE}/books/${reqBookId}/chapters/${reqChapterId}/translate/stream`,
        { method: "POST", signal: controller.signal, credentials: "include" },
      );
      if (response.status === 401 && unauthorizedHandler) {
        unauthorizedHandler();
      }
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        throw new Error(body?.detail ?? `Không thể dịch (${response.status})`);
      }
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let completed = false;
      let completedUpdatedAt = null;

      const handleEvent = (block) => {
        if (controller.signal.aborted) return;
        let eventName = "message";
        const data = [];
        for (const line of block.split(/\r?\n/)) {
          if (line.startsWith("event:")) eventName = line.slice(6).trim();
          if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
        }
        if (!data.length) return;
        const payload = JSON.parse(data.join("\n"));
        if (eventName === "delta") {
          setLiveTranslation((curr) => curr + payload.text);
          setStreamStatus("Đang dịch theo ngữ cảnh…");
        } else if (eventName === "completed") {
          setChapters((prev) =>
            prev.map((c) =>
              c.id === payload.chapter.id
                ? {
                    ...c,
                    ...payload.chapter,
                    source_text: c.source_text,
                    context_notes: c.context_notes,
                  }
                : c,
            ),
          );
          setPerformance(payload.metrics);
          setTranslationDraft(payload.chapter.translated_text ?? "");
          setLiveTranslation("");
          setStreamStatus("");
          completedUpdatedAt = payload.chapter.updated_at;
          completed = true;
        } else if (eventName === "error") {
          throw new Error(
            payload.message ?? "Mô hình không hoàn tất bản dịch.",
          );
        }
      };

      while (true) {
        const { done, value } = await reader.read();
        buffer += decoder.decode(value, { stream: !done });
        let boundary = buffer.match(/\r?\n\r?\n/);
        while (boundary) {
          handleEvent(buffer.slice(0, boundary.index));
          buffer = buffer.slice(boundary.index + boundary[0].length);
          boundary = buffer.match(/\r?\n\r?\n/);
        }
        if (done) break;
      }
      if (buffer.trim()) handleEvent(buffer);
      if (completed) {
        const refreshed = await loadChapters(reqBookId, reqChapterId);
        if (refreshed) {
          syncBookSummaryFromChapters(reqBookId, refreshed, completedUpdatedAt);
        }
        setVersionConflict(null);
        setLastAutoSavedAt(null);
        loadBookConsistency(reqBookId);
        loadLibraryConsistency();
        if (historyOpenRef.current) {
          loadVersionList(reqBookId, reqChapterId);
        }
        showToast("Đã hoàn tất bản dịch.");
      }
    } catch (err) {
      setLiveTranslation("");
      if (controller.signal.aborted) {
        setStreamStatus("Đã hủy dịch.");
      } else {
        setError(err.message);
        setStreamStatus("");
      }
    } finally {
      if (controllerRef.current === controller) {
        controllerRef.current = null;
        setTranslating(false);
      }
    }
  }

  const activeMetrics = performance ?? readMetrics(selectedChapter);
  const recentBooks = books.slice(0, 4);
  const activeDisplayName =
    authState.hasAccount && authState.authenticated && authState.user?.display_name
      ? authState.user.display_name
      : preferences.displayName;
  const activeAvatarUrl =
    authState.hasAccount && authState.authenticated && authState.user?.avatar_url
      ? `${API_BASE}${authState.user.avatar_url}`
      : null;
  const chapterConsistency = useMemo(() => {
    if (!selectedChapter || !bookConsistency?.chapters) return null;
    return (
      bookConsistency.chapters.find((c) => c.chapter_id === selectedChapter.id) ??
      null
    );
  }, [selectedChapter?.id, bookConsistency]);

  // Fullscreen Landing View
  if (view === "landing") {
    return (
      <>
        <LandingView
          booksCount={books.length}
          needsLogin={authState.hasAccount && !authState.authenticated}
          onOpenLibrary={() => navigateTo("library")}
          onOpenReaderPreview={() => {
            if (books[0]) {
              openProjectInReader(books[0].id, "library");
            } else {
              navigateTo("new");
            }
          }}
          onStartNew={() => navigateTo("new")}
          runtimeModel={runtimeModel}
        />
        {toast && (
          <div className="nt-toast" role="status" aria-live="polite">
            <Icon name="check" size={14} /> {toast}
          </div>
        )}
      </>
    );
  }

  // Auth gate when a local account exists and user is not logged in
  if (!authState.loading && authState.hasAccount && !authState.authenticated) {
    return <LoginView onLogin={handleLogin} runtimeModel={runtimeModel} />;
  }

  // Fullscreen Distraction-Free Reader View
  if (view === "reader") {
    return (
      <>
        <ReaderView
          book={selectedBook}
          chapter={selectedChapter}
          chapterIndex={selectedChapterIndex}
          chapters={chapters}
          exportUrl={exportUrl}
          onExitReader={() => navigateTo(readerReturnView || "library")}
          onOpenEditor={() => navigateTo("editor")}
          onSelectChapter={(chId) => setSelectedChapterId(String(chId))}
          onUpdatePreferences={updatePreferences}
          preferences={preferences}
        />
        {toast && (
          <div className="nt-toast" role="status" aria-live="polite">
            <Icon name="check" size={14} /> {toast}
          </div>
        )}
      </>
    );
  }

  // Main Workspace Shell (Library, New Project, Editor, Context Vault, Settings)
  return (
    <div className="nt-workspace-shell">
      <header className="nt-topbar">
        <div className="nt-topbar-brand-col">
          <button
            className="nt-wordmark"
            onClick={() => navigateTo("landing")}
            title="Về trang giới thiệu"
            translate="no"
            type="button"
          >
            <span className="nt-wordmark-dark">trans</span>
            <span className="nt-wordmark-accent">weave.</span>
          </button>
        </div>

        <div className="nt-topbar-main">
          <span className="nt-topbar-label">Không gian làm việc</span>

          <div className="nt-topbar-right">
            <button
              className="nt-model-chip"
              onClick={() => navigateTo("settings")}
              title={`Trạng thái: ${healthStatus} · ${runtimeProvider}`}
              type="button"
            >
              <span
                className={`nt-dot ${healthStatus === "ok" ? "ok" : "err"}`}
              />
              <span translate="no">{runtimeModel}</span>
            </button>

            <button
              aria-label="Cài đặt hồ sơ"
              className="nt-avatar-btn"
              onClick={() => navigateTo("settings")}
              title={activeDisplayName}
              type="button"
            >
              {activeAvatarUrl ? (
                <img
                  alt={activeDisplayName}
                  className="nt-topbar-avatar-img"
                  src={activeAvatarUrl}
                />
              ) : (
                userInitials(activeDisplayName)
              )}
            </button>
          </div>
        </div>
      </header>

      <div className="nt-workspace-body">
        <aside className="nt-sidebar" aria-label="Điều hướng không gian làm việc">
          <div className="nt-side-section">
            <span className="nt-side-kicker">WORKSPACE</span>
            <nav className="nt-side-nav">
              <button
                className={`nt-side-link ${
                  view === "library" || view === "editor" ? "active" : ""
                }`}
                onClick={() => navigateTo("library")}
                type="button"
              >
                <Icon name="bookshelf" size={16} />
                <span>Tủ sách</span>
              </button>

              <button
                className={`nt-side-link ${view === "new" ? "active" : ""}`}
                onClick={() => navigateTo("new")}
                type="button"
              >
                <Icon name="plus" size={16} />
                <span>Bản dịch mới</span>
              </button>

              <button
                className={`nt-side-link ${view === "context" ? "active" : ""}`}
                onClick={() => navigateTo("context")}
                type="button"
              >
                <Icon name="sparkles" size={16} />
                <span>Tủ ngữ cảnh</span>
              </button>

              <button
                className={`nt-side-link ${view === "settings" ? "active" : ""}`}
                onClick={() => navigateTo("settings")}
                type="button"
              >
                <Icon name="settings" size={16} />
                <span>Cài đặt</span>
              </button>
            </nav>
          </div>

          <div className="nt-side-divider" />

          <div className="nt-side-section">
            <span className="nt-side-kicker">GẦN ĐÂY</span>
            {recentBooks.length ? (
              <div className="nt-recent-list">
                {recentBooks.map((book) => {
                  const pct = bookProgress(book);
                  const isCurrent =
                    String(book.id) === selectedBookId &&
                    (view === "editor" || view === "context");
                  return (
                    <button
                      className={`nt-recent-item ${isCurrent ? "current" : ""}`}
                      key={book.id}
                      onClick={() => openProjectInEditor(book.id)}
                      type="button"
                    >
                      <strong>{book.title}</strong>
                      <span>
                        {book.chapter_count > 0
                          ? `Chương ${book.completed_chapter_count || 1} · ${pct}%`
                          : "Chưa có chương"}
                      </span>
                    </button>
                  );
                })}
              </div>
            ) : (
              <p className="nt-side-empty">Chưa có dự án nào.</p>
            )}
          </div>
        </aside>

        <main className="nt-canvas">
          {error && (
            <div className="nt-alert" role="alert">
              <span>{error}</span>
              <button onClick={() => setError("")} type="button">
                Đóng
              </button>
            </div>
          )}

          {view === "library" && (
            <LibraryView
              apiBase={API_BASE}
              books={books}
              displayName={activeDisplayName}
              exportUrl={exportUrl}
              libraryConsistency={libraryConsistency}
              loadingBooks={loadingBooks}
              onAddChapterToBook={openAddChapterForBook}
              onCreateNew={() => navigateTo("new")}
              onDeleteBook={handleDeleteBook}
              onDeleteBookCover={handleDeleteBookCover}
              onOpenContext={openProjectInContext}
              onOpenProject={openProjectInEditor}
              onOpenReader={(bookId) => openProjectInReader(bookId, "library")}
              onUpdateBook={handleUpdateBook}
              onUploadBookCover={handleUploadBookCover}
            />
          )}

          {view === "new" && (
            <NewProjectView
              books={books}
              creating={creating}
              defaultGenre={preferences.defaultGenre}
              initialTargetBookId={newProjectTargetBookId}
              onBackToLibrary={() => navigateTo("library")}
              onSubmitNewProject={handleSubmitNewProject}
            />
          )}

          {view === "editor" && (
            <>
              <EditorView
                activeMetrics={activeMetrics}
                autoSaving={autoSaving}
                book={selectedBook}
                chapter={selectedChapter}
                chapterConsistency={chapterConsistency}
                chapterContextDraft={chapterContextDraft}
                chapterIndex={selectedChapterIndex}
                chapters={chapters}
                exportUrl={exportUrl}
                extractingContext={extractingContext}
                glossaryChangedSinceTranslate={glossaryChangedSinceTranslate}
                lastAutoSavedAt={lastAutoSavedAt}
                liveTranslation={liveTranslation}
                onAddChapter={() =>
                  selectedBook && openAddChapterForBook(selectedBook.id)
                }
                onBackToLibrary={() => navigateTo("library")}
                onCancelTranslate={() => {
                  setLiveTranslation("");
                  controllerRef.current?.abort();
                }}
                onChapterContextDraftChange={setChapterContextDraft}
                onDeleteChapter={handleDeleteChapter}
                onExtractContext={(ch) =>
                  extractSingleChapterContext(selectedBookId, ch)
                }
                onOpenContextVault={() => navigateTo("context")}
                onOpenHistory={handleOpenHistory}
                onOpenReader={() => {
                  if (selectedBook) openProjectInReader(selectedBook.id, "editor");
                }}
                onOverwriteConflict={() =>
                  handleSaveTranslation({ forceOverwrite: true })
                }
                onReloadLatestChapter={handleReloadLatestChapter}
                onSaveChapterNotes={handleSaveChapterNotes}
                onSaveTranslation={() => handleSaveTranslation()}
                onSelectChapter={(chId) => {
                  if (confirmLeaveDirty()) setSelectedChapterId(String(chId));
                }}
                onTranslateChapter={handleTranslateChapter}
                onTranslationDraftChange={setTranslationDraft}
                parsedGlossary={parsedGlossary}
                savingChapterContext={savingChapterContext}
                savingTranslation={savingTranslation}
                streamStatus={streamStatus}
                translating={translating}
                translationDirty={translationDirty}
                translationDraft={translationDraft}
                versionConflict={versionConflict}
              />
              <VersionHistoryDrawer
                chapter={selectedChapter}
                loading={loadingVersions}
                loadingDetail={loadingVersionDetail}
                onClose={() => setHistoryOpen(false)}
                onRefresh={() =>
                  selectedBookId &&
                  selectedChapter &&
                  loadVersionList(selectedBookId, selectedChapter.id)
                }
                onRestoreVersion={handleRestoreVersion}
                onSelectVersion={handleSelectVersion}
                open={historyOpen}
                restoring={restoringVersion}
                selectedVersion={selectedVersion}
                translating={translating}
                versions={versionsList}
              />
            </>
          )}

          {view === "context" && (
            <ContextVaultView
              book={selectedBook}
              books={books}
              chapters={chapters}
              contextExtraction={contextExtraction}
              extractionApplyScope={extractionApplyScope}
              extractionDuplicates={extractionDuplicates}
              extractionMeta={extractionMeta}
              extractionScopeChapterId={extractionScopeChapterId}
              extraNotesDraft={extraNotesDraft}
              extractingContext={extractingContext}
              onAddCharacter={handleAddCharacter}
              onAddExtractionTerm={handleAddExtractionTerm}
              onAddPronoun={handleAddPronoun}
              onAddTerm={handleAddTerm}
              onApplyExtracted={handleApplyExtracted}
              onCancelScan={handleCancelScan}
              onDismissExtracted={() => {
                setContextExtraction(null);
                setExtractionMeta(null);
                setExtractionDuplicates({});
              }}
              onExtractionApplyScopeChange={setExtractionApplyScope}
              onExtraNotesChange={setExtraNotesDraft}
              onGoToNewProject={() => navigateTo("new")}
              onRemoveRow={handleRemoveGlossaryRow}
              onSaveChapterContextById={handleSaveChapterContextById}
              onSaveExtraNotes={handleSaveExtraNotes}
              onScanFullBook={handleScanFullBook}
              onSelectBook={(bookId) => {
                setSelectedBookId(String(bookId));
                setSelectedChapterId("");
              }}
              onSetExtractionSectionAll={handleSetExtractionSectionAll}
              onToggleExtractionItem={(key, idx) =>
                setSelectedExtractionItems((prev) => ({
                  ...prev,
                  [key]: prev[key].map((v, i) => (i === idx ? !v : v)),
                }))
              }
              onUpdateCharacter={handleUpdateCharacter}
              onUpdateExtractionTerm={handleUpdateExtractionTerm}
              onUpdateExtractionTermCategory={handleUpdateExtractionTermCategory}
              onUpdatePronoun={handleUpdatePronoun}
              onUpdateTerm={handleUpdateTerm}
              onUpdateTermCategory={handleUpdateTermCategory}
              onUpsertBookPronoun={handleUpsertBookPronoun}
              onUpsertChapterPronoun={handleUpsertChapterPronoun}
              parsedGlossary={parsedGlossary}
              savedBookContextNotes={savedBookContextNotes}
              savingGlossary={savingGlossary}
              scanProgress={scanProgress}
              selectedExtractionItems={selectedExtractionItems}
            />
          )}

          {view === "settings" && (
            <SettingsView
              apiBase={API_BASE}
              authState={authState}
              healthStatus={healthStatus}
              onChangePassword={handleChangePassword}
              onDeleteAvatar={handleDeleteAvatar}
              onLogout={handleLogout}
              onRecheckHealth={checkHealthAndBooks}
              onSetupAccount={handleSetupAccount}
              onUpdateDisplayName={handleUpdateDisplayName}
              onUpdatePreferences={updatePreferences}
              onUploadAvatar={handleUploadAvatar}
              preferences={preferences}
              runtimeModel={runtimeModel}
              runtimeProvider={runtimeProvider}
            />
          )}
        </main>
      </div>

      {toast && (
        <div className="nt-toast" role="status" aria-live="polite">
          <Icon name="check" size={14} /> {toast}
        </div>
      )}
    </div>
  );
}

export default App;
