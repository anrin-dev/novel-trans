export const CONTEXT_LIMIT = 20_000;

export const BOOK_GENRES = [
  { value: "classic_fantasy", label: "Kỳ ảo cổ điển" },
  { value: "modern_scifi", label: "Khoa huyễn hiện đại" },
  { value: "xianxia", label: "Tiên hiệp" },
  { value: "fantasy_scifi", label: "Fantasy / Sci-fi" },
  { value: "modern", label: "Hiện đại" },
  { value: "general", label: "Chung" },
];

export const GENRE_LABELS = Object.fromEntries(
  BOOK_GENRES.map((g) => [g.value, g.label]),
);

export const EXTRACTION_FIELDS = [
  { key: "characters", label: "Nhân vật", targetSection: "characters" },
  { key: "pronouns", label: "Xưng hô", targetSection: "pronouns" },
  { key: "glossary", label: "Thuật ngữ", targetSection: "terminology" },
  { key: "relationships", label: "Quan hệ", targetSection: "extra" },
];

export const TERM_CATEGORIES = [
  { value: "dia_danh", label: "Địa danh", cls: "nt-cat-place" },
  { value: "to_chuc", label: "Tổ chức", cls: "nt-cat-org" },
  { value: "vat_pham", label: "Vật phẩm", cls: "nt-cat-item" },
  { value: "ky_nang", label: "Kỹ năng", cls: "nt-cat-skill" },
  { value: "danh_hieu", label: "Danh hiệu", cls: "nt-cat-title" },
  { value: "khac", label: "Khác", cls: "nt-cat-other" },
];

export const TERM_CATEGORY_MAP = Object.fromEntries(
  TERM_CATEGORIES.map((c) => [c.value, c]),
);

const _CATEGORY_ALIASES = {
  dia_danh: "dia_danh",
  place: "dia_danh",
  location: "dia_danh",
  geo: "dia_danh",
  to_chuc: "to_chuc",
  org: "to_chuc",
  organization: "to_chuc",
  faction: "to_chuc",
  vat_pham: "vat_pham",
  item: "vat_pham",
  artifact: "vat_pham",
  weapon: "vat_pham",
  ky_nang: "ky_nang",
  skill: "ky_nang",
  spell: "ky_nang",
  magic: "ky_nang",
  technique: "ky_nang",
  danh_hieu: "danh_hieu",
  title: "danh_hieu",
  rank: "danh_hieu",
  role: "danh_hieu",
  khac: "khac",
  other: "khac",
};

export function normalizeTermCategory(rawCat) {
  if (!rawCat) return "khac";
  const key = String(rawCat)
    .trim()
    .toLowerCase()
    .replace(/[\s-]+/g, "_");
  return _CATEGORY_ALIASES[key] ?? "khac";
}

export function parseTermLine(line) {
  let cleaned = String(line ?? "").replace(/^[-*•]\s*/, "").trim();
  let category = "khac";
  const catMatch = cleaned.match(/^\[([A-Za-z0-9_\s-]+)\]\s*(.*)$/);
  if (catMatch) {
    category = normalizeTermCategory(catMatch[1]);
    cleaned = catMatch[2].trim();
  }
  const eq = cleaned.indexOf("=");
  if (eq > 0) {
    return {
      raw: cleaned.slice(0, eq).trim(),
      translated: cleaned.slice(eq + 1).trim(),
      category,
    };
  }
  const colon = cleaned.indexOf(":");
  if (colon > 0 && colon < 40) {
    return {
      raw: cleaned.slice(0, colon).trim(),
      translated: cleaned.slice(colon + 1).trim(),
      category,
    };
  }
  return { raw: cleaned, translated: "", category };
}

export function formatExtractorBadge(extractor, elapsedMs) {
  if (!extractor) return "";
  let label = extractor;
  if (extractor.startsWith("gemini:")) {
    const model = extractor.slice("gemini:".length).trim();
    label = model
      ? model
          .split("-")
          .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
          .join(" ")
      : "Gemini Flash";
  } else if (extractor.startsWith("local:")) {
    const model = extractor.slice("local:".length).replace(/\s*\(fallback\)/, "");
    label = extractor.includes("fallback")
      ? `Ollama cục bộ (${model}, dự phòng)`
      : `Ollama cục bộ (${model})`;
  }
  if (Number.isFinite(elapsedMs)) {
    return `${label} · ${(elapsedMs / 1000).toFixed(1)}s`;
  }
  return label;
}

