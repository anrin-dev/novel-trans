import { useMemo, useState } from "react";
import { Icon } from "./Icons";
import {
  buildChapterPronounState,
  parseStructuredContext,
  userInitials,
} from "../utils/contextParser";

const NODE_COLORS = [
  { fill: "#EFEAFE", stroke: "#5B4CE6", text: "#4334C9" },
  { fill: "#FDECE7", stroke: "#EF6C57", text: "#C84B35" },
  { fill: "#E5F5EC", stroke: "#1C7C4C", text: "#16623C" },
  { fill: "#EAF1FD", stroke: "#3B65C4", text: "#2A4B96" },
  { fill: "#F4F2EB", stroke: "#636270", text: "#3E3D4A" },
];

const SVG_W = 760;
const SVG_H = 440;
const CX = SVG_W / 2;
const CY = SVG_H / 2;
const NODE_R = 28;

export function PronounGraph({
  bookGlossary,
  chapters,
  initialChapterId = "all",
  savingGlossary,
  onUpsertBookPronoun,
  onUpsertChapterPronoun,
  onRequestAddPronoun,
}) {
  const [selectedChapterId, setSelectedChapterId] = useState(
    initialChapterId || "all",
  );
  const [onlyInChapter, setOnlyInChapter] = useState(false);
  const [selectedNodeKey, setSelectedNodeKey] = useState(null);
  const [selectedEdgeKey, setSelectedEdgeKey] = useState(null);

  // Quick edit / add form inside inspector
  const [editSpeaker, setEditSpeaker] = useState("");
  const [editListener, setEditListener] = useState("");
  const [editForms, setEditForms] = useState("");
  const [editingActive, setEditingActive] = useState(false);

  const chapterOverrideCounts = useMemo(() => {
    const counts = {};
    for (const ch of chapters ?? []) {
      const p = parseStructuredContext(ch.context_notes ?? "");
      counts[String(ch.id)] = p.pronouns.filter(
        (item) => item.speaker && item.listener,
      ).length;
    }
    return counts;
  }, [chapters]);

  const graphState = useMemo(
    () => buildChapterPronounState(bookGlossary, chapters, selectedChapterId),
    [bookGlossary, chapters, selectedChapterId],
  );

  const visibleNodes = useMemo(() => {
    if (selectedChapterId !== "all" && onlyInChapter) {
      return graphState.nodes.filter((n) => n.inChapter);
    }
    return graphState.nodes;
  }, [graphState.nodes, selectedChapterId, onlyInChapter]);

  const visibleNodeKeys = useMemo(
    () => new Set(visibleNodes.map((n) => n.key)),
    [visibleNodes],
  );

  const visibleEdges = useMemo(
    () =>
      graphState.edges.filter(
        (e) =>
          visibleNodeKeys.has(e.speaker.toLowerCase()) &&
          visibleNodeKeys.has(e.listener.toLowerCase()),
      ),
    [graphState.edges, visibleNodeKeys],
  );

  // Deterministic circular layout
  const nodePositions = useMemo(() => {
    const map = new Map();
    const count = visibleNodes.length;
    if (count === 0) return map;
    if (count === 1) {
      map.set(visibleNodes[0].key, { x: CX, y: CY });
      return map;
    }
    const radiusX = count <= 3 ? 160 : Math.min(265, 145 + count * 14);
    const radiusY = count <= 3 ? 105 : Math.min(148, 95 + count * 7);
    visibleNodes.forEach((node, idx) => {
      const angle = -Math.PI / 2 + (idx * 2 * Math.PI) / count;
      map.set(node.key, {
        x: CX + radiusX * Math.cos(angle),
        y: CY + radiusY * Math.sin(angle),
      });
    });
    return map;
  }, [visibleNodes]);

  const edgeKeySet = useMemo(
    () => new Set(visibleEdges.map((e) => e.key)),
    [visibleEdges],
  );

  function getEdgeGeometry(edge) {
    const from = nodePositions.get(edge.speaker.toLowerCase());
    const to = nodePositions.get(edge.listener.toLowerCase());
    if (!from || !to) return null;

    const dx = to.x - from.x;
    const dy = to.y - from.y;
    const dist = Math.hypot(dx, dy) || 1;
    const ux = dx / dist;
    const uy = dy / dist;

    // Perpendicular vector
    const nx = -uy;
    const ny = ux;

    const reverseKey = `${edge.listener.toLowerCase()}>${edge.speaker.toLowerCase()}`;
    const isBidirectional = edgeKeySet.has(reverseKey);
    const curveOffset = isBidirectional ? 38 : 0;

    // Control point for quadratic Bezier
    const midX = (from.x + to.x) / 2;
    const midY = (from.y + to.y) / 2;
    const ctrlX = midX + nx * curveOffset;
    const ctrlY = midY + ny * curveOffset;

    // Trim endpoints to stop cleanly at circle edge
    const startDx = ctrlX - from.x;
    const startDy = ctrlY - from.y;
    const startLen = Math.hypot(startDx, startDy) || 1;
    const sx = from.x + (startDx / startLen) * (NODE_R + 3);
    const sy = from.y + (startDy / startLen) * (NODE_R + 3);

    const endDx = to.x - ctrlX;
    const endDy = to.y - ctrlY;
    const endLen = Math.hypot(endDx, endDy) || 1;
    const ex = to.x - (endDx / endLen) * (NODE_R + 7);
    const ey = to.y - (endDy / endLen) * (NODE_R + 7);

    // Quadratic curve midpoint at t=0.5
    const labelX = 0.25 * sx + 0.5 * ctrlX + 0.25 * ex;
    const labelY = 0.25 * sy + 0.5 * ctrlY + 0.25 * ey;

    const d = `M ${sx.toFixed(1)} ${sy.toFixed(1)} Q ${ctrlX.toFixed(1)} ${ctrlY.toFixed(1)} ${ex.toFixed(1)} ${ey.toFixed(1)}`;
    return { d, labelX, labelY };
  }

  function handleSelectEdge(edge) {
    setSelectedEdgeKey(edge.key);
    setSelectedNodeKey(null);
    setEditSpeaker(edge.speaker);
    setEditListener(edge.listener);
    setEditForms(edge.forms);
    setEditingActive(true);
  }

  function handleSelectNode(node) {
    setSelectedEdgeKey(null);
    setEditingActive(false);
    setSelectedNodeKey((curr) => (curr === node.key ? null : node.key));
  }

  function startQuickAddFromNode(speakerName) {
    const firstOther = visibleNodes.find(
      (n) => n.name.toLowerCase() !== speakerName.toLowerCase(),
    );
    setEditSpeaker(speakerName);
    setEditListener(firstOther?.name || "");
    setEditForms("");
    setSelectedEdgeKey(null);
    setEditingActive(true);
  }

  async function saveBookRule(e) {
    if (e?.preventDefault) e.preventDefault();
    if (!editSpeaker.trim() || !editListener.trim() || !editForms.trim()) return;
    await onUpsertBookPronoun(
      editSpeaker.trim(),
      editListener.trim(),
      editForms.trim(),
    );
    setEditingActive(false);
  }

  async function saveChapterOverride() {
    if (
      selectedChapterId === "all" ||
      !editSpeaker.trim() ||
      !editListener.trim() ||
      !editForms.trim()
    ) {
      return;
    }
    await onUpsertChapterPronoun(
      selectedChapterId,
      editSpeaker.trim(),
      editListener.trim(),
      editForms.trim(),
    );
    setEditingActive(false);
  }

  const selectedNode = selectedNodeKey
    ? visibleNodes.find((n) => n.key === selectedNodeKey) ?? null
    : null;
  const outgoingEdges = selectedNode
    ? visibleEdges.filter((e) => e.speaker.toLowerCase() === selectedNode.key)
    : [];
  const incomingEdges = selectedNode
    ? visibleEdges.filter((e) => e.listener.toLowerCase() === selectedNode.key)
    : [];

  return (
    <section className="nt-card nt-graph-card" aria-label="Đồ thị quan hệ nhân xưng">
      <div className="nt-graph-toolbar">
        <div className="nt-graph-scope">
          <button
            className={`nt-filter-pill ${selectedChapterId === "all" ? "active" : ""}`}
            onClick={() => setSelectedChapterId("all")}
            type="button"
          >
            Toàn truyện
          </button>
          {(chapters ?? []).map((ch) => {
            const ovCount = chapterOverrideCounts[String(ch.id)] || 0;
            return (
              <button
                className={`nt-filter-pill ${
                  selectedChapterId === String(ch.id) ? "active" : ""
                }`}
                key={ch.id}
                onClick={() => setSelectedChapterId(String(ch.id))}
                title={ch.title}
                type="button"
              >
                Ch. {ch.chapter_number}
                {ovCount > 0 && (
                  <span className="nt-ov-dot" title={`${ovCount} quy tắc ghi đè`}>
                    {ovCount}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        <div className="nt-graph-controls">
          {selectedChapterId !== "all" && (
            <label className="nt-inline-check">
              <input
                checked={onlyInChapter}
                onChange={(e) => setOnlyInChapter(e.target.checked)}
                type="checkbox"
              />
              <span>Chỉ hiện nhân vật xuất hiện trong chương này</span>
            </label>
          )}
          <div className="nt-graph-legend">
            <span>
              <i className="nt-legend-line default" /> Toàn truyện
            </span>
            <span>
              <i className="nt-legend-line override" /> Ghi đè theo chương
            </span>
          </div>
        </div>
      </div>

      {visibleNodes.length === 0 ? (
        <div className="nt-graph-empty">
          <p>
            {onlyInChapter && selectedChapterId !== "all"
              ? "Không có nhân vật nào trong tủ ngữ cảnh xuất hiện trong chương này."
              : "Chưa có nhân vật hoặc quan hệ xưng hô để vẽ đồ thị."}
          </p>
          <button
            className="nt-btn nt-btn-primary nt-btn-sm"
            onClick={onRequestAddPronoun}
            type="button"
          >
            <Icon name="plus" size={14} /> Thêm quan hệ xưng hô
          </button>
        </div>
      ) : (
        <div className="nt-graph-canvas-wrap">
          <svg
            aria-label="Sơ đồ mũi tên xưng hô giữa các nhân vật"
            className="nt-graph-svg"
            viewBox={`0 0 ${SVG_W} ${SVG_H}`}
          >
            <defs>
              <marker
                id="nt-arrow-default"
                markerHeight="8"
                markerWidth="8"
                orient="auto"
                refX="7"
                refY="4"
                viewBox="0 0 8 8"
              >
                <path d="M 0 0 L 8 4 L 0 8 z" fill="#5B4CE6" />
              </marker>
              <marker
                id="nt-arrow-override"
                markerHeight="8"
                markerWidth="8"
                orient="auto"
                refX="7"
                refY="4"
                viewBox="0 0 8 8"
              >
                <path d="M 0 0 L 8 4 L 0 8 z" fill="#EF6C57" />
              </marker>
            </defs>

            {/* Edges */}
            {visibleEdges.map((edge) => {
              const geom = getEdgeGeometry(edge);
              if (!geom) return null;
              const isConnectedToNode =
                !selectedNodeKey ||
                edge.speaker.toLowerCase() === selectedNodeKey ||
                edge.listener.toLowerCase() === selectedNodeKey;
              const isSelectedEdge = selectedEdgeKey === edge.key;
              const color = edge.isOverride ? "#EF6C57" : "#5B4CE6";
              const pillBg = edge.isOverride ? "#FDECE7" : "#EFEAFE";
              const pillText = edge.isOverride ? "#C84B35" : "#4334C9";
              const opacity = selectedNodeKey
                ? isConnectedToNode
                  ? 1
                  : 0.18
                : selectedEdgeKey
                  ? isSelectedEdge
                    ? 1
                    : 0.3
                  : 0.92;
              const textWidth = Math.max(54, edge.forms.length * 7.2 + 18);

              return (
                <g
                  className="nt-graph-edge"
                  key={edge.key}
                  onClick={() => handleSelectEdge(edge)}
                  style={{ opacity, cursor: "pointer" }}
                >
                  <path
                    d={geom.d}
                    fill="none"
                    markerEnd={
                      edge.isOverride
                        ? "url(#nt-arrow-override)"
                        : "url(#nt-arrow-default)"
                    }
                    stroke={color}
                    strokeDasharray={edge.isOverride ? "5 3" : undefined}
                    strokeWidth={isSelectedEdge ? 2.8 : 1.9}
                  />
                  <rect
                    fill={pillBg}
                    height={22}
                    rx={11}
                    stroke={isSelectedEdge ? color : "transparent"}
                    strokeWidth={1.5}
                    width={textWidth}
                    x={geom.labelX - textWidth / 2}
                    y={geom.labelY - 11}
                  />
                  <text
                    dominantBaseline="central"
                    fill={pillText}
                    fontSize={11.5}
                    fontWeight={600}
                    textAnchor="middle"
                    x={geom.labelX}
                    y={geom.labelY}
                  >
                    {edge.forms}
                  </text>
                </g>
              );
            })}

            {/* Nodes */}
            {visibleNodes.map((node, idx) => {
              const pos = nodePositions.get(node.key);
              if (!pos) return null;
              const tone = NODE_COLORS[idx % NODE_COLORS.length];
              const isSelected = selectedNodeKey === node.key;
              const dimmed =
                selectedNodeKey &&
                !isSelected &&
                !visibleEdges.some(
                  (e) =>
                    (e.speaker.toLowerCase() === selectedNodeKey &&
                      e.listener.toLowerCase() === node.key) ||
                    (e.listener.toLowerCase() === selectedNodeKey &&
                      e.speaker.toLowerCase() === node.key),
                );
              const sub = [node.gender, node.detail].filter(Boolean).join(" · ");

              return (
                <g
                  className="nt-graph-node"
                  key={node.key}
                  onClick={() => handleSelectNode(node)}
                  style={{
                    opacity: dimmed ? 0.3 : node.inChapter ? 1 : 0.65,
                    cursor: "pointer",
                  }}
                >
                  {isSelected && (
                    <circle
                      cx={pos.x}
                      cy={pos.y}
                      fill="none"
                      r={NODE_R + 6}
                      stroke={tone.stroke}
                      strokeDasharray="3 3"
                      strokeWidth={1.6}
                    />
                  )}
                  <circle
                    cx={pos.x}
                    cy={pos.y}
                    fill={tone.fill}
                    r={NODE_R}
                    stroke={tone.stroke}
                    strokeWidth={isSelected ? 2.6 : 1.8}
                  />
                  <text
                    dominantBaseline="central"
                    fill={tone.text}
                    fontSize={14}
                    fontWeight={700}
                    textAnchor="middle"
                    x={pos.x}
                    y={pos.y}
                  >
                    {userInitials(node.name)}
                  </text>
                  <text
                    fill="#1D1E2C"
                    fontSize={12.5}
                    fontWeight={600}
                    textAnchor="middle"
                    x={pos.x}
                    y={pos.y + NODE_R + 17}
                  >
                    {node.name}
                  </text>
                  {sub && (
                    <text
                      fill="#636270"
                      fontSize={10.5}
                      textAnchor="middle"
                      x={pos.x}
                      y={pos.y + NODE_R + 31}
                    >
                      {sub}
                    </text>
                  )}
                </g>
              );
            })}
          </svg>
        </div>
      )}

      {/* Inspector / Quick Editor Bar */}
      <div className="nt-graph-inspector">
        {editingActive ? (
          <form className="nt-graph-edit-form" onSubmit={saveBookRule}>
            <div className="nt-graph-edit-fields">
              <input
                onChange={(e) => setEditSpeaker(e.target.value)}
                placeholder="Người nói"
                value={editSpeaker}
              />
              <span className="nt-arrow-sep">→</span>
              <input
                onChange={(e) => setEditListener(e.target.value)}
                placeholder="Người nghe"
                value={editListener}
              />
              <input
                onChange={(e) => setEditForms(e.target.value)}
                placeholder="xưng/gọi (VD: ta/ngươi)"
                value={editForms}
              />
            </div>
            <div className="nt-inline-btns">
              <button
                className="nt-btn nt-btn-primary nt-btn-sm"
                disabled={
                  savingGlossary ||
                  !editSpeaker.trim() ||
                  !editListener.trim() ||
                  !editForms.trim()
                }
                type="submit"
              >
                Lưu toàn truyện
              </button>
              {selectedChapterId !== "all" && graphState.targetChapter && (
                <button
                  className="nt-btn nt-btn-soft-purple nt-btn-sm"
                  disabled={
                    savingGlossary ||
                    !editSpeaker.trim() ||
                    !editListener.trim() ||
                    !editForms.trim()
                  }
                  onClick={saveChapterOverride}
                  type="button"
                >
                  Ghi đè riêng Ch. {graphState.targetChapter.chapter_number}
                </button>
              )}
              <button
                className="nt-btn nt-btn-outline nt-btn-sm"
                onClick={() => setEditingActive(false)}
                type="button"
              >
                Đóng
              </button>
            </div>
          </form>
        ) : selectedNode ? (
          <div className="nt-node-inspector">
            <div className="nt-node-inspector-head">
              <strong>{selectedNode.name}</strong>
              <span className="nt-muted-inline">
                {[selectedNode.gender, selectedNode.detail]
                  .filter(Boolean)
                  .join(" · ") || "Chưa ghi chú ngôi 3"}
              </span>
              <button
                className="nt-btn nt-btn-outline nt-btn-sm"
                onClick={() => startQuickAddFromNode(selectedNode.name)}
                type="button"
              >
                <Icon name="plus" size={13} /> Thêm xưng hô từ {selectedNode.name}
              </button>
            </div>
            <div className="nt-node-inspector-cols">
              <div>
                <span className="nt-col-kicker">NÓI VỚI ({outgoingEdges.length})</span>
                {outgoingEdges.length ? (
                  <div className="nt-chip-row">
                    {outgoingEdges.map((e) => (
                      <button
                        className={`nt-pill ${
                          e.isOverride ? "nt-pill-peach" : "nt-pill-lavender"
                        }`}
                        key={e.key}
                        onClick={() => handleSelectEdge(e)}
                        type="button"
                      >
                        → {e.listener}: {e.forms}
                      </button>
                    ))}
                  </div>
                ) : (
                  <span className="nt-muted-inline">Chưa có</span>
                )}
              </div>
              <div>
                <span className="nt-col-kicker">ĐƯỢC GỌI BỞI ({incomingEdges.length})</span>
                {incomingEdges.length ? (
                  <div className="nt-chip-row">
                    {incomingEdges.map((e) => (
                      <button
                        className={`nt-pill ${
                          e.isOverride ? "nt-pill-peach" : "nt-pill-lavender"
                        }`}
                        key={e.key}
                        onClick={() => handleSelectEdge(e)}
                        type="button"
                      >
                        {e.speaker} →: {e.forms}
                      </button>
                    ))}
                  </div>
                ) : (
                  <span className="nt-muted-inline">Chưa có</span>
                )}
              </div>
            </div>
          </div>
        ) : (
          <div className="nt-graph-hint">
            <span>
              Bấm vào <strong>nhân vật</strong> để xem mọi cặp xưng hô liên quan,
              hoặc bấm vào <strong>nhãn mũi tên</strong> để sửa nhanh quy tắc
              {graphState.targetChapter
                ? ` / ghi đè riêng cho Chương ${graphState.targetChapter.chapter_number}.`
                : "."}
            </span>
            <button
              className="nt-btn nt-btn-outline nt-btn-sm"
              onClick={() => {
                setEditSpeaker(visibleNodes[0]?.name || "");
                setEditListener(visibleNodes[1]?.name || "");
                setEditForms("");
                setEditingActive(true);
              }}
              type="button"
            >
              <Icon name="plus" size={13} /> Thêm cạnh mới
            </button>
          </div>
        )}
      </div>
    </section>
  );
}
