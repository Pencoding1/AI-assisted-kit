import type { FC } from "react";
import { AbsoluteFill } from "remotion";

/**
 * Static 9:16 safe-zone overlay for the 1080x1920 master canvas.
 *
 * Top 130px is reserved for platform chrome, bottom 420px for captions and
 * progress UI, and the right 160px for the interaction button cluster.
 */
export const SafeZoneHud: FC<{ visible: boolean }> = ({ visible }) => {
  if (!visible) {
    return null;
  }

  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 130,
          background: "rgba(255, 82, 82, 0.10)",
          borderBottom: "1px dashed rgba(255, 255, 255, 0.22)",
        }}
      />
      <div
        style={{
          position: "absolute",
          bottom: 0,
          left: 0,
          right: 0,
          height: 420,
          background: "rgba(255, 82, 82, 0.08)",
          borderTop: "1px dashed rgba(255, 255, 255, 0.22)",
        }}
      />
      <div
        style={{
          position: "absolute",
          top: 0,
          bottom: 0,
          right: 0,
          width: 160,
          background: "rgba(255, 82, 82, 0.08)",
          borderLeft: "1px dashed rgba(255, 255, 255, 0.22)",
        }}
      />
    </AbsoluteFill>
  );
};