export function readMetrics(chapter) {
  if (!chapter) return null;
  const metrics = {
    eval_count: chapter.eval_count,
    eval_duration: chapter.eval_duration,
    total_duration: chapter.total_duration,
  };
  if (!Object.values(metrics).some(Number.isFinite)) return null;
  if (
    Number.isFinite(metrics.eval_count) &&
    Number.isFinite(metrics.eval_duration) &&
    metrics.eval_duration > 0
  ) {
    metrics.tokens_per_second =
      (metrics.eval_count * 1_000_000_000) / metrics.eval_duration;
  }
  return metrics;
}

export function formatDuration(nanoseconds) {
  if (!Number.isFinite(nanoseconds) || nanoseconds < 0) return null;
  return `${(nanoseconds / 1_000_000_000).toFixed(1)}s`;
}

export function formatUpdatedAt(timestamp) {
  if (!timestamp) return "Mới tạo";
  const date = new Date(`${timestamp.replace(" ", "T")}Z`);
  if (Number.isNaN(date.getTime())) return timestamp;
  return new Intl.DateTimeFormat("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

export function formatRelativeTime(timestamp) {
  if (!timestamp) return "Mới tạo";
  const date = new Date(`${timestamp.replace(" ", "T")}Z`);
  if (Number.isNaN(date.getTime())) return timestamp;
  const diffMin = Math.round((Date.now() - date.getTime()) / 60000);
  if (diffMin < 1) return "Vừa xong";
  if (diffMin < 60) return `Cập nhật ${diffMin} phút trước`;
  const diffHour = Math.round(diffMin / 60);
  if (diffHour < 24) return `Cập nhật ${diffHour} giờ trước`;
  const diffDay = Math.round(diffHour / 24);
  if (diffDay < 7) return `Cập nhật ${diffDay} ngày trước`;
  return formatUpdatedAt(timestamp);
}

export function formatTimeOnly(timestamp) {
  if (!timestamp) return "";
  const date = new Date(`${timestamp.replace(" ", "T")}Z`);
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat("vi-VN", {
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

export function countWords(text) {
  if (!text || !text.trim()) return 0;
  return text.trim().split(/\s+/).filter(Boolean).length;
}

export function estimateReadMinutes(text) {
  const words = countWords(text);
  if (!words) return 1;
  return Math.max(1, Math.round(words / 220));
}

export function bookProgress(book) {
  const total = Number(book?.chapter_count) || 0;
  const completed = Number(book?.completed_chapter_count) || 0;
  if (!total) return 0;
  return Math.min(100, Math.round((completed / total) * 100));
}

export function bookTranslationStatus(chapterList) {
  if (!chapterList.length) return "empty";
  const completed = chapterList.filter(
    (c) => c.translation_status === "completed",
  ).length;
  if (completed === chapterList.length) return "completed";
  return completed ? "in_progress" : "untranslated";
}

export function greetingByHour() {
  const h = new Date().getHours();
  if (h < 12) return "Chào buổi sáng";
  if (h < 18) return "Chào buổi chiều";
  return "Chào buổi tối";
}

export function userInitials(name) {
  const parts = String(name || "NT")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (!parts.length) return "NT";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function pushCharacter(list, line) {
  const cleaned = line.replace(/^[-*•]\s*/, "").trim();
  if (!cleaned) return;
  const m = cleaned.match(/^([^(]+?)\s*\(([^)]+)\)\s*$/);
  if (m) {
    const parts = m[2].split(",").map((s) => s.trim());
    list.push({
      id: `${Date.now()}-${Math.random()}`,
      name: m[1].trim(),
      gender: parts[0] || "",
      detail: parts.slice(1).join(", ").replace(/^["“]|["”]$/g, ""),
      raw: cleaned,
    });
  } else {
    list.push({
      id: `${Date.now()}-${Math.random()}`,
      name: cleaned,
      gender: "",
      detail: "",
      raw: cleaned,
    });
  }
}

export function pushPronoun(list, line) {
  const cleaned = line.replace(/^[-*•]\s*/, "").trim();
  if (!cleaned) return;
  for (const part of cleaned
    .split(";")
    .map((s) => s.trim())
    .filter(Boolean)) {
    const m = part.match(/^([^>=]+?)>([^=]+?)\s*=\s*(.+)$/);
    if (m) {
      list.push({
        id: `${Date.now()}-${Math.random()}`,
        speaker: m[1].trim(),
        listener: m[2].trim(),
        forms: m[3].trim(),
      });
    } else {
      list.push({
        id: `${Date.now()}-${Math.random()}`,
        speaker: "",
        listener: "",
        forms: part,
      });
    }
  }
}

export function pushTerm(list, line) {
  const parsed = parseTermLine(line);
  if (!parsed.raw) return;
  list.push({
    id: `${Date.now()}-${Math.random()}`,
    raw: parsed.raw,
    translated: parsed.translated,
    category: parsed.category,
  });
}

export function parseStructuredContext(rawText) {
  const result = {
    characters: [],
    pronouns: [],
    terminology: [],
    extra: [],
  };
  if (!rawText || !rawText.trim()) return result;

  let section = "extra";
  for (const rawLine of rawText.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line) continue;
    const header = line.match(/^([A-Za-z]+)\s*:\s*(.*)$/);
    if (header) {
      const key = header[1].toLowerCase();
      const rest = header[2].trim();
      if (key === "characters") {
        section = "characters";
        if (rest) pushCharacter(result.characters, rest);
        continue;
      }
      if (key === "pronouns" || key === "address") {
        section = "pronouns";
        if (rest) pushPronoun(result.pronouns, rest);
        continue;
      }
      if (key === "terminology" || key === "terms") {
        section = "terminology";
        if (rest) pushTerm(result.terminology, rest);
        continue;
      }
      if (key === "relationships" || key === "gender" || key === "other") {
        section = "extra";
        result.extra.push(line);
        continue;
      }
    }
    if (section === "characters") {
      pushCharacter(result.characters, line);
    } else if (section === "pronouns") {
      pushPronoun(result.pronouns, line);
    } else if (section === "terminology") {
      pushTerm(result.terminology, line);
    } else {
      result.extra.push(line);
    }
  }
  return result;
}

export function serializeStructuredContext(data) {
  const blocks = [];
  if (data.characters.length) {
    const lines = data.characters.map((c) => {
      if (c.gender || c.detail) {
        const cleanDetail = String(c.detail ?? "").replace(/^["“]|["”]$/g, "").trim();
        const inner = [c.gender, cleanDetail].filter(Boolean).join(", ");
        return `${c.name} (${inner})`;
      }
      return c.name;
    });
    blocks.push(`Characters:\n${lines.join("\n")}`);
  }
  if (data.pronouns.length) {
    const lines = data.pronouns.map((p) =>
      p.speaker && p.listener
        ? `${p.speaker}>${p.listener} = ${p.forms}`
        : p.forms,
    );
    blocks.push(`Pronouns:\n${lines.join("\n")}`);
  }
  if (data.terminology.length) {
    const lines = data.terminology.map((t) => {
      const catPrefix =
        t.category && t.category !== "khac" ? `[${t.category}] ` : "";
      return t.translated
        ? `${catPrefix}${t.raw} = ${t.translated}`
        : `${catPrefix}${t.raw}`;
    });
    blocks.push(`Terminology:\n${lines.join("\n")}`);
  }
  const extraText = data.extra.join("\n").trim();
  if (extraText) {
    blocks.push(extraText);
  }
  return blocks.join("\n\n");
}

/* Find glossary terms, characters, and pronouns referenced in a given English text snippet */
export function findContextMatches(text, parsedGlossary) {
  if (!text || !parsedGlossary) {
    return { terms: [], characters: [], pronouns: [] };
  }
  const lower = text.toLowerCase();
  const terms = parsedGlossary.terminology.filter(
    (t) => t.raw && lower.includes(t.raw.toLowerCase()),
  );
  const characters = parsedGlossary.characters.filter(
    (c) => c.name && lower.includes(c.name.toLowerCase()),
  );
  const pronouns = parsedGlossary.pronouns.filter(
    (p) =>
      (p.speaker && lower.includes(p.speaker.toLowerCase())) ||
      (p.listener && lower.includes(p.listener.toLowerCase())),
  );
  return { terms, characters, pronouns };
}

/* Auto-split uploaded .txt content into chapters when headings like "Chapter 1" exist */
export function splitTextIntoChapters(rawText, fallbackTitle = "Chapter 1") {
  const normalized = String(rawText ?? "").replace(/\r\n/g, "\n").trim();
  if (!normalized) return [];

  const headingRegex = /^(?:chapter|chương|prologue|epilogue)\s*(?:\d+|[ivxlcdm]+)?(?:[\s:.\-–—]+.*)?$/gim;
  const matches = [...normalized.matchAll(headingRegex)];
  if (matches.length < 2) {
    return [{ title: fallbackTitle, source_text: normalized }];
  }

  const parts = [];
  for (let i = 0; i < matches.length; i++) {
    const start = matches[i].index;
    const end = i + 1 < matches.length ? matches[i + 1].index : normalized.length;
    const block = normalized.slice(start, end).trim();
    const lines = block.split("\n");
    const title = lines[0].trim().slice(0, 180) || `Chapter ${i + 1}`;
    const body = lines.slice(1).join("\n").trim();
    if (body) {
      parts.push({ title, source_text: body });
    }
  }
  return parts.length ? parts : [{ title: fallbackTitle, source_text: normalized }];
}

export function coverTheme(id) {
  const themes = [
    { bg: "#5B4CE6", orb: "#EF6C57", progress: "#5B4CE6" },
    { bg: "#EF6C57", orb: "#E5DFFA", progress: "#EF6C57" },
    { bg: "#212338", orb: "#EF6C57", progress: "#212338" },
  ];
  return themes[(Number(id) || 0) % themes.length];
}

function escapeRegex(value) {
  return String(value).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function containsWholeName(text, name) {
  if (!text || !name) return false;
  const rx = new RegExp(`(?<![\\p{L}\\p{N}_])${escapeRegex(name)}(?![\\p{L}\\p{N}_])`, "iu");
  return rx.test(text);
}

/**
 * Compute nodes & directed pronoun edges for either the whole book ("all")
 * or a specific chapter (merging book defaults + chronological overrides up to that chapter).
 */
export function buildChapterPronounState(bookGlossary, chapters, selectedChapterId) {
  const nodeMap = new Map();
  const edgeMap = new Map();

  const ensureNode = (name, meta = {}) => {
    const clean = String(name ?? "").trim();
    if (!clean) return;
    const key = clean.toLowerCase();
    if (!nodeMap.has(key)) {
      nodeMap.set(key, {
        key,
        name: clean,
        gender: meta.gender || "",
        detail: meta.detail || "",
        inChapter: true,
      });
    } else if (meta.gender || meta.detail) {
      const existing = nodeMap.get(key);
      nodeMap.set(key, {
        ...existing,
        gender: existing.gender || meta.gender || "",
        detail: existing.detail || meta.detail || "",
      });
    }
  };

  for (const c of bookGlossary?.characters ?? []) {
    ensureNode(c.name, { gender: c.gender, detail: c.detail });
  }
  for (const p of bookGlossary?.pronouns ?? []) {
    if (!p.speaker || !p.listener) continue;
    ensureNode(p.speaker);
    ensureNode(p.listener);
    const edgeKey = `${p.speaker.toLowerCase()}>${p.listener.toLowerCase()}`;
    edgeMap.set(edgeKey, {
      id: p.id || edgeKey,
      key: edgeKey,
      speaker: p.speaker,
      listener: p.listener,
      forms: p.forms,
      isOverride: false,
      overrideChapter: null,
    });
  }

  let targetChapter = null;
  if (selectedChapterId && selectedChapterId !== "all") {
    const sorted = [...(chapters ?? [])].sort(
      (a, b) => (a.chapter_number || 0) - (b.chapter_number || 0),
    );
    const targetIdx = sorted.findIndex((c) => String(c.id) === String(selectedChapterId));
    if (targetIdx >= 0) {
      targetChapter = sorted[targetIdx];
      for (let i = 0; i <= targetIdx; i++) {
        const ch = sorted[i];
        if (!ch.context_notes?.trim()) continue;
        const chParsed = parseStructuredContext(ch.context_notes);
        for (const c of chParsed.characters) {
          ensureNode(c.name, { gender: c.gender, detail: c.detail });
        }
        for (const p of chParsed.pronouns) {
          if (!p.speaker || !p.listener) continue;
          ensureNode(p.speaker);
          ensureNode(p.listener);
          const edgeKey = `${p.speaker.toLowerCase()}>${p.listener.toLowerCase()}`;
          edgeMap.set(edgeKey, {
            id: `${ch.id}-${edgeKey}`,
            key: edgeKey,
            speaker: p.speaker,
            listener: p.listener,
            forms: p.forms,
            isOverride: true,
            overrideChapter: ch.chapter_number,
          });
        }
      }
    }
  }

  const nodes = [...nodeMap.values()].map((node) => ({
    ...node,
    inChapter: targetChapter
      ? containsWholeName(targetChapter.source_text, node.name)
      : true,
  }));

  return {
    nodes,
    edges: [...edgeMap.values()],
    targetChapter,
  };
}

/** Update or insert a Speaker>Listener = forms rule inside a notes text block. */
export function upsertPronounInNotes(rawNotes, speaker, listener, forms) {
  const parsed = parseStructuredContext(rawNotes ?? "");
  const spKey = speaker.trim().toLowerCase();
  const liKey = listener.trim().toLowerCase();
  let updated = false;
  const nextPronouns = parsed.pronouns.map((p) => {
    if (
      p.speaker.trim().toLowerCase() === spKey &&
      p.listener.trim().toLowerCase() === liKey
    ) {
      updated = true;
      return { ...p, forms: forms.trim() };
    }
    return p;
  });
  if (!updated) {
    nextPronouns.push({
      id: `${Date.now()}`,
      speaker: speaker.trim(),
      listener: listener.trim(),
      forms: forms.trim(),
    });
  }
  return serializeStructuredContext({
    ...parsed,
    pronouns: nextPronouns,
  });
}
