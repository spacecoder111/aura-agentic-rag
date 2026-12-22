import { useEffect, useRef, useState } from "react";
import { MessageSquare, Minus, Plus, RefreshCw } from "lucide-react";
import { api } from "../lib/api";
import type { GraphNode, KnowledgeGraph, ThemeMode, Workspace } from "../lib/types";

interface GraphViewProps {
  workspace: Workspace | null;
  theme: ThemeMode;
  onAskAbout: (topic: string) => void;
}

interface SimNode extends GraphNode {
  x: number;
  y: number;
  vx: number;
  vy: number;
  radius: number;
}

const GROUP_COLORS: Record<string, string> = {
  document: "#f4f4f6",
  technique: "#72c49a",
  model: "#94a3b8",
  metric: "#60a5fa",
  system: "#a1a1aa",
  acronym: "#d4d4d8",
  concept: "#71717a",
};

const GROUP_LABELS: Record<string, string> = {
  document: "Document",
  technique: "Method",
  model: "Model",
  metric: "Metric",
  system: "System",
  acronym: "Term",
  concept: "Concept",
};

export function GraphView({ workspace, theme, onAskAbout }: GraphViewProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [graph, setGraph] = useState<KnowledgeGraph>({ nodes: [], links: [] });
  const [selected, setSelected] = useState<GraphNode | null>(null);
  const [zoom, setZoom] = useState(1);
  const [loading, setLoading] = useState(false);

  const loadGraph = async () => {
    if (!workspace) return;
    setLoading(true);
    try {
      const data = await api.getGraph(workspace.id);
      setGraph(data);
      setSelected(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadGraph();
  }, [workspace?.id]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || graph.nodes.length === 0) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const isDark = theme === "dark";
    const bgHalo = isDark ? "#0b0b0c" : "#fafafa";
    const labelColor = isDark ? "#e4e4e7" : "#18181b";
    const edgeBase = isDark ? "rgba(161,161,170,0.16)" : "rgba(17,17,19,0.09)";
    const edgeHot = isDark ? "#72c49a" : "#166534";

    const resize = () => {
      const rect = canvas.parentElement?.getBoundingClientRect();
      if (!rect) return;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = rect.width * dpr;
      canvas.height = rect.height * dpr;
      canvas.style.width = `${rect.width}px`;
      canvas.style.height = `${rect.height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();

    const width = canvas.parentElement?.clientWidth || 900;
    const height = canvas.parentElement?.clientHeight || 600;
    const cx = width / 2;
    const cy = height / 2;

    const nodes: SimNode[] = graph.nodes.map((n, i) => {
      const angle = (i / Math.max(1, graph.nodes.length)) * Math.PI * 2;
      const spread = n.group === "document" ? 115 : 220 + (i % 3) * 32;
      return {
        ...n,
        x: cx + Math.cos(angle) * spread,
        y: cy + Math.sin(angle) * spread,
        vx: 0,
        vy: 0,
        radius: n.group === "document" ? 10.5 : Math.min(8.5, 4.5 + Math.sqrt(n.weight || 1) * 1.3),
      };
    });

    const nodeMap = new Map(nodes.map((n) => [n.id, n]));
    const links = graph.links
      .map((l) => ({ a: nodeMap.get(l.source), b: nodeMap.get(l.target), weight: l.weight, kind: l.kind }))
      .filter((l): l is { a: SimNode; b: SimNode; weight: number; kind: string } => Boolean(l.a && l.b));

    let hovered: SimNode | null = null;
    let dragging: SimNode | null = null;
    let rafId = 0;

    const getPointer = (e: MouseEvent) => {
      const rect = canvas.getBoundingClientRect();
      return {
        x: (e.clientX - rect.left - cx) / zoom + cx,
        y: (e.clientY - rect.top - cy) / zoom + cy,
      };
    };

    const onMove = (e: MouseEvent) => {
      const p = getPointer(e);
      if (dragging) {
        dragging.x = p.x;
        dragging.y = p.y;
        dragging.vx = 0;
        dragging.vy = 0;
        return;
      }
      hovered = nodes.find((n) => Math.hypot(n.x - p.x, n.y - p.y) <= n.radius + 7) || null;
      canvas.style.cursor = hovered ? "pointer" : "default";
    };

    const onDown = (e: MouseEvent) => {
      const p = getPointer(e);
      const hit = nodes.find((n) => Math.hypot(n.x - p.x, n.y - p.y) <= n.radius + 7) || null;
      if (hit) {
        dragging = hit;
        setSelected(hit);
      } else {
        setSelected(null);
      }
    };

    const onUp = () => {
      dragging = null;
    };

    canvas.addEventListener("mousemove", onMove);
    canvas.addEventListener("mousedown", onDown);
    window.addEventListener("mouseup", onUp);
    window.addEventListener("resize", resize);

    let tick = 0;
    const step = () => {
      tick++;
      const alpha = Math.max(0.06, 1 - tick / 260);
      for (let i = 0; i < nodes.length; i++) {
        const a = nodes[i];
        a.vx += (cx - a.x) * 0.002 * alpha;
        a.vy += (cy - a.y) * 0.002 * alpha;
        for (let j = i + 1; j < nodes.length; j++) {
          const b = nodes[j];
          const dx = b.x - a.x || 0.1;
          const dy = b.y - a.y || 0.1;
          const dist = Math.hypot(dx, dy) || 1;
          if (dist < 290) {
            const minDist = a.radius + b.radius + 64;
            const force = ((dist < minDist ? 3200 : 820) / (dist * dist)) * alpha;
            const fx = (dx / dist) * force;
            const fy = (dy / dist) * force;
            a.vx -= fx;
            a.vy -= fy;
            b.vx += fx;
            b.vy += fy;
          }
        }
      }

      for (const l of links) {
        const dx = l.b.x - l.a.x;
        const dy = l.b.y - l.a.y;
        const dist = Math.hypot(dx, dy) || 1;
        const target = l.kind === "mentions" ? 130 : 155;
        const pull = (dist - target) * 0.01 * alpha;
        const fx = (dx / dist) * pull;
        const fy = (dy / dist) * pull;
        l.a.vx += fx;
        l.a.vy += fy;
        l.b.vx -= fx;
        l.b.vy -= fy;
      }

      for (const n of nodes) {
        if (n === dragging) continue;
        n.vx *= 0.82;
        n.vy *= 0.82;
        n.x += n.vx;
        n.y += n.vy;
      }

      ctx.clearRect(0, 0, width, height);
      ctx.save();
      ctx.translate(cx, cy);
      ctx.scale(zoom, zoom);
      ctx.translate(-cx, -cy);

      const focusId = hovered?.id || selected?.id;

      for (const l of links) {
        const active = focusId && (l.a.id === focusId || l.b.id === focusId);
        ctx.beginPath();
        ctx.moveTo(l.a.x, l.a.y);
        ctx.lineTo(l.b.x, l.b.y);
        ctx.strokeStyle = active ? edgeHot : edgeBase;
        ctx.lineWidth = active ? 1.5 : 0.85;
        ctx.globalAlpha = focusId ? (active ? 0.9 : 0.35) : 1;
        ctx.stroke();
      }
      ctx.globalAlpha = 1;

      for (const n of nodes) {
        const color = GROUP_COLORS[n.group] || "#6d6a62";
        const isHot = focusId === n.id;

        ctx.beginPath();
        ctx.arc(n.x, n.y, isHot ? n.radius + 2 : n.radius, 0, Math.PI * 2);
        ctx.fillStyle = color;
        ctx.fill();
        ctx.lineWidth = isHot ? 2.2 : 1.5;
        ctx.strokeStyle = bgHalo;
        ctx.stroke();

        // Crisp paper halo behind label for instant readability
        const label = n.label.length > 22 ? n.label.slice(0, 20) + "…" : n.label;
        ctx.font = n.group === "document" ? "600 11.5px Inter, sans-serif" : "500 10.5px Inter, sans-serif";
        ctx.textAlign = "center";
        ctx.lineWidth = 3.5;
        ctx.strokeStyle = bgHalo;
        ctx.lineJoin = "round";
        ctx.strokeText(label, n.x, n.y + n.radius + 14);
        ctx.fillStyle = labelColor;
        ctx.fillText(label, n.x, n.y + n.radius + 14);
      }

      ctx.restore();
      rafId = requestAnimationFrame(step);
    };
    step();

    return () => {
      cancelAnimationFrame(rafId);
      canvas.removeEventListener("mousemove", onMove);
      canvas.removeEventListener("mousedown", onDown);
      window.removeEventListener("mouseup", onUp);
      window.removeEventListener("resize", resize);
    };
  }, [graph, zoom, selected?.id, theme]);

  return (
    <div className="h-full flex flex-col">
      <div className="px-6 md:px-10 py-5 border-b border-[var(--border)] flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[20px] font-semibold tracking-[-0.025em] text-[var(--ink)] leading-tight">
            Knowledge map
          </h1>
          <p className="text-[13px] text-[var(--ink-muted)] mt-0.5 tabular-nums">
            {graph.nodes.length} entities and documents · {graph.links.length} co-occurrence links
          </p>
        </div>

        <div className="flex items-center gap-1.5">
          <div className="inline-flex rounded-lg border border-[var(--border)] bg-[var(--surface)] overflow-hidden">
            <button
              onClick={() => setZoom((z) => Math.max(0.55, +(z - 0.15).toFixed(2)))}
              className="h-8 w-8 flex items-center justify-center text-[var(--ink-secondary)] hover:bg-[var(--surface-subtle)] cursor-pointer"
              title="Zoom out"
            >
              <Minus className="h-3.5 w-3.5" />
            </button>
            <span className="h-8 px-2 flex items-center text-[11.5px] font-mono-num text-[var(--ink-muted)] border-x border-[var(--border)]">
              {Math.round(zoom * 100)}%
            </span>
            <button
              onClick={() => setZoom((z) => Math.min(1.9, +(z + 0.15).toFixed(2)))}
              className="h-8 w-8 flex items-center justify-center text-[var(--ink-secondary)] hover:bg-[var(--surface-subtle)] cursor-pointer"
              title="Zoom in"
            >
              <Plus className="h-3.5 w-3.5" />
            </button>
          </div>
          <button
            onClick={loadGraph}
            className="h-8 px-3 rounded-lg flex items-center gap-1.5 text-[12.5px] font-medium bg-[var(--surface)] border border-[var(--border)] hover:border-[var(--border-strong)] cursor-pointer"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
          </button>
        </div>
      </div>

      <div className="flex-1 relative min-h-0">
        {graph.nodes.length === 0 ? (
          <div className="h-full flex items-center justify-center text-sm text-[var(--ink-muted)]">
            Add documents to your library to automatically build the concept map.
          </div>
        ) : (
          <canvas ref={canvasRef} className="w-full h-full block" />
        )}

        {/* Quiet legend */}
        <div className="absolute bottom-4 left-5 flex flex-wrap items-center gap-x-4 gap-y-1.5 px-3.5 py-2 rounded-lg bg-[var(--surface)]/95 border border-[var(--border)] text-[11.5px] text-[var(--ink-secondary)]">
          {Object.entries(GROUP_COLORS).map(([group, color]) => (
            <span key={group} className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full" style={{ background: color }} />
              {GROUP_LABELS[group]}
            </span>
          ))}
        </div>

        {/* Selected node card */}
        {selected && (
          <div className="absolute top-4 right-5 w-72 ui-card p-4 space-y-3" style={{ boxShadow: "var(--shadow-popover)" }}>
            <div className="flex items-center gap-2 text-[11.5px] text-[var(--ink-muted)]">
              <span
                className="h-2.5 w-2.5 rounded-full"
                style={{ background: GROUP_COLORS[selected.group] || "#64748b" }}
              />
              {GROUP_LABELS[selected.group] || selected.group}
            </div>
            <div className="text-[15px] font-semibold text-[var(--ink)] leading-snug">
              {selected.label}
            </div>
            <div className="text-[12px] text-[var(--ink-muted)] tabular-nums">
              Appears in {selected.weight} passage{selected.weight === 1 ? "" : "s"}
            </div>
            <button
              onClick={() => onAskAbout(`Explain "${selected.label}" using the documents in this workspace.`)}
              className="w-full h-8 rounded-md text-[12.5px] font-medium bg-[var(--ink)] text-[var(--bg)] hover:opacity-90 transition flex items-center justify-center gap-1.5 cursor-pointer"
            >
              <MessageSquare className="h-3.5 w-3.5" /> Ask about this
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
