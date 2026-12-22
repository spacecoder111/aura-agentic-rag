import { cn } from "../lib/utils";

interface FolderBadge {
  label: string;
  bg: string;
  fg: string;
}

interface FolderCardProps {
  title: string;
  count: number;
  active?: boolean;
  badges?: FolderBadge[];
  paperLabel?: string;
  onClick?: () => void;
}

/**
 * Tactile matte-charcoal folder card inspired by Kevin's Dribbble "AI Knowledge Base" shot.
 * On hover or active state, crisp white paper sheets fan smoothly out of the folder pocket.
 */
export function FolderCard({
  title,
  count,
  active = false,
  badges = [],
  paperLabel = "PDF",
  onClick,
}: FolderCardProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        "kb-folder-card w-full text-center flex flex-col items-center",
        active && "kb-folder-card-active"
      )}
    >
      <div className="relative w-[138px] h-[106px] mt-1 mb-3 select-none">
        {/* Back tab + folder body */}
        <svg viewBox="0 0 138 106" className="w-full h-full overflow-visible" aria-hidden="true">
          {/* Rear folder silhouette */}
          <path
            d="M4 22C4 15.3726 9.37258 10 16 10H46C50.4 10 53.5 12.2 56 15.8L59 20H122C128.627 20 134 25.3726 134 32V92C134 98.6274 128.627 104 122 104H16C9.37258 104 4 98.6274 4 92V22Z"
            fill="var(--folder-back)"
            stroke="var(--folder-edge)"
            strokeWidth="1"
          />

          {/* Peeking white paper sheets (animate up on hover) */}
          <g className="kb-paper kb-paper-1" style={{ transformOrigin: "40px 55px" }}>
            <rect
              x="16"
              y="22"
              width="52"
              height="60"
              rx="6"
              fill="#f3f3f5"
              stroke="rgba(0,0,0,0.08)"
              strokeWidth="0.75"
            />
            <rect x="23" y="31" width="26" height="3" rx="1.5" fill="#d4d4d8" />
            <rect x="23" y="37" width="34" height="2.5" rx="1.2" fill="#e4e4e7" />
          </g>

          <g className="kb-paper kb-paper-2" style={{ transformOrigin: "69px 55px" }}>
            <rect
              x="44"
              y="18"
              width="52"
              height="62"
              rx="6"
              fill="#ffffff"
              stroke="rgba(0,0,0,0.08)"
              strokeWidth="0.75"
            />
            <text
              x="70"
              y="33"
              textAnchor="middle"
              fill="#27272a"
              fontSize="9"
              fontWeight="700"
              fontFamily="Inter, sans-serif"
            >
              {paperLabel}
            </text>
            <rect x="52" y="39" width="36" height="2.5" rx="1.2" fill="#d4d4d8" />
          </g>

          <g className="kb-paper kb-paper-3" style={{ transformOrigin: "96px 55px" }}>
            <rect
              x="70"
              y="23"
              width="52"
              height="58"
              rx="6"
              fill="#ececef"
              stroke="rgba(0,0,0,0.08)"
              strokeWidth="0.75"
            />
          </g>

          {/* Front matte pocket */}
          <defs>
            <linearGradient id={`fg-${title.replace(/\W/g, "")}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--folder-front-hi)" />
              <stop offset="100%" stopColor="var(--folder-front)" />
            </linearGradient>
          </defs>
          <path
            d="M4 38C4 32.4772 8.47715 28 14 28H124C129.523 28 134 32.4772 134 38V92C134 98.6274 128.627 104 122 104H16C9.37258 104 4 98.6274 4 92V38Z"
            fill={`url(#fg-${title.replace(/\W/g, "")})`}
            stroke="var(--folder-edge)"
            strokeWidth="1"
          />
          {/* Subtle top specular bevel on pocket lip */}
          <line x1="14" y1="29" x2="124" y2="29" stroke="rgba(255,255,255,0.10)" strokeWidth="1" />
        </svg>

        {/* Overlapping circular micro-badges in bottom-left of folder face */}
        {badges.length > 0 && (
          <div className="absolute left-3.5 bottom-2.5 flex items-center -space-x-1">
            {badges.slice(0, 3).map((b, i) => (
              <span
                key={`${b.label}-${i}`}
                className="h-[24px] w-[24px] rounded-full flex items-center justify-center text-[6.5px] font-bold tracking-[0.02em] border-[1.5px]"
                style={{
                  background: b.bg,
                  color: b.fg,
                  borderColor: "var(--folder-front)",
                  zIndex: badges.length - i,
                }}
                title={b.label}
              >
                {b.label}
              </span>
            ))}
          </div>
        )}
      </div>

      <div className="text-[13.5px] font-medium text-[var(--ink)] leading-snug truncate max-w-full">
        {title}
      </div>
      <div className="text-[12px] text-[var(--ink-muted)] mt-0.5 tabular-nums">
        {count} {count === 1 ? "File" : "Files"}
      </div>
    </button>
  );
}
