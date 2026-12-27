// Shared look of the link-preview cards (app/opengraph-image.tsx, app/movie/[qid]/opengraph-image.tsx). next/og renders
// this JSX to a PNG with Satori: flexbox only, inline styles, its built-in font. Colours follow the dark theme.
export const OG_SIZE = { width: 1200, height: 630 };
const BG = "#151518", FG = "#ececf1", MUTED = "#9a9aa3", ACCENT = "#7aa2ff", LINE = "#34343a";

export function Card({ kicker, title, sub, list, listLabel = "Similar movies" }:
  { kicker: string; title: string; sub?: string; list?: string[]; listLabel?: string }) {
  return (
    <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", background: BG, color: FG,
      padding: "64px 72px", fontSize: 32 }}>
      <div style={{ display: "flex", color: ACCENT, fontSize: 30, fontWeight: 700 }}>MovieGraph · {kicker}</div>
      <div style={{ display: "flex", fontSize: title.length > 40 ? 64 : 80, fontWeight: 700, lineHeight: 1.1,
        marginTop: 36 }}>{title}</div>
      {sub && <div style={{ display: "flex", color: MUTED, fontSize: 34, marginTop: 18 }}>{sub}</div>}
      {list && list.length > 0 && (
        <div style={{ display: "flex", flexDirection: "column", marginTop: "auto", borderTop: `2px solid ${LINE}`,
          paddingTop: 24 }}>
          <div style={{ display: "flex", color: MUTED, fontSize: 26 }}>{listLabel}</div>
          <div style={{ display: "flex", fontSize: 34, marginTop: 8 }}>{list.join("  ·  ")}</div>
        </div>
      )}
    </div>
  );
}
